"""Exercise the offline schema loader independently of ticket contracts."""

from collections.abc import Iterator
from decimal import localcontext
import json
from pathlib import Path
import socket
import subprocess
import sys
from urllib import request

import pytest

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import SchemaRegistry
from workflow_kit.schema_registry import strict_json

_DIALECT = "https://json-schema.org/draft/2020-12/schema"
_BASE = "https://schemas.example.invalid/test/"


@pytest.fixture(autouse=True)
def deny_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Fail on URL retrieval, socket creation or DNS access."""

    def denied(*_args: object, **_kwargs: object) -> None:
        pytest.fail("schema validation attempted network access")

    with monkeypatch.context() as patch:
        patch.setattr(request, "urlopen", denied)
        patch.setattr(socket, "socket", denied)
        patch.setattr(socket, "create_connection", denied)
        patch.setattr(socket, "getaddrinfo", denied)
        yield


def _load(
    directory: Path,
    *,
    base: str = _BASE,
    ids: dict[str, str] | None = None,
    **schemas: dict[str, object],
) -> SchemaRegistry:
    expected = {}
    for name, schema in schemas.items():
        filename = f"{name}.schema.json"
        identifier = (ids or {}).get(name, f"{base}{filename}")
        expected[name] = (filename, identifier)
        document = {"$schema": _DIALECT, "$id": identifier, **schema}
        (directory / filename).write_text(
            json.dumps(document), encoding="utf-8"
        )
    return SchemaRegistry.load(directory, expected, ("uri", "date-time"))


def test_load_without_ticket_imports(tmp_path: Path) -> None:
    """Validate a fresh custom resource set without loading ticket modules."""
    _load(tmp_path, sample={"type": "integer"})
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
from pathlib import Path
import sys
from workflow_kit.schema_registry import SchemaRegistry

registry = SchemaRegistry.load(
    Path(sys.argv[1]), {'sample': ('sample.schema.json', sys.argv[2])}, ()
)
assert registry.diagnostics == ()
assert registry.check('sample', 'record.json', 14) == ()
assert registry.check('sample', 'record.json', '14')[0].path == 'record.json'
assert not any(
    name.startswith(('workflow_kit.ticket', 'workflow_kit_software_development'))
    for name in sys.modules
)
""",
            str(tmp_path),
            f"{_BASE}sample.schema.json",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_nested_reference_bases_and_formats(tmp_path: Path) -> None:
    """Resolve relative resources, anchors, escaped pointers and formats."""
    registry = _load(
        tmp_path,
        sample={
            "type": "object",
            "properties": {
                "~/": {"$ref": "nested/entry#local"},
                "time": {"$ref": "fields.schema.json#/$defs/a~1b~0"},
            },
            "$defs": {
                "unused": {"$ref": "fields.schema.json#never-used"},
                "nested": {
                    "$id": "nested/entry",
                    "$anchor": "local",
                    "$ref": "../fields.schema.json#url",
                },
            },
        },
        fields={
            "$defs": {
                "a/b~": {"type": "string", "format": "date-time"},
                "uri": {"$anchor": "url", "format": "uri"},
                "never-used": {"$anchor": "never-used", "type": "string"},
            }
        },
    )
    assert registry.diagnostics == ()
    valid = {
        "~/": "https://example.invalid/path",
        "time": "2026-01-01T00:00:00Z",
    }
    assert registry.check("sample", "record.json", valid) == ()

    malformed = {"time": "2026-02-30T00:00:00Z", "~/": "/relative"}
    errors = registry.check("sample", "record.json", malformed)
    assert [(error.path, error.pointer) for error in errors] == [
        ("record.json", "/time"),
        ("record.json", "/~0~1"),
    ]
    assert "format:" in errors[0].message and "date-time" in errors[0].message
    assert "format:" in errors[1].message and "uri" in errors[1].message


@pytest.mark.parametrize(
    ("applicator", "restriction", "target", "valid", "invalid"),
    [
        ("contains", {}, {"type": "integer"}, [1], ["1"]),
        (
            "allOf",
            {"unevaluatedProperties": False},
            {"properties": {"x": {"type": "integer"}}},
            {"x": 1},
            {"x": "1"},
        ),
        (
            "allOf",
            {"unevaluatedItems": False},
            {"prefixItems": [{"type": "integer"}]},
            [1],
            ["1"],
        ),
    ],
)
def test_embedded_reference_keeps_lexical_base(
    tmp_path: Path,
    applicator: str,
    restriction: dict[str, object],
    *,
    target: dict[str, object],
    valid: object,
    invalid: object,
) -> None:
    """Apply the embedded base during validation and annotation collection."""
    embedded = {"$id": "inner/test", "$ref": "value"}
    registry = _load(
        tmp_path,
        sample={
            applicator: [embedded] if applicator == "allOf" else embedded,
            **restriction,
            "$defs": {"value": {"$id": "inner/value", **target}},
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", valid) == ()
    errors = registry.check("sample", "record.json", invalid)
    assert errors
    assert all(
        "unresolved schema reference" not in error.message for error in errors
    )


@pytest.mark.parametrize("scheme", ["https", "coap", "s3"])
def test_hierarchical_ids_resolve_relative_resources(
    tmp_path: Path, scheme: str
) -> None:
    """Resolve relative IDs and both references without scheme handlers."""
    registry = _load(
        tmp_path,
        base=f"{scheme}://schemas.example.invalid/test/",
        sample={
            "$ref": "fields.schema.json#entry",
        },
        fields={
            "$anchor": "entry",
            "$ref": "inner/entry",
            "$defs": {
                "nested": {
                    "$id": "inner/entry",
                    "$dynamicRef": "value#number",
                },
                "value": {
                    "$id": "inner/value",
                    "$dynamicAnchor": "number",
                    "type": "integer",
                },
            },
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", 1) == ()
    assert registry.check("sample", "record.json", "1") == (
        Diagnostic("record.json", "", "type: '1' is not of type 'integer'"),
    )


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
@pytest.mark.parametrize(
    ("base", "reference", "correct", "neighbor"),
    [
        (
            "https://schemas.example.invalid/",
            "values//number#slot",
            "https://schemas.example.invalid/values//number",
            "https://schemas.example.invalid/values/number",
        ),
        (
            "coap://schemas.example.invalid/path//",
            "number#slot",
            "coap://schemas.example.invalid/path//number",
            "coap://schemas.example.invalid/path/number",
        ),
        (
            "https://schemas.example.invalid/",
            "https://schemas.example.invalid/deeper/../values//number#slot",
            "https://schemas.example.invalid/values//number",
            "https://schemas.example.invalid/values/number",
        ),
        (
            "widget:schemas/",
            "./values/../number?#slot",
            "widget:schemas/number?",
            "widget:schemas/number",
        ),
        (
            "s3://schemas.example.invalid/",
            "//another.example.invalid/a/./b/../value#slot",
            "s3://another.example.invalid/a/value",
            "s3://another.example.invalid/a/value?",
        ),
    ],
)
def test_uri_references_select_the_exact_local_resource(
    tmp_path: Path,
    keyword: str,
    base: str,
    *,
    reference: str,
    correct: str,
    neighbor: str,
) -> None:
    """Keep URI components intact while resolving the reference path."""
    registry = _load(
        tmp_path,
        base=base,
        sample={
            keyword: reference,
            "$defs": {
                "correct": {
                    "$id": correct,
                    "$dynamicAnchor": "slot",
                    "type": "integer",
                },
                "neighbor": {
                    "$id": neighbor,
                    "$dynamicAnchor": "slot",
                    "type": "string",
                },
            },
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", 1) == ()
    assert registry.check("sample", "record.json", "1") == (
        Diagnostic("record.json", "", "type: '1' is not of type 'integer'"),
    )


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
@pytest.mark.parametrize(
    "embedded", [True, False], ids=["embedded", "separate"]
)
@pytest.mark.parametrize(
    ("base", "reference", "integer_id", "string_id"),
    [
        (
            "https://schemas.example.invalid/",
            "HtTpS://schemas.example.invalid/values//number#slot",
            "https://schemas.example.invalid/values//number",
            "https://schemas.example.invalid/values/number",
        ),
        (
            "https://schemas.example.invalid/",
            "https://schemas.example.invalid/values//number#slot",
            "HtTpS://schemas.example.invalid/values//number",
            "https://schemas.example.invalid/values/number",
        ),
        (
            "file://remote.invalid/",
            "file:///shared/number#slot",
            "file:///shared/number",
            "file://remote.invalid/shared/number",
        ),
        (
            "file://remote.invalid/",
            "///shared/number#slot",
            "file:///shared/number",
            "file://remote.invalid/shared/number",
        ),
        (
            "file://remote.invalid/",
            "file://remote.invalid/shared/number#slot",
            "file://remote.invalid/shared/number",
            "file:///shared/number",
        ),
        (
            "file://remote.invalid/",
            "/shared/number#slot",
            "file://remote.invalid/shared/number",
            "file:///shared/number",
        ),
    ],
    ids=[
        "mixed-case-reference",
        "mixed-case-id",
        "absolute-empty-authority",
        "relative-empty-authority",
        "explicit-named-authority",
        "inherited-named-authority",
    ],
)
def test_reference_resource_identity(
    tmp_path: Path,
    keyword: str,
    embedded: bool,
    *,
    base: str,
    reference: str,
    integer_id: str,
    string_id: str,
) -> None:
    """Resolve schema identities during preflight and instance validation."""
    targets: dict[str, dict[str, object]] = {
        "integer": {"$dynamicAnchor": "slot", "type": "integer"},
        "string": {"$dynamicAnchor": "slot", "type": "string"},
    }
    ids = {"integer": integer_id, "string": string_id}
    sample: dict[str, object] = {keyword: reference}
    if embedded:
        sample["$defs"] = {
            name: {"$id": ids[name], **schema}
            for name, schema in targets.items()
        }
        registry = _load(tmp_path, base=base, sample=sample)
    else:
        registry = _load(tmp_path, base=base, ids=ids, sample=sample, **targets)

    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", 1) == ()
    assert registry.check("sample", "record.json", "1") == (
        Diagnostic("record.json", "", "type: '1' is not of type 'integer'"),
    )


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
@pytest.mark.parametrize(
    ("reference", "target"),
    [
        ("child.schema.json", "child.schema.json"),
        ("#/$defs/n", "sample.schema.json#/$defs/n"),
    ],
)
def test_reference_diagnostic_public_uri(
    tmp_path: Path, keyword: str, *, reference: str, target: str
) -> None:
    """Report a public URI when oneOf displays the matching branches."""
    registry = _load(
        tmp_path,
        child={"type": "number"},
        sample={
            "$defs": {"n": {"type": "number"}},
            "properties": {
                "a/b~": {"oneOf": [{keyword: reference}, {"type": "integer"}]},
            },
        },
    )
    assert registry.diagnostics == ()
    sources = {path: path.read_bytes() for path in tmp_path.iterdir()}
    branch = {keyword: f"{_BASE}{target}"}
    record = {"a/b~": 1}
    expected = (
        Diagnostic(
            "record.json",
            "/a~1b~0",
            f"oneOf: 1 is valid under each of {{'type': 'integer'}}, {branch!r}",
        ),
    )
    assert registry.check("sample", "record.json", record) == expected
    assert registry.check("sample", "record.json", {"a/b~": 1.5}) == ()
    assert registry.check("sample", "record.json", {"a/b~": "no"}) == (
        Diagnostic(
            "record.json",
            "/a~1b~0",
            "oneOf: 'no' is not valid under any of the given schemas",
        ),
    )
    assert registry.check("sample", "record.json", record) == expected
    assert record == {"a/b~": 1}
    assert {path: path.read_bytes() for path in sources} == sources


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
@pytest.mark.parametrize(
    ("reference", "target"),
    [
        ("child.schema.json", "child.schema.json"),
        ("#/$defs/n", "sample.schema.json#/$defs/n"),
    ],
)
def test_reference_diagnostic_negated_uri(
    tmp_path: Path, keyword: str, *, reference: str, target: str
) -> None:
    """Report a public URI when not displays the matching branch."""
    registry = _load(
        tmp_path,
        child={"type": "number"},
        sample={
            "$defs": {"n": {"type": "number"}},
            "not": {keyword: reference},
        },
    )
    assert registry.diagnostics == ()
    branch = {keyword: f"{_BASE}{target}"}
    assert registry.check("sample", "record.json", 1) == (
        Diagnostic(
            "record.json",
            "",
            f"not: 1 should not be valid under {branch!r}",
        ),
    )
    assert registry.check("sample", "record.json", "no") == ()


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_reference_diagnostic_embedded_ids_and_fragments(
    tmp_path: Path, keyword: str
) -> None:
    """Display nested generated IDs and references in matching branch order."""
    registry = _load(
        tmp_path,
        base="file://remote.invalid/",
        sample={
            "$defs": {
                "child": {
                    "$id": "///shared/number",
                    "$defs": {"n": {"type": "number"}},
                },
                "neighbor": {
                    "$id": "/shared/number",
                    "$defs": {"n": {"type": "string"}},
                },
            },
            "oneOf": [
                {
                    "$id": "///branch",
                    "allOf": [{keyword: "///shared/number#/$defs/n"}],
                },
                {keyword: "FiLe:///shared/number#%2F$defs/n"},
                {keyword: "file://remote.invalid/shared/number#/$defs/n"},
            ],
        },
    )
    assert registry.diagnostics == ()
    ref = {keyword: "file:///shared/number#/$defs/n"}
    embedded = {"$id": "file:///branch", "allOf": [ref]}
    assert registry.check("sample", "record.json", 1) == (
        Diagnostic(
            "record.json",
            "",
            f"oneOf: 1 is valid under each of {ref!r}, {embedded!r}",
        ),
    )
    assert registry.check("sample", "record.json", "no") == ()


def test_reference_diagnostic_preserves_caller_literals(tmp_path: Path) -> None:
    """Preserve literal content and sorted diagnostics around an unused branch."""
    target = f"{_BASE}child.schema.json"
    opaque_looking = f"urn:workflow-kit:{target.encode().hex()}"
    string_branch = {"type": "string", "title": opaque_looking}
    const_branch = {"const": opaque_looking}
    registry = _load(
        tmp_path,
        child={"type": "number"},
        sample={
            "properties": {
                "b": {
                    "oneOf": [
                        {"$ref": "child.schema.json"},
                        string_branch,
                        const_branch,
                    ]
                },
                "a": {"type": "integer"},
            },
        },
    )
    assert registry.diagnostics == ()
    record = {"a": opaque_looking, "b": opaque_looking}
    assert registry.check("sample", "record.json", record) == (
        Diagnostic(
            "record.json",
            "/a",
            f"type: {opaque_looking!r} is not of type 'integer'",
        ),
        Diagnostic(
            "record.json",
            "/b",
            f"oneOf: {opaque_looking!r} is valid under each of {const_branch!r}, "
            f"{string_branch!r}",
        ),
    )
    assert record == {"a": opaque_looking, "b": opaque_looking}


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_missing_empty_authority_target(tmp_path: Path, keyword: str) -> None:
    """Reject an unused reference when only the named-authority ID exists."""
    registry = _load(
        tmp_path,
        base="file://remote.invalid/",
        sample={
            "$defs": {
                "unused": {keyword: "///shared/number#slot"},
                "neighbor": {
                    "$id": "/shared/number",
                    "$dynamicAnchor": "slot",
                },
            },
        },
    )
    assert registry.diagnostics == (
        Diagnostic(
            "sample.schema.json",
            f"/$defs/unused/{keyword}",
            "unresolved schema reference",
        ),
    )


def test_relative_ids_use_the_same_uri_resolution(tmp_path: Path) -> None:
    """Register a relative ID at the same URI as an equivalent reference."""
    registry = _load(
        tmp_path,
        base="widget:schemas/unused/../root/",
        sample={
            "$ref": "widget:schemas/root/values//number",
            "$defs": {
                "correct": {
                    "$id": "values//missing/../number",
                    "type": "integer",
                },
                "neighbor": {"$id": "values/number", "type": "string"},
            },
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", 1) == ()
    assert registry.check("sample", "record.json", "1")


def test_dynamic_reference_uses_local_scope(tmp_path: Path) -> None:
    """Follow a recursive dynamic anchor through a relative nested resource."""
    registry = _load(
        tmp_path,
        sample={
            "$dynamicAnchor": "item",
            "$ref": "nested/branch",
            "required": ["label"],
        },
        tree={
            "$defs": {
                "branch": {
                    "$id": "nested/branch",
                    "$dynamicAnchor": "item",
                    "type": "object",
                    "properties": {
                        "child": {"$dynamicRef": "#item"},
                    },
                }
            },
        },
    )
    assert registry.diagnostics == ()
    assert (
        registry.check(
            "sample",
            "record.json",
            {"label": "root", "child": {"label": "leaf"}},
        )
        == ()
    )
    errors = registry.check(
        "sample", "record.json", {"label": "root", "child": {}}
    )
    assert [item.pointer for item in errors] == ["/child"]
    assert "required" in errors[0].message


@pytest.mark.parametrize("reference", ["#/$defs/value", "value.json"])
def test_dynamic_override_keeps_its_own_lexical_base(
    tmp_path: Path, reference: str
) -> None:
    """Resolve a reference inside a caller's selected dynamic anchor."""
    registry = _load(
        tmp_path,
        sample={
            "$ref": "inner/nested",
            "$defs": {
                "override": {"$dynamicAnchor": "slot", "$ref": reference},
                "value": {"$id": "value.json", "type": "integer"},
                "nested": {
                    "$id": "inner/nested",
                    "properties": {"x": {"$dynamicRef": "#slot"}},
                    "$defs": {
                        "anchor": {"$dynamicAnchor": "slot", "type": "string"},
                        "value": {"type": "string"},
                    },
                },
            },
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", {"x": 1}) == ()
    assert registry.check("sample", "record.json", {"x": "1"}) == (
        Diagnostic("record.json", "/x", "type: '1' is not of type 'integer'"),
    )


def test_static_reference_to_dynamic_anchor(tmp_path: Path) -> None:
    """Use the exact target even if the caller has the same dynamic anchor."""
    registry = _load(
        tmp_path,
        sample={
            "$dynamicAnchor": "item",
            "$ref": "target.schema.json#item",
            "unevaluatedProperties": False,
        },
        target={
            "$defs": {
                "nested%#~/🌏": {
                    "$dynamicAnchor": "item",
                    "type": "object",
                    "properties": {"label": {"type": "string"}},
                },
            },
        },
    )
    assert registry.diagnostics == ()
    assert registry.check("sample", "record.json", {"label": "hello"}) == ()
    errors = registry.check("sample", "record.json", {"label": 12})
    assert errors == (
        Diagnostic("record.json", "/label", "type: 12 is not of type 'string'"),
    )


@pytest.mark.parametrize(
    ("divisor", "instance", "valid"),
    [
        (b"0.1", b"100000000000000000000000000000", True),
        (b"0.1", b"10000000000000000000000000000.1", True),
        (b"0.1", b"-10000000000000000000000000000.15", False),
        (b"1e-29", b"1", True),
        (b"1e-29", 0.9, True),
        (b"0.1", 0.9, True),
        (b"0.1", 0.91, False),
        (b"0.03", b"2e-1000000000", False),
        (b"0.03e-1000000000", b"1", False),
        (b"0.03e-1000000000", b"3", True),
        (b"1e-1000000000", b"0.3", True),
        (b"0.25", b"0.5", True),
        (b"3", b"9", True),
        (b"3", b"10", False),
    ],
)
def test_exact_multiple_of(
    tmp_path: Path, divisor: bytes, instance: bytes | float, *, valid: bool
) -> None:
    """Check exact divisibility at any Decimal precision and exponent."""
    filename = "sample.schema.json"
    identifier = f"{_BASE}{filename}"
    content = (
        f'{{"$schema":"{_DIALECT}","$id":"{identifier}",'
        '"$ref":"embedded","$defs":{"object":'
        f'{{"$id":"embedded","$schema":"{_DIALECT}","multipleOf":'
    )
    (tmp_path / filename).write_bytes(content.encode() + divisor + b"}}}")
    registry = SchemaRegistry.load(
        tmp_path, {"sample": (filename, identifier)}, ()
    )

    assert registry.diagnostics == ()
    record = strict_json(instance) if isinstance(instance, bytes) else instance
    with localcontext(prec=2, Emin=-10, Emax=10):
        errors = registry.check("sample", "record.json", record)
    if valid:
        assert errors == ()
    else:
        assert len(errors) == 1
        assert errors[0].message.startswith("multipleOf:")


@pytest.mark.parametrize(
    ("keyword", "reference", "reason"),
    [
        ("$ref", "#/missing", "unresolved schema reference"),
        ("$ref", "#/$defs/typed/type", "does not target a schema"),
        ("$ref", "#/$defs/typed/examples/0", "does not target a schema"),
        ("$ref", "nested/absent#key", "unresolved schema reference"),
        (
            "$ref",
            "https://example.invalid/missing",
            "unresolved schema reference",
        ),
        ("$dynamicRef", "#missing", "unresolved schema reference"),
    ],
)
def test_unused_reference_is_verified(
    tmp_path: Path, keyword: str, reference: str, *, reason: str
) -> None:
    """Reject every unreachable bad schema reference at installation time."""
    registry = _load(
        tmp_path,
        sample={
            "type": "number",
            "$defs": {
                "x/~": {keyword: reference},
                "typed": {"type": "object", "examples": [{"type": "object"}]},
            },
        },
    )
    errors = registry.check("sample", "record.json", 1)
    assert errors == registry.diagnostics
    assert len(errors) == 1
    assert errors[0].path == "sample.schema.json"
    assert errors[0].pointer == f"/$defs/x~1~0/{keyword}"
    assert reason in errors[0].message


def test_exact_numbers_and_boolean_targets(tmp_path: Path) -> None:
    """Keep decimal precision, integral exponent values and boolean schemas."""
    filename = "sample.schema.json"
    identifier = f"{_BASE}{filename}"
    (tmp_path / filename).write_text(
        f'{{"$schema": "{_DIALECT}", "$id": "{identifier}", '
        '"properties": {"integer": {"type": "integer"}, '
        '"decimal": {"const": 9007199254740992.1}, '
        '"boolean": {"$ref": "#/$defs/denied"}}, '
        '"$defs": {"denied": false}}',
        encoding="utf-8",
    )
    registry = SchemaRegistry.load(
        tmp_path, {"sample": (filename, identifier)}, ()
    )
    assert registry.diagnostics == ()
    assert (
        registry.check(
            "sample",
            "record.json",
            strict_json(b'{"integer": 1e2, "decimal": 9007199254740992.1}'),
        )
        == ()
    )
    errors = registry.check(
        "sample", "record.json", strict_json(b'{"decimal": 9007199254740992.2}')
    )
    assert len(errors) == 1
    assert errors[0].pointer == "/decimal"
    assert registry.check("sample", "record.json", {"boolean": False})


@pytest.mark.parametrize("spelling", [b"NaN", b"Infinity", b"-Infinity"])
def test_nonfinite_parsing_retains_pointer(spelling: bytes) -> None:
    """Report all nonfinite number spellings with their escaped locations."""
    with pytest.raises(JsonError, match="nonfinite") as error:
        strict_json(b'{"/~": [' + spelling + b"]}")
    assert error.value.pointer == "/~1~0/0"


def test_sorting_unresolved_references(tmp_path: Path) -> None:
    """Order reference faults across files and pointers by their locations."""
    registry = _load(
        tmp_path,
        zebra={"$ref": "absent.schema.json"},
        ant={"$defs": {"z": {"$ref": "#Z"}, "a": {"$ref": "#A"}}},
    )
    assert registry.diagnostics == (
        Diagnostic(
            "ant.schema.json", "/$defs/a/$ref", "unresolved schema reference"
        ),
        Diagnostic(
            "ant.schema.json", "/$defs/z/$ref", "unresolved schema reference"
        ),
        Diagnostic("zebra.schema.json", "/$ref", "unresolved schema reference"),
    )

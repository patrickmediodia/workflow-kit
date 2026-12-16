"""Exercise the offline schema loader independently of ticket contracts."""

from collections.abc import Iterator
import json
from pathlib import Path
import socket
import subprocess
import sys

import pytest

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import SchemaRegistry
from workflow_kit.schema_registry import strict_json

_DIALECT = "https://json-schema.org/draft/2020-12/schema"
_BASE = "https://schemas.example.invalid/test/"


@pytest.fixture(autouse=True)
def deny_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Fail even if attempted remote retrieval would catch a socket error."""

    def denied(*_args: object, **_kwargs: object) -> None:
        pytest.fail("schema validation attempted network access")

    with monkeypatch.context() as patch:
        patch.setattr(socket, "socket", denied)
        patch.setattr(socket, "create_connection", denied)
        patch.setattr(socket, "getaddrinfo", denied)
        yield


def _load(directory: Path, **schemas: dict[str, object]) -> SchemaRegistry:
    expected = {}
    for name, schema in schemas.items():
        filename = f"{name}.schema.json"
        identifier = f"{_BASE}{filename}"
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
    tmp_path: Path, keyword: str, reference: str, reason: str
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

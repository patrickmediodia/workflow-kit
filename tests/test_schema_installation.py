"""Verify installation preflight through the public ticket and CLI APIs."""

import builtins
from collections.abc import Iterator
from collections.abc import Sequence
from importlib import reload
from importlib.abc import MetaPathFinder
from importlib.machinery import ModuleSpec
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import socket
from struct import pack_into
from struct import unpack
import sys
from types import ModuleType
from typing import IO
from typing import Any
from typing import cast
from zipfile import ZIP_DEFLATED
from zipfile import ZIP_LZMA
from zipfile import ZIP_ZSTANDARD
from zipfile import Path as ZipPath
from zipfile import ZipFile
from zipimport import zipimporter

from jsonschema import Draft202012Validator
import pytest
from typer.testing import CliRunner
from workflow_kit_software_development import contracts

from workflow_kit import readiness
from workflow_kit import validation
from workflow_kit.cli import app
from workflow_kit.schema_registry import Diagnostic
from workflow_kit.ticket_validation import validate_planning
from workflow_kit.ticket_validation import validate_ticket

_ROOT = Path(__file__).parent.parent
_DRAFT = _ROOT / "tests/fixtures/contracts/v1/draft"
_SYNTHESIS = "synthesis.schema.json"


@pytest.fixture
def draft(tmp_path: Path) -> Path:
    """Copy a valid draft that does not supply any synthesis record."""
    return shutil.copytree(_DRAFT, tmp_path / "draft")


@pytest.fixture
def package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Redirect installed resource lookup to a disposable complete copy."""
    installed = files("workflow_kit_software_development").joinpath(
        "schemas", "v1"
    )
    package_root = tmp_path / "package"
    schemas = package_root / "schemas" / "v1"
    schemas.mkdir(parents=True)
    for schema in installed.iterdir():
        (schemas / schema.name).write_bytes(schema.read_bytes())

    reload(contracts)
    with monkeypatch.context() as patch:
        patch.setattr(contracts, "files", lambda _name: package_root)
        yield schemas
    reload(contracts)


@pytest.fixture(autouse=True)
def deny_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail on any socket attempt during the public preflight calls."""

    def denied(*_args: object, **_kwargs: object) -> None:
        pytest.fail("ticket validation attempted network access")

    monkeypatch.setattr(socket, "socket", denied)
    monkeypatch.setattr(socket, "create_connection", denied)
    monkeypatch.setattr(socket, "getaddrinfo", denied)


def _broken_results(
    draft: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Diagnostic, ...]:
    original_open = Path.open

    def guarded(path: Path, *args: Any, **kwargs: Any) -> IO[Any]:
        if path.is_relative_to(draft):
            pytest.fail(f"preflight opened ticket data at {path.name}")
        return cast(IO[Any], original_open(path, *args, **kwargs))

    runner = CliRunner()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", guarded)
        diagnostics = validate_planning(draft)
        assert diagnostics
        assert validate_ticket(draft) == diagnostics
        first = runner.invoke(app, ["validate", str(draft)])
        second = runner.invoke(app, ["validate", str(draft)])

    assert diagnostics == tuple(sorted(set(diagnostics)))
    assert first.exit_code == second.exit_code == 1
    assert first.stdout == second.stdout == ""
    assert first.stderr == second.stderr
    assert first.stderr.splitlines() == [str(item) for item in diagnostics]
    assert "Traceback" not in first.stderr
    assert str(draft.parent) not in first.stderr
    assert all(not Path(item.path).is_absolute() for item in diagnostics)
    return diagnostics


@pytest.mark.parametrize(
    ("fault", "path", "pointer", "reason"),
    [
        ("missing", _SYNTHESIS, "", "missing schema file"),
        ("extra", "extra.schema.json", "", "unexpected schema file"),
        ("nonfile", _SYNTHESIS, "", "cannot read schema file"),
        (b"\xff", _SYNTHESIS, "", "invalid UTF-8"),
        (b'{"$schema":', _SYNTHESIS, "", "invalid JSON"),
        (
            b'{"/": {"~": 0, "~": 1}}',
            _SYNTHESIS,
            "/~1/~0",
            "duplicate JSON key",
        ),
        (b'{"number": NaN}', _SYNTHESIS, "/number", "nonfinite JSON number"),
        ("dialect", _SYNTHESIS, "/$schema", "Draft 2020-12"),
        ("invalid schema", _SYNTHESIS, "/type", "invalid schema"),
        ("missing ID", _SYNTHESIS, "/$id", "missing schema ID"),
        ("repeated ID", _SYNTHESIS, "/$id", "duplicate schema ID"),
        ("unexpected ID", _SYNTHESIS, "/$id", "unexpected schema ID"),
        (
            "nested dialect",
            _SYNTHESIS,
            "/properties/recommendation/$schema",
            "schema resource root",
        ),
        (
            "nested vocabulary",
            _SYNTHESIS,
            "/properties/recommendation/$vocabulary",
            "schema document root",
        ),
        (
            "unused reference",
            _SYNTHESIS,
            "/$defs/unused/$ref",
            "unresolved schema reference",
        ),
    ],
    ids=[
        "missing",
        "extra",
        "nonfile",
        "utf8",
        "json",
        "duplicate-key",
        "nan",
        "dialect",
        "invalid-schema",
        "missing-id",
        "repeated-id",
        "unexpected-id",
        "nested-dialect",
        "nested-vocabulary",
        "unused-reference",
    ],
)
def test_each_schema_fault_precedes_ticket_reads(
    package: Path,
    draft: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    fault: str | bytes,
    path: str,
    pointer: str,
    reason: str,
) -> None:
    """Reject each isolated package fault through both entry points and CLI."""
    ticket = draft / "ticket.json"
    invalid_ticket = b"not a JSON ticket"
    ticket.write_bytes(invalid_ticket)
    schema = package / _SYNTHESIS
    original = schema.read_bytes()

    if fault in {"missing", "nonfile"}:
        schema.unlink()
        if fault == "nonfile":
            schema.mkdir()
    elif fault == "extra":
        (package / path).write_bytes(original)
    elif isinstance(fault, bytes):
        schema.write_bytes(fault)
    else:
        document = json.loads(original)
        if fault == "missing ID":
            document.pop("$id")
        elif fault == "nested dialect":
            document["properties"]["recommendation"]["$schema"] = document[
                "$schema"
            ]
        elif fault == "nested vocabulary":
            document["properties"]["recommendation"]["$vocabulary"] = {}
        else:
            changes = {
                "dialect": {
                    "$schema": "https://json-schema.org/draft-07/schema"
                },
                "invalid schema": {"type": "invalid type"},
                "repeated ID": {
                    "$id": document["$id"].replace(
                        _SYNTHESIS, "common.schema.json"
                    )
                },
                "unexpected ID": {"$id": "https://example.invalid/unexpected"},
                "unused reference": {
                    "$defs": {"unused": {"$ref": "common.schema.json#missing"}}
                },
            }
            document.update(changes[fault])
        schema.write_text(json.dumps(document), encoding="utf-8")

    assert any(
        (item.path, item.pointer) == (path, pointer) and reason in item.message
        for item in _broken_results(draft, monkeypatch)
    )
    assert ticket.read_bytes() == invalid_ticket


def test_unencodable_static_anchor_precedes_ticket_reads(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report an unencodable anchor pointer at the referring keyword."""
    schema = package / _SYNTHESIS
    original = schema.read_bytes()
    document = json.loads(original)
    document.setdefault("$defs", {}).update(
        {"use": {"$ref": "#slot"}, "\ud800": {"$dynamicAnchor": "slot"}}
    )
    schema.write_text(json.dumps(document), encoding="utf-8")

    assert _broken_results(draft, monkeypatch) == (
        Diagnostic(
            _SYNTHESIS, "/$defs/use/$ref", "invalid schema reference fragment"
        ),
    )
    schema.write_bytes(original)
    assert validate_planning(draft) == validate_ticket(draft) == ()


def test_unused_reference_does_not_fall_back_to_similar_id(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report an absent double-slash ID even if its neighbor is installed."""
    schema = package / _SYNTHESIS
    original = schema.read_bytes()
    document = json.loads(original)
    document.setdefault("$defs", {}).update(
        {
            "neighbor": {"$id": "values/item"},
            "unused": {"$ref": "values//item"},
        }
    )
    schema.write_text(json.dumps(document), encoding="utf-8")
    assert _broken_results(draft, monkeypatch) == (
        Diagnostic(
            _SYNTHESIS, "/$defs/unused/$ref", "unresolved schema reference"
        ),
    )
    schema.write_bytes(original)
    assert validate_planning(draft) == validate_ticket(draft) == ()


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_unused_mixed_case_reference_accepts_healthy_draft(
    package: Path, draft: Path, keyword: str
) -> None:
    """Preflight an equivalent scheme spelling through both APIs and CLI."""
    schema = package / _SYNTHESIS
    document = json.loads(schema.read_bytes())
    target = document["$id"].rsplit("/", 1)[0] + "/values//item"
    document.setdefault("$defs", {}).update(
        {
            "caseTarget": {"$id": target, "$dynamicAnchor": "caseProbe"},
            "caseProbe": {
                keyword: target.replace("https:", "HtTpS:", 1) + "#caseProbe"
            },
        }
    )
    modified = json.dumps(document).encode()
    schema.write_bytes(modified)
    ticket_bytes = (draft / "ticket.json").read_bytes()

    assert validate_planning(draft) == validate_ticket(draft) == ()
    result = CliRunner().invoke(app, ["validate", str(draft)])
    assert (result.exit_code, result.stdout, result.stderr) == (0, "", "")
    assert schema.read_bytes() == modified
    assert (draft / "ticket.json").read_bytes() == ticket_bytes


def test_duplicate_schema_resources_in_zip(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject duplicate directory entries provided by zip resources."""
    with ZipFile(package.parent / "resources.zip", mode="w") as archive:
        for schema in package.iterdir():
            archive.write(schema, f"schemas/v1/{schema.name}")
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.write(package / _SYNTHESIS, f"schemas/v1/{_SYNTHESIS}")
        with monkeypatch.context() as patch:
            patch.setattr(contracts, "files", lambda _name: ZipPath(archive))
            assert Diagnostic(_SYNTHESIS, "", "duplicate schema file") in (
                _broken_results(draft, monkeypatch)
            )


@pytest.mark.parametrize(
    ("compression", "fault"),
    [
        (ZIP_DEFLATED, "deflate"),
        (ZIP_DEFLATED, "unsupported"),
        (ZIP_LZMA, "lzma"),
        (ZIP_ZSTANDARD, "zstandard"),
        (ZIP_DEFLATED, "encrypted"),
    ],
)
def test_unreadable_compressed_schema_precedes_ticket_reads(
    package: Path,
    draft: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    compression: int,
    fault: str,
) -> None:
    """Report an unreadable compressed member at its resource path."""
    archive_path = package.parent / "resources.zip"
    member = f"schemas/v1/{_SYNTHESIS}"
    with ZipFile(archive_path, "w", compression=compression) as archive:
        for schema in package.iterdir():
            archive.write(schema, f"schemas/v1/{schema.name}")
        header = archive.getinfo(member).header_offset

    original = archive_path.read_bytes()
    data = bytearray(original)
    central_header = data.rindex(member.encode()) - 46
    assert data[central_header : central_header + 4] == b"PK\x01\x02"
    name_size, extra_size = unpack("<HH", data[header + 26 : header + 30])
    payload = header + 30 + name_size + extra_size
    if fault == "unsupported":
        pack_into("<H", data, central_header + 10, 97)
        pack_into("<H", data, header + 8, 97)
    elif fault == "encrypted":
        # Flag this schema as password-required in both member headers.
        for offset in (central_header + 8, header + 6):
            data[offset] |= 1
    elif fault == "deflate":
        # BTYPE=3 is reserved.
        data[payload] = 7
    elif fault == "lzma":
        data[payload + 4] = 0xFF
    else:
        data[payload] ^= 0xFF
    archive_path.write_bytes(data)

    with ZipFile(archive_path) as archive, monkeypatch.context() as patch:
        patch.setattr(contracts, "files", lambda _name: ZipPath(archive))
        assert _broken_results(draft, monkeypatch) == (
            Diagnostic(_SYNTHESIS, "", "cannot read schema file"),
        )

    archive_path.write_bytes(original)
    with ZipFile(archive_path) as archive, monkeypatch.context() as patch:
        patch.setattr(contracts, "files", lambda _name: ZipPath(archive))
        assert validate_planning(draft) == validate_ticket(draft) == ()


def test_interrupted_zip_member_read_precedes_ticket_reads(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report unexpected ZIP member EOF as an unreadable schema."""
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for schema in package.iterdir():
            archive.write(schema, f"schemas/v1/{schema.name}")
        local_header = archive.getinfo(f"schemas/v1/{_SYNTHESIS}").header_offset
    raw = data.getvalue()
    name_size, extra_size = unpack(
        "<HH", raw[local_header + 26 : local_header + 30]
    )
    member_start = local_header + 30 + name_size + extra_size

    class InterruptedStream(BytesIO):
        interrupted = True

        def read(self, size: int | None = None, /) -> bytes:
            if self.interrupted and self.tell() == member_start:
                return b""
            return super().read(size)

    stream = InterruptedStream(raw)
    with ZipFile(stream) as archive, monkeypatch.context() as patch:
        patch.setattr(contracts, "files", lambda _name: ZipPath(archive))
        assert _broken_results(draft, monkeypatch) == (
            Diagnostic(_SYNTHESIS, "", "cannot read schema file"),
        )
        stream.interrupted = False
        assert validate_planning(draft) == validate_ticket(draft) == ()


@pytest.mark.parametrize("fault", ["missing", "unreadable"])
def test_unavailable_zip_directory_precedes_ticket_reads(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch, *, fault: str
) -> None:
    """Retry when the resource reader's backing archive becomes available."""
    workflow_package = "workflow_kit_software_development"
    path = package.parent / "workflow.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr(f"{workflow_package}/__init__.py", "")
        for schema in package.iterdir():
            archive.write(
                schema, f"{workflow_package}/schemas/v1/{schema.name}"
            )
    reader = zipimporter(str(path)).get_resource_reader(workflow_package)
    monkeypatch.setattr(contracts, "files", lambda _name: reader.files())
    saved = path.with_suffix(".original")
    path.rename(saved)
    if fault == "unreadable":
        path.write_bytes(b"not a ZIP file")

    assert _broken_results(draft, monkeypatch) == (
        Diagnostic(
            f"{workflow_package}/schemas/v1",
            "",
            "cannot access schema directory",
        ),
    )
    saved.replace(path)
    assert validate_planning(draft) == validate_ticket(draft) == ()


@pytest.mark.parametrize(
    "module",
    [
        "",
        "contracts",
        "attempts",
        "ticket_approvals",
        "ticket_context",
        "ticket_git",
        "ticket_planning",
    ],
)
def test_absent_workflow_modules_precede_ticket_reads(
    draft: Path, monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    """Normalize a missing workflow module and allow a later repair."""
    prefix = "workflow_kit_software_development"
    missing_module = f"{prefix}.{module}" if module else prefix
    ticket = draft / "ticket.json"
    original = ticket.read_bytes()
    ticket.write_bytes(b"invalid ticket")

    class HideWorkflowModule(MetaPathFinder):
        def find_spec(
            self,
            fullname: str,
            path: Sequence[str] | None,
            target: ModuleType | None = None,
        ) -> ModuleSpec | None:
            if fullname == missing_module:
                raise ModuleNotFoundError(name=fullname)
            return None

    with monkeypatch.context() as patch:
        for imported in tuple(sys.modules):
            if imported.startswith(f"{prefix}.") or (
                not module and imported == prefix
            ):
                patch.delitem(sys.modules, imported)
        patch.setattr(sys, "meta_path", [HideWorkflowModule(), *sys.meta_path])
        if module:
            path = f"{prefix}/{module}.py"
            kind = "contract" if module == "contracts" else "policy"
            reason = f"installed workflow {kind} module is missing"
        else:
            path = prefix
            reason = "installed workflow package is missing"
        assert _broken_results(draft, monkeypatch) == (
            Diagnostic(path, "", reason),
        )
        result = CliRunner().invoke(
            app, ["graph", str(_ROOT / "examples/workflow.yaml")]
        )
        assert result.exit_code == 0 and result.stderr == ""

    assert ticket.read_bytes() == b"invalid ticket"
    ticket.write_bytes(original)
    assert validate_planning(draft) == validate_ticket(draft) == ()


@pytest.mark.parametrize("module", ["contracts", "attempts"])
def test_unrelated_missing_import_is_not_an_installation_diagnostic(
    draft: Path, monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    """Keep a missing dependency distinct from absent workflow modules."""
    original_import = builtins.__import__

    def missing_dependency(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == f"workflow_kit_software_development.{module}":
            raise ModuleNotFoundError(name="another_dependency")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing_dependency)
    with pytest.raises(ModuleNotFoundError) as error:
        validate_planning(draft)
    assert error.value.name == "another_dependency"


def test_unreadable_file_precedes_ticket_reads(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Handle permission failures without leaking the machine-local path."""
    schema = package / _SYNTHESIS
    assert schema.is_file()
    read_bytes = Path.read_bytes

    def denied(path: Path) -> bytes:
        if path == schema:
            raise PermissionError(f"permission denied: {path}")
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", denied)
    assert Diagnostic(_SYNTHESIS, "", "cannot read schema file") in (
        _broken_results(draft, monkeypatch)
    )


@pytest.mark.parametrize("format_name", ["date-time", "uri"])
def test_unavailable_format_is_recoverable(
    package: Path,
    draft: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    format_name: str,
) -> None:
    """Refuse silent format degradation and retry after restoration."""
    with monkeypatch.context() as patch:
        patch.delitem(Draft202012Validator.FORMAT_CHECKER.checkers, format_name)
        errors = _broken_results(draft, monkeypatch)
        assert any(
            re.search(
                rf"(?:unavailable|missing).*format.*{format_name}", item.message
            )
            for item in errors
        )
    assert validate_planning(draft) == validate_ticket(draft) == ()


def test_missing_unused_schema_recovery_preserves_explicit_readiness(
    package: Path, draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recover in process and leave explicit workflow inspection unchanged."""
    workflow = _ROOT / "examples/workflow.yaml"
    state_path = _ROOT / "examples/ticket.json"
    ticket = draft / "ticket.json"
    validate_args = ["validate", str(draft)]
    runner = CliRunner()
    commands = [
        [name, str(state_path), "--workflow", str(workflow), "--json"]
        for name in ("status", "next")
    ] + [["graph", str(workflow)]]
    healthy = [runner.invoke(app, command) for command in commands]
    assert all(item.exit_code == 0 and item.stderr == "" for item in healthy)
    assert json.loads(healthy[1].stdout)["ready"]
    definition = validation.load_workflow(workflow)
    state = validation.load_ticket(state_path, definition)
    assert state.completed_steps == frozenset({"research", "research-approval"})
    expected = readiness.evaluate(definition, state)
    assert any(item["state"] == "ready" for item in expected)

    schema = package / _SYNTHESIS
    original = schema.read_bytes()
    original_ticket = ticket.read_bytes()
    schema.unlink()
    assert Diagnostic(_SYNTHESIS, "", "missing schema file") in (
        _broken_results(draft, monkeypatch)
    )

    broken = [runner.invoke(app, command) for command in commands]
    assert [(item.exit_code, item.stdout, item.stderr) for item in broken] == [
        (item.exit_code, item.stdout, item.stderr) for item in healthy
    ]
    assert readiness.evaluate(definition, state) == expected

    schema.write_bytes(original)
    assert validate_planning(draft) == validate_ticket(draft) == ()
    recovered = runner.invoke(app, validate_args)
    assert recovered.exit_code == 0
    assert recovered.stdout == recovered.stderr == ""
    assert ticket.read_bytes() == original_ticket

    ticket.write_bytes(b"invalid ticket")
    diagnostics = validate_planning(draft)
    assert diagnostics == validate_ticket(draft)
    assert diagnostics and all(
        item.path == "ticket.json" for item in diagnostics
    )
    invalid = runner.invoke(app, validate_args)
    assert invalid.exit_code == 1
    assert invalid.stdout == ""
    assert invalid.stderr.splitlines() == [str(item) for item in diagnostics]
    assert runner.invoke(app, ["validate"]).exit_code == 2

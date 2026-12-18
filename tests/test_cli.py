"""Exercise the installed workflow command outside the checkout."""

from collections.abc import Iterator
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sysconfig

import pytest
from typer.testing import CliRunner

from workflow_kit import files
from workflow_kit.cli import app


@pytest.fixture(params=[False, True], ids=["empty", "existing-ticket"])
def workspace(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[Path]:
    """Check that every invocation leaves ticket data unchanged."""
    tickets = tmp_path / "tickets"
    ticket = tickets / "001" / "ticket.json"
    content = b'{"id": "001"}\n'
    if request.param:
        ticket.parent.mkdir(parents=True)
        ticket.write_bytes(content)

    yield tmp_path

    if request.param:
        assert set(tickets.rglob("*")) == {ticket.parent, ticket}
        assert ticket.read_bytes() == content
    else:
        assert not tickets.exists()


def _run(workspace: Path, *args: str) -> subprocess.CompletedProcess[str]:
    executable = shutil.which("workflow", path=sysconfig.get_path("scripts"))
    assert executable is not None
    return subprocess.run(
        [executable, *args],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("args", [(), ("--help",)])
def test_help(workspace: Path, args: tuple[str, ...]) -> None:
    """Show the purpose, options and available subcommands."""
    result = _run(workspace, *args)

    assert result.returncode == 0
    assert result.stderr == ""
    assert "Usage: workflow" in result.stdout
    assert "Coordinate work between people and coding agents" in result.stdout
    assert "--help" in result.stdout
    assert "--version" in result.stdout
    for command in ("status", "next", "graph", "find"):
        assert command in result.stdout


def test_version(workspace: Path) -> None:
    """Report the installed distribution version."""
    result = _run(workspace, "--version")

    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == f"workflow {metadata.version('workflow-kit')}\n"


@pytest.mark.parametrize(
    ("argument", "diagnostic"),
    [("--unknown", "No such option"), ("unknown", "No such command")],
)
def test_invalid_argument(
    workspace: Path, argument: str, diagnostic: str
) -> None:
    """Reject unsupported options and commands with a usage error."""
    result = _run(workspace, argument)

    assert result.returncode == 2
    assert result.stdout == ""
    assert diagnostic in result.stderr
    assert argument in result.stderr
    assert "Traceback" not in result.stderr


_WORKFLOW = """\
name: example
version: 1
stages:
  plan:
    steps:
      research: {}
      design: {requires: [research]}
  implement:
    steps:
      build: {requires: [design]}
      assets: {requires: [research]}
  review:
    steps:
      verify: {requires: [build, assets]}
  deploy:
    steps:
      publish: {requires: [verify]}
"""


@pytest.fixture
def definition(tmp_path: Path) -> Iterator[Path]:
    """Exercise explicit paths and verify that commands leave YAML intact."""
    path = tmp_path / "definition.yaml"
    path.write_bytes(_WORKFLOW.encode())
    yield tmp_path
    assert path.read_bytes() == _WORKFLOW.encode()


def _ticket(directory: Path, completed: list[str]) -> bytes:
    state = {
        "id": "007",
        "workflow": "example",
        "workflowVersion": 1,
        "completedSteps": completed,
    }
    data = json.dumps(state).encode()
    (directory / "state.json").write_bytes(data)
    return data


_INPUTS = ("state.json", "--workflow", "definition.yaml")


@pytest.mark.parametrize(
    ("completed", "ready"),
    [
        ([], [("plan", "research")]),
        (["research"], [("plan", "design"), ("implement", "assets")]),
        (["research", "design", "build"], [("implement", "assets")]),
        (["research", "design", "build", "assets"], [("review", "verify")]),
        (["research", "design", "build", "assets", "verify", "publish"], []),
    ],
)
def test_next(
    definition: Path, completed: list[str], ready: list[tuple[str, str]]
) -> None:
    """Return all ready steps in declaration order regardless of stage."""
    original = _ticket(definition, completed)
    result = _run(definition, "next", *_INPUTS, "--json")
    assert result.returncode == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "ticket": "007",
        "complete": not ready,
        "ready": [{"stage": stage, "step": step} for stage, step in ready],
    }
    assert _run(definition, *result.args[1:]).stdout == result.stdout
    plain = _run(definition, "next", *_INPUTS)
    assert plain.returncode == 0
    assert plain.stderr == ""
    assert ("Ticket 007 complete" in plain.stdout) == (not ready)
    assert plain.stdout.splitlines()[1:] == [
        f"{stage} / {step}  ready" for stage, step in ready
    ]
    assert (definition / "state.json").read_bytes() == original


@pytest.mark.parametrize("command", ["status", "next"])
def test_actor_independent_readiness(tmp_path: Path, command: str) -> None:
    """A human assignment has no effect on readiness or approval."""
    _ticket(tmp_path, ["research"])
    path = tmp_path / "definition.yaml"
    path.write_text(_WORKFLOW, encoding="utf-8")
    baseline = _run(tmp_path, command, *_INPUTS, "--json")
    path.write_text(
        _WORKFLOW.replace("design: {", "design: {actor: human, "),
        encoding="utf-8",
    )
    assigned = _run(tmp_path, command, *_INPUTS, "--json")
    assert assigned.returncode == baseline.returncode == 0
    assert assigned.stdout == baseline.stdout


def test_status(definition: Path) -> None:
    """List only unmet direct prerequisites, including cross-stage joins."""
    original = _ticket(definition, ["research", "design", "build"])
    result = _run(definition, "status", *_INPUTS, "--json")
    assert result.returncode == 0
    assert result.stderr == ""
    expected = [
        ("plan", "research", "completed", []),
        ("plan", "design", "completed", []),
        ("implement", "build", "completed", []),
        ("implement", "assets", "ready", []),
        ("review", "verify", "blocked", ["assets"]),
        ("deploy", "publish", "blocked", ["verify"]),
    ]
    assert json.loads(result.stdout) == {
        "ticket": "007",
        "complete": False,
        "steps": [
            {"stage": stage, "step": step, "state": state, "unmet": unmet}
            for stage, step, state, unmet in expected
        ],
    }
    assert _run(definition, *result.args[1:]).stdout == result.stdout
    plain = _run(definition, "status", *_INPUTS)
    assert plain.returncode == 0
    assert "review / verify  blocked (requires assets)" in plain.stdout
    assert (definition / "state.json").read_bytes() == original


@pytest.mark.parametrize("command", ["status", "next"])
def test_invalid_ticket(definition: Path, command: str) -> None:
    """Refuse inconsistent completions without returning a partial report."""
    original = _ticket(definition, ["publish"])
    result = _run(definition, command, *_INPUTS, "--json")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "state.json" in result.stderr
    assert "Traceback" not in result.stderr
    assert (definition / "state.json").read_bytes() == original


def test_legacy_ticket(definition: Path) -> None:
    """Identify missing explicit state and leave historical data unchanged."""
    legacy = b'{"id":"001","workflowVersion":null}'
    path = definition / "state.json"
    path.write_bytes(legacy)
    result = _run(definition, "status", *_INPUTS)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "completedSteps" in result.stderr
    assert path.read_bytes() == legacy


@pytest.mark.parametrize("command", ["status", "next", "graph"])
def test_invalid_definition(tmp_path: Path, command: str) -> None:
    """All commands report invalid definitions with a filename."""
    (tmp_path / "definition.yaml").write_text("name: [", encoding="utf-8")
    args = ("definition.yaml",) if command == "graph" else _INPUTS
    result = _run(tmp_path, command, *args)
    assert result.returncode == 1
    assert "definition.yaml" in result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "args",
    [
        ("status", "--workflow", "definition.yaml"),
        ("next", "state.json"),
        ("graph", "definition.yaml", "--check"),
    ],
)
def test_missing_arguments(tmp_path: Path, args: tuple[str, ...]) -> None:
    """Report missing command inputs as usage errors."""
    result = _run(tmp_path, *args)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "Error" in result.stderr
    assert "Traceback" not in result.stderr


def test_graph(definition: Path) -> None:
    """Check and update the same diagram as the standalone graph command."""
    graph = ("graph", "definition.yaml")
    source = _run(definition, *graph)
    assert source.returncode == 0
    assert source.stderr == ""
    assert source.stdout.startswith("flowchart ")
    assert source.stdout.count(" --> ") == 6

    doc = definition / "doc.md"
    start = b"# Example\n<!-- workflow-graph:start -->\n```mermaid\n"
    end = b"```\n<!-- workflow-graph:end -->\nMore text"
    old = start + b"flowchart TD\n" + end
    doc.write_bytes(old)
    update = (*graph, "--output", doc.name)
    stale = _run(definition, *update, "--check")
    assert stale.returncode == 1
    assert stale.stderr
    assert stale.stdout == ""
    assert doc.read_bytes() == old
    assert _run(definition, *update).returncode == 0
    assert doc.read_bytes() == start + source.stdout.encode() + end
    assert _run(definition, *update, "--check").returncode == 0


def _numbered_ticket(
    workspace: Path, path: str, metadata: bytes | None
) -> Path:
    ticket = workspace / "tickets" / path
    ticket.mkdir(parents=True)
    if metadata is not None:
        (ticket / "ticket.json").write_bytes(metadata)
    return ticket


_LEGACY_METADATA = (
    b'{"id":"007","issueUrl":"https://example.test/org/repo/issues/7"}'
)
_V1_LOOKUP = {
    "schemaVersion": 1,
    "publication": "published",
    "id": "draft-example",
    "slug": "example",
    "issue": {"number": 7, "directory": "007-example"},
}


@pytest.mark.parametrize("parent", ["", "custom-domain/"])
@pytest.mark.parametrize(
    "metadata", [None, _LEGACY_METADATA, json.dumps(_V1_LOOKUP).encode()]
)
def test_find_numbered_ticket(
    tmp_path: Path, parent: str, metadata: bytes | None
) -> None:
    """Find either layout with optional legacy or published metadata."""
    path = f"{parent}007-example"
    ticket = _numbered_ticket(tmp_path, path, metadata)
    for issue in ("7", "007"):
        result = _run(tmp_path, "find", issue)
        assert (result.returncode, result.stdout, result.stderr) == (
            0,
            f"tickets/{path}\n",
            "",
        )
    if metadata is None:
        assert not list(ticket.iterdir())
    else:
        assert (ticket / "ticket.json").read_bytes() == metadata


def test_find_ignores_unrelated_entries(tmp_path: Path) -> None:
    """Search only canonical real directories at the two supported levels."""
    matches = {"070-other": "070", "700-other": "700", "1000-large": "1000"}
    for name in matches:
        _numbered_ticket(tmp_path, name, None)
    for decoy in (
        "7-short",
        "07-short",
        "0007-wide",
        "007-",
        "007-dash--dash",
        "007-final-",
        "007-Foo",
        "007-non_ascii",
        "007-é",
        "draft-pending/007-draft",
        "070-other/007-within-ticket",
        "engine/subdomain/007-nested",
        "engine/009-other/implement/attempt/1/007-within-attempt",
        "Upper/007-uppercase-parent",
        "1engine/007-digit-parent",
    ):
        _numbered_ticket(tmp_path, decoy, None)
    tickets = tmp_path / "tickets"
    (tickets / "007-file").touch()
    (tickets / "007-link").symlink_to(
        tickets / "070-other", target_is_directory=True
    )
    (tickets / "007-broken").symlink_to(
        tickets / "missing", target_is_directory=True
    )
    outside = tmp_path / "outside"
    (outside / "007-linked-domain").mkdir(parents=True)
    (tickets / "linked-domain").symlink_to(outside, target_is_directory=True)
    for number in ("7", "007"):
        result = _run(tmp_path, "find", number)
        assert (result.returncode, result.stdout) == (1, "")
        assert "no ticket directory found for issue 7" in result.stderr
    for name, number in matches.items():
        result = _run(tmp_path, "find", number)
        assert (result.returncode, result.stdout, result.stderr) == (
            0,
            f"tickets/{name}\n",
            "",
        )


@pytest.mark.parametrize(
    "argument",
    [
        (),
        ("0",),
        ("000",),
        ("+7",),
        ("-7",),
        ("--", "-7"),
        ("７",),
        ("7.0",),
        ("7x",),
    ],
)
def test_find_rejects_invalid_input(
    tmp_path: Path, argument: tuple[str, ...]
) -> None:
    """Reject anything besides one positive ASCII decimal issue argument."""
    result = _run(tmp_path, "find", *argument)
    assert (result.returncode, result.stdout) == (2, "")
    assert "Error" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "paths",
    [
        ("engine/007-b", "engine/007-a"),
        ("workflow/007-b", "engine/007-a"),
        ("workflow/007-b", "007-a", "workflow/007-c", "engine/007-d"),
    ],
)
def test_find_reports_all_collisions(
    tmp_path: Path, paths: tuple[str, ...]
) -> None:
    """List all candidate directories in lexical order before reading metadata."""
    for path in paths:
        _numbered_ticket(tmp_path, path, b"invalid")
    result = _run(tmp_path, "find", "7")
    assert (result.returncode, result.stdout) == (1, "")
    candidates = ", ".join(f"tickets/{path}" for path in sorted(paths))
    assert (
        f"multiple ticket directories for issue 7: {candidates}"
        in result.stderr
    )


@pytest.mark.parametrize("root_kind", ["missing", "link", "file"])
def test_find_reports_unavailable_root(tmp_path: Path, root_kind: str) -> None:
    """Require a real, available tickets root in the working directory."""
    tickets = tmp_path / "tickets"
    if root_kind == "link":
        external = tmp_path / "external"
        (external / "007-example").mkdir(parents=True)
        tickets.symlink_to(external, target_is_directory=True)
    elif root_kind == "file":
        tickets.touch()
    result = _run(tmp_path, "find", "7")
    assert (result.returncode, result.stdout) == (1, "")
    assert "cannot scan tickets:" in result.stderr


@pytest.mark.parametrize(
    "error",
    [PermissionError("enumeration denied"), ValueError("expected a directory")],
    ids=["unreadable", "wrong-kind"],
)
def test_find_requires_complete_enumeration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """Report a failed domain scan even when another location has a match."""
    _numbered_ticket(tmp_path, "engine/007-example", None)
    (tmp_path / "tickets" / "workflow").mkdir()
    monkeypatch.chdir(tmp_path)
    original = files.real_directories
    scans = []

    def enumerate_directories(*, root: Path, path: Path) -> list[str]:
        scans.append(path)
        if path.as_posix() == "tickets/workflow":
            raise error
        return sorted(original(root=root, path=path))

    monkeypatch.setattr(files, "real_directories", enumerate_directories)
    result = CliRunner().invoke(app, ["find", "7"])
    assert [path.as_posix() for path in scans] == [
        "tickets",
        "tickets/engine",
        "tickets/workflow",
    ]
    assert (result.exit_code, result.stdout) == (1, "")
    assert f"cannot scan tickets/workflow: {error}" in result.stderr


@pytest.mark.parametrize(
    "metadata_kind", ["link", "broken-link", "directory", "unreadable"]
)
def test_find_reports_inaccessible_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, metadata_kind: str
) -> None:
    """Treat linked or inaccessible metadata as an operational failure."""
    ticket = _numbered_ticket(tmp_path, "007-example", None)
    metadata = ticket / "ticket.json"
    target = tmp_path / "source.json"
    reason = "symbolic link"
    if metadata_kind == "link":
        target.write_bytes(_LEGACY_METADATA)
    if metadata_kind in {"link", "broken-link"}:
        metadata.symlink_to(target)
    elif metadata_kind == "directory":
        metadata.mkdir()
        reason = "regular file"
    else:
        metadata.write_bytes(_LEGACY_METADATA)
        original = os.open

        def deny_metadata(path: str | Path, flags: int, **kwargs: int) -> int:
            if path == "ticket.json":
                raise PermissionError("metadata access denied")
            return original(path, flags, **kwargs)

        monkeypatch.setattr(os, "open", deny_metadata)
        reason = "metadata access denied"
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["find", "7"])
    assert (result.exit_code, result.stdout) == (1, "")
    assert (
        "cannot read metadata tickets/007-example/ticket.json" in result.stderr
    )
    assert reason in result.stderr


@pytest.mark.parametrize(
    ("metadata", "diagnostic"),
    [
        (b"invalid", "malformed metadata"),
        (b"[]", "malformed metadata: expected an object"),
        (b'{"id":"7","id":"8"}', "malformed metadata: duplicate JSON key"),
        (b'{"schemaVersion":2}', "unsupported metadata schemaVersion"),
        (b'{"id":true}', "malformed metadata field id"),
        (b'{"issueUrl":"wrong"}', "malformed metadata field issueUrl"),
        (b'{"id":"008"}', "conflicting issue binding in id"),
        (
            b'{"issueUrl":"https://example.test/org/repo/issues/8"}',
            "conflicting issue binding in issueUrl",
        ),
        (
            json.dumps(_V1_LOOKUP | {"publication": "draft"}).encode(),
            "conflicting issue binding in publication",
        ),
        (
            json.dumps(_V1_LOOKUP | {"slug": "other"}).encode(),
            "conflicting issue binding in slug",
        ),
        (
            json.dumps(_V1_LOOKUP | {"issue": {"number": "7"}}).encode(),
            "malformed metadata field issue.number",
        ),
        (
            json.dumps(_V1_LOOKUP | {"issue": {"number": 8}}).encode(),
            "conflicting issue binding in issue.number",
        ),
        (
            json.dumps(
                _V1_LOOKUP | {"issue": {"number": 7, "directory": "007-other"}}
            ).encode(),
            "conflicting issue binding in issue.directory",
        ),
    ],
)
def test_find_distinguishes_binding_failures(
    tmp_path: Path, metadata: bytes, diagnostic: str
) -> None:
    """Distinguish malformed metadata from an inconsistent issue binding."""
    _numbered_ticket(tmp_path, "engine/007-example", metadata)
    result = _run(tmp_path, "find", "7")
    assert (result.returncode, result.stdout) == (1, "")
    assert (
        f"tickets/engine/007-example/ticket.json: {diagnostic}" in result.stderr
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://example.test:word/org/repo/issues/7",
        "https://example.test:65536/org/repo/issues/7",
        "https://example.test:/org/repo/issues/7",
        "https://[2001:db8::1]extra/org/repo/issues/7",
        "\x00https://example.test/org/repo/issues/7",
        "https://example.test/org/repo/issues/\t7",
        "https://example.test/org/repo/issues/7?note=\x7f",
        "https://exam%ple.test/org/repo/issues/7",
        "https://example.test/org/repo%/issues/7",
        "https://example.test/org/repo%XY/issues/7",
        "https://example.test/org/repo|name/issues/7",
        "https://example.test/org/repo/issues/7?tag=%7",
        "https://example.test/org/repo/issues/7#%ZZ",
    ],
)
def test_find_rejects_malformed_legacy_issue_url(
    tmp_path: Path, url: str
) -> None:
    """Validate the literal URL before accepting the issue binding."""
    metadata = json.dumps({"issueUrl": url}).encode()
    _numbered_ticket(tmp_path, "007-example", metadata)
    result = _run(tmp_path, "find", "7")
    assert (result.returncode, result.stdout) == (1, "")
    assert "malformed metadata field issueUrl" in result.stderr


@pytest.mark.parametrize(
    "url",
    [
        "https://example.test:8443/org/repo/issues/7",
        "https://[2001:db8::1]:8443/org/repo/issues/7",
        "https://example.test/org/repo%2Dname/issues/7?q=in%20review#note%2D1",
    ],
)
def test_find_accepts_valid_legacy_issue_url(tmp_path: Path, url: str) -> None:
    """Accept explicit valid ports and percent-encoded URI components."""
    metadata = json.dumps({"issueUrl": url}).encode()
    _numbered_ticket(tmp_path, "007-example", metadata)
    result = _run(tmp_path, "find", "7")
    assert (result.returncode, result.stdout, result.stderr) == (
        0,
        "tickets/007-example\n",
        "",
    )


@pytest.mark.parametrize("parent", ["", "workflow/"])
def test_validate_still_checks_explicit_paths(
    tmp_path: Path, parent: str
) -> None:
    """Accept either parent while checking the explicit published basename."""
    fixtures = Path(__file__).parent / "fixtures/contracts/v1"
    path = f"tickets/{parent}042-structured-handoff"
    target = tmp_path / path
    shutil.copytree(fixtures / "draft", target)
    shutil.copyfile(fixtures / "published/ticket.json", target / "ticket.json")
    result = _run(tmp_path, "validate", target.relative_to(tmp_path).as_posix())
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    result = _run(
        tmp_path,
        "validate",
        target.rename(target.with_name("042-wrong")).as_posix(),
    )
    assert (result.returncode, result.stdout) == (1, "")
    assert "published directory basename must be" in result.stderr


def test_find_leaves_legacy_validation_eligibility(tmp_path: Path) -> None:
    """Locate legacy records without accepting them as structured tickets."""
    ticket = _numbered_ticket(tmp_path, "007-example", _LEGACY_METADATA)
    before = _run(tmp_path, "validate", ticket.as_posix())
    match = _run(tmp_path, "find", "7")
    after = _run(tmp_path, "validate", ticket.as_posix())
    assert (match.returncode, match.stdout, match.stderr) == (
        0,
        "tickets/007-example\n",
        "",
    )
    assert before.returncode == after.returncode == 1
    assert before.stderr == after.stderr
    assert (ticket / "ticket.json").read_bytes() == _LEGACY_METADATA

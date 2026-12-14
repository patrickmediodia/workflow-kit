"""Exercise the installed workflow command outside the checkout."""

from collections.abc import Iterator
from importlib import metadata
import json
from pathlib import Path
import shutil
import subprocess
import sysconfig

import pytest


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
    for command in ("status", "next", "graph"):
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

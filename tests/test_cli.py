"""Exercise the installed workflow command outside the checkout."""

from collections.abc import Iterator
from importlib import metadata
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
    """Show the purpose and options without advertising subcommands."""
    result = _run(workspace, *args)

    assert result.returncode == 0
    assert result.stderr == ""
    assert "Usage: workflow" in result.stdout
    assert "Coordinate work between people and coding agents" in result.stdout
    assert "--help" in result.stdout
    assert "--version" in result.stdout
    assert "COMMAND" not in result.stdout
    assert "Commands:" not in result.stdout


def test_version(workspace: Path) -> None:
    """Report the installed distribution version."""
    result = _run(workspace, "--version")

    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == f"workflow {metadata.version('workflow-kit')}\n"


@pytest.mark.parametrize(
    ("argument", "diagnostic"),
    [("--unknown", "No such option"), ("status", "unexpected extra argument")],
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

"""Exercise no-follow file operations using Windows reparse points."""

from pathlib import Path
import sys

import pytest
from typer.testing import CliRunner

from workflow_kit import files
from workflow_kit.cli import app


def _junction(source: Path, destination: Path) -> None:
    if sys.platform == "win32":
        from _winapi import CreateJunction

        CreateJunction(str(source), str(destination))
    else:
        pytest.skip("Windows junctions")


def test_windows_junctions_do_not_supply_lookup_or_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Treat junctions as links in both lookup and optional evidence reads."""
    tickets = tmp_path / "tickets"
    tickets.mkdir()
    outside = tmp_path / "outside"
    decoy = outside / "007-external"
    decoy.mkdir(parents=True)
    (decoy / "ticket.json").write_bytes(b'{"id":"007"}')
    _junction(outside, tickets / "engine")

    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    result = runner.invoke(app, ["find", "7"])
    assert (result.exit_code, result.stdout) == (1, "")
    assert "no ticket directory found for issue 7" in result.stderr

    literal = tickets / "007-example"
    literal.mkdir()
    result = runner.invoke(app, ["find", "7"])
    assert (result.exit_code, result.stdout) == (0, "tickets/007-example\n")

    with pytest.raises(ValueError, match="reparse point"):
        files.read_optional_regular_file(
            root=tmp_path,
            path=Path("tickets/engine/007-external/ticket.json"),
            allow_missing_parents=True,
        )

    tickets.rename(tmp_path / "actual-tickets")
    _junction(tmp_path / "actual-tickets", tickets)
    result = runner.invoke(app, ["find", "7"])
    assert (result.exit_code, result.stdout) == (1, "")
    assert "cannot scan tickets: symbolic link or other reparse point" in (
        result.stderr
    )

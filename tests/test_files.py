"""Exercise contained file operations independently of ticket validation."""

from pathlib import Path
import subprocess
import sys

import pytest

from workflow_kit.files import ContainedFiles
from workflow_kit.files import sha256_digest


def test_list_digest_and_cache(tmp_path: Path) -> None:
    """Sort entries and cache successful reads by resolved path."""
    folder = tmp_path / "files"
    folder.mkdir()
    original = folder / "z"
    original.write_bytes(b"hello")
    (folder / "a").symlink_to(original)
    files = ContainedFiles()

    assert files.children(tmp_path, "files") == ["a", "z"]
    assert sha256_digest(files.read(tmp_path, "files/a")) == (
        "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    )
    original.write_bytes(b"changed")
    assert files.read(folder, "z") == b"hello"
    assert ContainedFiles().read(folder, "z") == b"changed"


@pytest.mark.parametrize("path", ["", "/outside", "../outside", "x\\y", "link"])
def test_read_rejects_paths_outside_root(tmp_path: Path, path: str) -> None:
    """Reject escaped and invalid paths before attempting to read them."""
    root = tmp_path / "files"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.write_bytes(b"outside")
    (root / "link").symlink_to(outside)
    with pytest.raises(ValueError, match="escapes its root"):
        ContainedFiles().read(root, path)


def test_nonregular_and_missing_paths(tmp_path: Path) -> None:
    """Report missing and nonregular paths distinctly and allow retries."""
    (tmp_path / "folder").mkdir()
    with pytest.raises(ValueError, match="is not a regular file"):
        ContainedFiles().read(tmp_path, "folder")
    files = ContainedFiles()
    with pytest.raises(FileNotFoundError):
        files.read(tmp_path, "missing")
    (tmp_path / "missing").write_bytes(b"available")
    assert files.read(tmp_path, "missing") == b"available"


def test_generic_readers_and_cli_do_not_load_workflow(tmp_path: Path) -> None:
    """Block ticket imports while using generic readers and graph rendering."""
    root = Path(__file__).parents[1]
    snippet = """
import sys
from importlib.abc import MetaPathFinder
from pathlib import Path
import subprocess
import sys

class BlockTicketPolicy(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith((
            "workflow_kit_software_development", "workflow_kit.ticket_context",
            "workflow_kit.ticket_approvals", "workflow_kit.ticket_git",
            "workflow_kit.ticket_planning", "workflow_kit.attempts",
        )):
            raise AssertionError(f"unexpected import {fullname}")

sys.meta_path.insert(0, BlockTicketPolicy())
from workflow_kit.files import ContainedFiles
from workflow_kit.local_git import LocalGit
from workflow_kit.cli import app
from typer.testing import CliRunner

root, scratch = map(Path, sys.argv[1:])
(scratch / "unrelated").write_bytes(b"bytes")
assert ContainedFiles().read(scratch, "unrelated") == b"bytes"
assert LocalGit(root).root == root
runner = CliRunner()
workflow = root / "examples/workflow.yaml"
ticket = root / "examples/ticket.json"
for command in ("status", "next"):
    assert runner.invoke(app, [command, str(ticket), "--workflow",
                               str(workflow)]).exit_code == 0
assert runner.invoke(app, ["graph", str(workflow)]).exit_code == 0
"""
    subprocess.run(
        [sys.executable, "-c", snippet, str(root), str(tmp_path)], check=True
    )

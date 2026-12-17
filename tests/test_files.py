"""Exercise contained file operations independently of ticket validation."""

from pathlib import Path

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

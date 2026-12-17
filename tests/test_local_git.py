"""Exercise local Git reads independently of ticket validation."""

from pathlib import Path
import subprocess

import pytest

from workflow_kit.local_git import GitInputError
from workflow_kit.local_git import LocalGit


def _git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def test_regular_blobs_and_worktree_root(tmp_path: Path) -> None:
    """Return committed regular files, including byte paths and executables."""
    _git(tmp_path, "init", "-q")
    nested = tmp_path / "nested"
    nested.mkdir()
    name = "a\tfile\n"
    source = nested / name
    source.write_bytes(b"committed")
    executable = nested / "run"
    executable.write_bytes(b"executable")
    executable.chmod(0o755)
    (nested / "link").symlink_to(executable)
    _git(tmp_path, "add", ".")
    _git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "snapshot",
    )
    initial = _git(tmp_path, "rev-parse", "HEAD")
    source.write_bytes(b"committed after submodule")
    _git(tmp_path, "add", "nested")
    _git(
        tmp_path,
        "update-index",
        "--add",
        "--cacheinfo",
        f"160000,{initial},nested/submodule",
    )
    _git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "Add submodule entry",
    )
    commit = _git(tmp_path, "rev-parse", "HEAD")
    _git(tmp_path, "replace", commit, initial)

    git = LocalGit(nested)
    source.write_bytes(b"changed")
    path = f"nested/{name}".encode()

    assert git.root == tmp_path
    assert git.has_commit(commit)
    assert not git.has_commit(commit[:8])
    assert _git(tmp_path, "rev-parse", f"refs/replace/{commit}") == initial
    assert not git.has_commit(_git(tmp_path, "rev-parse", "HEAD^{tree}"))
    assert git.regular_paths(commit) == (path, b"nested/run")
    assert git.read_file(commit, path) == b"committed after submodule"
    assert git.read_file(commit, b"nested/run") == b"executable"
    with pytest.raises(GitInputError, match="regular file .* is unavailable"):
        git.read_file(commit, b"nested/link")
    with pytest.raises(GitInputError, match="regular file .* is unavailable"):
        git.read_file(commit, b"nested/submodule")


def test_unavailable_git_operations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report a missing worktree, Git executable or timeout as unavailable."""
    assert not LocalGit(tmp_path).has_commit("a" * 40)

    def missing(*_args: object, **_kwargs: object) -> None:
        raise FileNotFoundError("git")

    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "run", missing)
        assert LocalGit(tmp_path).root is None

    def timed_out(*_args: object, **kwargs: object) -> None:
        assert kwargs["timeout"] == 30
        env = kwargs["env"]
        assert isinstance(env, dict)
        assert env["GIT_NO_LAZY_FETCH"] == "1"
        assert env["GIT_ALLOW_PROTOCOL"] == ""
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert "GIT_DIR" not in env
        raise subprocess.TimeoutExpired("git", 30)

    monkeypatch.setenv("GIT_DIR", "wrong")
    monkeypatch.setattr(subprocess, "run", timed_out)
    assert LocalGit(tmp_path).root is None

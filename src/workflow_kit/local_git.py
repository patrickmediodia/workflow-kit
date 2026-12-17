"""Read regular files from local Git commits without remote access."""

from functools import cached_property
import os
from pathlib import Path
import re
import subprocess

_GIT_TIMEOUT_SECONDS = 30
_REGULAR_FILE_MODES = {b"100644", b"100755"}


class GitInputError(ValueError):
    """A Git reference cannot be verified from local objects."""


class LocalGit:
    """Resolve full commit IDs and read regular blobs without lazy fetch."""

    def __init__(self, directory: Path) -> None:
        """Anchor Git operations to the supplied directory."""
        self._directory = directory
        self._trees: dict[str, dict[bytes, str]] = {}
        self._commits: dict[str, bool] = {}
        self._blobs: dict[str, bytes | None] = {}

    def _git(self, directory: Path, *args: str) -> bytes | None:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        env.update(
            GIT_NO_LAZY_FETCH="1",
            GIT_ALLOW_PROTOCOL="",
            GIT_TERMINAL_PROMPT="0",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_OPTIONAL_LOCKS="0",
        )
        try:
            # Use the Git executable on PATH with fixed subcommands, no
            # shell, and the scrubbed Git environment above.
            result = subprocess.run(  # noqa: S603
                ["git", "--no-replace-objects", "-C", str(directory), *args],  # noqa: S607
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=False,
                timeout=_GIT_TIMEOUT_SECONDS,
            )
        except OSError, subprocess.TimeoutExpired:
            return None
        return result.stdout if result.returncode == 0 else None

    @cached_property
    def root(self) -> Path | None:
        """Find the actual worktree root for repository-scoped paths."""
        show = self._git(self._directory, "rev-parse", "--show-toplevel")
        if show is None:
            return None
        try:
            root = Path(os.fsdecode(show.removesuffix(b"\n"))).resolve()
            if self._directory.resolve().is_relative_to(root):
                return root
        except OSError, RuntimeError, ValueError:
            pass
        return None

    def has_commit(self, commit: str) -> bool:
        """Require the complete ID of a local object of type commit."""
        if commit not in self._commits:
            root = self.root
            self._commits[commit] = (
                root is not None
                and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit)
                is not None
                and self._git(
                    root, "rev-parse", "--verify", f"{commit}^{{commit}}"
                )
                == commit.encode("ascii") + b"\n"
            )
        return self._commits[commit]

    def _tree(self, commit: str) -> dict[bytes, str]:
        if commit in self._trees:
            return self._trees[commit]
        root = self.root
        if root is None or not self.has_commit(commit):
            raise GitInputError(f"local commit {commit} is unavailable")
        tree = self._git(root, "ls-tree", "-rz", "--full-tree", commit)
        if tree is None:
            raise GitInputError(
                f"tree for local commit {commit} is unavailable"
            )
        files = {}
        for entry in tree.rstrip(b"\x00").split(b"\x00") if tree else ():
            metadata, name = entry.split(b"\t", 1)
            mode, kind, oid = metadata.split()
            if mode in _REGULAR_FILE_MODES and kind == b"blob":
                files[name] = oid.decode("ascii")
        self._trees[commit] = files
        return files

    def _blob(self, oid: str) -> bytes | None:
        root = self.root
        if root is None:
            return None
        if oid not in self._blobs:
            self._blobs[oid] = self._git(root, "cat-file", "blob", oid)
        return self._blobs[oid]

    def regular_paths(self, commit: str) -> tuple[bytes, ...]:
        """Return the byte paths of all regular files in a local commit."""
        return tuple(self._tree(commit))

    def read_file(self, commit: str, path: bytes) -> bytes:
        """Read a regular file from exactly the supplied local commit."""
        oid = self._tree(commit).get(path)
        blob = self._blob(oid) if oid is not None else None
        if blob is None:
            raise GitInputError(
                f"regular file {os.fsdecode(path)!r} is unavailable at {commit}"
            )
        return blob

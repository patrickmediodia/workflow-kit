"""Read contained files without depending on a workflow."""

from collections.abc import Iterator
from contextlib import ExitStack
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
from pathlib import PurePosixPath
import stat
import sys


def sha256_digest(data: bytes) -> str:
    """Return the hexadecimal SHA-256 of the supplied bytes."""
    return sha256(data).hexdigest()


class ContainedFiles:
    """Resolve paths and cache successful reads for one operation."""

    def __init__(self) -> None:
        """Start with an empty byte cache."""
        self._files: dict[Path, bytes] = {}

    def resolve(self, root: Path, path: str) -> Path:
        """Resolve a relative path without leaving the supplied root."""
        relative = PurePosixPath(path)
        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
            or "\\" in path
        ):
            raise ValueError(f"path {path!r} escapes its root")
        resolved_root = root.resolve()
        resolved = (resolved_root / relative).resolve()
        if not resolved.is_relative_to(resolved_root):
            raise ValueError(
                f"path {path!r} escapes its root through a symlink"
            )
        return resolved

    def read(self, root: Path, path: str) -> bytes:
        """Read a regular file and reuse successful reads by resolved path."""
        resolved = self.resolve(root, path)
        if resolved not in self._files:
            if not stat.S_ISREG(resolved.stat().st_mode):
                raise ValueError(f"{path!r} is not a regular file")
            self._files[resolved] = resolved.read_bytes()
        return self._files[resolved]

    def children(self, root: Path, path: str) -> list[str]:
        """List sorted child names from a contained directory."""
        return sorted(
            child.name for child in self.resolve(root, path).iterdir()
        )


def _require_relative(path: Path) -> None:
    if path.anchor or ".." in path.parts:
        raise ValueError(f"{path.as_posix()!r} escapes its root")


@contextmanager
def _open_directories(root: Path, relative: Path) -> Iterator[int]:
    directory_flag = getattr(os, "O_DIRECTORY", None)
    if directory_flag is None or not hasattr(os, "O_NOFOLLOW"):
        raise OSError("no-follow directory access is unavailable")
    flags = os.O_RDONLY | directory_flag | os.O_NOFOLLOW
    with ExitStack() as stack:
        directory = os.open(root, flags)
        stack.callback(os.close, directory)
        for component in relative.parts:
            directory = os.open(component, flags, dir_fd=directory)
            stack.callback(os.close, directory)
        yield directory


def real_directories(*, root: Path, path: Path) -> list[str]:
    """List real directory entries without following any symlinks."""
    _require_relative(path)
    if sys.platform == "win32":
        from workflow_kit import _winfiles

        return _winfiles.real_directories(root=root, path=path)
    with (
        _open_directories(root, path) as directory,
        os.scandir(directory) as entries,
    ):
        return [
            entry.name
            for entry in entries
            if entry.is_dir(follow_symlinks=False)
        ]


def read_optional_regular_file(
    *, root: Path, path: Path, allow_missing_parents: bool = False
) -> bytes | None:
    """Read without following links, optionally allowing absent parents."""
    if not path.name or path.name == "..":
        raise ValueError(f"{path.as_posix()!r} does not name a contained file")
    _require_relative(path.parent)
    if sys.platform == "win32":
        from workflow_kit import _winfiles

        return _winfiles.read_optional_regular_file(
            root=root, path=path, allow_missing_parents=allow_missing_parents
        )
    with ExitStack() as stack:
        try:
            directory = stack.enter_context(
                _open_directories(root, path.parent)
            )
        except FileNotFoundError:
            if allow_missing_parents:
                return None
            raise
        try:
            mode = os.stat(
                path.name, dir_fd=directory, follow_symlinks=False
            ).st_mode
        except FileNotFoundError:
            return None
        _require_regular(mode)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        descriptor = os.open(path.name, flags, dir_fd=directory)
        with os.fdopen(descriptor, "rb") as file:
            _require_regular(os.fstat(file.fileno()).st_mode)
            return file.read()


def _require_regular(mode: int) -> None:
    if stat.S_ISLNK(mode):
        raise ValueError("symbolic link is not allowed")
    if not stat.S_ISREG(mode):
        raise ValueError("expected a regular file")

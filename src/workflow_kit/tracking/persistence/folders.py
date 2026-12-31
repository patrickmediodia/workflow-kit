"""Folders for private files, opened without following links."""

from collections.abc import Iterator
import contextlib
import os
import pathlib
import uuid

PRIVATE_MODE = 0o700
_FILE_MODE = 0o600
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def in_checkout(path: pathlib.Path) -> bool:
    """Return whether an absolute path is inside a Git checkout."""
    for candidate in (path, *path.parents):
        git = candidate / ".git"
        if git.is_file() or (git / "HEAD").is_file():
            return True
    return False


def is_private(directory: int) -> bool:
    """Return whether an open folder is the user's own and closed to others."""
    info = os.fstat(directory)
    return info.st_uid == os.getuid() and not info.st_mode & 0o077


def open_child(parent_fd: int, name: str, *, create: bool = False) -> int:
    """Open a folder in an open folder, without following a link.

    Returns:
        A descriptor that the caller closes.
    """
    if create:
        try:
            os.mkdir(name, mode=PRIVATE_MODE, dir_fd=parent_fd)
        except FileExistsError:
            pass
        # A previous mkdir may have succeeded before the parent was synced.
        os.fsync(parent_fd)
    return os.open(name, _DIRECTORY_FLAGS, dir_fd=parent_fd)


def open_path(path: pathlib.Path, *, create: bool = False) -> int:
    """Open an absolute folder, without following a link in any part.

    Returns:
        A descriptor that the caller closes.
    """
    fd = os.open(path.anchor, _DIRECTORY_FLAGS)
    try:
        for part in path.parts[1:]:
            child = open_child(fd, part, create=create)
            os.close(fd)
            fd = child
    except BaseException:
        os.close(fd)
        raise
    return fd


@contextlib.contextmanager
def staged(directory: int, raw: bytes) -> Iterator[str]:
    """Write a synced private file under a temporary name.

    The caller renames it into place. Otherwise, it is removed on exit.
    """
    temporary = f".{uuid.uuid4().hex}.tmp"
    fd = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        _FILE_MODE,
        dir_fd=directory,
    )
    try:
        with os.fdopen(fd, "wb") as destination:
            destination.write(raw)
            destination.flush()
            os.fsync(destination.fileno())
        yield temporary
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass

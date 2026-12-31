"""Write an export into a folder that holds only the user's own files."""

from collections.abc import Callable, Mapping
import errno
import os
import pathlib
import stat

from workflow_kit.tracking.persistence import folders
from workflow_kit.tracking.state import records


class RefusedError(Exception):
    """Nothing is exported. The message says why and what to do."""


def _regular(directory: int, name: str) -> bool:
    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
    return stat.S_ISREG(info.st_mode)


def _read(directory: int, name: str) -> bytes:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
    with os.fdopen(fd, "rb") as source:
        return source.read()


def _foreign(
    directory: int,
    files: Mapping[str, bytes],
    marker: str,
    is_earlier: Callable[[bytes], bool],
) -> list[str]:
    found = sorted(os.listdir(directory))
    unknown = [
        name
        for name in found
        if name not in files or not _regular(directory, name)
    ]
    if unknown or not found:
        return unknown
    if marker in found and is_earlier(_read(directory, marker)):
        return []
    return found


def write(
    folder: pathlib.Path,
    files: Mapping[str, bytes],
    *,
    marker: str,
    is_earlier: Callable[[bytes], bool],
) -> tuple[pathlib.Path, ...]:
    """Replace the files of a new, empty or earlier export folder.

    Args:
        folder: An absolute path, created if it does not exist.
        files: The content of each file, by name, in the order to write them.
        marker: The file that shows that a folder holds an earlier export.
        is_earlier: Whether the marker's content was written by an export.

    Returns:
        The path of each file, in the order written.

    Raises:
        RefusedError: The folder is not safe to write, or a write failed.
    """
    shown = records.safe_text(str(folder))
    if folders.in_checkout(folder):
        raise RefusedError(
            f"Cannot export to {shown}: it is inside a Git checkout. Give a "
            "folder outside it."
        )
    try:
        directory = folders.open_path(folder, create=True)
        try:
            if not folders.is_private(directory):
                raise RefusedError(
                    f"Cannot export to {shown}: it must be yours, with mode "
                    "0700. Give a new folder."
                )
            if foreign := _foreign(directory, files, marker, is_earlier):
                names = records.safe_text(", ".join(foreign))
                raise RefusedError(
                    f"Cannot export to {shown}: it holds files that do not "
                    f"belong to this export: {names}. Give a new folder."
                )
            for name, raw in files.items():
                with folders.staged(directory, raw) as temporary:
                    os.replace(
                        temporary,
                        name,
                        src_dir_fd=directory,
                        dst_dir_fd=directory,
                    )
        finally:
            os.close(directory)
    except OSError as error:
        # Opening a link as a folder without following it fails in these ways.
        advice = (
            "Give a new folder, by a path without links."
            if error.errno in (errno.ENOTDIR, errno.ELOOP)
            else "Fix that, or give a new folder."
        )
        raise RefusedError(
            f"Cannot export to {shown}: {records.safe_text(str(error))}. "
            f"{advice}"
        ) from error
    return tuple(folder / name for name in files)

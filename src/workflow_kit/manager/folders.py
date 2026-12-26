"""Refuse linked host folders."""

import pathlib

from workflow_kit.manager import ignores
from workflow_kit.manager import manifest


def require_unlinked(root: pathlib.Path, folder: ignores.Folder) -> None:
    """Explain a linked host folder, which no command writes through.

    Raises:
        manifest.ProjectError: The folder is a link.
    """
    if (root / folder.directory).is_symlink():
        raise manifest.ProjectError(
            describe_link(folder.directory, folder.kind)
        )


def describe_link(path: str, kind: str) -> str:
    """Describe a link that keeps files from being checked or managed.

    Returns:
        The error message.
    """
    return (
        f"{path} is a symbolic link, so the {kind} behind it cannot be "
        "checked or managed. Remove the link, not its target, then retry."
    )

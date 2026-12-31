"""The switch that lets one state folder hold states.

An older writer cannot read a run with states, and then refuses new tasks in
every run of the folder. So a folder that already has runs needs the user's
switch, and a folder without runs starts with states on.
"""

import os

from workflow_kit.tracking.state import records

# Not a valid run ID, so no version takes it for a run.
_MARKER = ".states-on"

OFF_MESSAGE = (
    "States are off in this folder, because older versions share it. The user "
    "turns them on after upgrading every project."
)


def _holds_runs(root_fd: int) -> bool:
    """Return whether an open state folder has any run."""
    return any(map(records.valid_id, os.listdir(root_fd)))


def is_on(root_fd: int) -> bool:
    """Return whether an open state folder may hold states."""
    try:
        os.stat(_MARKER, dir_fd=root_fd, follow_symlinks=False)
    except FileNotFoundError:
        return not _holds_runs(root_fd)
    return True


def turn_on(root_fd: int) -> None:
    """Save the empty private marker file, if it is not there."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW
    os.close(os.open(_MARKER, flags, 0o600, dir_fd=root_fd))
    os.fsync(root_fd)


def turn_on_if_new(root_fd: int) -> None:
    """Turn states on for good in a folder that has no run yet."""
    if not _holds_runs(root_fd):
        turn_on(root_fd)

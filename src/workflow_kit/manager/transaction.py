"""Apply reviewed project file changes with persistent rollback metadata."""

import base64
from collections.abc import Iterator, Sequence
import contextlib
import dataclasses
import errno
import json
import os
import pathlib
import stat
from typing import cast

from workflow_kit.manager import manifest

if os.name == "posix":
    import fcntl

JOURNAL = f"{manifest.KIT}.transaction"
_RECORD = f"{JOURNAL}/journal.json"
_STAGE = f"{JOURNAL}/stage"
_COMMITTED = f"{JOURNAL}/committed.json"
_RESERVED = {"journal.json", "stage", "committed.json"}


@dataclasses.dataclass(frozen=True)
class FileState:
    """A regular file's bytes and permissions."""

    data: bytes
    mode: int = 0o644


@dataclasses.dataclass(frozen=True)
class Change:
    """A file's expected state and desired state, with None meaning absent."""

    path: str
    before: FileState | None
    after: FileState | None

    def __post_init__(self) -> None:
        """Require a fixed project destination.

        Raises:
            manifest.ProjectError: The path is outside manager ownership.
        """
        if not manifest.is_destination(self.path):
            raise manifest.ProjectError(
                f"Unsupported destination: {self.path}. "
                f"{manifest.USE_MATCHING_COMMAND} check the journal in "
                f"{JOURNAL}/ for edits."
            )


def _exists(path: pathlib.Path, *, directory: bool) -> bool:
    """Check path components without accepting links or special files.

    Returns:
        True if all components exist with the required types.

    Raises:
        manifest.ProjectError: A component has an unexpected file type.
        OSError: A path could not be inspected.
    """
    for component in (*reversed(path.parents), path):
        try:
            mode = component.lstat().st_mode
        except FileNotFoundError:
            return False
        expected_directory = component != path or directory
        expected = (
            stat.S_ISDIR(mode) if expected_directory else stat.S_ISREG(mode)
        )
        if not expected:
            raise manifest.ProjectError(f"Unsafe path: {component}")
    return True


def project_root(path: pathlib.Path) -> pathlib.Path:
    """Validate an existing project root before normalizing it.

    Returns:
        The absolute, symlink-free project path.

    Raises:
        manifest.ProjectError: The project is missing or has unsafe ancestors.
        OSError: A component could not be inspected.
    """
    absolute = path.absolute()
    if not _exists(absolute, directory=True):
        raise manifest.ProjectError(f"Project directory does not exist: {path}")
    return pathlib.Path(os.path.abspath(absolute))


def read(root: pathlib.Path, relative: str) -> FileState | None:
    """Read a checked regular file, preserving its permissions.

    Routes are supplied by the fixed installation mapping and internal journal.

    Returns:
        The current state, or None for an absent file.

    Raises:
        manifest.ProjectError: A path is unsafe or changed during inspection.
        OSError: The file could not be read.
    """
    target = root / relative
    if not _exists(target, directory=False):
        return None
    flags = (
        os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(target, flags), "rb") as stream:
        status = os.fstat(stream.fileno())
        if not stat.S_ISREG(status.st_mode):
            raise manifest.ProjectError(f"Expected regular file: {target}")
        data = stream.read()
    if not _exists(target, directory=False) or not os.path.samestat(
        status, target.lstat()
    ):
        raise manifest.ProjectError(f"Path changed during inspection: {target}")
    return FileState(data, stat.S_IMODE(status.st_mode))


def directory_exists(root: pathlib.Path, relative: str) -> bool:
    """Inspect a directory, with the same path checks as file reads.

    Returns:
        Whether the directory exists.
    """
    return _exists(root / relative, directory=True)


def _parents(root: pathlib.Path, path: str) -> tuple[str, ...]:
    """Find project-relative parent directories in creation order.

    Returns:
        Ancestor paths excluding the project directory itself.
    """
    target = root / path
    return tuple(
        parent.relative_to(root).as_posix()
        for parent in reversed(target.parents)
        if parent != root and parent.is_relative_to(root)
    )


def _missing_dirs(
    root: pathlib.Path, changes: Sequence[Change]
) -> tuple[str, ...]:
    """Identify the directories that must be created to apply the changes.

    Returns:
        Missing parent paths in creation order.
    """
    paths: set[str] = set()
    for change in changes:
        if change.after is not None:
            paths.update(_parents(root, change.path))
    return tuple(
        path
        for path in sorted(paths, key=lambda item: (item.count("/"), item))
        if not directory_exists(root, path)
    )


@contextlib.contextmanager
def _exclusive(root: pathlib.Path) -> Iterator[None]:
    """Serialize apply and recovery on hosts supporting directory flock.

    Raises:
        manifest.ProjectError: Another manager operation is active.
    """
    if os.name != "posix":
        # The exclusive journal directory still protects apply on these hosts.
        # Recovery requires the prior process to have exited.
        yield
        return
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise manifest.ProjectError(
                "Another manager operation is active."
            ) from error
        yield
    finally:
        os.close(fd)


def pending(root: pathlib.Path) -> bool:
    """Check whether a transaction needs to finish or be recovered.

    Returns:
        True when the journal directory exists.
    """
    return directory_exists(root, JOURNAL)


def require_idle(root: pathlib.Path) -> None:
    """Disallow manager commands until any pending transaction is resolved.

    Raises:
        manifest.ProjectError: A journal is already present.
    """
    if pending(root):
        raise manifest.ProjectError(
            "Pending transaction. Run workflow-kit recover after confirming "
            "the prior process has stopped."
        )


def _write_stage(root: pathlib.Path, state: FileState) -> pathlib.Path:
    """Write and flush one complete file in the private journal directory.

    Returns:
        The staging file's path.

    Raises:
        manifest.ProjectError: The journal directory is missing.
    """
    stage = root / _STAGE
    if not directory_exists(root, JOURNAL):
        raise manifest.ProjectError("Missing transaction directory.")
    with stage.open("xb") as output:
        output.write(state.data)
        os.chmod(stage, state.mode)
        output.flush()
        os.fsync(output.fileno())
    return stage


def _write(root: pathlib.Path, change: Change) -> None:
    """Apply one checked change by replacing the directory entry.

    Raises:
        manifest.ProjectError: The destination changed since preflight.
    """
    if read(root, change.path) != change.before:
        raise manifest.ProjectError(
            f"File changed since preview: {change.path}"
        )
    if change.before == change.after:
        return
    target = root / change.path
    if change.after is None:
        target.unlink()
        return
    stage = _write_stage(root, change.after)
    if read(root, change.path) != change.before:
        raise manifest.ProjectError(
            f"File changed since preview: {change.path}"
        )
    if change.before is None:
        os.link(stage, target)
        stage.unlink()
    else:
        os.replace(stage, target)


def _encode_state(state: FileState | None) -> dict[str, object] | None:
    """Represent a file snapshot as JSON-safe data.

    Returns:
        The encoded state, or None for absent files.
    """
    return (
        None
        if state is None
        else {
            "data": base64.b64encode(state.data).decode("ascii"),
            "mode": state.mode,
        }
    )


def _decode_state(value: object) -> FileState | None:
    """Validate a snapshot from the journal.

    Returns:
        The decoded file state or None.

    Raises:
        manifest.ProjectError: Snapshot data or mode is invalid.
    """
    if value is None:
        return None
    data = manifest.object_fields(value, {"data", "mode"})
    encoded = data["data"]
    mode = data["mode"]
    if (
        not isinstance(encoded, str)
        or type(mode) is not int
        or not 0 <= mode <= 0o7777
    ):
        raise manifest.ProjectError("Invalid file snapshot.")
    try:
        return FileState(base64.b64decode(encoded, validate=True), mode)
    except ValueError as error:
        raise manifest.ProjectError(
            "Invalid file snapshot encoding."
        ) from error


def _encode_journal(changes: Sequence[Change], created: Sequence[str]) -> bytes:
    """Encode the full pre-operation snapshot and proposed replacements.

    Returns:
        The transaction journal bytes.
    """
    data = {
        "schema": 1,
        "created": list(created),
        "changes": [
            {
                "path": change.path,
                "before": _encode_state(change.before),
                "after": _encode_state(change.after),
            }
            for change in changes
        ],
    }
    return json.dumps(data, sort_keys=True).encode()


def _decode_change(value: object) -> Change:
    """Read a change without accepting destinations outside the allowlist.

    Returns:
        The validated change.

    Raises:
        manifest.ProjectError: The change has an invalid destination.
    """
    fields = manifest.object_fields(value, {"path", "before", "after"})
    path = fields["path"]
    if not isinstance(path, str):
        raise manifest.ProjectError("Invalid journal destination.")
    return Change(
        path, _decode_state(fields["before"]), _decode_state(fields["after"])
    )


def _decode_journal(
    root: pathlib.Path, data: bytes
) -> tuple[tuple[Change, ...], tuple[str, ...]]:
    """Read an interrupted transaction with fixed path validation.

    Returns:
        The journal's changes and originally missing directories.

    Raises:
        manifest.ProjectError: Malformed journal or unsafe paths.
    """
    fields = manifest.object_fields(
        manifest.decode_json(data), {"schema", "created", "changes"}
    )
    raw_changes, raw_created = fields["changes"], fields["created"]
    if (
        type(fields["schema"]) is not int
        or fields["schema"] != 1
        or not isinstance(raw_changes, list)
        or not isinstance(raw_created, list)
    ):
        raise manifest.ProjectError("Unsupported transaction journal.")
    changes = tuple(
        _decode_change(value) for value in cast(list[object], raw_changes)
    )
    if len({change.path for change in changes}) != len(changes):
        raise manifest.ProjectError("Duplicate journal destination.")
    allowed_dirs = {manifest.KIT}
    for change in changes:
        allowed_dirs.update(_parents(root, change.path))
    if not all(
        isinstance(path, str) and path in allowed_dirs for path in raw_created
    ):
        raise manifest.ProjectError("Unsupported journal directory.")
    return changes, tuple(cast(list[str], raw_created))


def _check_snapshot(root: pathlib.Path, changes: Sequence[Change]) -> None:
    """Ensure that all expected files still match the preview.

    Raises:
        manifest.ProjectError: A file has changed.
    """
    for change in changes:
        if read(root, change.path) != change.before:
            raise manifest.ProjectError(
                f"File changed since preview: {change.path}"
            )


def _ensure_dirs(root: pathlib.Path, created: Sequence[str]) -> None:
    """Create missing project directories after the journal is durable."""
    for relative in created:
        if not directory_exists(root, relative):
            (root / relative).mkdir()


def _prune(root: pathlib.Path, directories: Sequence[str]) -> None:
    """Remove only empty directories, preserving other local content.

    Raises:
        OSError: Unexpected directory removal error.
    """
    for relative in sorted(
        set(directories), key=lambda item: (-item.count("/"), item)
    ):
        if not directory_exists(root, relative):
            continue
        try:
            (root / relative).rmdir()
        except OSError as error:
            if error.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                raise


def _clean_journal(root: pathlib.Path) -> None:
    """Remove only known journal entries after completion or recovery.

    Raises:
        manifest.ProjectError: Unknown journal content is present.
    """
    directory = root / JOURNAL
    if {entry.name for entry in directory.iterdir()} - _RESERVED:
        raise manifest.ProjectError("Unknown content in transaction directory.")
    for relative in (_STAGE, _RECORD, _COMMITTED):
        if read(root, relative) is not None:
            (root / relative).unlink()
    directory.rmdir()


def _restoration(
    root: pathlib.Path, changes: Sequence[Change]
) -> tuple[Change, ...]:
    """Find the writes that restore the files from before the operation.

    Returns:
        Changes from the current state, without files already restored.

    Raises:
        manifest.ProjectError: A file has changed outside the transaction.
    """
    restoration: list[Change] = []
    for change in reversed(changes):
        current = read(root, change.path)
        if current == change.before:
            continue
        if current != change.after:
            raise manifest.ProjectError(
                f"Local edits prevent recovery: {change.path}"
            )
        restoration.append(Change(change.path, current, change.before))
    return tuple(restoration)


def _restore(root: pathlib.Path, changes: Sequence[Change]) -> None:
    """Restore pre-operation bytes without discarding later local edits."""
    restoration = _restoration(root, changes)
    if read(root, _STAGE) is not None:
        (root / _STAGE).unlink()
    for change in restoration:
        _write(root, change)


def _journal(
    root: pathlib.Path,
) -> tuple[bool, tuple[Change, ...], tuple[str, ...]]:
    """Inspect the pending transaction and its commit status.

    Returns:
        Commit status, changes and originally missing directories.

    Raises:
        manifest.ProjectError: Missing journal or unexpected content.
    """
    if not pending(root):
        raise manifest.ProjectError("No pending transaction.")
    if {entry.name for entry in (root / JOURNAL).iterdir()} - _RESERVED:
        raise manifest.ProjectError("Unknown content in transaction directory.")
    record = read(root, _RECORD)
    committed = read(root, _COMMITTED)
    if record is not None and committed is not None:
        raise manifest.ProjectError("Conflicting transaction records.")
    state = committed if committed is not None else record
    if state is None:
        # Either no replacements started or final cleanup already ran.
        return False, (), ()
    changes, created = _decode_journal(root, state.data)
    return committed is not None, changes, created


def recovery_plan(root: pathlib.Path) -> Plan:
    """Preview the file changes that recovery would make.

    Returns:
        The remaining changes, or none if only cleanup is left.
    """
    committed, changes, _ = _journal(root)
    return Plan(root, () if committed else _restoration(root, changes))


def _prune_removed(root: pathlib.Path, changes: Sequence[Change]) -> None:
    """Remove empty kit and skill directories after committed removals."""
    # External parent directories may have existed before installation.
    removed = [change.path for change in changes if change.after is None]
    removed_dirs = [
        directory
        for path in removed
        for directory in _parents(root, path)
        if directory == manifest.KIT or directory.startswith(f"{manifest.KIT}/")
    ]
    # A skill's own folders end below the host's skills folder.
    removed_dirs.extend(
        directory
        for path in removed
        if manifest.is_skill_file(path)
        for directory in _parents(root, path)[2:]
    )
    _prune(root, removed_dirs)


def recover(root: pathlib.Path) -> None:
    """Recover an interrupted operation after its process exits."""
    with _exclusive(root):
        _recover(root)


def _recover(root: pathlib.Path) -> None:
    """Restore an interrupted operation under the caller's exclusive lock."""
    committed, changes, created = _journal(root)
    if committed:
        _prune_removed(root, changes)
    else:
        _restore(root, changes)
        _prune(root, created)
    _clean_journal(root)


@dataclasses.dataclass(frozen=True)
class Plan:
    """A complete preview of validated changes to regular project files."""

    root: pathlib.Path
    changes: tuple[Change, ...]

    def describe(self) -> tuple[str, ...]:
        """Describe every changed file for a user reviewing the operation.

        Returns:
            A summary per affected path.
        """
        lines: list[str] = []
        for change in self.changes:
            if change.before == change.after:
                continue
            action = "Add" if change.before is None else "Update"
            if change.after is None:
                action = "Remove"
            lines.append(f"{action}: {change.path}")
        return tuple(lines)

    def execute(self) -> str | None:
        """Apply the full plan or restore its pre-operation state.

        Returns:
            A cleanup warning if committed changes need further cleanup.
        """
        with _exclusive(self.root):
            return self._execute()

    def _execute(self) -> str | None:
        """Apply the plan under the caller's exclusive lock.

        Returns:
            A cleanup warning if committed changes need further cleanup.

        Raises:
            manifest.ProjectError: Failed precondition or recovery required.
            ValueError: Metadata or file contents are invalid.
            OSError: An operation failed after successful rollback.
            KeyboardInterrupt: The operation was interrupted and rolled back.
        """
        require_idle(self.root)
        if len({change.path for change in self.changes}) != len(self.changes):
            raise manifest.ProjectError("Duplicate planned destination.")
        _check_snapshot(self.root, self.changes)
        changes = tuple(
            change for change in self.changes if change.before != change.after
        )
        if not changes:
            return None
        (self.root / JOURNAL).mkdir(mode=0o700)
        writes_started = False
        try:
            _check_snapshot(self.root, self.changes)
            _check_new_kit(self.root, changes)
            created = _missing_dirs(self.root, changes)
            stage = _write_stage(
                self.root, FileState(_encode_journal(changes, created), 0o600)
            )
            os.replace(stage, self.root / _RECORD)
            _check_snapshot(self.root, self.changes)
            writes_started = True
            _ensure_dirs(self.root, created)
            for change in changes:
                _write(self.root, change)
            # Atomic publication of the committed record ends rollback.
            os.replace(self.root / _RECORD, self.root / _COMMITTED)
        except OSError, ValueError, KeyboardInterrupt:
            if read(self.root, _COMMITTED) is not None:
                return _finish_committed(self.root, changes)
            if writes_started:
                _recover(self.root)
            else:
                _clean_journal(self.root)
            raise
        return _finish_committed(self.root, changes)


def _check_new_kit(root: pathlib.Path, changes: Sequence[Change]) -> None:
    """Reject an unmanaged kit directory appearing after preview.

    Raises:
        manifest.ProjectError: An unmanaged kit directory was found.
    """
    if any(
        change.path == manifest.MANIFEST and change.before is None
        for change in changes
    ) and directory_exists(root, manifest.KIT):
        raise manifest.ProjectError(
            "Existing unmanaged .workflow-kit directory."
        )


def _finish_committed(
    root: pathlib.Path, changes: Sequence[Change]
) -> str | None:
    """Finish post-commit cleanup, keeping the new file state on failure.

    Returns:
        A warning if cleanup failed and recovery is needed.
    """
    try:
        _prune_removed(root, changes)
        _clean_journal(root)
    except (OSError, ValueError, KeyboardInterrupt) as error:
        return (
            f"Changes committed, but transaction cleanup failed: {error}. "
            "Run workflow-kit recover to finish cleanup."
        )
    return None

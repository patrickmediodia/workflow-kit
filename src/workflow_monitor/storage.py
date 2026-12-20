"""Private filesystem store with atomic assignment snapshots."""

from collections.abc import Iterator
import contextlib
import fcntl
import hashlib
import json
import os
import pathlib
import re
import stat
import uuid

from workflow_monitor import state

ROOT_ENV = "WORKFLOW_MONITOR_ROOT"
_PRIVATE_MODE = 0o700
_FILE_MODE = 0o600
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_RETIRED_PREFIX = ".retired-"
WATERMARK_PREFIX = ".watermark-"
WATERMARK_REQUIRED_PREFIX = ".required-"
_MAX_WATERMARK_BYTES = 256


def default_root() -> pathlib.Path:
    """Resolve the configured state directory."""
    configured = os.environ.get(ROOT_ENV)
    if configured:
        return pathlib.Path(configured).expanduser()
    return pathlib.Path.home() / ".local" / "state" / "workflow-monitor"


def _private_directory(fd: int) -> None:
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("State directories must be private and owned")


def _open_directory(parent_fd: int, name: str, *, create: bool = False) -> int:
    if create:
        try:
            os.mkdir(name, mode=_PRIVATE_MODE, dir_fd=parent_fd)
        except FileExistsError:
            pass
    return os.open(name, _DIRECTORY_FLAGS, dir_fd=parent_fd)


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record: dict[str, object] = {}
    for key, value in pairs:
        if key in record:
            raise state.InvalidRecordError("Duplicate JSON field")
        record[key] = value
    return record


def _decode(raw: bytes) -> object:
    try:
        return json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError) as error:
        raise state.InvalidRecordError("Malformed JSON record") from error


def read_json(path: pathlib.Path, *, limit: int) -> object:
    """Read a bounded JSON input file for the publishing CLI."""
    fd = os.open(path, _READ_FLAGS)
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise state.InvalidRecordError("Expected a regular file")
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise state.InvalidRecordError("Record exceeds the size limit")
    return _decode(raw)


def _read_json(directory: int, name: str, limit: int) -> object | None:
    try:
        fd = os.open(name, _READ_FLAGS, dir_fd=directory)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise state.InvalidRecordError(
                "Expected a private regular state file"
            )
        if info.st_size > limit:
            raise state.InvalidRecordError("Record exceeds the size limit")
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise state.InvalidRecordError("Record exceeds the size limit")
    value = _decode(raw)
    if value is None:
        raise state.InvalidRecordError("Expected a JSON record, got null")
    return value


def _encode_json(value: dict[str, object], limit: int) -> bytes:
    raw = json.dumps(value, ensure_ascii=True).encode("ascii")
    if len(raw) > limit:
        raise state.InvalidRecordError("Record exceeds the size limit")
    return raw


def _write_json(directory: int, name: str, raw: bytes) -> None:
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
        os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass


def _manifest(directory: int, run_id: str) -> state.Manifest | None:
    record = _read_json(
        directory, state.MANIFEST_NAME, state.MAX_MANIFEST_BYTES
    )
    if record is None:
        return None
    value = state.parse_manifest(record)
    if value.run_id != run_id:
        raise state.InvalidRecordError(
            "Manifest run ID does not match its path"
        )
    return value


def _report(
    directory: int, run_id: str, assignment_id: str
) -> state.Report | None:
    record = _read_json(
        directory, f"{assignment_id}.json", state.MAX_REPORT_BYTES
    )
    if record is None:
        return None
    value = state.parse_report(record)
    if value.run_id != run_id or value.assignment_id != assignment_id:
        raise state.InvalidRecordError(
            "Report identity does not match its path"
        )
    return value


def _watermark_required(directory: int, assignment_id: str) -> bool:
    # The existence of any marker requires a watermark. Like retirement
    # markers, these markers have no payload and are never followed.
    try:
        os.stat(
            f"{WATERMARK_REQUIRED_PREFIX}{assignment_id}",
            dir_fd=directory,
            follow_symlinks=False,
        )
    except FileNotFoundError:
        return False
    return True


def _require_watermark(directory: int, assignment_id: str) -> None:
    try:
        fd = os.open(
            f"{WATERMARK_REQUIRED_PREFIX}{assignment_id}",
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            _FILE_MODE,
            dir_fd=directory,
        )
    except FileExistsError:
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    os.fsync(directory)


def _watermark(directory: int, assignment_id: str) -> tuple[int, str] | None:
    record = _read_json(
        directory, f"{WATERMARK_PREFIX}{assignment_id}", _MAX_WATERMARK_BYTES
    )
    if record is None:
        if _watermark_required(directory, assignment_id):
            raise state.InvalidRecordError("Required report watermark missing")
        return None
    if not isinstance(record, dict) or record.keys() != {"sequence", "digest"}:
        raise state.InvalidRecordError("Invalid report watermark")
    sequence: object = record["sequence"]
    digest: object = record["digest"]
    if (
        type(sequence) is not int
        or not 1 <= sequence <= state.MAX_NUMBER
        or not isinstance(digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
    ):
        raise state.InvalidRecordError("Invalid report watermark")
    return sequence, digest


def _committed_report(
    directory: int, run_id: str, assignment_id: str
) -> state.Report | None:
    report = _report(directory, run_id, assignment_id)
    if report is None:
        return None
    watermark = _watermark(directory, assignment_id)
    if watermark is not None:
        raw = _encode_json(state.report_data(report), state.MAX_REPORT_BYTES)
        if watermark != (report.sequence, hashlib.sha256(raw).hexdigest()):
            return None
    return report


def _is_retired(directory: int, assignment_id: str) -> bool:
    # Any existing marker reserves the ID. Never follow or open its contents.
    try:
        os.stat(
            f"{_RETIRED_PREFIX}{assignment_id}",
            dir_fd=directory,
            follow_symlinks=False,
        )
    except FileNotFoundError:
        return False
    return True


def _reserve_retired(directory: int, assignment_ids: set[str]) -> None:
    # Reserve superseded identities before publishing the replacement manifest.
    # If replacement fails, the old manifest remains current and writable.
    # Repeating this operation after such a failure is safe.
    for assignment_id in assignment_ids:
        try:
            fd = os.open(
                f"{_RETIRED_PREFIX}{assignment_id}",
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                _FILE_MODE,
                dir_fd=directory,
            )
        except FileExistsError:
            continue
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    if assignment_ids:
        os.fsync(directory)


class ReportBusyError(RuntimeError):
    """An active writer prevented a consistent report read."""


class StateStore:
    """Read and publish records under a configurable private state root."""

    def __init__(self, root: pathlib.Path) -> None:
        """Use an absolute state root outside Git checkouts."""
        self.root = pathlib.Path(os.path.abspath(root.expanduser()))
        for candidate in (self.root, *self.root.parents):
            git = candidate / ".git"
            if git.is_file() or (git / "HEAD").is_file():
                raise state.InvalidRecordError(
                    "State root must be outside the checkout"
                )

    @contextlib.contextmanager
    def _root(self, *, create: bool = False) -> Iterator[int]:
        # Traverse using directory descriptors so symlink components cannot
        # redirect operations between validation and file access.
        fd = os.open(self.root.anchor, _DIRECTORY_FLAGS)
        try:
            for part in self.root.parts[1:]:
                child = _open_directory(fd, part, create=create)
                os.close(fd)
                fd = child
            _private_directory(fd)
            yield fd
        finally:
            os.close(fd)

    @contextlib.contextmanager
    def _run(self, run_id: str, *, create: bool = False) -> Iterator[int]:
        if not state.valid_id(run_id):
            raise state.InvalidRecordError("Invalid run ID")
        with self._root(create=create) as root_fd:
            fd = _open_directory(root_fd, run_id, create=create)
            try:
                _private_directory(fd)
                yield fd
            finally:
                os.close(fd)

    def list_runs(self) -> tuple[str, ...]:
        """List candidate run directories; missing roots yield no runs."""
        try:
            with self._root() as fd, os.scandir(fd) as entries:
                return tuple(
                    sorted(
                        entry.name
                        for entry in entries
                        if state.valid_id(entry.name)
                        and entry.is_dir(follow_symlinks=False)
                    )
                )
        except OSError:
            return ()

    def read_manifest(self, run_id: str) -> state.Manifest | None:
        """Read a valid manifest or return unavailable."""
        try:
            with self._run(run_id) as fd:
                return _manifest(fd, run_id)
        except state.InvalidRecordError, OSError:
            return None

    def read_report(
        self, run_id: str, assignment_id: str
    ) -> state.Report | None:
        """Read an identity-checked report or return unavailable.

        Raises:
            ReportBusyError: A writer holds the run lock; retry the read later.
        """
        if not state.valid_id(assignment_id):
            return None
        try:
            with self._run(run_id) as fd:
                try:
                    fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise ReportBusyError(
                        "Report publication in progress"
                    ) from error
                return _committed_report(fd, run_id, assignment_id)
        except state.InvalidRecordError, OSError:
            return None

    def read_current_report(
        self, run_id: str, assignment_id: str
    ) -> state.Report | None:
        """Read a report verified against a consistent manifest snapshot."""
        if not state.valid_id(assignment_id):
            return None
        try:
            with self._run(run_id) as fd:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                manifest = _manifest(fd, run_id)
                report = _committed_report(fd, run_id, assignment_id)
                if manifest is not None and any(
                    state.match_report(manifest, task, report)
                    for task in manifest.tasks
                ):
                    return report
        except state.InvalidRecordError, OSError:
            return None
        return None

    def write_manifest(self, manifest: state.Manifest) -> None:
        """Publish an orchestrator manifest with increasing revision."""
        value = state.parse_manifest(state.manifest_data(manifest))
        with self._run(value.run_id, create=True) as fd:
            fcntl.flock(fd, fcntl.LOCK_EX)
            previous = _manifest(fd, value.run_id)
            if previous is not None:
                state.check_manifest_update(previous, value)
            existing = (
                set()
                if previous is None
                else {task.assignment_id for task in previous.tasks}
            )
            current = {task.assignment_id for task in value.tasks}
            for assignment_id in current - existing:
                if (
                    _is_retired(fd, assignment_id)
                    or _watermark_required(fd, assignment_id)
                    or _report(fd, value.run_id, assignment_id) is not None
                    or _watermark(fd, assignment_id) is not None
                ):
                    raise state.InvalidRecordError(
                        "Assignment ID already published"
                    )
            _reserve_retired(fd, existing - current)
            _write_json(
                fd,
                state.MANIFEST_NAME,
                _encode_json(
                    state.manifest_data(value), state.MAX_MANIFEST_BYTES
                ),
            )

    def write_report(self, report: state.Report) -> None:
        """Publish a current assignment report with increasing sequence."""
        value = state.parse_report(state.report_data(report))
        # Both writers take the same directory lock. A retry cannot invalidate
        # an assignment between the worker's validation and its replacement.
        with self._run(value.run_id) as fd:
            fcntl.flock(fd, fcntl.LOCK_EX)
            manifest = _manifest(fd, value.run_id)
            if manifest is None or not any(
                state.match_report(manifest, task, value)
                for task in manifest.tasks
            ):
                raise state.InvalidRecordError(
                    "Report does not match current assignment"
                )
            previous = _report(fd, value.run_id, value.assignment_id)
            if previous is not None and (
                previous.task_id != value.task_id
                or previous.revision != value.revision
                or previous.sequence >= value.sequence
            ):
                raise state.InvalidRecordError(
                    "Report identity or sequence mismatch"
                )
            watermark = _watermark(fd, value.assignment_id)
            if watermark is not None and watermark[0] >= value.sequence:
                raise state.InvalidRecordError("Report sequence mismatch")
            raw = _encode_json(state.report_data(value), state.MAX_REPORT_BYTES)
            # Retain independent evidence that a watermark must exist even
            # if the watermark or snapshot subsequently disappears.
            _require_watermark(fd, value.assignment_id)
            # Reserve the sequence before exposing its snapshot. If publication
            # is interrupted, a lower sequence cannot revive an obsolete report.
            _write_json(
                fd,
                f"{WATERMARK_PREFIX}{value.assignment_id}",
                _encode_json(
                    {
                        "sequence": value.sequence,
                        "digest": hashlib.sha256(raw).hexdigest(),
                    },
                    _MAX_WATERMARK_BYTES,
                ),
            )
            _write_json(fd, f"{value.assignment_id}.json", raw)

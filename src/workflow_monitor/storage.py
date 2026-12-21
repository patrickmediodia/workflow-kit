"""Private atomic run state with exclusive lifetime writer ownership."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
import contextlib
import dataclasses
import fcntl
import json
import os
import pathlib
import shutil
import stat
from typing import cast
import uuid

from workflow_monitor import state

ROOT_ENV = "WORKFLOW_MONITOR_ROOT"
_PRIVATE_MODE = 0o700
_FILE_MODE = 0o600
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
MAX_STATE_BYTES = 128 * 1024 * 1024
MAX_BATCH_SIZE = 64

type Update = state.Manifest | state.Report
type CommitResult = Update | Exception


class _SizeLimitError(state.InvalidRecordError):
    """An encoded record exceeded its size limit."""


class AggregateSizeRejectedError(state.InvalidRecordError):
    """A report exceeded aggregate capacity before any publication."""


class ManifestRejectedError(state.InvalidRecordError):
    """A manifest was refused before publication by the writer."""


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
        # A previous mkdir may have succeeded before the parent was synced.
        os.fsync(parent_fd)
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
        raise _SizeLimitError("Record exceeds the size limit")
    return raw


@contextlib.contextmanager
def _staged_json(directory: int, raw: bytes) -> Iterator[str]:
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


def _publish_json(directory: int, temporary: str) -> None:
    os.replace(
        temporary,
        state.STATE_NAME,
        src_dir_fd=directory,
        dst_dir_fd=directory,
    )
    os.fsync(directory)


@dataclasses.dataclass(frozen=True, slots=True)
class RunState:
    """One consistent current run, including all retired attempt identities."""

    manifest: state.Manifest
    reports: tuple[state.Report, ...] = ()
    retired_ids: frozenset[str] = frozenset()


def _state_data(run: RunState) -> dict[str, object]:
    return {
        "manifest": state.manifest_data(run.manifest),
        "retired_ids": sorted(run.retired_ids),
        "reports": {
            report.assignment_id: {
                "report": state.report_data(report),
                "sequence": report.sequence,
                "digest": state.report_digest(report),
            }
            for report in run.reports
        },
    }


def _assignments(
    manifest: state.Manifest,
) -> dict[str, tuple[state.Parent, state.Assignment]]:
    return {
        task.assignment_id: (parent, task)
        for parent, task in manifest.iter_tasks()
    }


def _parse_report_entry(
    key: str,
    entry: object,
    manifest: state.Manifest,
    assignments: dict[str, tuple[state.Parent, state.Assignment]],
) -> state.Report:
    if not isinstance(entry, dict) or entry.keys() != {
        "sequence",
        "digest",
        "report",
    }:
        raise state.InvalidRecordError("Invalid committed report fields")
    report = state.parse_report(entry["report"])
    assigned = assignments.get(key)
    if (
        assigned is None
        or not state.match_report(manifest, *assigned, report)
        or type(entry["sequence"]) is not int
        or entry["sequence"] != report.sequence
        or entry["digest"] != state.report_digest(report)
    ):
        raise state.InvalidRecordError("Invalid committed report receipt")
    return report


def _read_run(directory: int, run_id: str) -> RunState:
    record = _read_json(directory, state.STATE_NAME, MAX_STATE_BYTES)
    if not isinstance(record, dict) or record.keys() != {
        "manifest",
        "retired_ids",
        "reports",
    }:
        raise state.InvalidRecordError("Missing or invalid run state")
    manifest = state.parse_manifest(record["manifest"])
    _encode_json(state.manifest_data(manifest), state.MAX_MANIFEST_BYTES)
    if manifest.run_id != run_id:
        raise state.InvalidRecordError("Run ID does not match its directory")
    retired = record["retired_ids"]
    assignments = _assignments(manifest)
    if not isinstance(retired, list) or not all(
        isinstance(item, str) and state.valid_assignment_id(item)
        for item in retired
    ):
        raise state.InvalidRecordError("Invalid retired assignment IDs")
    retired_ids = frozenset(cast(list[str], retired))
    if len(retired_ids) != len(retired) or retired_ids & assignments.keys():
        raise state.InvalidRecordError("Conflicting retired assignment IDs")
    entries = record["reports"]
    if not isinstance(entries, dict):
        raise state.InvalidRecordError("Invalid committed reports")
    reports = tuple(
        _parse_report_entry(key, entry, manifest, assignments)
        for key, entry in entries.items()
    )
    return RunState(manifest, reports, retired_ids)


class StateStore:
    """Open private state for independent reads or exclusive ownership."""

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
    def open_root(self, *, create: bool = False) -> Iterator[int]:
        """Pin the private root without following directory symlinks."""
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
    def writer(self) -> Iterator[StateWriter]:
        """Acquire exclusive ownership until the writer context exits."""
        with self.open_root(create=True) as fd:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Finish any run directory publication interrupted before sync.
            os.fsync(fd)
            writer = StateWriter(fd)
            try:
                yield writer
            finally:
                writer.close()

    def list_runs(self) -> tuple[str, ...]:
        """List candidate run directories; missing roots yield no runs."""
        try:
            with self.open_root() as fd:
                return tuple(sorted(_run_ids(fd)))
        except OSError:
            return ()

    def read_run(self, run_id: str) -> RunState | None:
        """Read one validated image without any writer lock."""
        if not state.valid_id(run_id):
            return None
        try:
            with self.open_root() as root_fd, _open_run(root_fd, run_id) as fd:
                return _read_run(fd, run_id)
        except state.InvalidRecordError, OSError:
            return None

    def read_manifest(self, run_id: str) -> state.Manifest | None:
        """Read the current validated manifest or return unavailable."""
        run = self.read_run(run_id)
        return run.manifest if run is not None else None

    def read_manifest_checked(self, run_id: str) -> state.Manifest | None:
        """Distinguish an absent run from invalid or unreadable state."""
        if not state.valid_id(run_id):
            raise state.InvalidRecordError("Invalid run ID")
        with self.open_root() as root_fd:
            try:
                os.stat(run_id, dir_fd=root_fd, follow_symlinks=False)
            except FileNotFoundError:
                return None
            with _open_run(root_fd, run_id) as fd:
                return _read_run(fd, run_id).manifest

    def read_report(
        self, run_id: str, assignment_id: str
    ) -> state.Report | None:
        """Read the current report from a consistent validated image."""
        return self.read_current_report(run_id, assignment_id)

    def read_current_report(
        self, run_id: str, assignment_id: str
    ) -> state.Report | None:
        """Read the exact current attempt's report or return unavailable."""
        run = self.read_run(run_id)
        if run is not None:
            return next(
                (
                    report
                    for report in run.reports
                    if report.assignment_id == assignment_id
                ),
                None,
            )
        return None


def _run_ids(root_fd: int) -> set[str]:
    with os.scandir(root_fd) as entries:
        return {
            entry.name
            for entry in entries
            if state.valid_id(entry.name)
            and entry.is_dir(follow_symlinks=False)
        }


@contextlib.contextmanager
def _open_run(root_fd: int, run_id: str) -> Iterator[int]:
    fd = _open_directory(root_fd, run_id)
    try:
        _private_directory(fd)
        yield fd
    finally:
        os.close(fd)


def _stage_manifest(
    previous: RunState | None, value: state.Manifest
) -> RunState:
    if previous is None:
        return RunState(value)
    if previous.manifest == value:
        return previous
    state.check_manifest_update(previous.manifest, value)
    current = _assignments(value).keys()
    old = _assignments(previous.manifest).keys()
    if current & previous.retired_ids:
        raise ManifestRejectedError("Assignment ID already retired")
    return RunState(
        value,
        tuple(
            report
            for report in previous.reports
            if report.assignment_id in current
        ),
        previous.retired_ids | (old - current),
    )


def _stage_report(previous: RunState, value: state.Report) -> RunState:
    assigned = _assignments(previous.manifest).get(value.assignment_id)
    if assigned is None or not state.match_report(
        previous.manifest, *assigned, value
    ):
        raise state.InvalidRecordError(
            "Report does not match current assignment"
        )
    reports = {report.assignment_id: report for report in previous.reports}
    saved = reports.get(value.assignment_id)
    if saved == value:
        return previous
    expected = 1 if saved is None else saved.sequence + 1
    if value.sequence != expected:
        raise state.InvalidRecordError("Report sequence mismatch")
    state.check_report_progress(saved, value)
    reports[value.assignment_id] = value
    return dataclasses.replace(previous, reports=tuple(reports.values()))


def _normalize(update: Update) -> Update:
    if isinstance(update, state.Manifest):
        value = state.parse_manifest(state.manifest_data(update))
        _encode_json(state.manifest_data(value), state.MAX_MANIFEST_BYTES)
        return value
    return state.parse_report(state.report_data(update))


class StateWriter:
    """Single owner, used serially by the orchestrator's writer service."""

    def __init__(self, root_fd: int) -> None:
        """Retain the locked descriptor owned by the store context."""
        self._root_fd: int | None = root_fd
        # Even an unsafe candidate may conceal allocated assignment IDs.
        self._known_runs = {
            name for name in os.listdir(root_fd) if state.valid_id(name)
        }
        self._uncertain: dict[str, set[Update]] = {}

    @property
    def root_fd(self) -> int:
        """Return the pinned root while this writer owns it."""
        if self._root_fd is None:
            raise RuntimeError("Writer ownership has ended")
        return self._root_fd

    def close(self) -> None:
        """Invalidate this writer before the owner context releases the lock."""
        self._root_fd = None

    def _check_pending(self, update: Update) -> None:
        pending = self._uncertain.get(update.run_id)
        if pending is not None and update not in pending:
            raise OSError(
                "Run has uncertain receipts; reconcile pending updates"
            )

    def _mark_pending(self, run_id: str, updates: Sequence[Update]) -> None:
        """Track potentially published receipts until durable confirmation."""
        self._uncertain.setdefault(run_id, set()).update(updates)

    def _confirm(self, update: Update) -> None:
        pending = self._uncertain.get(update.run_id)
        if pending is not None:
            pending.discard(update)
            if not pending:
                self._uncertain.pop(update.run_id)

    def _check_new_ids(
        self, candidate: RunState, previous: RunState | None
    ) -> None:
        new_ids = set(_assignments(candidate.manifest))
        if previous is not None:
            new_ids -= _assignments(previous.manifest).keys()
        if not new_ids:
            return
        for run_id in self._known_runs - {candidate.manifest.run_id}:
            with _open_run(self.root_fd, run_id) as fd:
                other = _read_run(fd, run_id)
            if new_ids & (
                _assignments(other.manifest).keys() | other.retired_ids
            ):
                raise ManifestRejectedError(
                    "Assignment ID already allocated in another run"
                )

    def _manifest(self, value: state.Manifest) -> state.Manifest:
        run_id = value.run_id
        if run_id in self._known_runs:
            os.fsync(self.root_fd)
            with _open_run(self.root_fd, run_id) as fd:
                previous = _read_run(fd, run_id)
                staged = _stage_manifest(previous, value)
                self._check_new_ids(staged, previous)
                try:
                    self._save(fd, previous, staged, (value,))
                except _SizeLimitError as error:
                    raise ManifestRejectedError(str(error)) from error
        else:
            staged = _stage_manifest(None, value)
            self._check_new_ids(staged, None)
            try:
                raw = _encode_json(_state_data(staged), MAX_STATE_BYTES)
            except _SizeLimitError as error:
                raise ManifestRejectedError(str(error)) from error
            self._create_run(value, raw)
        return value

    def _create_run(self, value: state.Manifest, raw: bytes) -> None:
        run_id = value.run_id
        # Publish the directory entry only after its complete image is synced.
        # Abandoned staging directories cannot be mistaken for run IDs.
        temporary = f".{uuid.uuid4().hex}.run"
        os.mkdir(temporary, _PRIVATE_MODE, dir_fd=self.root_fd)
        try:
            with (
                _open_run(self.root_fd, temporary) as fd,
                _staged_json(fd, raw) as image,
            ):
                _publish_json(fd, image)
            # Never replace an existing run directory, even if it is empty.
            try:
                os.stat(run_id, dir_fd=self.root_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError("Run directory already exists")
            self._mark_pending(run_id, (value,))
            os.rename(
                temporary,
                run_id,
                src_dir_fd=self.root_fd,
                dst_dir_fd=self.root_fd,
            )
            self._known_runs.add(run_id)
            os.fsync(self.root_fd)
        finally:
            shutil.rmtree(temporary, dir_fd=self.root_fd, ignore_errors=True)

    def _save(
        self,
        fd: int,
        previous: RunState,
        staged: RunState,
        updates: Sequence[Update],
    ) -> None:
        if staged == previous:
            # A prior replacement may have succeeded before directory sync.
            self._mark_pending(staged.manifest.run_id, updates)
            os.fsync(fd)
            return
        raw = _encode_json(_state_data(staged), MAX_STATE_BYTES)
        with _staged_json(fd, raw) as image:
            self._mark_pending(staged.manifest.run_id, updates)
            _publish_json(fd, image)

    def _commit_reports(
        self,
        reports: list[tuple[int, state.Report]],
        results: list[CommitResult],
    ) -> None:
        run_id = reports[0][1].run_id
        accepted: list[tuple[int, state.Report]] = []
        try:
            with _open_run(self.root_fd, run_id) as fd:
                previous = _read_run(fd, run_id)
                staged = previous
                for index, report in reports:
                    try:
                        self._check_pending(report)
                        candidate = _stage_report(staged, report)
                        _encode_json(_state_data(candidate), MAX_STATE_BYTES)
                    except _SizeLimitError as error:
                        # An exact retry of an uncertain write must retain its
                        # intent even if it no longer fits the aggregate.
                        results[index] = (
                            error
                            if report in self._uncertain.get(run_id, ())
                            else AggregateSizeRejectedError(str(error))
                        )
                        continue
                    except (OSError, state.InvalidRecordError) as error:
                        results[index] = error
                        continue
                    staged = candidate
                    accepted.append((index, report))
                if accepted:
                    self._save(
                        fd, previous, staged, [report for _, report in accepted]
                    )
        except (OSError, state.InvalidRecordError) as error:
            for index, _ in reports:
                if not isinstance(results[index], Exception):
                    results[index] = error
            return
        for index, report in accepted:
            self._confirm(report)
            results[index] = report

    def commit_batch(
        self, updates: Sequence[Update]
    ) -> tuple[CommitResult, ...]:
        """Commit bounded FIFO updates, with one image per independent run.

        A manifest or a subsequent update of an already staged attempt flushes
        the previous receipts first. Invalid inputs do not invalidate unrelated
        updates. A failed publication leaves all affected receipts uncertain.
        """
        if self._root_fd is None:
            raise RuntimeError("Writer ownership has ended")
        if not 1 <= len(updates) <= MAX_BATCH_SIZE:
            raise state.InvalidRecordError("Invalid batch size")
        results: list[CommitResult] = list(updates)
        pending: dict[str, list[tuple[int, state.Report]]] = {}
        seen: set[tuple[str, str]] = set()
        for index, update in enumerate(updates):
            try:
                value = _normalize(update)
            except state.InvalidRecordError as error:
                results[index] = error
                continue
            if isinstance(value, state.Manifest):
                self._flush(pending, results)
                seen.clear()
                try:
                    self._check_pending(value)
                except OSError as error:
                    results[index] = error
                    continue
                try:
                    results[index] = self._manifest(value)
                except ManifestRejectedError as error:
                    results[index] = (
                        state.InvalidRecordError(str(error))
                        if value in self._uncertain.get(value.run_id, ())
                        else error
                    )
                except (OSError, state.InvalidRecordError) as error:
                    results[index] = error
                else:
                    self._confirm(value)
            else:
                key = (value.run_id, value.assignment_id)
                if key in seen:
                    self._flush(pending, results)
                    seen.clear()
                pending.setdefault(value.run_id, []).append((index, value))
                seen.add(key)
        self._flush(pending, results)
        return tuple(results)

    def _flush(
        self,
        pending: dict[str, list[tuple[int, state.Report]]],
        results: list[CommitResult],
    ) -> None:
        for reports in pending.values():
            self._commit_reports(reports, results)
        pending.clear()

    def write_manifest(self, manifest: state.Manifest) -> state.Manifest:
        """Commit one manifest; raise its failure if unsuccessful."""
        result = self.commit_batch((manifest,))[0]
        if isinstance(result, Exception):
            raise result
        return cast(state.Manifest, result)

    def write_report(self, report: state.Report) -> state.Report:
        """Commit one report; raise its failure if unsuccessful."""
        result = self.commit_batch((report,))[0]
        if isinstance(result, Exception):
            raise result
        return cast(state.Report, result)

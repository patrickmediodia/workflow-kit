"""Private atomic run state with exclusive lifetime writer ownership."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
import contextlib
import fcntl
import json
import os
import pathlib
import shutil
import stat
from typing import cast
import uuid

from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

ROOT_ENV = "WORKFLOW_MONITOR_ROOT"
_PRIVATE_MODE = 0o700
_FILE_MODE = 0o600
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
MAX_STATE_BYTES = 128 * 1024 * 1024
MAX_BATCH_SIZE = 64

type Update = models.Manifest | models.Report
type CommitResult = Update | Exception


class _SizeLimitError(models.InvalidRecordError):
    """An encoded record exceeded its size limit."""


class AggregateSizeRejectedError(models.InvalidRecordError):
    """A report exceeded aggregate capacity before any publication."""


def default_root() -> pathlib.Path:
    """Resolve the configured state directory.

    Returns:
        The expanded configured path or the default under the user's home
        directory.
    """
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
            raise models.InvalidRecordError("Duplicate JSON field")
        record[key] = value
    return record


def _decode(raw: bytes) -> object:
    try:
        return json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError) as error:
        raise models.InvalidRecordError("Malformed JSON record") from error


def read_json(path: pathlib.Path, *, limit: int) -> object:
    """Read a bounded JSON input file for the publishing CLI.

    Returns:
        The decoded JSON value.

    Raises:
        InvalidRecordError: The input is not a regular file, exceeds the byte
            limit or contains malformed JSON or duplicate fields.
        OSError: The file cannot be opened or read.
    """
    fd = os.open(path, _READ_FLAGS)
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise models.InvalidRecordError("Expected a regular file")
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise models.InvalidRecordError("Record exceeds the size limit")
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
            raise models.InvalidRecordError(
                "Expected a private regular state file"
            )
        if info.st_size > limit:
            raise models.InvalidRecordError("Record exceeds the size limit")
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise models.InvalidRecordError("Record exceeds the size limit")
    value = _decode(raw)
    if value is None:
        raise models.InvalidRecordError("Expected a JSON record, got null")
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
        models.STATE_NAME,
        src_dir_fd=directory,
        dst_dir_fd=directory,
    )
    os.fsync(directory)


def _state_data(run: models.RunState) -> dict[str, object]:
    return {
        "manifest": records.manifest_data(run.manifest),
        "retired_ids": sorted(run.retired_ids),
        "reports": {
            report.assignment_id: {
                "report": records.report_data(report),
                "sequence": report.sequence,
                "digest": records.report_digest(report),
            }
            for report in run.reports
        },
    }


def _parse_report_entry(
    key: str,
    entry: object,
    manifest: models.Manifest,
    assignments: dict[str, tuple[models.Parent, models.Assignment]],
) -> models.Report:
    if not isinstance(entry, dict) or entry.keys() != {
        "sequence",
        "digest",
        "report",
    }:
        raise models.InvalidRecordError("Invalid committed report fields")
    report = records.parse_report(entry["report"])
    assigned = assignments.get(key)
    if (
        assigned is None
        or not transitions.match_report(manifest, *assigned, report)
        or type(entry["sequence"]) is not int
        or entry["sequence"] != report.sequence
        or entry["digest"] != records.report_digest(report)
    ):
        raise models.InvalidRecordError("Invalid committed report receipt")
    return report


def _read_run(directory: int, run_id: str) -> models.RunState:
    record = _read_json(directory, models.STATE_NAME, MAX_STATE_BYTES)
    if not isinstance(record, dict) or record.keys() != {
        "manifest",
        "retired_ids",
        "reports",
    }:
        raise models.InvalidRecordError("Missing or invalid run state")
    manifest = records.parse_manifest(record["manifest"])
    _encode_json(records.manifest_data(manifest), models.MAX_MANIFEST_BYTES)
    if manifest.run_id != run_id:
        raise models.InvalidRecordError("Run ID does not match its directory")
    retired = record["retired_ids"]
    assignments = transitions.assignments(manifest)
    if not isinstance(retired, list) or not all(
        isinstance(item, str) and records.valid_assignment_id(item)
        for item in retired
    ):
        raise models.InvalidRecordError("Invalid retired assignment IDs")
    retired_ids = frozenset(cast(list[str], retired))
    if len(retired_ids) != len(retired) or retired_ids & assignments.keys():
        raise models.InvalidRecordError("Conflicting retired assignment IDs")
    entries = record["reports"]
    if not isinstance(entries, dict):
        raise models.InvalidRecordError("Invalid committed reports")
    reports = tuple(
        _parse_report_entry(key, entry, manifest, assignments)
        for key, entry in entries.items()
    )
    return models.RunState(manifest, reports, retired_ids)


class StateStore:
    """Open private state for independent reads or exclusive ownership."""

    def __init__(self, root: pathlib.Path) -> None:
        """Use an absolute state root outside Git checkouts.

        Raises:
            InvalidRecordError: The state root is inside a Git checkout.
        """
        self.root = pathlib.Path(os.path.abspath(root.expanduser()))
        for candidate in (self.root, *self.root.parents):
            git = candidate / ".git"
            if git.is_file() or (git / "HEAD").is_file():
                raise models.InvalidRecordError(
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
        """List candidate run directories; missing roots yield no runs.

        Returns:
            Sorted run IDs, or an empty tuple if the root cannot be read.
        """
        try:
            with self.open_root() as fd:
                return tuple(sorted(_run_ids(fd)))
        except OSError:
            return ()

    def read_run(self, run_id: str) -> models.RunState | None:
        """Read one validated image without any writer lock.

        Returns:
            The validated run or None for an invalid ID or unavailable state.
        """
        if not records.valid_id(run_id):
            return None
        try:
            with self.open_root() as root_fd, _open_run(root_fd, run_id) as fd:
                return _read_run(fd, run_id)
        except models.InvalidRecordError, OSError:
            return None

    def read_manifest(self, run_id: str) -> models.Manifest | None:
        """Read the current validated manifest or return unavailable.

        Returns:
            The run's manifest or None if the run cannot be read or validated.
        """
        run = self.read_run(run_id)
        return run.manifest if run is not None else None

    def read_manifest_checked(self, run_id: str) -> models.Manifest | None:
        """Distinguish an absent run from invalid or unreadable state.

        Returns:
            The validated manifest or None if the run directory is absent.

        Raises:
            InvalidRecordError: The run ID or stored state is invalid.
            OSError: The root or an existing run cannot be accessed.
        """
        if not records.valid_id(run_id):
            raise models.InvalidRecordError("Invalid run ID")
        with self.open_root() as root_fd:
            try:
                os.stat(run_id, dir_fd=root_fd, follow_symlinks=False)
            except FileNotFoundError:
                return None
            with _open_run(root_fd, run_id) as fd:
                return _read_run(fd, run_id).manifest

    def read_current_report(
        self, run_id: str, assignment_id: str
    ) -> models.Report | None:
        """Read the exact current attempt's report or return unavailable.

        Returns:
            The report for this assignment or None if no current match is
            available.
        """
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
            if records.valid_id(entry.name)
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


def _normalize(update: Update) -> Update:
    if isinstance(update, models.Manifest):
        value = records.parse_manifest(records.manifest_data(update))
        _encode_json(records.manifest_data(value), models.MAX_MANIFEST_BYTES)
        return value
    return records.parse_report(records.report_data(update))


class StateWriter:
    """Single owner, used serially by the orchestrator's writer service."""

    def __init__(self, root_fd: int) -> None:
        """Retain the locked descriptor owned by the store context."""
        self._root_fd: int | None = root_fd
        # Even an unsafe candidate may conceal allocated assignment IDs.
        self._known_runs = {
            name for name in os.listdir(root_fd) if records.valid_id(name)
        }
        self._uncertain: dict[str, set[Update]] = {}

    @property
    def root_fd(self) -> int:
        """Return the pinned root while this writer owns it.

        Raises:
            RuntimeError: The writer no longer owns the root.
        """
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
        self, candidate: models.RunState, previous: models.RunState | None
    ) -> None:
        new_ids = set(transitions.assignments(candidate.manifest))
        if previous is not None:
            new_ids -= transitions.assignments(previous.manifest).keys()
        if not new_ids:
            return
        for run_id in self._known_runs - {candidate.manifest.run_id}:
            with _open_run(self.root_fd, run_id) as fd:
                other = _read_run(fd, run_id)
            if new_ids & (
                transitions.assignments(other.manifest).keys()
                | other.retired_ids
            ):
                raise models.ManifestRejectedError(
                    "Assignment ID already allocated in another run"
                )

    def _manifest(self, value: models.Manifest) -> models.Manifest:
        run_id = value.run_id
        if run_id in self._known_runs:
            os.fsync(self.root_fd)
            with _open_run(self.root_fd, run_id) as fd:
                previous = _read_run(fd, run_id)
                staged = transitions.stage_manifest(previous, value)
                self._check_new_ids(staged, previous)
                try:
                    self._save(fd, previous, staged, (value,))
                except _SizeLimitError as error:
                    raise models.ManifestRejectedError(str(error)) from error
        else:
            staged = transitions.stage_manifest(None, value)
            self._check_new_ids(staged, None)
            try:
                raw = _encode_json(_state_data(staged), MAX_STATE_BYTES)
            except _SizeLimitError as error:
                raise models.ManifestRejectedError(str(error)) from error
            self._create_run(value, raw)
        return value

    def _create_run(self, value: models.Manifest, raw: bytes) -> None:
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
        previous: models.RunState,
        staged: models.RunState,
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

    def _stage_report(
        self, staged: models.RunState, report: models.Report
    ) -> models.RunState | Exception:
        try:
            self._check_pending(report)
            candidate = transitions.stage_report(staged, report)
            _encode_json(_state_data(candidate), MAX_STATE_BYTES)
        except _SizeLimitError as error:
            # An exact retry of an uncertain write must retain its intent even
            # if it no longer fits the aggregate.
            return (
                error
                if report in self._uncertain.get(report.run_id, ())
                else AggregateSizeRejectedError(str(error))
            )
        except (OSError, models.InvalidRecordError) as error:
            return error
        return candidate

    def _commit_reports(
        self,
        reports: list[tuple[int, models.Report]],
        results: list[CommitResult],
    ) -> None:
        run_id = reports[0][1].run_id
        accepted: list[tuple[int, models.Report]] = []
        try:
            with _open_run(self.root_fd, run_id) as fd:
                previous = _read_run(fd, run_id)
                staged = previous
                for index, report in reports:
                    candidate = self._stage_report(staged, report)
                    if isinstance(candidate, Exception):
                        results[index] = candidate
                        continue
                    staged = candidate
                    accepted.append((index, report))
                if accepted:
                    self._save(
                        fd, previous, staged, [report for _, report in accepted]
                    )
        except (OSError, models.InvalidRecordError) as error:
            for index, _ in reports:
                if not isinstance(results[index], Exception):
                    results[index] = error
            return
        for index, report in accepted:
            self._confirm(report)
            results[index] = report

    def _commit_manifest(self, value: models.Manifest) -> CommitResult:
        try:
            self._check_pending(value)
        except OSError as error:
            return error
        try:
            saved = self._manifest(value)
        except models.ManifestRejectedError as error:
            return (
                models.InvalidRecordError(str(error))
                if value in self._uncertain.get(value.run_id, ())
                else error
            )
        except (OSError, models.InvalidRecordError) as error:
            return error
        self._confirm(value)
        return saved

    def commit_batch(
        self, updates: Sequence[Update]
    ) -> tuple[CommitResult, ...]:
        """Commit bounded FIFO updates, with one image per independent run.

        A manifest or a subsequent update of an already staged attempt flushes
        the previous receipts first. Invalid inputs do not invalidate unrelated
        updates. A failed publication leaves all affected receipts uncertain.

        Returns:
            One receipt or exception per update, in input order.

        Raises:
            InvalidRecordError: The batch is empty or exceeds the size limit.
            RuntimeError: The writer no longer owns the root.
        """
        if self._root_fd is None:
            raise RuntimeError("Writer ownership has ended")
        if not 1 <= len(updates) <= MAX_BATCH_SIZE:
            raise models.InvalidRecordError("Invalid batch size")
        results: list[CommitResult] = list(updates)
        pending: dict[str, list[tuple[int, models.Report]]] = {}
        seen: set[tuple[str, str]] = set()
        for index, update in enumerate(updates):
            try:
                value = _normalize(update)
            except models.InvalidRecordError as error:
                results[index] = error
                continue
            if isinstance(value, models.Manifest):
                self._flush(pending, results)
                seen.clear()
                results[index] = self._commit_manifest(value)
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
        pending: dict[str, list[tuple[int, models.Report]]],
        results: list[CommitResult],
    ) -> None:
        for reports in pending.values():
            self._commit_reports(reports, results)
        pending.clear()

    def write_manifest(self, manifest: models.Manifest) -> models.Manifest:
        """Commit one manifest; raise its failure if unsuccessful.

        Returns:
            The normalized manifest confirmed by the writer.

        Raises:
            InvalidRecordError: The manifest is invalid or rejected.
            OSError: The write could not be confirmed.
            RuntimeError: The writer no longer owns the root.
        """
        result = self.commit_batch((manifest,))[0]
        if isinstance(result, Exception):
            raise result
        return cast(models.Manifest, result)

    def write_report(self, report: models.Report) -> models.Report:
        """Commit one report; raise its failure if unsuccessful.

        Returns:
            The normalized report confirmed by the writer.

        Raises:
            InvalidRecordError: The report is invalid or rejected.
            OSError: The write could not be confirmed.
            RuntimeError: The writer no longer owns the root.
        """
        result = self.commit_batch((report,))[0]
        if isinstance(result, Exception):
            raise result
        return cast(models.Report, result)

"""Read-only monitor service, independent of the terminal UI."""

from __future__ import annotations

from collections.abc import Generator, Iterable, Iterator
import dataclasses
import pathlib
import threading
import time

import watchfiles

from workflow_monitor import state
from workflow_monitor import storage

RECONCILE_SECONDS = 5.0
WATCH_TIMEOUT_MS = 500
WATCH_DEBOUNCE_MS = 50
WATCH_STEP_MS = 50


@dataclasses.dataclass(frozen=True)
class Counts:
    """Task progress totals for a run or deliverable."""

    planned: int = 0
    running: int = 0
    blocked: int = 0
    done: int = 0

    @classmethod
    def from_tasks(cls, tasks: Iterable[TaskSnapshot]) -> Counts:
        """Count each current task once according to its progress."""
        counts = dict.fromkeys(state.Progress, 0)
        for task in tasks:
            counts[task.progress] += 1
        return cls(
            planned=counts[state.Progress.PLANNED],
            running=counts[state.Progress.RUNNING],
            blocked=counts[state.Progress.BLOCKED],
            done=counts[state.Progress.DONE],
        )


@dataclasses.dataclass(frozen=True)
class TaskSnapshot:
    """Current assignment and its latest matching, available report."""

    parent_id: str
    task_id: str
    title: str
    assignment_id: str
    revision: int
    owner: str
    progress: state.Progress
    report: state.Report | None

    @classmethod
    def from_assignment(
        cls,
        parent: state.Parent,
        assignment: state.Assignment,
        report: state.Report | None,
    ) -> TaskSnapshot:
        """Build a task view, with planned as the initial progress."""
        return cls(
            parent_id=parent.parent_id,
            task_id=assignment.task_id,
            title=assignment.title,
            assignment_id=assignment.assignment_id,
            revision=assignment.revision,
            owner=assignment.owner,
            progress=report.progress if report else state.Progress.PLANNED,
            report=report,
        )


@dataclasses.dataclass(frozen=True)
class ParentSnapshot:
    """Summary of one deliverable's current child task progress."""

    parent_id: str
    title: str
    task_ids: tuple[str, ...]
    counts: Counts
    total: int
    blocked_task_ids: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class RunSnapshot:
    """Current tasks and progress counts for one run."""

    run_id: str
    revision: int
    counts: Counts
    tasks: tuple[TaskSnapshot, ...]
    parents: tuple[ParentSnapshot, ...]


@dataclasses.dataclass(frozen=True)
class Snapshot:
    """Immutable view of all current workflow runs."""

    runs: tuple[RunSnapshot, ...] = ()


@dataclasses.dataclass(frozen=True)
class Delta:
    """Changed run, task and parent summary identities with a snapshot."""

    snapshot: Snapshot
    changed_runs: tuple[str, ...]
    changed_tasks: tuple[tuple[str, str], ...]
    removed_runs: tuple[str, ...]
    changed_parents: tuple[tuple[str, str], ...] = ()

    @property
    def changed(self) -> bool:
        """Whether this update changes visible state."""
        return bool(self.changed_runs or self.removed_runs)


@dataclasses.dataclass
class _RunState:
    """Reader state, including sequence high-water marks for assignments."""

    manifest: state.Manifest
    directory: pathlib.Path
    available: bool = True
    reports: dict[str, state.Report] = dataclasses.field(default_factory=dict)
    pending_reports: set[str] = dataclasses.field(default_factory=set)
    high_water: dict[str, state.Report] = dataclasses.field(
        default_factory=dict
    )

    report_paths: dict[str, tuple[pathlib.Path, ...]] = dataclasses.field(
        init=False
    )

    def __post_init__(self) -> None:
        """Build paths for the initial manifest."""
        self._refresh_paths()

    def _refresh_paths(self) -> None:
        # Cache only immutable paths for current assignments. Reconciliation
        # must still retrieve fresh metadata for every file.
        self.report_paths = {
            key: (
                self.directory / f"{key}.json",
                self.directory / f"{storage.WATERMARK_PREFIX}{key}",
                self.directory / f"{storage.WATERMARK_REQUIRED_PREFIX}{key}",
            )
            for key in (
                task.assignment_id for _, task in self.manifest.iter_tasks()
            )
        }

    def replace_manifest(self, manifest: state.Manifest) -> None:
        """Keep sequence history only for surviving identical assignments."""
        retained = {
            (parent.parent_id, assignment)
            for parent, assignment in self.manifest.iter_tasks()
        } & {
            (parent.parent_id, assignment)
            for parent, assignment in manifest.iter_tasks()
        }
        retained_ids = {assignment.assignment_id for _, assignment in retained}
        self.reports = {
            key: value
            for key, value in self.reports.items()
            if key in retained_ids
        }
        self.high_water = {
            key: value
            for key, value in self.high_water.items()
            if key in retained_ids
        }
        self.pending_reports.intersection_update(retained_ids)
        self.manifest = manifest
        self._refresh_paths()

    def update(
        self,
        parent: state.Parent,
        assignment: state.Assignment,
        report: state.Report | None,
    ) -> None:
        """Accept only matching, monotonic records for this assignment."""
        key = assignment.assignment_id
        if report is None or not state.match_report(
            self.manifest, parent, assignment, report
        ):
            self.reports.pop(key, None)
            return
        previous = self.high_water.get(key)
        if previous is not None and report.sequence <= previous.sequence:
            if report == previous:
                self.reports[key] = report
            else:
                self.reports.pop(key, None)
            return
        self.high_water[key] = report
        self.reports[key] = report

    def snapshot(self) -> RunSnapshot:
        """Build a run snapshot and derive its counts from current tasks."""
        tasks: list[TaskSnapshot] = []
        parents: list[ParentSnapshot] = []
        for parent in self.manifest.parents:
            children = tuple(
                TaskSnapshot.from_assignment(
                    parent,
                    assignment,
                    self.reports.get(assignment.assignment_id),
                )
                for assignment in parent.tasks
            )
            tasks.extend(children)
            parents.append(
                ParentSnapshot(
                    parent_id=parent.parent_id,
                    title=parent.title,
                    task_ids=tuple(child.task_id for child in children),
                    counts=Counts.from_tasks(children),
                    total=len(children),
                    blocked_task_ids=tuple(
                        child.task_id
                        for child in children
                        if child.progress == state.Progress.BLOCKED
                    ),
                )
            )
        return RunSnapshot(
            run_id=self.manifest.run_id,
            revision=self.manifest.revision,
            counts=Counts.from_tasks(tasks),
            tasks=tuple(tasks),
            parents=tuple(parents),
        )


# The fingerprint avoids decoding unchanged records at every periodic scan.
# It is only a hint: explicit file events and overflow always reread records.
type _Fingerprint = tuple[int, int, int, int, int] | None


class Monitor:
    """Maintain snapshots and deltas from a private local state directory.

    The caller owns this service on a single background thread. Its immutable
    snapshots can safely cross thread boundaries. The reader performs no writes.
    """

    def __init__(self, root: pathlib.Path) -> None:
        """Initialize an empty reader for the configured state root."""
        self._store = storage.StateStore(root)
        self.root = self._store.root
        self._runs: dict[str, _RunState] = {}
        self._fingerprints: dict[pathlib.Path, _Fingerprint] = {}
        self._views: dict[str, RunSnapshot] = {}

    def snapshot(self) -> Snapshot:
        """Return the current immutable snapshot without accessing disk."""
        return Snapshot(tuple(self._views[key] for key in sorted(self._views)))

    def _changed(self, path: pathlib.Path, *, force: bool) -> bool:
        try:
            info = path.stat(follow_symlinks=False)
            fingerprint = (
                info.st_dev,
                info.st_ino,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )
        except OSError:
            fingerprint = None
        changed = (
            force
            or path not in self._fingerprints
            or self._fingerprints[path] != fingerprint
        )
        self._fingerprints[path] = fingerprint
        return changed

    def _refresh_manifest(self, run_id: str, *, force: bool) -> bool:
        path = self.root / run_id / state.MANIFEST_NAME
        if not self._changed(path, force=force):
            return False
        manifest = self._store.read_manifest(run_id)
        previous = self._runs.get(run_id)
        if manifest is None:
            if previous is not None:
                previous.available = False
                previous.reports.clear()
            else:
                self._remove_run(run_id)
            return True
        if previous is None:
            self._runs[run_id] = _RunState(manifest, path.parent)
            return True
        if manifest == previous.manifest:
            restored = not previous.available
            previous.available = True
            return restored
        try:
            state.check_manifest_update(previous.manifest, manifest)
        except state.InvalidRecordError:
            previous.available = False
            previous.reports.clear()
            return True
        previous_ids = {
            task.assignment_id for _, task in previous.manifest.iter_tasks()
        }
        current_ids = {task.assignment_id for _, task in manifest.iter_tasks()}
        for assignment_id in previous_ids - current_ids:
            for report_path in previous.report_paths[assignment_id]:
                self._fingerprints.pop(report_path, None)
        previous.replace_manifest(manifest)
        previous.available = True
        return True

    def _remove_run(self, run_id: str) -> None:
        self._runs.pop(run_id, None)
        parent = self.root / run_id
        for path in tuple(self._fingerprints):
            if path.parent == parent or path == parent:
                self._fingerprints.pop(path)

    def _refresh_reports(
        self,
        run_id: str,
        assignment_ids: set[str] | None = None,
        *,
        force: bool,
    ) -> None:
        run = self._runs.get(run_id)
        if run is None or not run.available:
            return
        for parent, assignment in run.manifest.iter_tasks():
            key = assignment.assignment_id
            if assignment_ids is not None and key not in assignment_ids:
                continue
            changed = False
            for path in run.report_paths[key]:
                changed |= self._changed(path, force=False)
            if force or changed or key in run.pending_reports:
                try:
                    report = self._store.read_report(run_id, key)
                except storage.ReportBusyError:
                    # Keep a previously validated view only while its files
                    # appear unchanged. Retry even if no further event arrives.
                    if changed:
                        run.update(parent, assignment, None)
                    run.pending_reports.add(key)
                    continue
                run.pending_reports.discard(key)
                run.update(parent, assignment, report)

    def _publish(self, run_ids: Iterable[str]) -> Delta:
        changed_runs = []
        changed_tasks: list[tuple[str, str]] = []
        changed_parents: list[tuple[str, str]] = []
        removed_runs = []
        for run_id in sorted(run_ids):
            old = self._views.get(run_id)
            run = self._runs.get(run_id)
            if run is None or not run.available:
                if old is not None:
                    self._views.pop(run_id)
                    removed_runs.append(run_id)
                continue
            new = run.snapshot()
            if old == new:
                continue
            self._views[run_id] = new
            changed_runs.append(run_id)
            old_tasks = (
                {task.task_id: task for task in old.tasks} if old else {}
            )
            new_tasks = {task.task_id: task for task in new.tasks}
            changed_tasks.extend(
                (run_id, task_id)
                for task_id in old_tasks.keys() | new_tasks.keys()
                if old_tasks.get(task_id) != new_tasks.get(task_id)
            )
            old_parents = (
                {parent.parent_id: parent for parent in old.parents}
                if old
                else {}
            )
            new_parents = {parent.parent_id: parent for parent in new.parents}
            changed_parents.extend(
                (run_id, parent_id)
                for parent_id in old_parents.keys() | new_parents.keys()
                if old_parents.get(parent_id) != new_parents.get(parent_id)
            )
        return Delta(
            self.snapshot(),
            tuple(changed_runs),
            tuple(sorted(changed_tasks)),
            tuple(removed_runs),
            tuple(sorted(changed_parents)),
        )

    def scan(self, *, force: bool = False) -> Delta:
        """Discover runs and reconcile matching records with disk state."""
        run_ids = set(self._store.list_runs())
        removed = self._runs.keys() - run_ids
        for run_id in removed:
            self._remove_run(run_id)
        for run_id in run_ids:
            directory_changed = self._changed(self.root / run_id, force=force)
            manifest_changed = self._refresh_manifest(
                run_id, force=force or directory_changed
            )
            self._refresh_reports(run_id, force=force or manifest_changed)
        return self._publish(run_ids | removed)

    def apply_changes(self, paths: Iterable[pathlib.Path]) -> Delta:
        """Process one coalesced burst, rereading only affected records."""
        changed_manifests: set[str] = set()
        changed_reports: dict[str, set[str]] = {}
        for path in paths:
            if not path.is_relative_to(self.root):
                continue
            parts = path.relative_to(self.root).parts
            if len(parts) == 0:
                return self.scan(force=True)
            if not state.valid_id(parts[0]):
                continue
            if (
                len(parts) == 1
                or len(parts) == 2
                and parts[1] == state.MANIFEST_NAME
            ):
                changed_manifests.add(parts[0])
            elif len(parts) == 2 and path.suffix == ".json":
                changed_reports.setdefault(parts[0], set()).add(path.stem)
            elif len(parts) == 2:
                for prefix in (
                    storage.WATERMARK_PREFIX,
                    storage.WATERMARK_REQUIRED_PREFIX,
                ):
                    if path.name.startswith(prefix):
                        changed_reports.setdefault(parts[0], set()).add(
                            path.name.removeprefix(prefix)
                        )
        run_ids = changed_manifests | changed_reports.keys()
        for run_id in run_ids:
            if (
                run_id in changed_manifests or run_id not in self._runs
            ) and self._refresh_manifest(run_id, force=True):
                self._refresh_reports(run_id, force=True)
                continue
            self._refresh_reports(
                run_id, changed_reports.get(run_id, set()), force=True
            )
        return self._publish(run_ids)

    def _retry_pending_reports(self) -> Delta:
        run_ids = set()
        for run_id, run in self._runs.items():
            if run.available and run.pending_reports:
                self._refresh_reports(run_id, run.pending_reports, force=False)
                run_ids.add(run_id)
        return self._publish(run_ids)

    def updates(
        self, *, stop: threading.Event, reconcile: threading.Event | None = None
    ) -> Generator[Delta]:
        """Watch filesystem changes, with periodic and explicit reconciliation.

        Watch failures fall back to regular scans. A caller may set reconcile to
        request a full read after a known overflow or on an explicit signal.
        """
        yield self.scan(force=True)
        while not stop.is_set():
            try:
                yield from self._watch_updates(stop=stop, reconcile=reconcile)
            except OSError, RuntimeError:
                yield self.scan(force=True)
                # A removed or inaccessible root must not busy-loop. Retry the
                # native watcher after a polling interval.
                deadline = time.monotonic() + RECONCILE_SECONDS
                while not stop.wait(WATCH_TIMEOUT_MS / 1000):
                    if reconcile is not None and reconcile.is_set():
                        reconcile.clear()
                        yield self.scan(force=True)
                    if time.monotonic() >= deadline:
                        yield self.scan()
                        break

    def _watch_updates(
        self, *, stop: threading.Event, reconcile: threading.Event | None
    ) -> Iterator[Delta]:
        deadline = time.monotonic() + RECONCILE_SECONDS
        for changes in watchfiles.watch(
            self.root,
            stop_event=stop,
            debounce=WATCH_DEBOUNCE_MS,
            step=WATCH_STEP_MS,
            rust_timeout=WATCH_TIMEOUT_MS,
            yield_on_timeout=True,
            watch_filter=None,
        ):
            if reconcile is not None and reconcile.is_set():
                reconcile.clear()
                yield self.scan(force=True)
                deadline = time.monotonic() + RECONCILE_SECONDS
            elif time.monotonic() >= deadline:
                # Process the current batch too, so any changed file sharing a
                # fingerprint with an earlier version is explicitly reread.
                yield self.apply_changes(
                    pathlib.Path(path) for _, path in changes
                )
                yield self.scan()
                deadline = time.monotonic() + RECONCILE_SECONDS
            elif changes:
                yield self.apply_changes(
                    pathlib.Path(path) for _, path in changes
                )
            if any(
                run.available and run.pending_reports
                for run in self._runs.values()
            ):
                yield self._retry_pending_reports()

"""Read-only monitor service, independent of the terminal UI."""

from __future__ import annotations

import collections
from collections.abc import Generator, Iterable, Iterator
import dataclasses
import pathlib
import threading
import time

import watchfiles

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

RECONCILE_SECONDS = 5.0
WATCH_TIMEOUT_MS = 500
WATCH_DEBOUNCE_MS = 50
WATCH_STEP_MS = 50
_ANSWERED = (
    decisions.State.APPROVED,
    decisions.State.APPROVED_BY_ORCHESTRATOR,
    decisions.State.APPROVED_EARLY,
    decisions.State.DECLINED,
)


@dataclasses.dataclass(frozen=True)
class Counts:
    """Task progress totals for a run or deliverable."""

    planned: int = 0
    running: int = 0
    blocked: int = 0
    done: int = 0
    cancelled: int = 0

    @classmethod
    def from_tasks(cls, tasks: Iterable[TaskSnapshot]) -> Counts:
        """Count each current task once.

        Returns:
            Separate totals for planned, running, blocked, done and cancelled
            tasks.
        """
        counts = collections.Counter(task.counted_as for task in tasks)
        return cls(
            planned=counts[models.Progress.PLANNED],
            running=counts[models.Progress.RUNNING],
            blocked=counts[models.Progress.BLOCKED],
            done=counts[models.Progress.DONE],
            cancelled=counts[None],
        )


@dataclasses.dataclass(frozen=True)
class TaskSnapshot:
    """Current assignment, its latest report and what the session saved.

    A run that uses no kinds, dependencies or saved steps has no states.
    """

    parent_id: str
    task_id: str
    title: str
    assignment_id: str
    revision: int
    owner: str
    progress: models.Progress
    report: models.Report | None
    kind: models.Kind
    state: decisions.State | None = None
    depends_on: tuple[str, ...] = ()
    decision: models.Decision | None = None

    @property
    def counted_as(self) -> models.Progress | None:
        """The total that the task counts in, or None if it is cancelled.

        An approval has no worker, so its answer decides its total.
        """
        if self.state is decisions.State.CANCELLED:
            return None
        if self.kind is not models.Kind.APPROVAL:
            return self.progress
        if self.state is decisions.State.WAITING:
            return models.Progress.BLOCKED
        if self.state in _ANSWERED:
            return models.Progress.DONE
        return models.Progress.PLANNED

    @classmethod
    def from_assignment(
        cls,
        parent: models.Parent,
        assignment: models.Assignment,
        report: models.Report | None,
    ) -> TaskSnapshot:
        """Build a task view, with planned as the initial progress.

        Returns:
            A snapshot of the assignment with its report and current progress.
        """
        return cls(
            parent_id=parent.parent_id,
            task_id=assignment.task_id,
            title=assignment.title,
            assignment_id=assignment.assignment_id,
            revision=assignment.revision,
            owner=assignment.owner,
            progress=report.progress if report else models.Progress.PLANNED,
            report=report,
            kind=assignment.kind,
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

    manifest: models.Manifest
    available: bool = True
    reports: dict[str, models.Report] = dataclasses.field(default_factory=dict)
    high_water: dict[str, models.Report] = dataclasses.field(
        default_factory=dict
    )

    def replace_manifest(self, manifest: models.Manifest) -> None:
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
        self.manifest = manifest

    def update(
        self,
        parent: models.Parent,
        assignment: models.Assignment,
        report: models.Report | None,
    ) -> None:
        """Accept only matching, monotonic records for this assignment."""
        key = assignment.assignment_id
        if report is None or not transitions.match_report(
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
        """Build a run snapshot and derive its counts from current tasks.

        Returns:
            The run revision, tasks and parent summaries in manifest order, with
            totals by progress.
        """
        states = (
            decisions.states(
                models.RunState(self.manifest, tuple(self.reports.values()))
            )
            if self.manifest.uses_states
            else {}
        )
        dependencies = dict(self.manifest.dependencies)
        saved_steps = dict(self.manifest.decisions)
        tasks: list[TaskSnapshot] = []
        parents: list[ParentSnapshot] = []
        for parent in self.manifest.parents:
            children = tuple(
                dataclasses.replace(
                    TaskSnapshot.from_assignment(
                        parent,
                        assignment,
                        self.reports.get(assignment.assignment_id),
                    ),
                    state=states.get(assignment.task_id),
                    depends_on=dependencies.get(assignment.task_id, ()),
                    decision=saved_steps.get(assignment.task_id),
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
                        if child.counted_as == models.Progress.BLOCKED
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
type _Fingerprint = (
    tuple[tuple[int, int, int, int, int], tuple[int, int, int, int, int]] | None
)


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
            directory = path.parent.stat(follow_symlinks=False)
            info = path.stat(follow_symlinks=False)
            # Reading also requires a private, owned run directory. Its
            # metadata can change independently of the state file.
            fingerprint = (
                (
                    directory.st_dev,
                    directory.st_ino,
                    directory.st_uid,
                    directory.st_mode,
                    directory.st_ctime_ns,
                ),
                (
                    info.st_dev,
                    info.st_ino,
                    info.st_size,
                    info.st_mtime_ns,
                    info.st_ctime_ns,
                ),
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

    def _refresh_run(self, run_id: str, *, force: bool) -> None:
        path = self.root / run_id / models.STATE_NAME
        if not self._changed(path, force=force):
            return
        current = self._store.read_run(run_id)
        previous = self._runs.get(run_id)
        if current is None:
            # A failed read may recover without any fingerprint change.
            # Retry on the next reconciliation while retaining high-water marks.
            self._fingerprints.pop(path, None)
            if previous is not None:
                previous.available = False
                previous.reports.clear()
            return
        manifest = current.manifest
        if previous is None:
            previous = self._runs[run_id] = _RunState(manifest)
        elif manifest != previous.manifest:
            try:
                transitions.check_manifest_update(previous.manifest, manifest)
            except models.InvalidRecordError:
                previous.available = False
                previous.reports.clear()
                return
            previous.replace_manifest(manifest)
        previous.available = True
        reports = {report.assignment_id: report for report in current.reports}
        for parent, assignment in manifest.iter_tasks():
            previous.update(
                parent, assignment, reports.get(assignment.assignment_id)
            )

    def _remove_run(self, run_id: str) -> None:
        self._runs.pop(run_id, None)
        self._fingerprints.pop(self.root / run_id / models.STATE_NAME, None)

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
        """Discover runs and reconcile matching records with disk state.

        Returns:
            The updated snapshot and the changes since the last publication,
            including removed runs.
        """
        run_ids = set(self._store.list_runs())
        known_runs = set(self._runs) | {
            path.parent.name for path in self._fingerprints
        }
        removed = known_runs - run_ids
        for run_id in removed:
            self._remove_run(run_id)
        for run_id in run_ids:
            self._refresh_run(run_id, force=force)
        return self._publish(run_ids | removed)

    def apply_changes(self, paths: Iterable[pathlib.Path]) -> Delta:
        """Process coalesced replacements, refreshing each affected run once.

        Returns:
            The updated snapshot and the runs, tasks and parents affected by the
            refresh.
        """
        run_ids: set[str] = set()
        for path in paths:
            if not path.is_relative_to(self.root):
                continue
            parts = path.relative_to(self.root).parts
            if not parts:
                return self.scan(force=True)
            if records.valid_id(parts[0]) and (
                len(parts) == 1 or parts[1:] == (models.STATE_NAME,)
            ):
                run_ids.add(parts[0])
        for run_id in run_ids:
            self._refresh_run(run_id, force=True)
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

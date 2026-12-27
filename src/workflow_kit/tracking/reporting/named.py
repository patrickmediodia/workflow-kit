"""Find saved runs and tasks by name and build their next updates.

Nothing here sends an update. Each builder returns a validated record with its
IDs, revision, sequence number and time filled in.
"""

from collections.abc import Callable, Iterable
import dataclasses
import datetime
import time
import uuid

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_RUNNING = (
    models.Event.PROGRESS,
    models.Event.BLOCK,
    models.Event.HANDOFF,
    models.Event.EARLY_EXIT,
)
_ALLOWED = {
    models.Progress.PLANNED: (models.Event.START,),
    models.Progress.RUNNING: _RUNNING,
    models.Progress.BLOCKED: (*_RUNNING, models.Event.RESUME),
    models.Progress.DONE: (),
}


@dataclasses.dataclass(frozen=True)
class NewTask:
    """What the caller says about a task that is not saved yet."""

    task_id: str
    title: str
    owner: str
    parent_id: str
    parent_title: str | None = None


@dataclasses.dataclass(frozen=True, kw_only=True)
class Facts:
    """What the caller says about an event."""

    summary: str = ""
    details: str = ""
    evidence: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    outcome: models.Handoff | None = None


@dataclasses.dataclass(frozen=True)
class Task:
    """A saved task with its parent and the latest report of its attempt."""

    run_id: str
    parent: models.Parent
    assignment: models.Assignment
    report: models.Report | None

    @property
    def progress(self) -> models.Progress:
        """Return the progress of the attempt."""
        return self.report.progress if self.report else models.Progress.PLANNED

    def __str__(self) -> str:
        """Return the names, title, owner and attempt, to check the task."""
        task = self.assignment
        return (
            f'{self.run_id} / {task.task_id} "{task.title}" ({task.owner}), '
            f"attempt {task.revision}"
        )


def read_run(store: storage.StateStore, run_id: str) -> models.RunState | None:
    """Read a saved run, telling an absent run from one that cannot be read.

    Returns:
        The saved run, or None if there is no run of that name.

    Raises:
        InvalidRecordError: The run or the state folder cannot be read.
    """
    reason = "the read kept failing"
    # A read that overlaps a save can fail, so a failed read is repeated.
    for _ in range(20):
        if (run := store.read_run(run_id)) is not None:
            return run
        try:
            if store.read_manifest_checked(run_id) is None:
                return None
        except (OSError, models.InvalidRecordError) as error:
            reason = str(error)
        time.sleep(0.05)
    raise models.InvalidRecordError(
        f"Cannot read run {run_id} in {store.root}: {reason}. Check that the "
        "writer runs on this state folder, then run the command again."
    )


def _known(names: Iterable[str]) -> str:
    return ", ".join(names) or "none"


def saved_run(store: storage.StateStore, run_id: str) -> models.RunState:
    """Read a run that must exist.

    Returns:
        The saved run.

    Raises:
        InvalidRecordError: The run is unknown or cannot be read.
    """
    run = read_run(store, run_id)
    if run is None:
        raise models.InvalidRecordError(
            f"Unknown run '{run_id}'. Known: {_known(store.list_runs())}. "
            "To start a new run, use create."
        )
    return run


def tasks(run: models.RunState) -> dict[str, Task]:
    """Return a run's tasks by name, in their saved order."""
    reports = {report.assignment_id: report for report in run.reports}
    return {
        task.task_id: Task(
            run.manifest.run_id, parent, task, reports.get(task.assignment_id)
        )
        for parent, task in run.manifest.iter_tasks()
    }


def find(run: models.RunState, task_id: str) -> Task:
    """Look up a task that must exist.

    Returns:
        The saved task.

    Raises:
        InvalidRecordError: The run has no task of that name.
    """
    saved = tasks(run)
    if task_id not in saved:
        raise models.InvalidRecordError(
            f"Unknown task '{task_id}' in run {run.manifest.run_id}. "
            f"Known: {_known(saved)}. To add it, use add."
        )
    return saved[task_id]


def _checked[Record](
    parse: Callable[[object], Record], data: dict[str, object]
) -> Record:
    # The writer saves the parsed form, so the confirmation must match it.
    try:
        return parse(data)
    except models.InvalidRecordError as error:
        raise models.InvalidRecordError(
            f"Nothing was saved: {error}. Correct the values and try again."
        ) from error


def _manifest(
    run_id: str, revision: int, parents: Iterable[models.Parent]
) -> models.Manifest:
    manifest = models.Manifest(run_id, revision, tuple(parents))
    return _checked(records.parse_manifest, records.manifest_data(manifest))


def _replace_parent(
    manifest: models.Manifest, parent: models.Parent
) -> models.Manifest:
    parents = {saved.parent_id: saved for saved in manifest.parents}
    parents[parent.parent_id] = parent
    return _manifest(manifest.run_id, manifest.revision + 1, parents.values())


def _assignment(new: NewTask) -> models.Assignment:
    return models.Assignment(
        new.task_id, new.title, str(uuid.uuid4()), 1, new.owner
    )


def new_run(
    store: storage.StateStore, run_id: str, new: NewTask
) -> models.Manifest:
    """Build the first task list of a run.

    Returns:
        A manifest with one parent and one task.

    Raises:
        InvalidRecordError: The run exists or cannot be read, or a value is
            invalid.
    """
    if (run := read_run(store, run_id)) is not None:
        raise models.InvalidRecordError(
            f"Run {run_id} exists, with tasks: {_known(tasks(run))}. To add a "
            "task to it, use add."
        )
    parent = models.Parent(
        new.parent_id, new.parent_title or "", (_assignment(new),)
    )
    return _manifest(run_id, 1, (parent,))


def _parent_for(run: models.RunState, new: NewTask) -> models.Parent:
    parents = {parent.parent_id: parent for parent in run.manifest.parents}
    parent = parents.get(new.parent_id)
    if parent is None:
        if new.parent_title is None:
            raise models.InvalidRecordError(
                f"Unknown parent '{new.parent_id}' in run "
                f"{run.manifest.run_id}. Known: {_known(parents)}. For a new "
                "parent, also give --parent-title."
            )
        return models.Parent(new.parent_id, new.parent_title, ())
    if new.parent_title not in (None, parent.title):
        raise models.InvalidRecordError(
            f'Parent {new.parent_id} is titled "{parent.title}". Leave out '
            "--parent-title, or give a new parent another name."
        )
    return parent


def added_task(run: models.RunState, new: NewTask) -> models.Manifest:
    """Build the task list with one more task, at the end of its parent.

    Returns:
        The next manifest of the run.

    Raises:
        InvalidRecordError: The task exists, the parent does not fit, or a
            value is invalid.
    """
    if (saved := tasks(run).get(new.task_id)) is not None:
        raise models.InvalidRecordError(
            f"Task exists: {saved}. Use record or retry for it, or add the new "
            "task under another name."
        )
    parent = _parent_for(run, new)
    return _replace_parent(
        run.manifest,
        dataclasses.replace(parent, tasks=(*parent.tasks, _assignment(new))),
    )


def next_attempt(
    run: models.RunState, task_id: str, owner: str | None
) -> models.Manifest:
    """Build the task list that gives a task a new attempt.

    Returns:
        The next manifest of the run.

    Raises:
        InvalidRecordError: The task is unknown, or its attempt has not ended
            and it is not a planned task that gets a new owner.
    """
    task = find(run, task_id)
    old = task.assignment
    if task.report is None:
        allowed = owner not in (None, old.owner)
        hint = "To name a new owner before it starts, give --owner."
    else:
        allowed = (
            task.progress is models.Progress.DONE
            or task.report.event
            in (
                models.Event.HANDOFF,
                models.Event.EARLY_EXIT,
            )
        )
        hint = "Record its handoff or early-exit first."
    if not allowed:
        raise models.InvalidRecordError(
            f"No new attempt for {task}: it is {task.progress}. {hint}"
        )
    new = dataclasses.replace(
        old,
        assignment_id=str(uuid.uuid4()),
        revision=old.revision + 1,
        owner=old.owner if owner is None else owner,
    )
    changed = tuple(new if item == old else item for item in task.parent.tasks)
    return _replace_parent(
        run.manifest, dataclasses.replace(task.parent, tasks=changed)
    )


def _progress_after(
    task: Task, event: models.Event, outcome: models.Handoff | None
) -> models.Progress:
    if event in (models.Event.START, models.Event.RESUME):
        return models.Progress.RUNNING
    if event is models.Event.PROGRESS:
        return task.progress
    if outcome is models.Handoff.COMPLETED:
        return models.Progress.DONE
    return models.Progress.BLOCKED


def next_report(
    run: models.RunState, task_id: str, event: models.Event, facts: Facts
) -> models.Report:
    """Build the report of an event that happens to a task now.

    Returns:
        The next report of the task's attempt.

    Raises:
        InvalidRecordError: The task is unknown, its progress does not allow
            the event, or a value is missing, invalid or too large.
    """
    task = find(run, task_id)
    allowed = _ALLOWED[task.progress]
    if event not in allowed:
        hint = f"It takes: {', '.join(allowed)}."
        if not allowed:
            hint = "It takes no event. To reopen it, use retry."
        raise models.InvalidRecordError(
            f"Cannot record {event} for {task}: it is {task.progress}. {hint}"
        )
    if (event is models.Event.HANDOFF) != (facts.outcome is not None):
        raise models.InvalidRecordError(
            "A handoff needs an outcome, and no other event takes one."
        )
    blockers = facts.blockers
    # A progress report replaces the last one, so it repeats open blockers.
    if (
        event is models.Event.PROGRESS
        and task.progress is models.Progress.BLOCKED
        and task.report is not None
    ):
        blockers = tuple(dict.fromkeys((*task.report.blockers, *blockers)))
    report = models.Report(
        run_id=run.manifest.run_id,
        parent_id=task.parent.parent_id,
        task_id=task_id,
        assignment_id=task.assignment.assignment_id,
        revision=task.assignment.revision,
        sequence=task.report.sequence + 1 if task.report else 1,
        progress=_progress_after(task, event, facts.outcome),
        event=event,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=facts.evidence,
        summary=facts.summary,
        details=facts.details,
        blockers=blockers,
        handoff=facts.outcome,
    )
    return _checked(records.parse_report, records.report_data(report))


def compare(
    run: models.RunState | None, update: storage.Update
) -> tuple[bool, bool]:
    """Compare a saved run with an update.

    Returns:
        Whether the run holds the update or one saved after it, and whether
        something else now stands where the update would be saved.
    """
    if run is None:
        return False, False
    if isinstance(update, models.Manifest):
        same = run.manifest == update
        saved, number = run.manifest.revision, update.revision
    else:
        report = next(
            (
                report
                for report in run.reports
                if report.assignment_id == update.assignment_id
            ),
            None,
        )
        same = report == update
        saved, number = report.sequence if report else 0, update.sequence
        if update.assignment_id in run.retired_ids:
            saved = models.MAX_NUMBER
    return same or saved > number, not same and saved >= number

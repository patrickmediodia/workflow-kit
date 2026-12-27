"""Look up saved runs and tasks by name and build their next updates."""

from collections.abc import Iterable
import dataclasses
import datetime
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
_AFTER: dict[models.Event | models.Handoff, models.Progress] = {
    models.Event.START: models.Progress.RUNNING,
    models.Event.RESUME: models.Progress.RUNNING,
    models.Event.BLOCK: models.Progress.BLOCKED,
    models.Event.EARLY_EXIT: models.Progress.BLOCKED,
    **dict.fromkeys(models.Handoff, models.Progress.BLOCKED),
    models.Handoff.COMPLETED: models.Progress.DONE,
}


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
    """A saved task with the latest report of its attempt."""

    run_id: str
    parent: models.Parent
    assignment: models.Assignment
    report: models.Report | None

    @property
    def progress(self) -> models.Progress:
        """Return the progress of the attempt."""
        return self.report.progress if self.report else models.Progress.PLANNED

    def __str__(self) -> str:
        """Return what tells the caller whether this is the intended task."""
        task = self.assignment
        return (
            f'{self.run_id} / {task.task_id} "{task.title}" ({task.owner}), '
            f"attempt {task.revision}"
        )


def saved_run(store: storage.StateStore, run_id: str) -> models.RunState:
    """Return a saved run that must exist.

    Raises:
        InvalidRecordError: The run is unknown or cannot be read.
    """
    if run := store.read_run(run_id):
        return run
    # An unreadable run must not be called unknown.
    try:
        saved = store.read_manifest_checked(run_id)
    except (OSError, models.InvalidRecordError) as error:
        raise models.InvalidRecordError(
            f"Cannot read run {run_id}: {error}. Check --root, and that the "
            "writer runs on that folder."
        ) from error
    if saved is None:
        raise models.InvalidRecordError(
            f"Unknown run '{run_id}'. Known: "
            f"{', '.join(store.list_runs()) or 'none'}. To start a new run, "
            "use create."
        )
    raise models.InvalidRecordError(
        f"Run {run_id} changed while being read. Run the command again."
    )


def find(run: models.RunState, task_id: str) -> Task:
    """Return a task that must exist.

    Raises:
        InvalidRecordError: The run has no task of that name.
    """
    reports = {report.assignment_id: report for report in run.reports}
    for parent, task in run.manifest.iter_tasks():
        if task.task_id == task_id:
            report = reports.get(task.assignment_id)
            return Task(run.manifest.run_id, parent, task, report)
    known = ", ".join(task.task_id for _, task in run.manifest.iter_tasks())
    raise models.InvalidRecordError(
        f"Unknown task '{task_id}' in run {run.manifest.run_id}. "
        f"Known: {known}. To add it, use add."
    )


def _manifest(
    run_id: str, revision: int, parents: Iterable[models.Parent]
) -> models.Manifest:
    # The writer confirms the parsed form, so send exactly that.
    manifest = models.Manifest(run_id, revision, tuple(parents))
    return records.parse_manifest(records.manifest_data(manifest))


def _revised(run: models.RunState, parent: models.Parent) -> models.Manifest:
    old = run.manifest
    parents = {saved.parent_id: saved for saved in old.parents}
    parents[parent.parent_id] = parent
    return _manifest(old.run_id, old.revision + 1, parents.values())


def new_task(
    parent_id: str,
    parent_title: str | None,
    task_id: str,
    title: str,
    owner: str,
) -> models.Parent:
    """Return a new task, alone in its parent. A new parent needs a title."""
    task = models.Assignment(task_id, title, str(uuid.uuid4()), 1, owner)
    return models.Parent(parent_id, parent_title or "", (task,))


def new_run(
    store: storage.StateStore, run_id: str, parent: models.Parent
) -> models.Manifest:
    """Return the first task list of a run.

    Raises:
        InvalidRecordError: The run exists or a value is invalid.
    """
    if run_id in store.list_runs():
        raise models.InvalidRecordError(f"Run {run_id} exists. Use add.")
    return _manifest(run_id, 1, (parent,))


def added_task(run: models.RunState, new: models.Parent) -> models.Manifest:
    """Return the task list with one more task, at the end of its parent.

    Raises:
        InvalidRecordError: The task, parent or a value does not fit.
    """
    task_id = new.tasks[0].task_id
    if any(task.task_id == task_id for _, task in run.manifest.iter_tasks()):
        raise models.InvalidRecordError(
            f"Task exists: {find(run, task_id)}. Run show, or use another name."
        )
    parents = {parent.parent_id: parent for parent in run.manifest.parents}
    old = parents.get(new.parent_id)
    if old is None and not new.title:
        raise models.InvalidRecordError(
            f"Unknown parent '{new.parent_id}' in run {run.manifest.run_id}. "
            f"Known: {', '.join(parents)}. For a new parent, also give "
            "--parent-title."
        )
    if old and new.title not in ("", old.title):
        raise models.InvalidRecordError(
            f'Parent {old.parent_id} is titled "{old.title}". Leave out '
            "--parent-title, or use another --parent."
        )
    if old:
        new = dataclasses.replace(
            new, title=old.title, tasks=old.tasks + new.tasks
        )
    return _revised(run, new)


def next_attempt(
    run: models.RunState, task_id: str, owner: str | None
) -> tuple[models.Manifest, int]:
    """Return the task list for a new attempt, and the old one's last sequence.

    Raises:
        InvalidRecordError: The task is unknown or cannot get an attempt.
    """
    task = find(run, task_id)
    old = task.assignment
    if task.report is None:
        allowed = owner not in (None, old.owner)
    else:
        allowed = task.progress is models.Progress.DONE or (
            task.report.event in (models.Event.HANDOFF, models.Event.EARLY_EXIT)
        )
    if not allowed:
        raise models.InvalidRecordError(
            f"No new attempt for {task}: it is {task.progress}. Record its "
            "handoff or early-exit first. Before a task starts, retry only "
            "changes its --owner."
        )
    new = dataclasses.replace(
        old,
        assignment_id=str(uuid.uuid4()),
        revision=old.revision + 1,
        owner=old.owner if owner is None else owner,
    )
    changed = tuple(new if item == old else item for item in task.parent.tasks)
    last = task.report.sequence if task.report else 0
    return _revised(run, dataclasses.replace(task.parent, tasks=changed)), last


def drops(store: storage.StateStore, new: storage.Update, last: int) -> bool:
    """Return whether saving new drops a report saved after sequence last."""
    if not isinstance(new, models.Manifest):
        return False
    kept = {task.assignment_id for _, task in new.iter_tasks()}
    return any(
        report.assignment_id not in kept and report.sequence > last
        for report in saved_run(store, new.run_id).reports
    )


def next_report(
    run: models.RunState, task_id: str, event: models.Event, facts: Facts
) -> models.Report:
    """Return the report of an event that happens to a task now.

    Raises:
        InvalidRecordError: The task, event or a value is not allowed.
    """
    task = find(run, task_id)
    allowed = _ALLOWED[task.progress]
    if event not in allowed:
        takes = ", ".join(allowed) or "no event, and retry reopens it"
        raise models.InvalidRecordError(
            f"Cannot record {event} for {task}: it is {task.progress} and "
            f"takes {takes}."
        )
    if bool(facts.outcome) != (event is models.Event.HANDOFF):
        raise models.InvalidRecordError(
            "Give --outcome for a handoff. Leave out --outcome otherwise."
        )
    progress = _AFTER.get(facts.outcome or event, task.progress)
    blockers = facts.blockers
    # A progress report replaces the last one, so it repeats open blockers.
    if (
        event is models.Event.PROGRESS
        and task.progress is models.Progress.BLOCKED
        and task.report
    ):
        blockers = tuple(dict.fromkeys((*task.report.blockers, *blockers)))
    report = models.Report(
        run_id=task.run_id,
        parent_id=task.parent.parent_id,
        task_id=task_id,
        assignment_id=task.assignment.assignment_id,
        revision=task.assignment.revision,
        sequence=task.report.sequence + 1 if task.report else 1,
        progress=progress,
        event=event,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=facts.evidence,
        summary=facts.summary,
        details=facts.details,
        blockers=blockers,
        handoff=facts.outcome,
    )
    return records.parse_report(records.report_data(report))

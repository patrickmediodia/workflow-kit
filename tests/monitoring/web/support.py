"""Made-up runs and their real export."""

from collections.abc import Sequence
import dataclasses
import datetime
import pathlib
import uuid

from workflow_kit.monitoring import cli
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


@dataclasses.dataclass(frozen=True)
class Task:
    """A made-up task, with its report if it has an event."""

    title: str
    event: models.Event | None = None
    handoff: models.Handoff | None = None
    minutes_ago: int = 5
    summary: str = ""
    blockers: tuple[str, ...] = ()


def _report(
    manifest: models.Manifest,
    number: int,
    task: Task,
    now: datetime.datetime,
) -> models.Report | None:
    if task.event is None:
        return None
    assignment = manifest.parents[0].tasks[number]
    outcome = task.handoff or task.event
    return models.Report(
        run_id=manifest.run_id,
        parent_id="work",
        task_id=assignment.task_id,
        assignment_id=assignment.assignment_id,
        revision=1,
        sequence=1,
        progress=models.PROGRESS_AFTER[outcome],
        event=task.event,
        updated_at=(
            now - datetime.timedelta(minutes=task.minutes_ago)
        ).isoformat(),
        evidence=("made up",),
        summary=task.summary,
        blockers=task.blockers,
        handoff=task.handoff,
    )


def _stable_id(title: str) -> str:
    return f"task-{uuid.uuid5(uuid.NAMESPACE_URL, title).hex}"


def save_run(
    root: pathlib.Path, run_id: str, title: str, tasks: Sequence[Task]
) -> None:
    """Save one made-up run, reported relative to the present."""
    assignments = tuple(
        models.Assignment(
            _stable_id(task.title), task.title, str(uuid.uuid4()), 1, "worker"
        )
        for task in tasks
    )
    manifest = models.Manifest(
        run_id, 1, (models.Parent("work", title, assignments),)
    )
    now = datetime.datetime.now(datetime.UTC)
    with storage.StateStore(root).writer() as writer:
        writer.write_manifest(manifest)
        for number, task in enumerate(tasks):
            if report := _report(manifest, number, task, now):
                writer.write_report(report)


def export(root: pathlib.Path, folder: pathlib.Path, *runs: str) -> None:
    """Export with the real command."""
    arguments = ["--root", str(root), "--export", str(folder)]
    for run in runs:
        arguments += ["--run", run]
    cli.main(arguments)

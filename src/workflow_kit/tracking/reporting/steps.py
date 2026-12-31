"""Build the task list that saves a step or dependencies of a named task.

Nothing here checks whether the step is allowed: the rules of the state
package do.
"""

from collections.abc import Sequence
import dataclasses
import datetime

from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models


@dataclasses.dataclass(frozen=True, kw_only=True)
class Said:
    """What the caller says about a step."""

    covers: str | None = None
    record: str | None = None
    note: str | None = None
    update: int | None = None
    verdict: models.Verdict | None = None
    by: models.Approver | None = None
    declined: bool = False
    early: bool = False


def _saved(run: models.RunState, task_id: str) -> models.Decision | None:
    return dict(run.manifest.decisions).get(task_id)


def _revised(
    run: models.RunState, task_id: str, step: models.Decision | None
) -> models.Manifest:
    saved_steps = dict(run.manifest.decisions)
    saved_steps.pop(task_id, None)
    if step is not None:
        saved_steps[task_id] = step
    return dataclasses.replace(
        run.manifest,
        revision=run.manifest.revision + 1,
        decisions=tuple(sorted(saved_steps.items())),
    )


def _step(
    run: models.RunState,
    task_id: str,
    result: models.Result,
    said: Said,
) -> models.Manifest:
    cancelled = result is models.Result.CANCELLED
    step = models.Decision(
        result=result,
        assignment_id=named.find(run, task_id).assignment.assignment_id,
        decided_at=datetime.datetime.now(datetime.UTC).isoformat(),
        relied_on=() if cancelled else decisions.relied_on(run, task_id),
        sequence=said.update,
        covers=said.covers,
        verdict=said.verdict,
        by=said.by,
        record=said.record,
        note=said.note,
    )
    return _revised(run, task_id, step)


def accept(run: models.RunState, task_id: str, said: Said) -> models.Manifest:
    """Return the task list that accepts a result."""
    return _step(run, task_id, models.Result.ACCEPTED, said)


def request(run: models.RunState, task_id: str, said: Said) -> models.Manifest:
    """Return the task list that asks for approval."""
    result = (
        models.Result.REQUESTED_EARLY if said.early else models.Result.REQUESTED
    )
    return _step(run, task_id, result, said)


def answer(run: models.RunState, task_id: str, said: Said) -> models.Manifest:
    """Return the task list that saves an answer to a request.

    The answer to a pending request covers what the request covers, unless the
    caller says more.
    """
    old = _saved(run, task_id)
    asked = (models.Result.REQUESTED, models.Result.REQUESTED_EARLY)
    if said.covers is None and old is not None and old.result in asked:
        said = dataclasses.replace(said, covers=old.covers)
    result = models.Result.APPROVED
    if said.declined:
        result = models.Result.DECLINED
    elif old is not None and old.result is models.Result.REQUESTED_EARLY:
        result = models.Result.APPROVED_EARLY
    return _step(run, task_id, result, said)


def cancel(run: models.RunState, task_id: str, said: Said) -> models.Manifest:
    """Return the task list that cancels a task."""
    return _step(run, task_id, models.Result.CANCELLED, said)


def withdraw(run: models.RunState, task_id: str) -> models.Manifest:
    """Return the task list without the task's saved step.

    Raises:
        InvalidRecordError: The task is unknown or has no saved step.
    """
    task = named.find(run, task_id)
    if _saved(run, task_id) is None:
        raise models.InvalidRecordError(
            f"Nothing to withdraw: {task} has no saved step. Run show."
        )
    return _revised(run, task_id, None)


def set_dependencies(
    run: models.RunState, task_id: str, depends_on: Sequence[str]
) -> models.Manifest:
    """Return the task list with the full new dependencies of a task."""
    named.find(run, task_id)
    dependencies = dict(run.manifest.dependencies)
    dependencies.pop(task_id, None)
    if depends_on:
        dependencies[task_id] = tuple(depends_on)
    return dataclasses.replace(
        run.manifest,
        revision=run.manifest.revision + 1,
        dependencies=tuple(sorted(dependencies.items())),
    )

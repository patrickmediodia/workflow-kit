"""The rules of saved steps: what is allowed, and each task's state."""

from collections.abc import Callable
import dataclasses
import enum
import graphlib

from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_EARLY = (models.Result.REQUESTED_EARLY, models.Result.APPROVED_EARLY)
# These say no, so no later change makes them doubtful.
_LASTING = (models.Result.DECLINED, models.Result.CANCELLED)


class State(enum.StrEnum):
    """What a task shows: saved, worked out or its worker's progress."""

    PLANNED = "planned"
    READY = "ready"
    RUNNING = "running"
    BLOCKED = "blocked"
    DONE = "done"
    ACCEPTED = "accepted"
    CHANGES_REQUESTED = "changes requested"
    REVIEW_BLOCKED = "review blocked"
    REVIEW_PENDING = "review pending"
    WAITING = "waiting for approval"
    APPROVED = "approved"
    APPROVED_BY_ORCHESTRATOR = "approved by the orchestrator"
    APPROVED_EARLY = "approved early"
    DECLINED = "declined"
    OUT_OF_DATE = "out of date"
    CANCELLED = "cancelled"


_REVIEW_STATES = {
    models.Verdict.APPROVED: State.ACCEPTED,
    models.Verdict.CHANGES_REQUESTED: State.CHANGES_REQUESTED,
    models.Verdict.BLOCKED: State.REVIEW_BLOCKED,
    models.Verdict.PENDING: State.REVIEW_PENDING,
}
_RESULT_STATES = {
    models.Result.REQUESTED: State.WAITING,
    models.Result.REQUESTED_EARLY: State.WAITING,
    models.Result.APPROVED: State.APPROVED,
    models.Result.APPROVED_EARLY: State.APPROVED_EARLY,
    models.Result.DECLINED: State.DECLINED,
    models.Result.CANCELLED: State.CANCELLED,
}


def words(state: State) -> str:
    """Name a state, saying that an approval is only what was recorded.

    Returns:
        The words to show for the state.
    """
    approved = (
        State.APPROVED,
        State.APPROVED_BY_ORCHESTRATOR,
        State.APPROVED_EARLY,
    )
    return f"{state} (as recorded)" if state in approved else state


def _reports(run: models.RunState) -> dict[str, models.Report]:
    return {report.assignment_id: report for report in run.reports}


def _lets_work_go_ahead(kind: models.Kind, saved: models.Decision) -> bool:
    if kind is models.Kind.APPROVAL:
        return saved.result is models.Result.APPROVED
    return saved.result is models.Result.ACCEPTED and (
        kind is models.Kind.WORK or saved.verdict is models.Verdict.APPROVED
    )


def _is_out_of_date(
    saved: models.Decision,
    depends_on: tuple[str, ...],
    counting: dict[str, models.Decision],
    report: models.Report | None,
) -> bool:
    if saved.result in _LASTING:
        return False
    if saved.result is models.Result.ACCEPTED and (
        report is None or report.sequence != saved.sequence
    ):
        return True
    relied = dict(saved.relied_on)
    if saved.result not in _EARLY and set(depends_on) - relied.keys():
        return True
    return any(
        task_id not in depends_on
        or task_id not in counting
        or records.decision_digest(counting[task_id]) != digest
        for task_id, digest in relied.items()
    )


def _evaluate(
    run: models.RunState,
) -> tuple[dict[str, models.Decision], frozenset[str]]:
    """Find the steps that let later work go ahead, and those out of date.

    Returns:
        The counting step of each task that has one, and the out-of-date tasks.
    """
    tasks = {task.task_id: task for _, task in run.manifest.iter_tasks()}
    dependencies = dict(run.manifest.dependencies)
    saved_steps = dict(run.manifest.decisions)
    reports = _reports(run)
    counting: dict[str, models.Decision] = {}
    old: set[str] = set()
    graph = {task_id: dependencies.get(task_id, ()) for task_id in tasks}
    for task_id in graphlib.TopologicalSorter(graph).static_order():
        if (saved := saved_steps.get(task_id)) is None:
            continue
        task = tasks[task_id]
        report = reports.get(task.assignment_id)
        if _is_out_of_date(saved, graph[task_id], counting, report):
            old.add(task_id)
        elif _lets_work_go_ahead(task.kind, saved):
            counting[task_id] = saved
    return counting, frozenset(old)


def _state(
    task: models.Assignment,
    saved: models.Decision | None,
    report: models.Report | None,
    ready: bool,
) -> State:
    if saved is None:
        if report is not None:
            return State(report.progress.value)
        return State.READY if ready else State.PLANNED
    if saved.result is models.Result.ACCEPTED:
        if task.kind is models.Kind.REVIEW and saved.verdict is not None:
            return _REVIEW_STATES[saved.verdict]
        return State.ACCEPTED
    if saved.by is models.Approver.ORCHESTRATOR:
        return State.APPROVED_BY_ORCHESTRATOR
    return _RESULT_STATES[saved.result]


def states(run: models.RunState) -> dict[str, State]:
    """Work out the state of every task.

    Returns:
        The state of each task ID, in the order of the task list.
    """
    counting, old = _evaluate(run)
    dependencies = dict(run.manifest.dependencies)
    saved_steps = dict(run.manifest.decisions)
    reports = _reports(run)
    result = {}
    for _, task in run.manifest.iter_tasks():
        needed = dependencies.get(task.task_id, ())
        result[task.task_id] = (
            State.OUT_OF_DATE
            if task.task_id in old
            else _state(
                task,
                saved_steps.get(task.task_id),
                reports.get(task.assignment_id),
                bool(needed) and all(name in counting for name in needed),
            )
        )
    return result


def waits_for(run: models.RunState, task_id: str) -> tuple[str, ...]:
    """Return the dependencies of a task that do not count yet."""
    counting, _ = _evaluate(run)
    needed = dict(run.manifest.dependencies).get(task_id, ())
    return tuple(name for name in needed if name not in counting)


def relied_on(
    run: models.RunState, task_id: str
) -> tuple[tuple[str, str], ...]:
    """Fingerprint the steps that a new step of the task relies on.

    Returns:
        The task ID and digest of each dependency that counts now.
    """
    counting, _ = _evaluate(run)
    needed = dict(run.manifest.dependencies).get(task_id, ())
    return tuple(
        (name, records.decision_digest(counting[name]))
        for name in sorted(needed)
        if name in counting
    )


def newly_out_of_date(
    before: models.RunState | None, after: models.RunState
) -> tuple[str, ...]:
    """Return the tasks that a change made out of date, in list order.

    Without a run from before the change, return every task that is out of date.
    """
    old = _evaluate(before)[1] if before else frozenset()
    return tuple(
        task_id
        for task_id, state in states(after).items()
        if state is State.OUT_OF_DATE and task_id not in old
    )


@dataclasses.dataclass(frozen=True)
class _Step:
    """A new step with everything that decides whether it is allowed."""

    task: models.Assignment
    new: models.Decision
    old: models.Decision | None
    old_state: State
    waits: tuple[str, ...]
    report: models.Report | None


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise models.InvalidRecordError(reason)


def _require_counting(step: _Step) -> None:
    _require(
        not step.waits,
        f"it waits for {', '.join(step.waits)}. First accept or approve what "
        "it waits for.",
    )


def _check_accept(step: _Step) -> None:
    _require(
        step.task.kind is not models.Kind.APPROVAL,
        "it is an approval. Use request, then answer.",
    )
    _require(
        step.old is None or step.old_state is State.OUT_OF_DATE,
        f"it is {step.old_state}. To change that, run withdraw first.",
    )
    report = step.report
    _require(
        report is not None and report.handoff is models.Handoff.COMPLETED,
        "it has no Completed handoff. Record the handoff first.",
    )
    _require(
        report is not None and step.new.sequence == report.sequence,
        "the saved update number is another one. Run show --task, check that "
        "update, then accept with its number.",
    )
    _require(
        (step.new.verdict is not None)
        == (step.task.kind is models.Kind.REVIEW),
        "accept needs --verdict for a review, and takes none for work.",
    )
    kept = step.old.verdict if step.old else None
    _require(
        step.old is None or step.new.verdict is kept,
        f"it is out of date and its verdict was {kept}. Accept it with that "
        "verdict, or run retry to review again.",
    )
    _require(
        step.old is None or step.new.note is not None,
        "it is out of date. Accept it with --note that says why the evidence "
        "still applies, or run retry.",
    )
    _require_counting(step)


def _check_request(step: _Step) -> None:
    _require(
        step.task.kind is models.Kind.APPROVAL,
        "only an approval can be requested. Use accept.",
    )
    _require(
        step.old_state is not State.CANCELLED,
        "it is cancelled. Run withdraw first.",
    )
    if step.new.result is models.Result.REQUESTED:
        _require(
            not step.waits,
            f"it waits for {', '.join(step.waits)}. First accept or approve "
            "what it waits for, or ask now with request --early.",
        )


def _check_orchestrator(step: _Step) -> None:
    _require(
        step.new.result is models.Result.APPROVED,
        "the orchestrator can only answer approved. Use request to ask the "
        "human.",
    )
    _require(
        step.old is None
        or (
            step.old.by is models.Approver.ORCHESTRATOR
            and step.old_state is State.OUT_OF_DATE
        ),
        f"it is {step.old_state}, so the orchestrator cannot answer. Ask the "
        "human: run request.",
    )
    _require_counting(step)
    _require(
        step.new.covers is not None,
        "an approval by the orchestrator needs --covers with what it approves.",
    )


def _check_confirmation(step: _Step) -> None:
    _require(
        step.new.result is models.Result.APPROVED,
        "it is approved early. To take that back, run withdraw.",
    )
    _require_counting(step)
    _require(
        step.new.covers is not None,
        "it is approved early. The full approval needs --covers with what it "
        "covers now.",
    )


def _check_answer(step: _Step) -> None:
    _require(
        step.task.kind is models.Kind.APPROVAL,
        "only an approval can be answered. Use accept.",
    )
    if step.new.by is models.Approver.ORCHESTRATOR:
        _check_orchestrator(step)
        return
    old = step.old
    if old is not None and old.result is models.Result.APPROVED_EARLY:
        _check_confirmation(step)
        return
    _require(
        old is not None and step.old_state is State.WAITING,
        f"it is {step.old_state}, with no request to answer. Run request "
        "first.",
    )
    early = old is not None and old.result is models.Result.REQUESTED_EARLY
    approved = models.Result.APPROVED_EARLY if early else models.Result.APPROVED
    _require(
        step.new.result in (approved, models.Result.DECLINED),
        "the answer to an early request is saved as early, and to another "
        "request as not early. Run answer again.",
    )
    _require(
        old is not None and step.new.covers == old.covers,
        "the answer covers something else than the request. Run request again "
        "with what it covers now.",
    )


def _check_cancel(step: _Step) -> None:
    _require(
        step.old is None
        or step.old_state
        not in (
            *_REVIEW_STATES.values(),
            State.APPROVED,
            State.APPROVED_BY_ORCHESTRATOR,
            State.CANCELLED,
        ),
        f"it is {step.old_state}. To cancel it, run withdraw first.",
    )


_CHECKS: dict[models.Result, Callable[[_Step], None]] = {
    models.Result.ACCEPTED: _check_accept,
    models.Result.REQUESTED: _check_request,
    models.Result.REQUESTED_EARLY: _check_request,
    models.Result.APPROVED: _check_answer,
    models.Result.APPROVED_EARLY: _check_answer,
    models.Result.DECLINED: _check_answer,
    models.Result.CANCELLED: _check_cancel,
}


def _check_step(
    run: models.RunState,
    task: models.Assignment,
    old: models.Decision | None,
    new: models.Decision,
) -> None:
    steps = dict(run.manifest.decisions)
    del steps[task.task_id]
    if old is not None:
        steps[task.task_id] = old
    before = dataclasses.replace(
        run,
        manifest=dataclasses.replace(
            run.manifest, decisions=tuple(steps.items())
        ),
    )
    step = _Step(
        task,
        new,
        old,
        states(before)[task.task_id],
        waits_for(run, task.task_id),
        _reports(run).get(task.assignment_id),
    )
    _CHECKS[new.result](step)
    expected = (
        ()
        if new.result is models.Result.CANCELLED
        else relied_on(run, task.task_id)
    )
    _require(
        new.relied_on == expected,
        "what it relies on changed. Run show, then the command again.",
    )


def check_new_attempt(
    before: models.Assignment,
    after: models.Assignment,
    saved: models.Decision | None,
    started: bool,
) -> None:
    """Refuse a new attempt that would lose a saved step or change history.

    A run keeps no report of an earlier attempt, so only a first attempt shows
    that a task never started.

    Raises:
        InvalidRecordError: The task is cancelled, is an approval with a saved
            step, or changes its kind and is not work on its first attempt
            that has not started.
    """
    name = before.task_id
    _require(
        before.kind is after.kind
        or (
            before.kind is models.Kind.WORK
            and before.revision == 1
            and not started
        ),
        f"{name}: only work on its first attempt, before it starts, can become "
        "a review or an approval, and those keep their kind. Ask the user to "
        "drop the task, then add another.",
    )
    _require(
        saved is None or saved.result is not models.Result.CANCELLED,
        f"{name}: it is cancelled. Run withdraw first.",
    )
    _require(
        saved is None or before.kind is not models.Kind.APPROVAL,
        f"{name}: it is an approval with a saved step. Use request to ask "
        "again.",
    )


def check_changes(
    previous: models.RunState | None, current: models.RunState
) -> None:
    """Check each new attempt and each new or changed step of a task list.

    A removed step is a withdrawal, which is always allowed.

    Raises:
        InvalidRecordError: A change is not allowed. The message names the
            task, the reason and what to do next.
    """
    tasks: dict[str, models.Assignment] = {}
    saved_steps: dict[str, models.Decision] = {}
    started: set[str] = set()
    if previous is not None:
        tasks = {
            task.task_id: task for _, task in previous.manifest.iter_tasks()
        }
        saved_steps = dict(previous.manifest.decisions)
        started = {report.assignment_id for report in previous.reports}
    new_steps = dict(current.manifest.decisions)
    for _, task in current.manifest.iter_tasks():
        saved = saved_steps.get(task.task_id)
        before = tasks.get(task.task_id)
        if before is not None and before != task:
            check_new_attempt(
                before, task, saved, before.assignment_id in started
            )
        new = new_steps.get(task.task_id)
        if new is not None and new != saved:
            try:
                _check_step(current, task, saved, new)
            except models.InvalidRecordError as error:
                raise models.InvalidRecordError(
                    f"{task.task_id}: {error}"
                ) from error

"""Compare generated steps on the real writer with a simple model.

The model does no fingerprints. A saved step remembers everything before it
as it was, and counts only while all of that is still the same.
"""

from collections.abc import Callable
import contextlib
import dataclasses
import os
import pathlib
import stat
import tempfile
from unittest import mock
import uuid

import hypothesis
from hypothesis import stateful
from hypothesis import strategies
import pytest

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models

_KINDS = {
    "build": models.Kind.WORK,
    "review": models.Kind.REVIEW,
    "approve": models.Kind.APPROVAL,
    "publish": models.Kind.WORK,
}
_NAMES = strategies.sampled_from(list(_KINDS))
# Most requests and answers go to the approval, to reach its later states.
_ASK_NAMES = strategies.sampled_from(["approve"] * 8 + list(_KINDS))
_ACCEPT_NAMES = strategies.sampled_from(["review"] * 4 + list(_KINDS))
_CHAIN = {"review": ("build",), "approve": ("review",), "publish": ("approve",)}
_ASKED = ("requested", "requested-early")


@dataclasses.dataclass
class _Step:
    result: str
    serial: int
    before: dict[str, object]
    verdict: str = ""
    by: str = ""
    update: int = 0


@dataclasses.dataclass
class _Task:
    kind: models.Kind
    needs: tuple[str, ...] = ()
    update: int = 0
    outcome: models.Handoff | None = None
    step: _Step | None = None
    attempts: int = 1


class _Model:
    """What the table says is saved, without the code that enforces it."""

    def __init__(self) -> None:
        self.tasks = {
            name: _Task(kind, _CHAIN.get(name, ()))
            for name, kind in _KINDS.items()
        }
        self.serial = 0

    def history(self, name: str) -> object:
        """Describe a task and everything before it.

        Returns:
            A value that changes with any of that.
        """
        task = self.tasks[name]
        step = task.step
        return (
            step.serial if step else None,
            task.update,
            tuple((dep, self.history(dep)) for dep in sorted(task.needs)),
        )

    def current(self, name: str) -> bool:
        """Return whether nothing that the saved step saw has changed."""
        task = self.tasks[name]
        step = task.step
        assert step is not None
        if step.result == "accepted" and step.update != task.update:
            return False
        early = step.result.endswith("-early")
        if not early and set(step.before) != set(task.needs):
            return False
        return all(
            dep in task.needs and self.history(dep) == seen
            for dep, seen in step.before.items()
        )

    def counts(self, name: str) -> bool:
        task = self.tasks[name]
        step = task.step
        if step is None:
            return False
        if task.kind is models.Kind.APPROVAL:
            fits = step.result == "approved"
        else:
            fits = step.result == "accepted" and step.verdict in (
                "",
                "approved",
            )
        return fits and self.current(name)

    def ready(self, name: str) -> bool:
        return all(map(self.counts, self.tasks[name].needs))

    def state(self, name: str) -> str:
        task = self.tasks[name]
        step = task.step
        if step is None:
            return self._progress(name)
        if step.result not in ("declined", "cancelled") and not self.current(
            name
        ):
            return "out of date"
        if step.result in _ASKED:
            return "waiting for approval"
        if step.result == "accepted":
            words = {
                "changes requested": "changes requested",
                "blocked": "review blocked",
                "pending": "review pending",
            }
            return words.get(step.verdict, "accepted")
        word = step.result.replace("-", " ")
        by_orchestrator = step.by == "orchestrator"
        return "approved by the orchestrator" if by_orchestrator else word

    def _progress(self, name: str) -> str:
        task = self.tasks[name]
        if task.outcome is models.Handoff.COMPLETED:
            return "done"
        if task.outcome:
            return "blocked"
        if task.update:
            return "running"
        return "ready" if task.needs and self.ready(name) else "planned"

    def save(
        self,
        name: str,
        result: str,
        *,
        verdict: str = "",
        by: str = "",
    ) -> None:
        self.serial += 1
        task = self.tasks[name]
        before = (
            {}
            if result == "cancelled"
            else {
                dep: self.history(dep) for dep in task.needs if self.counts(dep)
            }
        )
        update = task.update if result == "accepted" else 0
        task.step = _Step(result, self.serial, before, verdict, by, update)

    def circle(self, name: str, needs: tuple[str, ...]) -> bool:
        seen: set[str] = set()
        left = list(needs)
        while left:
            current = left.pop()
            if current == name:
                return True
            if current not in seen:
                seen.add(current)
                left.extend(self.tasks[current].needs)
        return False


def _accept(
    model: _Model, name: str, verdict: models.Verdict
) -> Callable[[], None] | None:
    task = model.tasks[name]
    word = verdict.value if task.kind is models.Kind.REVIEW else ""
    again = task.step is not None and model.state(name) == "out of date"
    allowed = (
        task.kind is not models.Kind.APPROVAL
        and task.outcome is models.Handoff.COMPLETED
        and (task.step is None or (again and task.step.verdict == word))
        and model.ready(name)
    )
    return (
        (lambda: model.save(name, "accepted", verdict=word))
        if allowed
        else None
    )


def _request(
    model: _Model, name: str, early: bool
) -> Callable[[], None] | None:
    task = model.tasks[name]
    allowed = (
        task.kind is models.Kind.APPROVAL
        and model.state(name) != "cancelled"
        and (early or model.ready(name))
    )
    result = "requested-early" if early else "requested"
    return (lambda: model.save(name, result)) if allowed else None


def _answer(
    model: _Model, name: str, declined: bool, covers: bool
) -> Callable[[], None] | None:
    step = model.tasks[name].step
    if step is None:
        return None
    if step.result == "approved-early":
        if declined or not covers or not model.ready(name):
            return None
        return lambda: model.save(name, "approved", by="human")
    if step.result not in _ASKED or not model.current(name):
        return None
    result = "approved-early" if step.result.endswith("early") else "approved"
    result = "declined" if declined else result
    return lambda: model.save(name, result, by="human")


def _orchestrate(
    model: _Model, name: str, covers: bool
) -> Callable[[], None] | None:
    task = model.tasks[name]
    step = task.step
    allowed = (
        covers
        and task.kind is models.Kind.APPROVAL
        and (
            step is None
            or (step.by == "orchestrator" and not model.current(name))
        )
        and model.ready(name)
    )
    return (
        (lambda: model.save(name, "approved", by="orchestrator"))
        if allowed
        else None
    )


def _cancel(model: _Model, name: str) -> Callable[[], None] | None:
    step = model.tasks[name].step
    state = model.state(name)
    if step is not None and (
        state == "cancelled"
        or (step.result in ("accepted", "approved") and state != "out of date")
    ):
        return None
    return lambda: model.save(name, "cancelled")


def _raw_attempt(
    run: models.RunState, name: str, kind: models.Kind
) -> models.Manifest:
    """Build a new attempt as a raw request, with no check of the rules.

    Returns:
        The task list with the new attempt and without its saved step.
    """
    task = named.find(run, name)
    new = dataclasses.replace(
        task.assignment,
        assignment_id=str(uuid.uuid4()),
        revision=task.assignment.revision + 1,
        kind=kind,
    )
    tasks = tuple(
        new if item == task.assignment else item for item in task.parent.tasks
    )
    return dataclasses.replace(
        run.manifest,
        revision=run.manifest.revision + 1,
        parents=(dataclasses.replace(task.parent, tasks=tasks),),
        decisions=tuple(
            item for item in run.manifest.decisions if item[0] != name
        ),
    )


class _StepHistory(stateful.RuleBasedStateMachine):
    """Save steps through the writer, with restarts and lost confirmations."""

    def __init__(self) -> None:
        super().__init__()
        self.resources = contextlib.ExitStack()
        temporary = self.resources.enter_context(tempfile.TemporaryDirectory())
        self.root = pathlib.Path(temporary)
        self.owner = self.resources.enter_context(contextlib.ExitStack())
        self.lose = False
        self.healthy = True
        self.model = _Model()
        self._restart()
        self.store.turn_on_states()
        tasks = tuple(
            models.Assignment(name, name, str(uuid.uuid4()), 1, "a", kind)
            for name, kind in _KINDS.items()
        )
        self.writer.write_manifest(
            models.Manifest(
                "run",
                1,
                (models.Parent("p", "P", tasks),),
                tuple(sorted(_CHAIN.items())),
            )
        )

    def _restart(self) -> None:
        self.owner.close()
        self.store = storage.StateStore(self.root)
        self.writer = self.owner.enter_context(self.store.writer())

    def _run(self) -> models.RunState:
        run = self.store.read_run("run")
        assert run is not None
        return run

    def _write(self, update: storage.Update) -> None:
        result = self.writer.commit_batch((update,))[0]
        if isinstance(result, Exception):
            raise result

    def _save(self, update: storage.Update) -> None:
        if not self.lose:
            self._write(update)
            return
        self.lose = False
        real_fsync = os.fsync

        def fsync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("interrupted")
            real_fsync(fd)

        with mock.patch.object(os, "fsync", fsync), pytest.raises(OSError):
            self._write(update)
        self._restart()
        self._write(update)

    def _try(
        self,
        build: Callable[[models.RunState], models.Manifest],
        then: Callable[[], None] | None,
    ) -> None:
        """Send a request as it is, and expect what the model says."""
        before = self._run()
        if then is None:
            with pytest.raises(models.InvalidRecordError):
                self._write(build(before))
            assert self._run() == before
            return
        self._save(build(before))
        then()

    @stateful.rule(
        name=_ACCEPT_NAMES, verdict=strategies.sampled_from(models.Verdict)
    )
    def accept(self, name: str, verdict: models.Verdict) -> None:
        review = self.model.tasks[name].kind is models.Kind.REVIEW
        report = named.find(self._run(), name).report
        said = steps.Said(
            covers="c",
            note="n",
            update=report.sequence if report else 1,
            verdict=verdict if review else None,
        )
        self._try(
            lambda run: steps.accept(run, name, said),
            _accept(self.model, name, verdict),
        )

    @stateful.rule(name=_ASK_NAMES, early=strategies.booleans())
    def request(self, name: str, early: bool) -> None:
        said = steps.Said(covers="c", record="r", early=early)
        then = _request(self.model, name, early)
        self._try(lambda run: steps.request(run, name, said), then)

    @stateful.rule(
        name=_ASK_NAMES,
        declined=strategies.booleans(),
        covers=strategies.booleans(),
    )
    def answer(self, name: str, declined: bool, covers: bool) -> None:
        said = steps.Said(
            covers="c" if covers else None,
            record="r",
            by=models.Approver.HUMAN,
            declined=declined,
        )
        then = _answer(self.model, name, declined, covers)
        self._try(lambda run: steps.answer(run, name, said), then)

    @stateful.rule(declined=strategies.booleans(), covers=strategies.booleans())
    def reply(self, declined: bool, covers: bool) -> None:
        self.answer("approve", declined, covers)

    @stateful.rule()
    def ask_early(self) -> None:
        """Get an early answer, which a later rule can confirm."""
        self.request("approve", True)
        self.answer("approve", False, False)

    @stateful.rule(name=_ASK_NAMES, covers=strategies.booleans())
    def orchestrate(self, name: str, covers: bool) -> None:
        said = steps.Said(
            covers="c" if covers else None,
            record="r",
            by=models.Approver.ORCHESTRATOR,
        )
        then = _orchestrate(self.model, name, covers)
        self._try(lambda run: steps.answer(run, name, said), then)

    @stateful.rule(name=_NAMES)
    def cancel(self, name: str) -> None:
        said = steps.Said(record="r")
        then = _cancel(self.model, name)
        self._try(lambda run: steps.cancel(run, name, said), then)

    @stateful.rule(name=_NAMES)
    def withdraw(self, name: str) -> None:
        if self.model.tasks[name].step is None:
            with pytest.raises(models.InvalidRecordError, match="Nothing"):
                steps.withdraw(self._run(), name)
            return
        self._save(steps.withdraw(self._run(), name))
        self.model.tasks[name].step = None

    @stateful.rule(name=_NAMES, needs=strategies.sets(_NAMES, max_size=2))
    def set_dependencies(self, name: str, needs: set[str]) -> None:
        ordered = tuple(sorted(needs))
        then = None
        if not self.model.circle(name, ordered):

            def then() -> None:
                self.model.tasks[name].needs = ordered

        self._try(lambda run: steps.set_dependencies(run, name, ordered), then)

    @stateful.rule(
        name=_NAMES,
        kind=strategies.none() | strategies.sampled_from(models.Kind),
    )
    def retry(self, name: str, kind: models.Kind | None = None) -> None:
        task = self.model.tasks[name]
        if task.update and not task.outcome:
            return
        new = kind or task.kind
        first = task.attempts == 1 and not task.update
        fixed = new is not task.kind and not (
            task.kind is models.Kind.WORK and first
        )
        dropped = task.step and (
            task.step.result == "cancelled" or task.kind is models.Kind.APPROVAL
        )
        run = self._run()
        if fixed or dropped:
            with pytest.raises(models.InvalidRecordError):
                self._write(_raw_attempt(run, name, new))
            assert self._run() == run
            return
        self._save(named.next_attempt(run, name, uuid.uuid4().hex, new)[0])
        task.kind, task.attempts = new, task.attempts + 1
        task.step, task.update, task.outcome = None, 0, None

    def _report(
        self, name: str, event: models.Event, outcome: models.Handoff | None
    ) -> None:
        facts = named.Facts(
            summary="s",
            evidence=("e",),
            blockers=("b",),
            outcome=outcome,
            early="test" if event is models.Event.START else "",
        )
        run = self._run()
        if self.model.state(name) == "cancelled" and event is (
            models.Event.START
        ):
            return
        self._save(named.next_report(run, name, event, facts))
        self.model.tasks[name].update += 1
        self.model.tasks[name].outcome = outcome

    @stateful.rule(
        name=_NAMES,
        outcome=strategies.sampled_from(
            [models.Handoff.COMPLETED, models.Handoff.BLOCKED]
        ),
    )
    def work(self, name: str, outcome: models.Handoff) -> None:
        task = self.model.tasks[name]
        if task.kind is models.Kind.APPROVAL or task.outcome:
            return
        if not task.update:
            self._report(name, models.Event.START, None)
        if task.update:
            self._report(name, models.Event.HANDOFF, outcome)

    @stateful.rule(verdict=strategies.sampled_from(models.Verdict))
    def review(self, verdict: models.Verdict) -> None:
        """Bring the review to a finished state, then accept it."""
        self._finish("build")
        self.work("review", models.Handoff.COMPLETED)
        self.accept("review", verdict)

    @stateful.rule(name=_NAMES)
    def later_report(self, name: str) -> None:
        report = named.find(self._run(), name).report
        if report is None or not self.model.tasks[name].outcome:
            return
        later = dataclasses.replace(report, sequence=report.sequence + 1)
        self._save(later)
        self.model.tasks[name].update += 1

    @stateful.rule(name=_NAMES)
    def advance(self, name: str) -> None:
        """Make a task and what it needs count, to reach later steps."""
        self._finish(name)

    @stateful.rule()
    def restart(self) -> None:
        self._restart()

    @stateful.rule()
    def lose_the_next_confirmation(self) -> None:
        self.lose = True

    @stateful.invariant()
    def saved_states_match(self) -> None:
        """The saved file says what the model says, task by task."""
        self.healthy = False
        run = self._run()
        assert dict(run.manifest.dependencies) == {
            name: task.needs
            for name, task in self.model.tasks.items()
            if task.needs
        }
        assert {
            name: str(state) for name, state in decisions.states(run).items()
        } == {name: self.model.state(name) for name in _KINDS}
        self.healthy = True

    def _finish(self, name: str) -> None:
        """Take allowed steps until the task counts."""
        if self.model.counts(name):
            return
        for dep in self.model.tasks[name].needs:
            self._finish(dep)
        task = self.model.tasks[name]
        if task.step:
            self.withdraw(name)
        if task.kind is models.Kind.APPROVAL:
            self.orchestrate(name, True)
        else:
            if task.outcome is models.Handoff.BLOCKED:
                self.retry(name)
            if not task.outcome:
                self.work(name, models.Handoff.COMPLETED)
            self.accept(name, models.Verdict.APPROVED)
        assert self.model.counts(name)

    def teardown(self) -> None:
        """Every run can still be finished by allowed steps."""
        try:
            if self.healthy:
                for name in _KINDS:
                    self._finish(name)
                self.saved_states_match()
        finally:
            self.resources.close()


def test_generated_step_histories() -> None:
    """Explore and shrink histories of every step, allowed and refused."""
    stateful.run_state_machine_as_test(
        _StepHistory,
        settings=hypothesis.settings(
            max_examples=60, stateful_step_count=30, deadline=None
        ),
    )

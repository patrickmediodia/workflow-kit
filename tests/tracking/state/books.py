"""Build runs with saved steps in memory, through the real rules."""

from collections.abc import Sequence
import dataclasses
import uuid

from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions


@dataclasses.dataclass(frozen=True)
class Plan:
    """A task of a made-up run."""

    name: str
    kind: models.Kind = models.Kind.WORK
    depends_on: Sequence[str] = ()


class Book:
    """A run that each step goes into as the writer would check it."""

    def __init__(self, *plans: Plan) -> None:
        """Start a run with these tasks and no reports."""
        tasks = tuple(
            models.Assignment(
                plan.name,
                plan.name,
                str(uuid.uuid4()),
                1,
                "worker",
                plan.kind,
            )
            for plan in plans
        )
        manifest = models.Manifest(
            "run",
            1,
            (models.Parent("parent", "Parent", tasks),),
            tuple(
                sorted(
                    (plan.name, tuple(plan.depends_on))
                    for plan in plans
                    if plan.depends_on
                )
            ),
        )
        self.run = transitions.stage_manifest(None, manifest)

    def save(self, manifest: models.Manifest) -> None:
        """Put a task list in the run, or raise why it is refused.

        Like the commands, this checks the rules before the record's shape.
        """
        decisions.check_changes(
            self.run, dataclasses.replace(self.run, manifest=manifest)
        )
        parsed = records.parse_manifest(records.manifest_data(manifest))
        self.run = transitions.stage_manifest(self.run, parsed)

    def record(
        self,
        name: str,
        event: models.Event,
        outcome: models.Handoff | None = None,
    ) -> None:
        """Record what a worker did."""
        facts = named.Facts(
            summary="Work",
            evidence=("check",),
            blockers=("blocker",),
            outcome=outcome,
            early="test" if event is models.Event.START else "",
        )
        report = named.next_report(self.run, name, event, facts)
        self.run = transitions.stage_report(self.run, report)

    def finish(
        self, name: str, outcome: models.Handoff = models.Handoff.COMPLETED
    ) -> None:
        """Start a planned task and hand it off."""
        self.record(name, models.Event.START)
        self.record(name, models.Event.HANDOFF, outcome)

    def retry(self, name: str) -> None:
        """Give a task a new attempt."""
        self.save(named.next_attempt(self.run, name, f"{uuid.uuid4().hex}")[0])

    def kind(self, name: str) -> models.Kind:
        """Return the kind of a task."""
        return named.find(self.run, name).assignment.kind

    def update(self, name: str) -> int:
        """Return the saved update number of a task, or one without it."""
        report = named.find(self.run, name).report
        return report.sequence if report else 1

    def accept(
        self,
        name: str,
        verdict: models.Verdict = models.Verdict.APPROVED,
        note: str | None = "Still applies",
    ) -> None:
        """Accept a result with what its kind needs."""
        review = self.kind(name) is models.Kind.REVIEW
        said = steps.Said(
            covers="Commit 1",
            note=note,
            update=self.update(name),
            verdict=verdict if review else None,
        )
        self.save(steps.accept(self.run, name, said))

    def request(self, name: str, *, early: bool = False) -> None:
        """Ask for approval."""
        said = steps.Said(covers="Commit 1", record="link", early=early)
        self.save(steps.request(self.run, name, said))

    def answer(
        self,
        name: str,
        *,
        by: models.Approver = models.Approver.HUMAN,
        covers: str | None = None,
        declined: bool = False,
    ) -> None:
        """Save an answer."""
        said = steps.Said(
            covers=covers, record="reply", by=by, declined=declined
        )
        self.save(steps.answer(self.run, name, said))

    def orchestrate(self, name: str) -> None:
        """Approve under a delegated approval."""
        self.answer(name, by=models.Approver.ORCHESTRATOR, covers="Plan 1")

    def cancel(self, name: str) -> None:
        """Cancel a task."""
        said = steps.Said(record="reply")
        self.save(steps.cancel(self.run, name, said))

    def withdraw(self, name: str) -> None:
        """Undo a saved step."""
        self.save(steps.withdraw(self.run, name))

    def depend(self, name: str, *depends_on: str) -> None:
        """Replace what a task depends on."""
        self.save(steps.set_dependencies(self.run, name, depends_on))

    def state(self, name: str) -> decisions.State:
        """Return the state of a task."""
        return decisions.states(self.run)[name]

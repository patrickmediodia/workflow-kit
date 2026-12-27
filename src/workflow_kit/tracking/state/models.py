"""Immutable workflow state values and shared invariants."""

from collections.abc import Iterator
import dataclasses
import enum

STATE_NAME = "state.json"
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024
MAX_ID_LENGTH = 64
MAX_NUMBER = 2**63 - 1


class InvalidRecordError(ValueError):
    """A record violates the reporting contract."""


class RefusedError(InvalidRecordError):
    """The writer refused an update that sending again can never save."""


class Progress(enum.StrEnum):
    """Progress independent of handoff and acceptance."""

    PLANNED = "planned"
    RUNNING = "running"
    BLOCKED = "blocked"
    DONE = "done"


class Event(enum.StrEnum):
    """Something that happens to a task."""

    START = "start"
    PROGRESS = "progress"
    BLOCK = "block"
    RESUME = "resume"
    HANDOFF = "handoff"
    EARLY_EXIT = "early-exit"


class Handoff(enum.StrEnum):
    """Existing workflow handoff outcomes."""

    COMPLETED = "Completed"
    BLOCKED = "Blocked"
    NEEDS_DECISION = "Needs decision"


# The progress that an event, or a handoff's outcome, leaves a task in.
# Any other event keeps the progress.
PROGRESS_AFTER: dict[Event | Handoff, Progress] = {
    Event.START: Progress.RUNNING,
    Event.RESUME: Progress.RUNNING,
    Event.BLOCK: Progress.BLOCKED,
    Event.EARLY_EXIT: Progress.BLOCKED,
    **dict.fromkeys(Handoff, Progress.BLOCKED),
    Handoff.COMPLETED: Progress.DONE,
}


@dataclasses.dataclass(frozen=True, slots=True)
class Assignment:
    """A planned task and its current attempt."""

    task_id: str
    title: str
    assignment_id: str
    revision: int
    owner: str


@dataclasses.dataclass(frozen=True, slots=True)
class Parent:
    """A deliverable and its ordered assigned child tasks."""

    parent_id: str
    title: str
    tasks: tuple[Assignment, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class Manifest:
    """The orchestrator's run and current assignments."""

    run_id: str
    revision: int
    parents: tuple[Parent, ...]

    def iter_tasks(self) -> Iterator[tuple[Parent, Assignment]]:
        """Traverse all assignments with their parent in declared order."""
        for parent in self.parents:
            for task in parent.tasks:
                yield parent, task


@dataclasses.dataclass(frozen=True, slots=True)
class Report:
    """Full latest snapshot of a worker's assigned attempt."""

    run_id: str
    parent_id: str
    task_id: str
    assignment_id: str
    revision: int
    sequence: int
    progress: Progress
    event: Event
    updated_at: str
    evidence: tuple[str, ...] = ()
    summary: str = ""
    details: str = ""
    blockers: tuple[str, ...] = ()
    handoff: Handoff | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class RunState:
    """One consistent current run, including all retired attempt identities."""

    manifest: Manifest
    reports: tuple[Report, ...] = ()
    retired_ids: frozenset[str] = frozenset()


def check_report_progress(previous: Report | None, report: Report) -> None:
    """Require ordinary progress to preserve status and unresolved blockers.

    Raises:
        InvalidRecordError: A progress event changes status or drops a current
            blocker.
    """
    if report.event is not Event.PROGRESS:
        return
    current_progress = previous.progress if previous else Progress.PLANNED
    if report.progress != current_progress:
        raise InvalidRecordError(
            "Progress event must preserve current progress"
        )
    if (
        previous is not None
        and previous.progress is Progress.BLOCKED
        and not set(previous.blockers).issubset(report.blockers)
    ):
        raise InvalidRecordError(
            "Progress event must preserve current blockers"
        )

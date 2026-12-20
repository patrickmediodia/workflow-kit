"""Versioned, UI-independent workflow reporting records."""

import dataclasses
import datetime
import enum
import re
from typing import cast
import unicodedata

SCHEMA_VERSION = 1
MANIFEST_NAME = "manifest.json"
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024
MAX_ID_LENGTH = 64
MAX_NUMBER = 2**63 - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class InvalidRecordError(ValueError):
    """A record violates the reporting contract."""


class Progress(enum.StrEnum):
    """Progress independent of handoff and acceptance."""

    PLANNED = "planned"
    RUNNING = "running"
    BLOCKED = "blocked"
    DONE = "done"


class Event(enum.StrEnum):
    """Worker or host-proxy lifecycle event."""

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


@dataclasses.dataclass(frozen=True, slots=True)
class Assignment:
    """A planned task and its current attempt."""

    task_id: str
    assignment_id: str
    revision: int
    owner: str


@dataclasses.dataclass(frozen=True, slots=True)
class Manifest:
    """The orchestrator's run and current assignments."""

    run_id: str
    revision: int
    tasks: tuple[Assignment, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class Report:
    """Full latest snapshot of a worker's assigned attempt."""

    run_id: str
    task_id: str
    assignment_id: str
    revision: int
    sequence: int
    progress: Progress
    event: Event
    updated_at: str
    evidence: tuple[str, ...] = ()
    next_steps: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    handoff: Handoff | None = None


def valid_id(value: str) -> bool:
    """Return whether an ID is safe as a file or directory name."""
    return (
        len(value) <= MAX_ID_LENGTH
        and value != "manifest"
        and _ID.fullmatch(value) is not None
    )


def safe_text(value: str) -> str:
    """Replace terminal controls, format controls and invalid surrogates."""
    return "".join(
        "\ufffd" if unicodedata.category(char).startswith("C") else char
        for char in value
    )


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(
        isinstance(key, str) for key in value
    ):
        raise InvalidRecordError("Expected a JSON object")
    return cast(dict[str, object], value)


def _keys(
    record: dict[str, object],
    required: set[str],
    optional: frozenset[str] = frozenset(),
) -> None:
    missing = required - record.keys()
    extra = record.keys() - required - optional
    if missing or extra:
        raise InvalidRecordError("Unexpected or missing record fields")


def _string(value: object) -> str:
    if not isinstance(value, str):
        raise InvalidRecordError("Expected a string")
    return value


def _identifier(value: object) -> str:
    result = _string(value)
    if not valid_id(result):
        raise InvalidRecordError("Invalid identifier")
    return result


def _number(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_NUMBER:
        raise InvalidRecordError("Expected a positive bounded integer")
    return value


def _version(record: dict[str, object]) -> None:
    if _number(record.get("schema_version")) != SCHEMA_VERSION:
        raise InvalidRecordError("Unsupported schema version")


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise InvalidRecordError("Expected an array of strings")
    return tuple(safe_text(_string(item)) for item in value)


def _assignment(value: object) -> Assignment:
    record = _object(value)
    _keys(record, {"task_id", "assignment_id", "revision", "owner"})
    return Assignment(
        task_id=_identifier(record["task_id"]),
        assignment_id=_identifier(record["assignment_id"]),
        revision=_number(record["revision"]),
        owner=safe_text(_string(record["owner"])),
    )


def parse_manifest(value: object) -> Manifest:
    """Validate JSON data as an immutable manifest."""
    record = _object(value)
    _keys(record, {"schema_version", "run_id", "revision", "tasks"})
    _version(record)
    raw_tasks = record["tasks"]
    if not isinstance(raw_tasks, (list, tuple)):
        raise InvalidRecordError("Expected tasks array")
    tasks = tuple(_assignment(task) for task in raw_tasks)
    if len({task.task_id for task in tasks}) != len(tasks):
        raise InvalidRecordError("Duplicate task ID")
    if len({task.assignment_id for task in tasks}) != len(tasks):
        raise InvalidRecordError("Duplicate assignment ID")
    return Manifest(
        run_id=_identifier(record["run_id"]),
        revision=_number(record["revision"]),
        tasks=tasks,
    )


def _timestamp(value: object) -> str:
    text = _string(value)
    try:
        timestamp = datetime.datetime.fromisoformat(text)
    except ValueError as error:
        raise InvalidRecordError("Invalid timestamp") from error
    if timestamp.utcoffset() is None:
        raise InvalidRecordError("Timestamp must include a UTC offset")
    # fromisoformat accepts some unusual separators; normalize them.
    return timestamp.isoformat()


def parse_report(value: object) -> Report:
    """Validate JSON data as an immutable report."""
    record = _object(value)
    _keys(
        record,
        {
            "schema_version",
            "run_id",
            "task_id",
            "assignment_id",
            "revision",
            "sequence",
            "progress",
            "event",
            "updated_at",
        },
        frozenset({"evidence", "next_steps", "blockers", "handoff"}),
    )
    _version(record)
    try:
        progress = Progress(_string(record["progress"]))
        event = Event(_string(record["event"]))
        handoff = (
            None
            if record.get("handoff") is None
            else Handoff(_string(record["handoff"]))
        )
    except ValueError as error:
        raise InvalidRecordError("Unknown lifecycle value") from error
    if progress is Progress.PLANNED:
        raise InvalidRecordError("Only the manifest specifies planned progress")
    required_progress = {
        Event.START: Progress.RUNNING,
        Event.BLOCK: Progress.BLOCKED,
        Event.RESUME: Progress.RUNNING,
        Event.EARLY_EXIT: Progress.BLOCKED,
    }
    if event in required_progress and progress != required_progress[event]:
        raise InvalidRecordError("Progress inconsistent with lifecycle event")
    if event is Event.HANDOFF and handoff is None:
        raise InvalidRecordError("Handoff event requires an outcome")
    return Report(
        run_id=_identifier(record["run_id"]),
        task_id=_identifier(record["task_id"]),
        assignment_id=_identifier(record["assignment_id"]),
        revision=_number(record["revision"]),
        sequence=_number(record["sequence"]),
        progress=progress,
        event=event,
        updated_at=_timestamp(record["updated_at"]),
        evidence=_strings(record.get("evidence", ())),
        next_steps=_strings(record.get("next_steps", ())),
        blockers=_strings(record.get("blockers", ())),
        handoff=handoff,
    )


def manifest_data(manifest: Manifest) -> dict[str, object]:
    """Produce a versioned JSON manifest representation."""
    return {"schema_version": SCHEMA_VERSION, **dataclasses.asdict(manifest)}


def report_data(report: Report) -> dict[str, object]:
    """Produce a versioned JSON report representation."""
    return {"schema_version": SCHEMA_VERSION, **dataclasses.asdict(report)}


def match_report(
    manifest: Manifest,
    assignment: Assignment,
    report: Report | None,
) -> bool:
    """Check the report belongs to the exact current assignment revision."""
    return (
        report is not None
        and manifest.run_id == report.run_id
        and assignment.task_id == report.task_id
        and assignment.assignment_id == report.assignment_id
        and assignment.revision == report.revision
    )


def check_manifest_update(previous: Manifest, current: Manifest) -> None:
    """Require increasing revisions and fresh IDs for changed tasks."""
    if current.run_id != previous.run_id:
        raise InvalidRecordError("Manifest run ID cannot change")
    if current.revision <= previous.revision:
        raise InvalidRecordError("Manifest revision must increase")
    previous_tasks = {task.task_id: task for task in previous.tasks}
    if previous_tasks.keys() - {task.task_id for task in current.tasks}:
        raise InvalidRecordError("Manifest cannot remove existing tasks")
    previous_ids = {task.assignment_id for task in previous.tasks}
    for task in current.tasks:
        old = previous_tasks.get(task.task_id)
        if task == old:
            continue
        if task.assignment_id in previous_ids:
            raise InvalidRecordError(
                "Changed task requires a new assignment ID"
            )
        if old is not None and task.revision <= old.revision:
            raise InvalidRecordError("Changed task requires a higher revision")

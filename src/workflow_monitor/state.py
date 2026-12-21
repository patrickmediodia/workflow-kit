"""UI-independent workflow reporting records."""

from collections.abc import Iterator
import dataclasses
import datetime
import enum
import hashlib
import json
import re
from typing import cast
import unicodedata
import uuid

from workflow_monitor import handoff as handoff_contract

STATE_NAME = "state.json"
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
# A worker's 64 KiB UTF-8 JSON reply can expand during projection. ASCII JSON
# escaping costs up to 3 bytes per input byte of text; criterion evidence is
# copied twice (6x). Indentation after escaped newlines and added variable
# separators fit in another 1x of input bytes. Fixed metadata and headings
# need less than 1 KiB, so 8x covers the complete projection.
MAX_REPORT_BYTES = 8 * handoff_contract.MAX_RESULT_BYTES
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


Handoff = handoff_contract.Status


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


def valid_id(value: str) -> bool:
    """Return whether an ID is safe as a file or directory name."""
    return (
        len(value) <= MAX_ID_LENGTH
        and value != "manifest"
        and _ID.fullmatch(value) is not None
    )


def valid_assignment_id(value: str) -> bool:
    """Require the canonical lowercase UUID4 of an allocated attempt."""
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        return False
    return parsed.version == 4 and str(parsed) == value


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


def _attempt_id(value: object) -> str:
    result = _string(value)
    if not valid_assignment_id(result):
        raise InvalidRecordError("Expected a canonical UUID4 assignment ID")
    return result


def _number(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_NUMBER:
        raise InvalidRecordError("Expected a positive bounded integer")
    return value


def _title(value: object) -> str:
    title = _string(value)
    if not title.strip() or safe_text(title) != title:
        raise InvalidRecordError("Title must be nonblank and safe to display")
    return title


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise InvalidRecordError("Expected an array of strings")
    return tuple(safe_text(_string(item)) for item in value)


def _assignment(value: object) -> Assignment:
    record = _object(value)
    _keys(record, {"task_id", "title", "assignment_id", "revision", "owner"})
    owner = safe_text(_string(record["owner"]))
    if not owner.strip():
        raise InvalidRecordError("Assignment must have an owner")
    return Assignment(
        task_id=_identifier(record["task_id"]),
        title=_title(record["title"]),
        assignment_id=_attempt_id(record["assignment_id"]),
        revision=_number(record["revision"]),
        owner=owner,
    )


def _parent(value: object) -> Parent:
    record = _object(value)
    _keys(record, {"parent_id", "title", "tasks"})
    raw_tasks = record["tasks"]
    if not isinstance(raw_tasks, (list, tuple)) or not raw_tasks:
        raise InvalidRecordError("Expected a nonempty tasks array")
    return Parent(
        parent_id=_identifier(record["parent_id"]),
        title=_title(record["title"]),
        tasks=tuple(_assignment(task) for task in raw_tasks),
    )


def parse_manifest(value: object) -> Manifest:
    """Validate JSON data as an immutable manifest."""
    record = _object(value)
    _keys(record, {"run_id", "revision", "parents"})
    raw_parents = record["parents"]
    if not isinstance(raw_parents, (list, tuple)) or not raw_parents:
        raise InvalidRecordError("Expected a nonempty parents array")
    manifest = Manifest(
        run_id=_identifier(record["run_id"]),
        revision=_number(record["revision"]),
        parents=tuple(_parent(parent) for parent in raw_parents),
    )
    if len({parent.parent_id for parent in manifest.parents}) != len(
        manifest.parents
    ):
        raise InvalidRecordError("Duplicate parent ID")
    task_ids: set[str] = set()
    assignment_ids: set[str] = set()
    for _, task in manifest.iter_tasks():
        if task.task_id in task_ids:
            raise InvalidRecordError("Duplicate task ID")
        if task.assignment_id in assignment_ids:
            raise InvalidRecordError("Duplicate assignment ID")
        task_ids.add(task.task_id)
        assignment_ids.add(task.assignment_id)
    return manifest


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
    """Validate and bound normalized JSON data as an immutable report."""
    record = _object(value)
    _keys(
        record,
        {
            "run_id",
            "parent_id",
            "task_id",
            "assignment_id",
            "revision",
            "sequence",
            "progress",
            "event",
            "updated_at",
        },
        frozenset({"evidence", "summary", "details", "blockers", "handoff"}),
    )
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
    summary = safe_text(_string(record.get("summary", "")))
    evidence = _strings(record.get("evidence", ()))
    blockers = _strings(record.get("blockers", ()))
    details = "\n".join(
        safe_text(line)
        for line in _string(record.get("details", "")).split("\n")
    )
    if handoff is not None:
        if not summary.strip():
            raise InvalidRecordError("Handoff requires a meaningful summary")
        if handoff is Handoff.COMPLETED and not any(
            item.strip() for item in evidence
        ):
            raise InvalidRecordError("Completed handoff requires evidence")
        if handoff is Handoff.BLOCKED and not any(
            item.strip() for item in blockers
        ):
            raise InvalidRecordError("Blocked handoff requires blockers")
    report = Report(
        run_id=_identifier(record["run_id"]),
        parent_id=_identifier(record["parent_id"]),
        task_id=_identifier(record["task_id"]),
        assignment_id=_attempt_id(record["assignment_id"]),
        revision=_number(record["revision"]),
        sequence=_number(record["sequence"]),
        progress=progress,
        event=event,
        updated_at=_timestamp(record["updated_at"]),
        evidence=evidence,
        summary=summary,
        details=details,
        blockers=blockers,
        handoff=handoff,
    )
    raw = json.dumps(report_data(report), ensure_ascii=True).encode("ascii")
    if len(raw) > MAX_REPORT_BYTES:
        raise InvalidRecordError("Record exceeds the size limit")
    return report


def check_report_progress(previous: Report | None, report: Report) -> None:
    """Require ordinary progress to preserve status and unresolved blockers."""
    if previous is None or report.event is not Event.PROGRESS:
        return
    if report.progress != previous.progress:
        raise InvalidRecordError(
            "Progress event must preserve current progress"
        )
    if previous.progress is Progress.BLOCKED and not set(
        previous.blockers
    ).issubset(report.blockers):
        raise InvalidRecordError(
            "Progress event must preserve current blockers"
        )


def manifest_data(manifest: Manifest) -> dict[str, object]:
    """Produce the JSON manifest representation."""
    return dataclasses.asdict(manifest)


def report_data(report: Report) -> dict[str, object]:
    """Produce the JSON report representation."""
    return dataclasses.asdict(report)


def report_digest(report: Report) -> str:
    """Return the SHA-256 digest of the canonical normalized report."""
    raw = json.dumps(
        report_data(report),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def match_report(
    manifest: Manifest,
    parent: Parent,
    assignment: Assignment,
    report: Report | None,
) -> bool:
    """Check the report belongs to the exact current assignment revision."""
    return (
        report is not None
        and manifest.run_id == report.run_id
        and parent.parent_id == report.parent_id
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
    previous_parents = {
        parent.parent_id: parent.title for parent in previous.parents
    }
    current_parents = {
        parent.parent_id: parent.title for parent in current.parents
    }
    for parent_id, title in previous_parents.items():
        if parent_id not in current_parents:
            raise InvalidRecordError("Manifest cannot remove existing parents")
        if current_parents[parent_id] != title:
            raise InvalidRecordError("Parent title cannot change")
    if tuple(
        parent_id
        for parent_id in current_parents
        if parent_id in previous_parents
    ) != tuple(previous_parents):
        raise InvalidRecordError("Existing parent order cannot change")
    previous_tasks = {
        task.task_id: (parent.parent_id, task)
        for parent, task in previous.iter_tasks()
    }
    current_tasks = {
        task.task_id: (parent.parent_id, task)
        for parent, task in current.iter_tasks()
    }
    if previous_tasks.keys() - current_tasks.keys():
        raise InvalidRecordError("Manifest cannot remove existing tasks")
    if tuple(
        task_id for task_id in current_tasks if task_id in previous_tasks
    ) != tuple(previous_tasks):
        raise InvalidRecordError("Existing task order cannot change")
    previous_ids = {task.assignment_id for _, task in previous_tasks.values()}
    for task_id, (parent_id, task) in current_tasks.items():
        old = previous_tasks.get(task_id)
        if old is not None:
            old_parent_id, old_task = old
            if parent_id != old_parent_id:
                raise InvalidRecordError("Task parent cannot change")
            if task.title != old_task.title:
                raise InvalidRecordError("Task title cannot change")
            if task == old_task:
                continue
            if task.revision <= old_task.revision:
                raise InvalidRecordError(
                    "Changed task requires a higher revision"
                )
        if task.assignment_id in previous_ids:
            raise InvalidRecordError(
                "Changed task requires a new assignment ID"
            )

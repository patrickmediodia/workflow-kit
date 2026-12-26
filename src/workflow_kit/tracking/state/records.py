"""Strict workflow record parsing and canonical representations."""

import dataclasses
import datetime
import hashlib
import json
import re
from typing import cast
import unicodedata
import uuid

from workflow_kit.tracking.state import models

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def valid_id(value: str) -> bool:
    """Return whether an ID is safe as a file or directory name."""
    return (
        len(value) <= models.MAX_ID_LENGTH
        and value != "manifest"
        and _ID.fullmatch(value) is not None
    )


def valid_assignment_id(value: str) -> bool:
    """Require the canonical lowercase UUID4 of an allocated attempt.

    Returns:
        True only for a canonical lowercase version 4 UUID string.
    """
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        return False
    return parsed.version == 4 and str(parsed) == value


def safe_text(value: str) -> str:
    """Replace terminal controls, format controls and invalid surrogates.

    Returns:
        The input with Unicode category C characters replaced by U+FFFD.
    """
    return "".join(
        "\ufffd" if unicodedata.category(char).startswith("C") else char
        for char in value
    )


def safe_narrative(value: str, *, multiline: bool) -> str:
    """Normalize narrative whitespace while sanitizing terminal controls.

    Returns:
        Sanitized text with tabs expanded to four-column stops and line
        breaks preserved only in multiline mode.
    """
    value = value.replace("\r\n", "\n").expandtabs(4)
    if multiline:
        return "\n".join(safe_text(line) for line in value.split("\n"))
    return safe_text(value)


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(
        isinstance(key, str) for key in value
    ):
        raise models.InvalidRecordError("Expected a JSON object")
    return cast(dict[str, object], value)


def _keys(
    record: dict[str, object],
    required: set[str],
    optional: frozenset[str] = frozenset(),
) -> None:
    missing = required - record.keys()
    extra = record.keys() - required - optional
    if missing or extra:
        raise models.InvalidRecordError("Unexpected or missing record fields")


def _string(value: object) -> str:
    if not isinstance(value, str):
        raise models.InvalidRecordError("Expected a string")
    return value


def _identifier(value: object) -> str:
    result = _string(value)
    if not valid_id(result):
        raise models.InvalidRecordError("Invalid identifier")
    return result


def _attempt_id(value: object) -> str:
    result = _string(value)
    if not valid_assignment_id(result):
        raise models.InvalidRecordError(
            "Expected a canonical UUID4 assignment ID"
        )
    return result


def _number(value: object) -> int:
    if type(value) is not int or not 1 <= value <= models.MAX_NUMBER:
        raise models.InvalidRecordError("Expected a positive bounded integer")
    return value


def _title(value: object) -> str:
    title = _string(value)
    if not title.strip() or safe_text(title) != title:
        raise models.InvalidRecordError(
            "Title must be nonblank and safe to display"
        )
    return title


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise models.InvalidRecordError("Expected an array of strings")
    return tuple(safe_text(_string(item)) for item in value)


def _assignment(value: object) -> models.Assignment:
    record = _object(value)
    _keys(record, {"task_id", "title", "assignment_id", "revision", "owner"})
    owner = safe_text(_string(record["owner"]))
    if not owner.strip():
        raise models.InvalidRecordError("Assignment must have an owner")
    return models.Assignment(
        task_id=_identifier(record["task_id"]),
        title=_title(record["title"]),
        assignment_id=_attempt_id(record["assignment_id"]),
        revision=_number(record["revision"]),
        owner=owner,
    )


def _parent(value: object) -> models.Parent:
    record = _object(value)
    _keys(record, {"parent_id", "title", "tasks"})
    raw_tasks = record["tasks"]
    if not isinstance(raw_tasks, (list, tuple)) or not raw_tasks:
        raise models.InvalidRecordError("Expected a nonempty tasks array")
    return models.Parent(
        parent_id=_identifier(record["parent_id"]),
        title=_title(record["title"]),
        tasks=tuple(_assignment(task) for task in raw_tasks),
    )


def parse_manifest(value: object) -> models.Manifest:
    """Validate JSON data as an immutable manifest.

    Returns:
        The run revision and its ordered parents and task assignments.

    Raises:
        InvalidRecordError: Fields are invalid, a required collection is empty
            or an identifier is duplicated within its kind.
    """
    record = _object(value)
    _keys(record, {"run_id", "revision", "parents"})
    raw_parents = record["parents"]
    if not isinstance(raw_parents, (list, tuple)) or not raw_parents:
        raise models.InvalidRecordError("Expected a nonempty parents array")
    manifest = models.Manifest(
        run_id=_identifier(record["run_id"]),
        revision=_number(record["revision"]),
        parents=tuple(_parent(parent) for parent in raw_parents),
    )
    if len({parent.parent_id for parent in manifest.parents}) != len(
        manifest.parents
    ):
        raise models.InvalidRecordError("Duplicate parent ID")
    task_ids: set[str] = set()
    assignment_ids: set[str] = set()
    for _, task in manifest.iter_tasks():
        if task.task_id in task_ids:
            raise models.InvalidRecordError("Duplicate task ID")
        if task.assignment_id in assignment_ids:
            raise models.InvalidRecordError("Duplicate assignment ID")
        task_ids.add(task.task_id)
        assignment_ids.add(task.assignment_id)
    return manifest


def _timestamp(value: object) -> str:
    text = _string(value)
    try:
        timestamp = datetime.datetime.fromisoformat(text)
    except ValueError as error:
        raise models.InvalidRecordError("Invalid timestamp") from error
    if timestamp.utcoffset() is None:
        raise models.InvalidRecordError("Timestamp must include a UTC offset")
    # fromisoformat accepts some unusual separators; normalize them.
    return timestamp.isoformat()


def _check_handoff(
    handoff: models.Handoff,
    summary: str,
    evidence: tuple[str, ...],
    blockers: tuple[str, ...],
) -> None:
    if not summary.strip():
        raise models.InvalidRecordError("Handoff requires a meaningful summary")
    if handoff is models.Handoff.COMPLETED and not any(
        item.strip() for item in evidence
    ):
        raise models.InvalidRecordError("Completed handoff requires evidence")
    if handoff is models.Handoff.BLOCKED and not any(
        item.strip() for item in blockers
    ):
        raise models.InvalidRecordError("Blocked handoff requires blockers")


def parse_report(value: object) -> models.Report:
    """Validate and bound normalized JSON data as an immutable report.

    Returns:
        The validated report with normalized display text.

    Raises:
        InvalidRecordError: The report exceeds the size limit, has invalid
            fields or violates lifecycle or handoff requirements.
    """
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
        progress = models.Progress(_string(record["progress"]))
        event = models.Event(_string(record["event"]))
        handoff = (
            None
            if record.get("handoff") is None
            else models.Handoff(_string(record["handoff"]))
        )
    except ValueError as error:
        raise models.InvalidRecordError("Unknown lifecycle value") from error
    if progress is models.Progress.PLANNED:
        raise models.InvalidRecordError(
            "Only the manifest specifies planned progress"
        )
    required_progress = {
        models.Event.START: models.Progress.RUNNING,
        models.Event.BLOCK: models.Progress.BLOCKED,
        models.Event.RESUME: models.Progress.RUNNING,
        models.Event.EARLY_EXIT: models.Progress.BLOCKED,
    }
    if event in required_progress and progress != required_progress[event]:
        raise models.InvalidRecordError(
            "Progress inconsistent with lifecycle event"
        )
    if event is models.Event.HANDOFF and handoff is None:
        raise models.InvalidRecordError("Handoff event requires an outcome")
    summary = safe_narrative(
        _string(record.get("summary", "")), multiline=False
    )
    evidence = _strings(record.get("evidence", ()))
    blockers = _strings(record.get("blockers", ()))
    details = safe_narrative(_string(record.get("details", "")), multiline=True)
    if handoff is not None:
        _check_handoff(handoff, summary, evidence, blockers)
    report = models.Report(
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
    if report.sequence == 1:
        models.check_report_progress(None, report)
    raw = json.dumps(report_data(report), ensure_ascii=True).encode("ascii")
    if len(raw) > models.MAX_REPORT_BYTES:
        raise models.InvalidRecordError("Record exceeds the size limit")
    return report


def manifest_data(manifest: models.Manifest) -> dict[str, object]:
    """Produce the JSON manifest representation.

    Returns:
        A dictionary of the run ID, revision and ordered parent records.
    """
    return dataclasses.asdict(manifest)


def report_data(report: models.Report) -> dict[str, object]:
    """Produce the JSON report representation.

    Returns:
        A dictionary of assignment identity, event details and handoff fields.
    """
    return dataclasses.asdict(report)


def report_digest(report: models.Report) -> str:
    """Return the SHA-256 digest of the canonical normalized report."""
    raw = json.dumps(
        report_data(report),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()

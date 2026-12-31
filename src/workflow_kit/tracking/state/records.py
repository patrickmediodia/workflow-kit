"""Strict workflow record parsing and canonical representations."""

import dataclasses
import datetime
import graphlib
import hashlib
import json
import re
from typing import cast
import unicodedata
import uuid

from workflow_kit.tracking.state import models

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
_DIGEST = re.compile(r"[0-9a-f]{64}")

# The fields that each saved step needs and may have, besides the common ones.
_COMMON_FIELDS = {"result", "assignment_id", "decided_at", "relied_on"}
_REQUEST_FIELDS = {"covers", "record"}
_ANSWER_FIELDS = {"covers", "record", "by"}
_DECISION_FIELDS: dict[models.Result, tuple[set[str], frozenset[str]]] = {
    models.Result.ACCEPTED: (
        {"covers", "sequence"},
        frozenset({"verdict", "record", "note"}),
    ),
    models.Result.REQUESTED: (_REQUEST_FIELDS, frozenset()),
    models.Result.REQUESTED_EARLY: (_REQUEST_FIELDS, frozenset()),
    models.Result.APPROVED: (_ANSWER_FIELDS, frozenset()),
    models.Result.APPROVED_EARLY: (_ANSWER_FIELDS, frozenset()),
    models.Result.DECLINED: (_ANSWER_FIELDS, frozenset()),
    models.Result.CANCELLED: ({"record"}, frozenset()),
}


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
    _keys(
        record,
        {"task_id", "title", "assignment_id", "revision", "owner"},
        frozenset({"kind"}),
    )
    try:
        kind = models.Kind(_string(record.get("kind", models.Kind.WORK)))
    except ValueError as error:
        raise models.InvalidRecordError("Unknown task kind") from error
    owner = safe_text(_string(record["owner"]))
    if not owner.strip():
        raise models.InvalidRecordError("Assignment must have an owner")
    return models.Assignment(
        task_id=_identifier(record["task_id"]),
        title=_title(record["title"]),
        assignment_id=_attempt_id(record["assignment_id"]),
        revision=_number(record["revision"]),
        owner=owner,
        kind=kind,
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
    _keys(
        record,
        {"run_id", "revision", "parents"},
        frozenset({"dependencies", "decisions"}),
    )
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
    return dataclasses.replace(
        manifest,
        dependencies=_dependencies(record.get("dependencies", {}), task_ids),
        decisions=_decisions(record.get("decisions", {}), manifest),
    )


def _depends_on(
    task_id: str, value: object, task_ids: set[str]
) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise models.InvalidRecordError("Expected an array of task IDs")
    names = tuple(_identifier(item) for item in value)
    for name in names:
        if name not in task_ids:
            raise models.InvalidRecordError(
                f"{task_id} depends on unknown task {name}. Add it first."
            )
    if task_id in names:
        raise models.InvalidRecordError(
            f"{task_id} cannot depend on itself. Leave it out."
        )
    if len(set(names)) != len(names):
        raise models.InvalidRecordError(
            f"{task_id} names a dependency twice. Name each task once."
        )
    return names


def _dependencies(
    value: object, task_ids: set[str]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    record = _object(value)
    if not record.keys() <= task_ids:
        raise models.InvalidRecordError("Dependencies of an unknown task")
    result = {
        task_id: names
        for task_id, item in sorted(record.items())
        if (names := _depends_on(task_id, item, task_ids))
    }
    try:
        graphlib.TopologicalSorter(result).prepare()
    except graphlib.CycleError as error:
        circle = " and ".join(sorted(set(error.args[1])))
        raise models.InvalidRecordError(
            f"Circle of dependencies between {circle}. Leave one of them out."
        ) from error
    return tuple(result.items())


def _text(value: object) -> str:
    text = safe_narrative(_string(value), multiline=False)
    if not text.strip():
        raise models.InvalidRecordError("A saved step has a blank text")
    return text


def _relied_on(value: object) -> tuple[tuple[str, str], ...]:
    record = _object(value)
    result = []
    for task_id, item in sorted(record.items()):
        digest = _string(item)
        if _DIGEST.fullmatch(digest) is None:
            raise models.InvalidRecordError("Expected a SHA-256 digest")
        result.append((_identifier(task_id), digest))
    return tuple(result)


def _decision(value: object) -> models.Decision:
    record = _object(value)
    try:
        result = models.Result(_string(record.get("result")))
        verdict = (
            models.Verdict(_string(record["verdict"]))
            if "verdict" in record
            else None
        )
        by = models.Approver(_string(record["by"])) if "by" in record else None
    except ValueError as error:
        raise models.InvalidRecordError("Unknown saved step value") from error
    required, optional = _DECISION_FIELDS[result]
    _keys(record, _COMMON_FIELDS | required, optional)
    decision = models.Decision(
        result=result,
        assignment_id=_attempt_id(record["assignment_id"]),
        decided_at=_timestamp(record["decided_at"]),
        relied_on=_relied_on(record["relied_on"]),
        sequence=_number(record["sequence"]) if "sequence" in record else None,
        covers=_text(record["covers"]) if "covers" in record else None,
        verdict=verdict,
        by=by,
        record=_text(record["record"]) if "record" in record else None,
        note=_text(record["note"]) if "note" in record else None,
    )
    _check_size(decision_data(decision))
    return decision


def _decisions(
    value: object, manifest: models.Manifest
) -> tuple[tuple[str, models.Decision], ...]:
    record = _object(value)
    attempts = {
        task.task_id: task.assignment_id for _, task in manifest.iter_tasks()
    }
    result = []
    for task_id, item in sorted(record.items()):
        decision = _decision(item)
        if attempts.get(task_id) != decision.assignment_id:
            raise models.InvalidRecordError(
                "A saved step must name its task's current attempt"
            )
        result.append((task_id, decision))
    return tuple(result)


def _check_size(data: dict[str, object]) -> None:
    raw = json.dumps(data, ensure_ascii=True).encode("ascii")
    if len(raw) > models.MAX_REPORT_BYTES:
        raise models.InvalidRecordError(
            f"Record exceeds the size limit: {len(raw)} bytes, limit "
            f"{models.MAX_REPORT_BYTES}. Shorten its text."
        )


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
    if progress != models.PROGRESS_AFTER.get(event, progress):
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
    _check_size(report_data(report))
    return report


def _assignment_data(task: models.Assignment) -> dict[str, object]:
    data = dataclasses.asdict(task)
    if task.kind is models.Kind.WORK:
        del data["kind"]
    return data


def decision_data(decision: models.Decision) -> dict[str, object]:
    """Produce the JSON representation of a saved step.

    Returns:
        A dictionary of the fields that the step uses.
    """
    data = {
        key: value
        for key, value in dataclasses.asdict(decision).items()
        if value is not None
    }
    return data | {"relied_on": dict(decision.relied_on)}


def manifest_data(manifest: models.Manifest) -> dict[str, object]:
    """Produce the JSON manifest representation.

    Returns:
        A dictionary of the run ID, revision and ordered parent records, with
        the dependencies and saved steps if there are any.
    """
    data: dict[str, object] = {
        "run_id": manifest.run_id,
        "revision": manifest.revision,
        "parents": tuple(
            {
                "parent_id": parent.parent_id,
                "title": parent.title,
                "tasks": tuple(map(_assignment_data, parent.tasks)),
            }
            for parent in manifest.parents
        ),
    }
    if manifest.dependencies:
        data["dependencies"] = dict(manifest.dependencies)
    if manifest.decisions:
        data["decisions"] = {
            task_id: decision_data(decision)
            for task_id, decision in manifest.decisions
        }
    return data


def report_data(report: models.Report) -> dict[str, object]:
    """Produce the JSON report representation.

    Returns:
        A dictionary of assignment identity, event details and handoff fields.
    """
    return dataclasses.asdict(report)


def report_digest(report: models.Report) -> str:
    """Return the SHA-256 digest of the canonical normalized report."""
    return _digest(report_data(report))


def decision_digest(decision: models.Decision) -> str:
    """Return the SHA-256 digest of the canonical saved step."""
    return _digest(decision_data(decision))


def _digest(data: dict[str, object]) -> str:
    raw = json.dumps(
        data,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()

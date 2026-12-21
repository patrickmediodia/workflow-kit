"""Validate one worker result and render it using trusted assignment context.

This module also runs as a standalone script from an adopted project.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import dataclasses
import enum
import json
import pathlib
import sys
from typing import cast
import unicodedata

MAX_RESULT_BYTES = 64 * 1024


class InvalidResultError(ValueError):
    """A message does not satisfy the worker handoff contract."""


class Status(enum.StrEnum):
    """Outcome of the assigned worker step."""

    COMPLETED = "Completed"
    BLOCKED = "Blocked"
    NEEDS_DECISION = "Needs decision"


class Verdict(enum.StrEnum):
    """Independent review outcome."""

    APPROVED = "approved"
    CHANGES_REQUESTED = "changes requested"
    BLOCKED = "blocked"
    PENDING = "pending"


class CriterionResult(enum.StrEnum):
    """Assessment of an individual criterion or invariant."""

    PASS = "pass"
    FAIL = "fail"
    UNVERIFIED = "unverified"


@dataclasses.dataclass(frozen=True, slots=True)
class CriterionEvidence:
    """A review finding against an assigned criterion or invariant."""

    id: str
    result: CriterionResult
    evidence: str


@dataclasses.dataclass(frozen=True, slots=True)
class WorkerResult:
    """Validated work facts, independent of reporting mode."""

    status: Status
    summary: str
    evidence: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    details: str = ""
    findings: str = ""
    recommendations: str = ""
    next_steps: str = ""
    verdict: Verdict | None = None
    criterion_evidence: tuple[CriterionEvidence, ...] = ()


@dataclasses.dataclass(frozen=True, slots=True)
class HandoffContext:
    """Host-verified assignment context, supplied outside the worker result."""

    assignment_id: str
    task_id: str
    role: str
    revision: str
    settings: str
    parent_id: str = ""
    run_id: str = ""
    owner: str = ""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InvalidResultError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _invalid_constant(value: str) -> object:
    raise InvalidResultError(f"Invalid JSON constant: {value}")


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(
        isinstance(key, str) for key in value
    ):
        raise InvalidResultError("Expected a JSON object")
    return cast(dict[str, object], value)


def _text(value: object, *, field: str, optional: bool = False) -> str:
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise InvalidResultError(f"{field} requires nonempty text")
    if any(
        unicodedata.category(char).startswith("C") and char not in "\n\t"
        for char in value
    ):
        raise InvalidResultError(f"{field} contains invalid text characters")
    return value if value.strip() else ""


def _texts(value: object, *, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise InvalidResultError(f"{field} must be an array of strings")
    return tuple(_text(item, field=field) for item in value)


def _criteria(value: object) -> tuple[CriterionEvidence, ...]:
    if not isinstance(value, list):
        raise InvalidResultError("criterion_evidence must be an array")
    rows: list[CriterionEvidence] = []
    seen: set[str] = set()
    for item in value:
        row = _object(item)
        if row.keys() != {"id", "result", "evidence"}:
            raise InvalidResultError("Invalid criterion evidence fields")
        identifier = _text(row["id"], field="criterion id")
        if identifier in seen:
            raise InvalidResultError(f"Duplicate criterion: {identifier}")
        seen.add(identifier)
        rows.append(
            CriterionEvidence(
                id=identifier,
                result=CriterionResult(_text(row["result"], field="result")),
                evidence=_text(row["evidence"], field="criterion evidence"),
            )
        )
    return tuple(rows)


def _validate_review(
    result: WorkerResult,
    *,
    review: bool,
    expected_criteria: tuple[str, ...],
) -> None:
    if result.verdict is None:
        if review or expected_criteria or result.criterion_evidence:
            raise InvalidResultError("Review requires a verdict")
        return
    ids = {row.id for row in result.criterion_evidence}
    if not ids or expected_criteria and ids != set(expected_criteria):
        raise InvalidResultError("Review requires all assigned criteria")
    if result.verdict is Verdict.APPROVED and (
        result.status is not Status.COMPLETED
        or any(
            row.result is not CriterionResult.PASS
            for row in result.criterion_evidence
        )
    ):
        raise InvalidResultError("Approval conflicts with review evidence")


def validate_result(
    value: object,
    *,
    review: bool = False,
    expected_criteria: tuple[str, ...] = (),
) -> WorkerResult:
    """Validate decoded work facts with host-supplied review requirements."""
    record = _object(value)
    required = {"status", "summary"}
    optional = {
        "evidence",
        "blockers",
        "details",
        "findings",
        "recommendations",
        "next_steps",
        "verdict",
        "criterion_evidence",
    }
    if required - record.keys() or record.keys() - required - optional:
        raise InvalidResultError("Unexpected or missing worker result fields")
    try:
        result = WorkerResult(
            status=Status(_text(record["status"], field="status")),
            summary=_text(record["summary"], field="summary"),
            evidence=_texts(record.get("evidence", []), field="evidence"),
            blockers=_texts(record.get("blockers", []), field="blockers"),
            details=_text(
                record.get("details", ""), field="details", optional=True
            ),
            findings=_text(
                record.get("findings", ""), field="findings", optional=True
            ),
            recommendations=_text(
                record.get("recommendations", ""),
                field="recommendations",
                optional=True,
            ),
            next_steps=_text(
                record.get("next_steps", ""), field="next_steps", optional=True
            ),
            verdict=(
                Verdict(_text(record["verdict"], field="verdict"))
                if "verdict" in record
                else None
            ),
            criterion_evidence=_criteria(record.get("criterion_evidence", [])),
        )
    except ValueError as error:
        raise InvalidResultError(str(error)) from error
    if result.status is Status.COMPLETED:
        if not (result.evidence or result.criterion_evidence):
            raise InvalidResultError("Completed handoff requires evidence")
        if result.blockers:
            raise InvalidResultError(
                "Completed handoff conflicts with blockers"
            )
    if result.status is Status.BLOCKED and not result.blockers:
        raise InvalidResultError("Blocked handoff requires blockers")
    _validate_review(result, review=review, expected_criteria=expected_criteria)
    return result


def parse_result(
    message: str,
    *,
    review: bool = False,
    expected_criteria: tuple[str, ...] = (),
) -> WorkerResult:
    """Parse exactly one bounded JSON object, rejecting duplicate fields."""
    try:
        if len(message.encode("utf-8")) > MAX_RESULT_BYTES:
            raise InvalidResultError("Worker result exceeds size limit")
        value: object = json.loads(
            message,
            object_pairs_hook=_unique_object,
            parse_constant=_invalid_constant,
        )
    except (ValueError, RecursionError) as error:
        raise InvalidResultError(str(error)) from error
    return validate_result(
        value, review=review, expected_criteria=expected_criteria
    )


def result_to_record(result: WorkerResult) -> dict[str, object]:
    """Return the validated result as a serializable JSON object."""
    record: dict[str, object] = {
        "status": result.status.value,
        "summary": result.summary,
    }
    for name, items in (
        ("evidence", result.evidence),
        ("blockers", result.blockers),
    ):
        if items:
            record[name] = list(items)
    for name, markdown in (
        ("details", result.details),
        ("findings", result.findings),
        ("recommendations", result.recommendations),
        ("next_steps", result.next_steps),
    ):
        if markdown:
            record[name] = markdown
    if result.verdict is not None:
        record["verdict"] = result.verdict.value
    if result.criterion_evidence:
        record["criterion_evidence"] = [
            {"id": row.id, "result": row.result.value, "evidence": row.evidence}
            for row in result.criterion_evidence
        ]
    return record


def render_summary(result: WorkerResult, *, context: HandoffContext) -> str:
    """Render the validated facts and trusted host context in fixed order."""
    sections: list[str] = [f"Status: {result.status.value}", result.summary]
    host_lines = [
        f"- {label}: {value}"
        for label, value in (
            ("Run", context.run_id),
            ("Parent", context.parent_id),
            ("Task", context.task_id),
            ("Assignment", context.assignment_id),
            ("Role", context.role),
            ("Owner", context.owner),
            ("Revision", context.revision),
            ("Settings", context.settings),
        )
        if value
    ]
    if host_lines:
        sections.append("## Assignment\n\n" + "\n".join(host_lines))
    for title, items in (
        ("Evidence", result.evidence),
        ("Blockers", result.blockers),
    ):
        if items:
            lines = ["- " + item.replace("\n", "\n  ") for item in items]
            sections.append(f"## {title}\n\n" + "\n".join(lines))
    details = render_details(result)
    if details:
        sections.append(details)
    return "\n\n".join(sections) + "\n"


def render_details(result: WorkerResult) -> str:
    """Render review facts and optional Markdown for a details panel."""
    sections: list[str] = []
    if result.verdict is not None:
        sections.append(f"Verdict: {result.verdict.value}")
    if result.criterion_evidence:
        lines = [
            f"- {row.id} ({row.result.value}): "
            + row.evidence.replace("\n", "\n  ")
            for row in result.criterion_evidence
        ]
        sections.append("## Criterion evidence\n\n" + "\n".join(lines))
    for heading, markdown in (
        ("Details", result.details),
        ("Findings", result.findings),
        ("Recommendations", result.recommendations),
        ("Next steps", result.next_steps),
    ):
        if markdown:
            sections.append(f"## {heading}\n\n{markdown}")
    return "\n\n".join(sections)


def safe_diagnostic(error: Exception) -> str:
    """Escape diagnostic characters that could manipulate terminal output."""
    return "".join(
        char if char.isprintable() else ascii(char)[1:-1] for char in str(error)
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Validate a result file and print its deterministic human summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message", type=pathlib.Path)
    parser.add_argument("--assignment-id", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--settings", required=True)
    parser.add_argument("--parent-id", default="")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--owner", default="")
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--criterion", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        with args.message.open("rb") as source:
            message = source.read(MAX_RESULT_BYTES + 1).decode("utf-8")
        result = parse_result(
            message, review=args.review, expected_criteria=tuple(args.criterion)
        )
        context = HandoffContext(
            assignment_id=args.assignment_id,
            task_id=args.task_id,
            role=args.role,
            revision=args.revision,
            settings=args.settings,
            parent_id=args.parent_id,
            run_id=args.run_id,
            owner=args.owner,
        )
        print(render_summary(result, context=context), end="")
    except (OSError, ValueError) as error:
        print(
            f"Rejected worker result: {safe_diagnostic(error)}", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

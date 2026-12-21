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
import re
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


# The portable reader implements only the schema vocabulary used by the handoff
# contract. Changes to that vocabulary require an explicit reader update.
_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
_SCHEMA_FILENAME = "handoff.schema.json"
_SCHEMA_TYPES = {"object": dict, "array": list, "string": str}
_SCHEMA_KEY_TYPES = {
    "$schema": str,
    "$defs": dict,
    "$ref": str,
    "title": str,
    "description": str,
    "type": str,
    "properties": dict,
    "required": list,
    "additionalProperties": bool,
    "const": str,
    "enum": list,
    "items": dict,
    "pattern": str,
    "minItems": int,
    "maxItems": int,
    "allOf": list,
    "anyOf": list,
    "if": dict,
    "then": dict,
}


def _schema_path() -> pathlib.Path:
    module = pathlib.Path(__file__).resolve()
    if module.name == "workflow_handoff.py":
        return module.parents[1] / "schemas" / _SCHEMA_FILENAME
    parent = module.parents[1]
    # An installed wheel may have a target directory named src. Its adjacent
    # distribution metadata distinguishes that layout from a source checkout.
    if parent.name == "src" and not any(
        parent.glob("workflow_monitor-*.dist-info")
    ):
        return module.parents[2] / "schemas" / _SCHEMA_FILENAME
    return parent / _SCHEMA_FILENAME


def _schema_children(schema: dict[str, object]) -> list[object]:
    children: list[object] = []
    for keyword in ("$defs", "properties"):
        children.extend(_object(schema.get(keyword, {})).values())
    for keyword in ("allOf", "anyOf"):
        if keyword in schema:
            group = cast(list[object], schema[keyword])
            if not group:
                raise ValueError(f"Empty schema {keyword}")
            children.extend(group)
    for keyword in ("items", "if", "then"):
        if keyword in schema:
            children.append(schema[keyword])
    return children


def _schema_reference(
    reference: str, definitions: dict[str, object]
) -> dict[str, object]:
    prefix = "#/$defs/"
    name = reference[len(prefix) :]
    if (
        not reference.startswith(prefix)
        or re.fullmatch(r"[A-Za-z0-9_-]+", name) is None
        or name not in definitions
    ):
        raise ValueError(f"Unsupported schema reference: {reference}")
    return _object(definitions[name])


def _check_schema(
    schema: dict[str, object],
    definitions: dict[str, object],
    references: tuple[str, ...] = (),
    *,
    root: bool = False,
) -> None:
    if not root and {"$schema", "$defs"} & schema.keys():
        raise ValueError("Schema dialect and definitions must be at the root")
    for keyword, value in schema.items():
        if keyword not in _SCHEMA_KEY_TYPES:
            raise ValueError(f"Unsupported schema keyword: {keyword}")
        if type(value) is not _SCHEMA_KEY_TYPES[keyword]:
            raise ValueError(f"Invalid schema keyword value: {keyword}")
    if "type" in schema and schema["type"] not in _SCHEMA_TYPES:
        raise ValueError("Unsupported schema type")
    for keyword in ("enum", "required"):
        if keyword in schema:
            values = cast(list[object], schema[keyword])
            if not all(isinstance(item, str) for item in values):
                raise ValueError(f"Unsupported schema {keyword} values")
            if keyword == "required" and len(values) != len(set(values)):
                raise ValueError("Duplicate schema required values")
            if keyword == "enum" and not values:
                raise ValueError("Empty schema enum")
    for keyword in ("minItems", "maxItems"):
        if keyword in schema and cast(int, schema[keyword]) < 0:
            raise ValueError(f"Invalid schema {keyword}")
    if "pattern" in schema:
        re.compile(cast(str, schema["pattern"]))
    if ("if" in schema) != ("then" in schema):
        raise ValueError("Schema requires paired if and then")
    if "$ref" in schema:
        reference = cast(str, schema["$ref"])
        if reference in references:
            raise ValueError(f"Cyclic schema reference: {reference}")
        _check_schema(
            _schema_reference(reference, definitions),
            definitions,
            (*references, reference),
        )
    for child in _schema_children(schema):
        _check_schema(_object(child), definitions, references)


def _load_schema() -> dict[str, object]:
    try:
        schema = _object(
            json.loads(
                _schema_path().read_text(encoding="utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_invalid_constant,
            )
        )
        if schema.get("$schema") != _SCHEMA_DIALECT:
            raise ValueError("Unsupported handoff schema dialect")
        if (
            schema.get("type") != "object"
            or not {"properties", "required", "additionalProperties"}
            <= schema.keys()
        ):
            raise ValueError("Expected an object handoff schema")
        _check_schema(schema, _object(schema.get("$defs", {})), root=True)
    except (OSError, ValueError, RecursionError, re.error) as error:
        raise InvalidResultError(f"Invalid handoff schema: {error}") from error
    return schema


def _object_violation(
    schema: dict[str, object],
    value: dict[str, object],
    definitions: dict[str, object],
    field: str,
) -> str | None:
    properties = _object(schema.get("properties", {}))
    if (
        set(cast(list[str], schema.get("required", []))) - value.keys()
        or schema.get("additionalProperties") is False
        and value.keys() - properties.keys()
    ):
        return str(schema.get("title", f"Invalid fields in {field}"))
    for name, child in properties.items():
        if name in value:
            label = name
            if field == "criterion_evidence":
                label = {
                    "id": "criterion id",
                    "evidence": "criterion evidence",
                }.get(name, name)
            problem = _schema_violation(
                _object(child), value[name], definitions, label
            )
            if problem is not None:
                return problem
    return None


def _array_violation(
    schema: dict[str, object],
    value: list[object],
    definitions: dict[str, object],
    field: str,
) -> str | None:
    if len(value) < cast(int, schema.get("minItems", 0)) or (
        "maxItems" in schema and len(value) > cast(int, schema["maxItems"])
    ):
        return f"Invalid array length: {field}"
    if "items" in schema:
        for item in value:
            problem = _schema_violation(
                _object(schema["items"]), item, definitions, field
            )
            if problem is not None:
                return problem
    return None


def _type_violation(schema_type: str, field: str) -> str:
    if schema_type == "array":
        if field == "criterion_evidence":
            return "criterion_evidence must be an array"
        return f"{field} must be an array of strings"
    if schema_type == "object":
        return "Expected a JSON object"
    return f"{field} requires nonempty text"


def _schema_violation(
    schema: dict[str, object],
    value: object,
    definitions: dict[str, object],
    field: str,
) -> str | None:
    if "$ref" in schema:
        referenced = _schema_reference(cast(str, schema["$ref"]), definitions)
        problem = _schema_violation(referenced, value, definitions, field)
        if problem is not None:
            return problem
    if "type" in schema:
        schema_type = cast(str, schema["type"])
        if not isinstance(value, _SCHEMA_TYPES[schema_type]):
            return _type_violation(schema_type, field)
    if "enum" in schema and value not in cast(list[str], schema["enum"]):
        return f"{value!r} is not a valid {schema.get('title', field)}"
    if "const" in schema and schema["const"] != value:
        return f"Invalid value for {field}"
    if (
        isinstance(value, str)
        and "pattern" in schema
        and re.search(cast(str, schema["pattern"]), value) is None
    ):
        return f"{field} requires nonempty text"
    if isinstance(value, dict):
        problem = _object_violation(schema, _object(value), definitions, field)
        if problem is not None:
            return problem
    if isinstance(value, list):
        problem = _array_violation(
            schema, cast(list[object], value), definitions, field
        )
        if problem is not None:
            return problem
    return _conditional_violation(schema, value, definitions, field)


def _conditional_violation(
    schema: dict[str, object],
    value: object,
    definitions: dict[str, object],
    field: str,
) -> str | None:
    for child in cast(list[object], schema.get("allOf", [])):
        problem = _schema_violation(_object(child), value, definitions, field)
        if problem is not None:
            return problem
    if "anyOf" in schema and all(
        _schema_violation(_object(child), value, definitions, field) is not None
        for child in cast(list[object], schema["anyOf"])
    ):
        return str(schema.get("title", f"Invalid value for {field}"))
    if (
        "if" in schema
        and _schema_violation(_object(schema["if"]), value, definitions, field)
        is None
    ):
        consequence = _object(schema["then"])
        problem = _schema_violation(consequence, value, definitions, field)
        if problem is not None:
            return str(consequence.get("title", problem))
    return None


def _text(value: object, *, field: str) -> str:
    # This guard protects the typed API if a future schema permits other types.
    if not isinstance(value, str):
        raise InvalidResultError(f"Cannot represent {field} as text")
    text = value
    if any(
        unicodedata.category(char).startswith("C") and char not in "\n\t"
        for char in text
    ):
        raise InvalidResultError(f"{field} contains invalid text characters")
    return text if text.strip() else ""


def _texts(value: object, *, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise InvalidResultError(f"Cannot represent {field} as a text array")
    return tuple(_text(item, field=field) for item in value)


def _criteria(value: object) -> tuple[CriterionEvidence, ...]:
    if not isinstance(value, list):
        raise InvalidResultError(
            "Cannot represent criterion_evidence as an array"
        )
    rows: list[CriterionEvidence] = []
    seen: set[str] = set()
    for item in value:
        row = _object(item)
        if row.keys() - {
            field.name for field in dataclasses.fields(CriterionEvidence)
        }:
            raise InvalidResultError(
                "Cannot represent additional criterion evidence fields"
            )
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
        if review or expected_criteria:
            raise InvalidResultError("Review requires a verdict")
        return
    ids = {row.id for row in result.criterion_evidence}
    if expected_criteria and ids != set(expected_criteria):
        raise InvalidResultError("Review requires all assigned criteria")


def validate_result(
    value: object,
    *,
    review: bool = False,
    expected_criteria: tuple[str, ...] = (),
) -> WorkerResult:
    """Validate decoded work facts with host-supplied review requirements."""
    record = _object(value)
    schema = _load_schema()
    definitions = _object(schema.get("$defs", {}))
    problem = _schema_violation(schema, record, definitions, "worker result")
    if problem is not None:
        raise InvalidResultError(problem)
    # Preserve every admitted field in the existing typed result. Schema
    # extensions requiring a different data model must also update that model.
    if record.keys() - {
        field.name for field in dataclasses.fields(WorkerResult)
    }:
        raise InvalidResultError(
            "Cannot represent additional worker result fields"
        )
    try:
        result = WorkerResult(
            status=Status(_text(record["status"], field="status")),
            summary=_text(record["summary"], field="summary"),
            evidence=_texts(record.get("evidence", []), field="evidence"),
            blockers=_texts(record.get("blockers", []), field="blockers"),
            details=_text(record.get("details", ""), field="details"),
            findings=_text(record.get("findings", ""), field="findings"),
            recommendations=_text(
                record.get("recommendations", ""),
                field="recommendations",
            ),
            next_steps=_text(record.get("next_steps", ""), field="next_steps"),
            verdict=(
                Verdict(_text(record["verdict"], field="verdict"))
                if "verdict" in record
                else None
            ),
            criterion_evidence=_criteria(record.get("criterion_evidence", [])),
        )
    except KeyError as error:
        raise InvalidResultError(
            f"Missing field required by typed result: {error}"
        ) from error
    except ValueError as error:
        raise InvalidResultError(str(error)) from error
    _validate_review(result, review=review, expected_criteria=expected_criteria)
    normalized = result_to_record(result)
    if normalized != record:
        problem = _schema_violation(
            schema, normalized, definitions, "worker result"
        )
        if problem is not None:
            raise InvalidResultError(
                f"Normalized worker result fails schema: {problem}"
            )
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

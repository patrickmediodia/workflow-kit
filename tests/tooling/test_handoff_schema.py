"""Check the portable JSON Schema against Python and adopted tools."""

import itertools
import json
import pathlib
import shutil
import subprocess
import sys
from typing import cast

import jsonschema
import pytest

from workflow_monitor import handoff

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "schemas/handoff.schema.json"
SAMPLES = ROOT / "examples/handoffs"
DECISION = {"status": "Needs decision", "summary": "Choose a version."}
PASS_ROW = {"id": "AC-1", "result": "pass", "evidence": "Output"}
FAIL_ROW = {**PASS_ROW, "result": "fail"}


@pytest.fixture
def schema() -> dict[str, object]:
    """Load the independently validated Draft 2020-12 schema."""
    value: object = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    result = cast(dict[str, object], value)
    assert result["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    jsonschema.Draft202012Validator.check_schema(result)
    return result


@pytest.fixture
def validator(schema: dict[str, object]) -> jsonschema.Draft202012Validator:
    """Build an independent standard JSON Schema validator."""
    return jsonschema.Draft202012Validator(schema)


def _parity(validator: jsonschema.Draft202012Validator, record: object) -> bool:
    """Assert decoded shape agreement, excluding host-only checks."""
    valid = validator.is_valid(record)
    message = json.dumps(record)
    try:
        parsed = handoff.parse_result(message)
    except handoff.InvalidResultError as error:
        assert not valid, (record, error)
    else:
        assert valid, record
        assert validator.is_valid(handoff.result_to_record(parsed)), record
    return valid


def test_examples(validator: jsonschema.Draft202012Validator) -> None:
    """All published worker examples and their round trips conform."""
    samples = sorted(SAMPLES.glob("*.json"))
    assert samples
    for sample in samples:
        message = sample.read_text(encoding="utf-8")
        record: object = json.loads(message)
        assert _parity(validator, record), sample.name
        assert isinstance(record, dict)
        if "verdict" in record:
            result = handoff.parse_result(
                message, review=True, expected_criteria=("AC-1",)
            )
            assert validator.is_valid(handoff.result_to_record(result))


def test_conditional_parity(
    validator: jsonschema.Draft202012Validator,
) -> None:
    """Compare status, evidence, blocker and review combinations."""
    evidence_options: tuple[dict[str, object], ...] = (
        {},
        {"evidence": []},
        {"evidence": ["Output"]},
    )
    blocker_options: tuple[dict[str, object], ...] = (
        {},
        {"blockers": []},
        {"blockers": ["No runner"]},
    )
    verdict_options: tuple[dict[str, object], ...] = (
        {},
        {"verdict": "approved"},
        {"verdict": "changes requested"},
        {"verdict": "blocked"},
        {"verdict": "pending"},
        {"verdict": "unknown"},
    )
    criteria_options: tuple[dict[str, object], ...] = (
        {},
        {"criterion_evidence": []},
        {"criterion_evidence": [PASS_ROW]},
        {"criterion_evidence": [FAIL_ROW]},
        {"criterion_evidence": [{**PASS_ROW, "result": "unverified"}]},
        {"criterion_evidence": [PASS_ROW, {**FAIL_ROW, "id": "AC-2"}]},
    )
    for status, evidence, blockers, verdict, criteria in itertools.product(
        ("Completed", "Blocked", "Needs decision", "unknown"),
        evidence_options,
        blocker_options,
        verdict_options,
        criteria_options,
    ):
        _parity(
            validator,
            {
                **DECISION,
                "status": status,
                **evidence,
                **blockers,
                **verdict,
                **criteria,
            },
        )


@pytest.mark.parametrize(
    ("record", "valid"),
    (
        (DECISION, True),
        ({**DECISION, "details": " \n\t"}, True),
        ({**DECISION, "details": "- **Choice**\n- Option"}, True),
        ({**DECISION, "summary": "Résumé: 測試"}, True),
        ({**DECISION, "summary": " \t\n\u00a0"}, False),
        ({**DECISION, "summary": ""}, False),
        ({**DECISION, "summary": False}, False),
        ({**DECISION, "details": None}, False),
        ({**DECISION, "next_steps": []}, False),
        ({**DECISION, "findings": {}}, False),
        ({**DECISION, "recommendations": 5}, False),
        ({**DECISION, "evidence": "Output"}, False),
        ({**DECISION, "evidence": [""]}, False),
        ({**DECISION, "blockers": [None]}, False),
        ({**DECISION, "assignment_id": "worker-assignment"}, False),
        ({**DECISION, "role": "reviewer"}, False),
        ({**DECISION, "unknown": "field"}, False),
        ({"status": "Needs decision"}, False),
        ({"summary": "Missing status"}, False),
        ([], False),
        (None, False),
    ),
)
def test_shape_parity(
    validator: jsonschema.Draft202012Validator, record: object, valid: bool
) -> None:
    """Cover required fields, text, types and undeclared properties."""
    assert _parity(validator, record) == valid


@pytest.mark.parametrize(
    "row",
    (
        {},
        {"id": "AC-1", "result": "pass"},
        {**PASS_ROW, "result": "unknown"},
        {**PASS_ROW, "id": " "},
        {**PASS_ROW, "evidence": False},
        {**PASS_ROW, "unknown": "field"},
        "Output",
    ),
)
def test_invalid_criterion_rows(
    validator: jsonschema.Draft202012Validator, row: object
) -> None:
    """Reject malformed criterion evidence even in review completions."""
    assert not _parity(
        validator,
        {
            "status": "Completed",
            "summary": "Reviewed",
            "verdict": "approved",
            "criterion_evidence": [row],
        },
    )


@pytest.mark.parametrize(
    ("record", "review", "criteria"),
    (
        (DECISION, True, ()),
        (DECISION, False, ("AC-1",)),
        (
            {
                "status": "Completed",
                "summary": "Reviewed",
                "verdict": "approved",
                "criterion_evidence": [PASS_ROW],
            },
            True,
            ("AC-1", "AC-2"),
        ),
        (
            {
                "status": "Completed",
                "summary": "Reviewed",
                "verdict": "approved",
                "criterion_evidence": [
                    PASS_ROW,
                    {**PASS_ROW, "evidence": "Other output"},
                ],
            },
            True,
            ("AC-1",),
        ),
    ),
)
def test_trusted_context_checks(
    validator: jsonschema.Draft202012Validator,
    record: object,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Role requirements, assigned criteria and unique IDs use Python checks."""
    assert validator.is_valid(record)
    with pytest.raises(handoff.InvalidResultError):
        handoff.parse_result(
            json.dumps(record), review=review, expected_criteria=criteria
        )


@pytest.mark.parametrize(
    "message",
    (
        (
            '{"status":"Needs decision","status":"Needs decision",'
            '"summary":"Choice"}'
        ),
        '{"status":"Needs decision","summary":"Choose \\u001b version"}',
        '{"status":"Needs decision","summary":"Choose \\ud800 version"}',
        json.dumps(DECISION).ljust(handoff.MAX_RESULT_BYTES + 1),
    ),
    ids=("duplicate-key", "control-character", "surrogate", "byte-limit"),
)
def test_transport_checks(
    validator: jsonschema.Draft202012Validator, message: str
) -> None:
    """Strict transport and safe-text checks also guard schema-valid data."""
    assert validator.is_valid(json.loads(message))
    with pytest.raises(handoff.InvalidResultError):
        handoff.parse_result(message)


@pytest.fixture
def adoption(tmp_path: pathlib.Path) -> pathlib.Path:
    """Copy the portable script and schema into a consumer project."""
    project = tmp_path / "adopted"
    (project / "scripts").mkdir(parents=True)
    (project / "schemas").mkdir()
    shutil.copyfile(
        ROOT / "src/workflow_monitor/handoff.py",
        project / "scripts/workflow_handoff.py",
    )
    shutil.copyfile(SCHEMA, project / "schemas/handoff.schema.json")
    return project


def _run_adopted(adoption: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Run the adopted helper using only stdlib from an unrelated cwd."""
    elsewhere = adoption.parent / "elsewhere"
    (elsewhere / "schemas").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SCHEMA, elsewhere / "schemas/handoff.schema.json")
    message = elsewhere / "reply.json"
    message.write_text(json.dumps(DECISION), encoding="utf-8")
    return subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            str(adoption / "scripts/workflow_handoff.py"),
            str(message),
            "--assignment-id",
            "assignment",
            "--task-id",
            "task",
            "--role",
            "worker",
            "--revision",
            "revision",
            "--settings",
            "Unverified",
        ],
        cwd=elsewhere,
        capture_output=True,
        text=True,
        check=False,
    )


def test_adopted_schema_is_authoritative(
    adoption: pathlib.Path, schema: dict[str, object]
) -> None:
    """Tightening the installed portable schema changes CLI acceptance."""
    result = _run_adopted(adoption)
    assert result.returncode == 0, result.stderr
    assert "Status: Needs decision" in result.stdout

    modified = {**schema, "required": ["status", "summary", "details"]}
    jsonschema.Draft202012Validator.check_schema(modified)
    assert not jsonschema.Draft202012Validator(modified).is_valid(DECISION)
    (adoption / "schemas/handoff.schema.json").write_text(
        json.dumps(modified), encoding="utf-8"
    )
    result = _run_adopted(adoption)
    assert result.returncode == 1, result.stderr
    assert not result.stdout
    assert "Rejected worker result" in result.stderr


def test_duplicate_schema_required_fields_fail_closed(
    adoption: pathlib.Path, schema: dict[str, object]
) -> None:
    """A duplicated required property makes the schema malformed."""
    modified = {**schema, "required": ["status", "summary", "summary"]}
    with pytest.raises(jsonschema.SchemaError):
        jsonschema.Draft202012Validator.check_schema(modified)
    (adoption / "schemas/handoff.schema.json").write_text(
        json.dumps(modified), encoding="utf-8"
    )
    result = _run_adopted(adoption)
    assert result.returncode == 1
    assert not result.stdout
    assert "Duplicate schema required values" in result.stderr


def test_unsupported_schema_keyword_fails_closed(
    adoption: pathlib.Path, schema: dict[str, object]
) -> None:
    """A standard keyword outside the supported vocabulary cannot be ignored."""
    modified = {**schema, "maxProperties": 100}
    jsonschema.Draft202012Validator.check_schema(modified)
    assert jsonschema.Draft202012Validator(modified).is_valid(DECISION)
    (adoption / "schemas/handoff.schema.json").write_text(
        json.dumps(modified), encoding="utf-8"
    )
    result = _run_adopted(adoption)
    assert result.returncode == 1
    assert not result.stdout
    assert "Unsupported schema keyword" in result.stderr


@pytest.mark.parametrize(
    "replacement",
    (
        None,
        "invalid JSON",
        "{}",
        (
            '{"$schema":"https://json-schema.org/draft/2020-12/schema",'
            '"type":"unsupported"}'
        ),
    ),
    ids=("missing", "malformed", "empty-schema", "invalid-type"),
)
def test_adopted_schema_errors_fail_closed(
    adoption: pathlib.Path, replacement: str | None
) -> None:
    """A valid schema in cwd cannot mask the broken adopted schema."""
    path = adoption / "schemas/handoff.schema.json"
    if replacement is None:
        path.unlink()
    else:
        path.write_text(replacement, encoding="utf-8")
    result = _run_adopted(adoption)
    assert result.returncode == 1
    assert not result.stdout
    assert "Rejected worker result" in result.stderr

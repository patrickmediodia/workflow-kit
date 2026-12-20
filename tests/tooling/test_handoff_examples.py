"""Validates optional fictional handoff fixtures against their schema."""

import json
import pathlib
from typing import cast

import jsonschema
import pytest

_EXAMPLES = (
    pathlib.Path(__file__).resolve().parents[2] / "examples" / "handoffs"
)
_DRAFT = "https://json-schema.org/draft/2020-12/schema"


def _read_object(filename: str) -> dict[str, object]:
    """Loads an object fixture with string keys."""
    value: object = json.loads(
        (_EXAMPLES / filename).read_text(encoding="utf-8")
    )
    assert isinstance(value, dict)
    assert all(isinstance(key, str) for key in value)
    return cast(dict[str, object], value)


def _read_records(filename: str) -> list[dict[str, object]]:
    """Loads an array of fixture record objects with string keys."""
    value: object = json.loads(
        (_EXAMPLES / filename).read_text(encoding="utf-8")
    )
    assert isinstance(value, list)
    assert all(
        isinstance(record, dict) and all(isinstance(key, str) for key in record)
        for record in value
    )
    return cast(list[dict[str, object]], value)


_SCHEMA = _read_object("handoff.schema.json")
_VALIDATOR = jsonschema.Draft202012Validator(_SCHEMA)
_COMPLETE = _read_records("complete.json")
_INCOMPLETE = _read_records("incomplete.json")
_SEMANTIC_GAPS = _read_records("semantic-gaps.json")


def test_declared_schema_and_stage_coverage() -> None:
    """Every declared stage has a complete and an incomplete fixture."""
    assert _SCHEMA["$schema"] == _DRAFT
    jsonschema.Draft202012Validator.check_schema(_SCHEMA)
    properties = _SCHEMA["properties"]
    assert isinstance(properties, dict)
    stage = properties["stage"]
    assert isinstance(stage, dict)
    stages = stage["enum"]
    assert isinstance(stages, list)
    assert all(isinstance(name, str) for name in stages)
    assert sorted(stages) == sorted(
        str(record["stage"]) for record in _COMPLETE
    )
    incomplete_stages = []
    for record in _INCOMPLETE:
        handoff = record["handoff"]
        assert isinstance(handoff, dict)
        incomplete_stages.append(handoff["stage"])
    assert sorted(stages) == sorted(incomplete_stages)


@pytest.mark.parametrize("handoff", _COMPLETE, ids=lambda item: item["stage"])
def test_complete_examples(handoff: dict[str, object]) -> None:
    """A structurally complete example passes the schema checks."""
    _VALIDATOR.validate(handoff)


@pytest.mark.parametrize(
    "record", _INCOMPLETE, ids=lambda item: item["missing"]
)
def test_missing_required_evidence(record: dict[str, object]) -> None:
    """Rejects the example for the intended missing evidence field only."""
    handoff = record["handoff"]
    missing = record["missing"]
    assert isinstance(missing, str)
    assert isinstance(handoff, dict)
    evidence = handoff["evidence"]
    assert isinstance(evidence, dict)
    assert missing not in evidence

    errors = list(_VALIDATOR.iter_errors(handoff))
    assert len(errors) == 1
    error = errors[0]
    assert error.validator == "required"
    assert list(error.path) == ["evidence"]
    assert error.message == f"{missing!r} is a required property"


@pytest.mark.parametrize(
    "record", _SEMANTIC_GAPS, ids=lambda item: item["case"]
)
def test_semantic_counterexamples_are_structurally_complete(
    record: dict[str, object],
) -> None:
    """Shows why a shape pass cannot establish readiness."""
    _VALIDATOR.validate(record["handoff"])

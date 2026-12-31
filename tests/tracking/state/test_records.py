"""Validate canonical record parsing independently of storage."""

import dataclasses

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"parent_id": "../escape"},
        {"run_id": "../escape"},
        {"sequence": False},
        {"revision": 0},
        {"event": "unknown"},
        {"event": "handoff"},
        {"updated_at": "2026-12-20"},
        {"progress": "planned"},
        {"evidence": [123]},
        {"acceptance": "approved"},
    ],
)
def test_reject_invalid_report_fields(change: dict[str, object]) -> None:
    """Validate every contract field used for lifecycle and identity."""
    data = records.report_data(fixtures.START)
    data.update(change)
    with pytest.raises(models.InvalidRecordError):
        records.parse_report(data)


def test_manifest_validation() -> None:
    """Require one schema and run-wide uniqueness across parents."""
    data = records.manifest_data(fixtures.MANIFEST)
    data["schema_version"] = 1
    with pytest.raises(models.InvalidRecordError, match="fields"):
        records.parse_manifest(data)
    with pytest.raises(models.InvalidRecordError, match="Duplicate parent"):
        records.parse_manifest(
            records.manifest_data(
                dataclasses.replace(
                    fixtures.MANIFEST,
                    parents=(fixtures.PARENT, fixtures.PARENT),
                )
            )
        )
    second = models.Parent("parent2", "Parent two", (fixtures.ASSIGNMENT,))
    with pytest.raises(models.InvalidRecordError, match="Duplicate task"):
        records.parse_manifest(
            records.manifest_data(
                dataclasses.replace(
                    fixtures.MANIFEST, parents=(fixtures.PARENT, second)
                )
            )
        )
    other = dataclasses.replace(fixtures.ASSIGNMENT, task_id="task2")
    with pytest.raises(models.InvalidRecordError, match="Duplicate assignment"):
        records.parse_manifest(
            records.manifest_data(
                dataclasses.replace(
                    fixtures.MANIFEST,
                    parents=(
                        fixtures.PARENT,
                        dataclasses.replace(second, tasks=(other,)),
                    ),
                )
            )
        )


@pytest.mark.parametrize(
    "parents",
    [
        [],
        [{"parent_id": "parent1", "title": "Parent", "tasks": []}],
        [{"parent_id": "../escape", "title": "Parent", "tasks": []}],
        [{**dataclasses.asdict(fixtures.PARENT), "title": "  "}],
        [{**dataclasses.asdict(fixtures.PARENT), "title": "inject\x1b"}],
        [{**dataclasses.asdict(fixtures.PARENT), "parents": []}],
        [
            {
                **dataclasses.asdict(fixtures.PARENT),
                "tasks": [{"task_id": "task1"}],
            }
        ],
        [
            {
                **dataclasses.asdict(fixtures.PARENT),
                "tasks": [
                    {**dataclasses.asdict(fixtures.ASSIGNMENT), "owner": " "},
                ],
            }
        ],
        [
            {
                **dataclasses.asdict(fixtures.PARENT),
                "tasks": [
                    {
                        **dataclasses.asdict(fixtures.ASSIGNMENT),
                        "title": "\u202efake",
                    },
                ],
            }
        ],
        [
            {
                **dataclasses.asdict(fixtures.PARENT),
                "tasks": [
                    {
                        **dataclasses.asdict(fixtures.ASSIGNMENT),
                        "revision": True,
                    },
                ],
            }
        ],
    ],
)
def test_invalid_manifest_parents(parents: object) -> None:
    """Reject incomplete, malformed and unsafe hierarchy fields."""
    with pytest.raises(models.InvalidRecordError):
        records.parse_manifest(
            {"run_id": "run1", "revision": 1, "parents": parents}
        )


_HANDOFF = {
    "event": "handoff",
    "progress": "done",
    "handoff": "Completed",
    "summary": "Checked",
    "evidence": ["log"],
}
_FIELDS = "Unexpected or missing record fields"
_LIFECYCLE = "Unknown lifecycle value"
_PLANNED = "Only the manifest specifies planned progress"
_INCONSISTENT = "Progress inconsistent with lifecycle event"
_NO_OUTCOME = "Handoff event requires an outcome"
_STRING = "Expected a string"
_NO_SUMMARY = "Handoff requires a meaningful summary"
_NO_EVIDENCE = "Completed handoff requires evidence"
_NO_BLOCKERS = "Blocked handoff requires blockers"
_PRESERVE = "Progress event must preserve current progress"


@pytest.mark.parametrize(
    ("message", "change"),
    [
        (_FIELDS, {"extra": 1}),
        (_LIFECYCLE, {"progress": "unknown"}),
        (_LIFECYCLE, {"handoff": ""}),
        (_PLANNED, {"progress": "planned", "event": "progress"}),
        (_INCONSISTENT, {"progress": "blocked"}),
        (_INCONSISTENT, {"event": "block"}),
        (_INCONSISTENT, {"event": "resume", "progress": "blocked"}),
        (_INCONSISTENT, {"event": "early-exit"}),
        (_NO_OUTCOME, {"event": "handoff"}),
        (_STRING, {"summary": 1}),
        (_STRING, {"evidence": [1]}),
        (_STRING, {"blockers": [1]}),
        (_STRING, {"details": 1}),
        (_NO_SUMMARY, _HANDOFF | {"summary": " "}),
        (_NO_SUMMARY, {"event": "progress", "handoff": "Completed"}),
        (_NO_EVIDENCE, _HANDOFF | {"evidence": [" "]}),
        (_NO_BLOCKERS, _HANDOFF | {"handoff": "Blocked", "blockers": [" "]}),
        ("Invalid identifier", {"run_id": "../escape"}),
        ("Invalid timestamp", {"updated_at": "today"}),
        (_PRESERVE, {"event": "progress"}),
        # Two broken rules: the earlier check reports.
        (_FIELDS, {"extra": 1, "progress": "unknown"}),
        (_LIFECYCLE, {"progress": "planned", "event": "unknown"}),
        (_PLANNED, {"progress": "planned"}),
        (_NO_OUTCOME, {"event": "handoff", "summary": 1}),
        (_STRING, _HANDOFF | {"summary": " ", "details": 1}),
        (_NO_SUMMARY, _HANDOFF | {"summary": " ", "evidence": []}),
        (_NO_EVIDENCE, _HANDOFF | {"evidence": [], "run_id": "../escape"}),
    ],
)
def test_rejected_report_names_the_first_broken_rule(
    message: str, change: dict[str, object]
) -> None:
    """Reject each invalid field combination with its message, in order."""
    data = records.report_data(fixtures.START) | change
    with pytest.raises(models.InvalidRecordError) as error:
        records.parse_report(data)
    assert str(error.value) == message


@pytest.mark.parametrize("field", ["updated_at", "event", "sequence"])
def test_report_requires_each_identity_field(field: str) -> None:
    """A missing required field is reported as a field error."""
    data = records.report_data(fixtures.START)
    del data[field]
    with pytest.raises(models.InvalidRecordError, match=_FIELDS):
        records.parse_report(data)


def test_report_normalizes_narrative_fields() -> None:
    """Summaries are one line, details keep lines and controls are removed."""
    report = records.parse_report(
        records.report_data(fixtures.START)
        | {
            "summary": "one\ntwo",
            "details": "one\ntwo",
            "evidence": ["a\x1bb"],
            "blockers": ["c\nd"],
        }
    )
    assert report.summary == "one\ufffdtwo"
    assert report.details == "one\ntwo"
    assert report.evidence == ("a\ufffdb",)
    assert report.blockers == ("c\ufffdd",)


def _steps_data() -> dict[str, object]:
    data = records.manifest_data(fixtures.MANIFEST)
    data["decisions"] = {
        "task1": {
            "result": "accepted",
            "assignment_id": fixtures.ATTEMPT1,
            "sequence": 1,
            "decided_at": "2026-12-31T12:00:00+00:00",
            "covers": "Commit 1",
            "relied_on": {},
        }
    }
    return data


def test_a_saved_step_keeps_its_form() -> None:
    """Unused fields are left out, and the form parses to the same value."""
    manifest = records.parse_manifest(_steps_data())
    again = records.manifest_data(manifest)
    assert again["decisions"] == _steps_data()["decisions"]
    assert records.parse_manifest(again) == manifest
    assert manifest.uses_states


@pytest.mark.parametrize(
    "parts",
    [
        {},
        {"dependencies": {}},
        {"dependencies": {"task1": []}},
        {"decisions": {}},
    ],
)
def test_unused_parts_are_left_out(parts: dict[str, object]) -> None:
    """A run that uses no states is written as before."""
    data = records.manifest_data(fixtures.MANIFEST)
    manifest = records.parse_manifest(data | parts)
    assert manifest == fixtures.MANIFEST
    assert not manifest.uses_states
    assert records.manifest_data(manifest) == data


@pytest.mark.parametrize(
    "change",
    [
        {"result": "done"},
        {"assignment_id": fixtures.ATTEMPT2},
        {"decided_at": "today"},
        {"covers": "  "},
        {"covers": 1},
        {"covers": "x" * models.MAX_REPORT_BYTES},
        {"relied_on": []},
        {"relied_on": {"task1": "abc"}},
        {"sequence": 0},
        {"verdict": "fine"},
        {"by": "human"},
        {"record": ""},
        {"extra": "x"},
    ],
)
def test_reject_invalid_saved_steps(change: dict[str, object]) -> None:
    """Damaged or misplaced values are refused."""
    data = _steps_data()
    decisions = data["decisions"]
    assert isinstance(decisions, dict)
    decisions["task1"] |= change
    with pytest.raises(models.InvalidRecordError):
        records.parse_manifest(data)


@pytest.mark.parametrize("missing", ["covers", "sequence", "relied_on"])
def test_reject_a_saved_step_without_a_field(missing: str) -> None:
    """Each result has the fields that it needs."""
    data = _steps_data()
    decisions = data["decisions"]
    assert isinstance(decisions, dict)
    del decisions["task1"][missing]
    with pytest.raises(models.InvalidRecordError, match="fields"):
        records.parse_manifest(data)


@pytest.mark.parametrize(
    "parts",
    [
        {"dependencies": {"other": ["task1"]}},
        {"dependencies": {"task1": "task1"}},
        {"decisions": {"other": {}}},
        {"decisions": []},
    ],
)
def test_reject_parts_of_unknown_tasks(parts: dict[str, object]) -> None:
    """Dependencies and steps belong to tasks of the list."""
    data = records.manifest_data(fixtures.MANIFEST) | parts
    with pytest.raises(models.InvalidRecordError):
        records.parse_manifest(data)


def test_reject_an_unknown_task_kind() -> None:
    """Only the three kinds are read."""
    data = records.manifest_data(fixtures.MANIFEST)
    task = dataclasses.asdict(fixtures.ASSIGNMENT) | {"kind": "milestone"}
    data["parents"] = [{"parent_id": "p", "title": "P", "tasks": [task]}]
    with pytest.raises(models.InvalidRecordError, match="kind"):
        records.parse_manifest(data)


def test_step_texts_are_cleaned_like_a_report() -> None:
    """Terminal controls are replaced and line breaks removed."""
    data = _steps_data()
    decisions = data["decisions"]
    assert isinstance(decisions, dict)
    decisions["task1"]["covers"] = "a\x1b[31m\nb"
    ((_, step),) = records.parse_manifest(data).decisions
    assert step.covers == "a\ufffd[31m\ufffdb"

"""Validate canonical record parsing independently of storage."""

import dataclasses
import json
import pathlib
import re

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

_REFERENCE = pathlib.Path(__file__).parents[3] / "docs/monitor/reporting.md"


def test_documented_examples_are_valid_records() -> None:
    """The reference's examples parse, and its report fits its manifest."""
    blocks = re.findall(
        r"^```json\n(.*?)^```", _REFERENCE.read_text(), re.MULTILINE | re.DOTALL
    )
    manifest_example, report_example = (json.loads(block) for block in blocks)
    manifest = records.parse_manifest(manifest_example)
    report = records.parse_report(report_example)
    parent, assignment = next(manifest.iter_tasks())
    assert transitions.match_report(manifest, parent, assignment, report)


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

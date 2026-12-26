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

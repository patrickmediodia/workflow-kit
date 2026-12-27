"""Checks of a saved handoff, its messages and the verify command."""

import dataclasses
import functools
import inspect
import json
import pathlib
from unittest import mock

import pytest

from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import verify
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_HANDOFF = dataclasses.replace(
    fixtures.START,
    event=models.Event.HANDOFF,
    progress=models.Progress.DONE,
    handoff=models.Handoff.COMPLETED,
    summary="Checked",
    evidence=("log",),
)
_UNAVAILABLE = "Manifest or report unavailable"
_MISMATCH = "Report does not match current handoff"
_OUTCOME = "Handoff outcome unavailable"
_EVIDENCE = "Handoff evidence unavailable"


_changed = functools.partial(dataclasses.replace, _HANDOFF)


def _verify(report: models.Report | None) -> models.Report:
    store = mock.create_autospec(storage.StateStore, instance=True)
    store.read_current_report.return_value = report
    return verify.verify_handoff(
        store,
        verify.HandoffIdentity(
            run_id="run1",
            parent_id="parent1",
            task_id="task1",
            assignment_id=fixtures.ATTEMPT1,
            revision=1,
            sequence=1,
        ),
    )


@pytest.mark.parametrize(
    ("message", "report"),
    [
        (_UNAVAILABLE, None),
        (_MISMATCH, _changed(parent_id="other")),
        (_MISMATCH, _changed(task_id="other")),
        (_MISMATCH, _changed(revision=2)),
        (_MISMATCH, _changed(sequence=2)),
        (_MISMATCH, _changed(sequence=2, handoff=None)),
        (_OUTCOME, _changed(event=models.Event.PROGRESS)),
        (_OUTCOME, _changed(handoff=None)),
        (_OUTCOME, _changed(handoff=None, evidence=())),
        (_EVIDENCE, _changed(evidence=())),
        (_EVIDENCE, _changed(evidence=(" ",))),
    ],
)
def test_refused_handoff(message: str, report: models.Report | None) -> None:
    """Name the first reason a handoff cannot be inspected."""
    with pytest.raises(models.InvalidRecordError) as error:
        _verify(report)
    assert str(error.value) == message


def test_handoff_identity_takes_keyword_arguments_only() -> None:
    """The text fields cannot be swapped by position."""
    parameters = inspect.signature(verify.HandoffIdentity).parameters.values()
    assert {parameter.kind for parameter in parameters} == {
        inspect.Parameter.KEYWORD_ONLY
    }


def test_blocked_handoff_needs_no_evidence() -> None:
    """Only a completed handoff requires evidence references."""
    report = _changed(handoff=models.Handoff.BLOCKED, evidence=())
    assert _verify(report) == report


def test_handoff_verify_does_not_write(tmp_path: pathlib.Path) -> None:
    """No verification receipt is persisted on success or failure."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(handoff)
    directory = store.root / handoff.run_id
    before = {
        path.name: (
            path.stat().st_ino,
            path.stat().st_mtime_ns,
            path.read_bytes(),
        )
        for path in directory.iterdir()
    }
    assert support.verify_cli(store.root, handoff).returncode == 0
    assert (
        support.verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )
    after = {
        path.name: (
            path.stat().st_ino,
            path.stat().st_mtime_ns,
            path.read_bytes(),
        )
        for path in directory.iterdir()
    }
    assert before == after


@pytest.mark.parametrize("damage", ["missing", "sequence", "digest", "report"])
def test_handoff_without_freshness_is_unverified_after_restart(
    tmp_path: pathlib.Path, damage: str
) -> None:
    """Missing or incomplete committed receipts receive no credit."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        fixtures.START,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(handoff)
    path = store.root / handoff.run_id / models.STATE_NAME
    if damage == "missing":
        path.unlink()
    else:
        data = json.loads(path.read_text())
        del data["reports"][fixtures.ATTEMPT1][damage]
        path.write_text(json.dumps(data))
    result = support.verify_cli(store.root, handoff)
    assert result.returncode == 1
    assert not result.stdout


@pytest.mark.parametrize("handoff", list(models.Handoff))
def test_handoff_separate_from_acceptance(
    tmp_path: pathlib.Path, handoff: models.Handoff
) -> None:
    """Verification matches handoff identity without granting gate authority."""
    store = storage.StateStore(tmp_path / "root")
    report = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        handoff=handoff,
        progress=models.Progress.DONE,
        summary="Outcome reported",
        evidence=("check results",),
        blockers=("missing input",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        assert support.verify_cli(store.root, report).returncode == 1
        owner.write_report(report)
        newer = dataclasses.replace(report, sequence=2)
        owner.write_report(newer)
    assert support.verify_cli(store.root, report).returncode == 1
    result = support.verify_cli(store.root, newer)
    assert result.returncode == 0, result.stderr
    assert records.parse_report(json.loads(result.stdout)) == newer
    assert "Acceptance remains pending" in result.stderr
    assert store.read_current_report("run1", fixtures.ATTEMPT1) == newer
    data = records.report_data(newer)
    data["acceptance"] = "approved"
    with pytest.raises(models.InvalidRecordError, match="fields"):
        records.parse_report(data)

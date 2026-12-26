"""Checks of a saved handoff receipt, their messages and their order."""

import dataclasses
import functools
from unittest import mock

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import verify
from workflow_kit.tracking.state import models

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


def test_blocked_handoff_needs_no_evidence() -> None:
    """Only a completed handoff requires evidence references."""
    report = _changed(handoff=models.Handoff.BLOCKED, evidence=())
    assert _verify(report) == report

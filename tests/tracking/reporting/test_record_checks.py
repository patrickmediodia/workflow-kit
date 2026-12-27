"""Checks of saved and pending updates in a host work record."""

import dataclasses
import functools
import pathlib

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.state import models

_BINDING = host.Binding(
    "session",
    "run1",
    "parent1",
    "task1",
    fixtures.ATTEMPT1,
    1,
    owner="worker",
)
_SAVED = host.Prepared("start", None, fixtures.START)
_NEXT = dataclasses.replace(
    fixtures.START, sequence=2, event=models.Event.PROGRESS
)
_PENDING = host.Prepared("next", "start", _NEXT)
_RECORD = host.AttemptRecord(_BINDING, _SAVED, _PENDING)

_IDENTITY = "Missing work record identity"
_BOUND = "Work record report binding mismatch"
_UNVALIDATED = "Unvalidated saved handoff"
_FACTS = "Saved handoff facts mismatch"
_ORDER = "Work record pending order mismatch"
_PRESERVE = "Progress event must preserve current progress"


_binding = functools.partial(dataclasses.replace, _BINDING)
_saved_update = functools.partial(dataclasses.replace, _SAVED)
_pending_update = functools.partial(dataclasses.replace, _PENDING)
_report = functools.partial(dataclasses.replace, _NEXT)


def _bound(**changes: object) -> host.AttemptRecord:
    return dataclasses.replace(_RECORD, binding=_binding(**changes))


def _saved(**changes: object) -> host.AttemptRecord:
    return dataclasses.replace(
        _RECORD,
        saved=_saved_update(**changes),
        pending=None,
    )


def _pending(**changes: object) -> host.AttemptRecord:
    return dataclasses.replace(_RECORD, pending=_pending_update(**changes))


_HANDOFF = dataclasses.replace(
    fixtures.START,
    event=models.Event.HANDOFF,
    progress=models.Progress.DONE,
    handoff=models.Handoff.COMPLETED,
    summary="Checked",
    evidence=("log",),
)
_HANDOFF_FACTS = host.HandoffFacts(
    models.Handoff.COMPLETED, "Other summary", evidence=("log",)
)


@pytest.mark.parametrize(
    ("message", "record"),
    [
        (_IDENTITY, _bound(owner=" ")),
        (_IDENTITY, _bound(session_id=" ")),
        (_BOUND, _bound(run_id="other")),
        (_BOUND, _bound(parent_id="other")),
        (_BOUND, _bound(task_id="other")),
        (_BOUND, _bound(assignment_id=fixtures.ATTEMPT2)),
        (_BOUND, _bound(revision=2)),
        (_BOUND, _saved(report=dataclasses.replace(_HANDOFF, revision=2))),
        (_BOUND, _pending(report=_report(task_id="other"))),
        (_UNVALIDATED, _saved(report=_HANDOFF)),
        (_UNVALIDATED, _saved(facts=_HANDOFF_FACTS)),
        (_UNVALIDATED, _saved(report=_HANDOFF, raw_handoff="Done")),
        (
            _UNVALIDATED,
            _pending(report=_report(handoff=models.Handoff.COMPLETED)),
        ),
        (
            _FACTS,
            _saved(report=_HANDOFF, raw_handoff="Done", facts=_HANDOFF_FACTS),
        ),
        (_ORDER, _pending(predecessor=None)),
        (_ORDER, _pending(predecessor="other")),
        (_ORDER, _pending(event_id="start")),
        (_ORDER, _pending(report=_report(sequence=3))),
        (
            _PRESERVE,
            _pending(report=_report(progress=models.Progress.BLOCKED)),
        ),
        (
            _PRESERVE,
            host.AttemptRecord(
                _BINDING,
                pending=host.Prepared(
                    "first",
                    None,
                    _report(sequence=1),
                ),
            ),
        ),
        # Each of these breaks two rules.
        (_BOUND, _pending(report=_report(task_id="other"), predecessor=None)),
        (
            _UNVALIDATED,
            host.AttemptRecord(
                _BINDING,
                _saved_update(report=_HANDOFF),
                _pending_update(report=_report(task_id="other")),
            ),
        ),
    ],
)
def test_inconsistent_record_is_refused_before_any_save(
    tmp_path: pathlib.Path, message: str, record: host.AttemptRecord
) -> None:
    """Each broken relation is named without reading or saving anything."""
    saves: list[host.AttemptRecord] = []
    with pytest.raises(models.InvalidRecordError) as error:
        host.reconcile(
            storage.StateStore(tmp_path), record, save_record=saves.append
        )
    assert str(error.value) == message
    assert not saves

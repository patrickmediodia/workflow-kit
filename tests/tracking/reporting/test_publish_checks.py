"""Check order, saves and messages of manifest publication."""

from collections.abc import Callable
import dataclasses
import json
import pathlib
from unittest import mock

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_OLD = fixtures.MANIFEST
_NEW = dataclasses.replace(_OLD, revision=2)
_NEWER = dataclasses.replace(_OLD, revision=3)
_ATTEMPTS = {fixtures.ATTEMPT1: None}
_RENAMED = fixtures.manifest_with_tasks(
    2, (dataclasses.replace(fixtures.ASSIGNMENT, title="Renamed"),)
)


class _Host:
    """One host's durable saves and a stand-in for the writer service."""

    def __init__(
        self, owner: storage.StateWriter, root: storage.StateStore
    ) -> None:
        self.owner = owner
        self.store = root
        self.events: list[object] = []
        self.answer: Callable[[models.Manifest], models.Manifest] = (
            owner.write_manifest
        )

    def send(
        self, _: storage.StateStore, update: models.Manifest
    ) -> dict[str, object]:
        self.events.append("publish")
        return records.manifest_data(self.answer(update))

    def publish(
        self,
        record: host.ManifestRecord,
        manifest: models.Manifest,
        attempts: dict[str, host.AttemptRecord | None] | None = None,
    ) -> host.ManifestRecord:
        with mock.patch.object(writer, "publish", self.send):
            return host.publish_manifest(
                self.store,
                record,
                manifest,
                attempts=_ATTEMPTS if attempts is None else attempts,
                callbacks=host.SaveCallbacks(
                    save_record=self.events.append,
                    save_manifest=self.events.append,
                ),
            )


@pytest.fixture
def work(state_writer: storage.StateWriter, tmp_path: pathlib.Path) -> _Host:
    """Publish the first manifest for a host that has saved it.

    Returns:
        The host and writer stand-in.
    """
    state_writer.write_manifest(_OLD)
    return _Host(state_writer, storage.StateStore(tmp_path))


def _record(
    saved: models.Manifest | None = _OLD,
    pending: models.Manifest | None = None,
) -> host.ManifestRecord:
    return host.ManifestRecord("run1", saved, pending)


def test_pending_intent_is_saved_before_publication(work: _Host) -> None:
    """Save the intent, publish it, then save the confirmation."""
    confirmed = work.publish(_record(), _NEW)
    assert confirmed == _record(_NEW)
    assert work.events == [_record(_OLD, _NEW), "publish", _record(_NEW)]


def test_unchanged_manifest_saves_and_sends_nothing(work: _Host) -> None:
    """A confirmed manifest needs no second publication."""
    assert work.publish(_record(), _OLD) == _record()
    assert work.events == []


def test_published_pending_manifest_is_confirmed(work: _Host) -> None:
    """Resume when the writer already holds the pending manifest."""
    work.owner.write_manifest(_NEW)
    assert work.publish(_record(_OLD, _NEW), _NEW) == _record(_NEW)
    assert work.events == ["publish", _record(_NEW)]


@pytest.mark.parametrize(
    ("message", "record", "manifest"),
    [
        (
            "Invalid manifest record run ID",
            host.ManifestRecord("../run"),
            dataclasses.replace(_NEW, revision=0),
        ),
        (
            "Expected a positive bounded integer",
            _record(),
            dataclasses.replace(_NEW, revision=0, run_id="run2"),
        ),
        (
            "Manifest record run mismatch",
            _record(),
            dataclasses.replace(_NEW, run_id="run2"),
        ),
        ("Reconcile the pending manifest first", _record(_OLD, _NEW), _NEWER),
        ("Saved manifest no longer matches state", _record(None), _NEW),
        ("Saved manifest no longer matches state", _record(_NEW), _NEW),
        ("Task title cannot change", _record(), _RENAMED),
    ],
)
def test_refused_before_any_save(
    work: _Host,
    message: str,
    record: host.ManifestRecord,
    manifest: models.Manifest,
) -> None:
    """Each check names its failure and leaves the host record alone."""
    with pytest.raises(models.InvalidRecordError) as error:
        work.publish(record, manifest, attempts={})
    assert str(error.value) == message
    assert work.events == []


def test_missing_attempt_records_are_refused(work: _Host) -> None:
    """Every current assignment must be supplied before the intent."""
    with pytest.raises(models.InvalidRecordError) as error:
        work.publish(_record(), _NEW, attempts={})
    assert str(error.value) == "Supply every current assignment record"
    assert work.events == []


def test_superseded_pending_manifest_is_refused(work: _Host) -> None:
    """A newer published manifest cannot be replaced by an older intent."""
    work.owner.write_manifest(_NEWER)
    with pytest.raises(models.InvalidRecordError) as error:
        work.publish(_record(_OLD, _NEW), _NEW)
    assert str(error.value) == "Pending manifest has been superseded"
    assert work.events == []


def test_pending_mismatch_is_named_before_supersession(work: _Host) -> None:
    """A different manifest than the pending one is refused first."""
    work.owner.write_manifest(_NEWER)
    with pytest.raises(models.InvalidRecordError) as error:
        work.publish(_record(_OLD, _NEW), _NEWER)
    assert str(error.value) == "Reconcile the pending manifest first"
    assert work.events == []


@pytest.mark.parametrize("run_id", ["run1", "run2"])
def test_size_is_checked_before_the_run(work: _Host, run_id: str) -> None:
    """An oversized manifest is refused whatever run it names."""
    oversized = dataclasses.replace(_NEW, run_id=run_id)
    size = len(json.dumps(records.manifest_data(oversized)))
    with (
        mock.patch.object(models, "MAX_MANIFEST_BYTES", size - 1),
        pytest.raises(models.InvalidRecordError) as error,
    ):
        work.publish(_record(), oversized)
    assert str(error.value) == "Manifest exceeds the size limit"
    assert work.events == []


@pytest.mark.parametrize("wrong", ["confirmation", "stored state"])
def test_unconfirmed_publication_keeps_the_intent(
    work: _Host, wrong: str
) -> None:
    """The confirmation and the stored manifest must both match."""

    def answer(update: models.Manifest) -> models.Manifest:
        if wrong == "confirmation":
            work.owner.write_manifest(update)
            return _OLD
        return update

    work.answer = answer
    with pytest.raises(models.InvalidRecordError) as error:
        work.publish(_record(), _NEW)
    assert str(error.value) == "Pending manifest is not current"
    assert work.events == [_record(_OLD, _NEW), "publish"]


def _refuse(_: models.Manifest) -> models.Manifest:
    raise models.ManifestRejectedError("refused")


def test_refusal_clears_the_intent_when_state_is_unchanged(
    work: _Host,
) -> None:
    """A definitive refusal restores the previous record."""
    work.answer = _refuse
    with pytest.raises(models.ManifestRejectedError):
        work.publish(_record(), _NEW)
    assert work.events == [_record(_OLD, _NEW), "publish", _record()]


def test_refusal_keeps_the_intent_of_a_published_manifest(
    work: _Host,
) -> None:
    """A manifest that was already visible stays pending."""
    work.owner.write_manifest(_NEW)
    work.answer = _refuse
    with pytest.raises(models.ManifestRejectedError):
        work.publish(_record(_OLD, _NEW), _NEW)
    assert work.events == ["publish"]


def test_refusal_keeps_an_intent_that_was_visible_before(work: _Host) -> None:
    """Only a manifest unseen before the refusal can be withdrawn."""
    work.owner.write_manifest(_NEW)
    work.answer = _refuse
    with (
        mock.patch.object(
            work.store, "read_manifest_checked", return_value=_OLD
        ),
        pytest.raises(models.ManifestRejectedError),
    ):
        work.publish(_record(_OLD, _NEW), _NEW)
    assert work.events == ["publish"]


def test_refusal_keeps_the_intent_when_state_moved_meanwhile(
    work: _Host,
) -> None:
    """A change during publication leaves the outcome uncertain."""

    def answer(update: models.Manifest) -> models.Manifest:
        work.owner.write_manifest(update)
        return _refuse(update)

    work.answer = answer
    with pytest.raises(models.ManifestRejectedError):
        work.publish(_record(), _NEW)
    assert work.events == [_record(_OLD, _NEW), "publish"]

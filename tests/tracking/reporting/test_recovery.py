"""Manifest recovery after refusals and restarts, and attempt boundaries."""

from collections.abc import Iterator
import contextlib
import dataclasses
import datetime
import json
import os
import pathlib
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def _assignment(task_id: str, revision: int = 1) -> models.Assignment:
    return models.Assignment(
        task_id, task_id, str(uuid.uuid4()), revision, "owner"
    )


def _manifest(run_id: str, *tasks: models.Assignment) -> models.Manifest:
    return models.Manifest(
        run_id, 1, (models.Parent("parent", "Parent", tasks),)
    )


def _revise(
    manifest: models.Manifest, *tasks: models.Assignment
) -> models.Manifest:
    return dataclasses.replace(
        manifest,
        revision=manifest.revision + 1,
        parents=(dataclasses.replace(manifest.parents[0], tasks=tasks),),
    )


def _refusal_fixture(
    store: storage.StateStore,
    reason: str,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[host.ManifestRecord, models.Manifest, models.Manifest]:
    original = _assignment("task")
    manifest = _manifest("run", original)
    with store.writer() as owner:
        owner.write_manifest(manifest)
        if reason == "another run":
            rejected = _manifest("new-run", original)
            corrected = _manifest("new-run", _assignment("task"))
            return host.ManifestRecord("new-run"), rejected, corrected
        if reason == "retired":
            current = _assignment("task", revision=2)
            manifest = _revise(manifest, current)
            owner.write_manifest(manifest)
            rejected = _revise(
                manifest, dataclasses.replace(original, revision=3)
            )
            corrected = _revise(manifest, _assignment("task", revision=3))
        else:
            added = _assignment("new-task")
            corrected = _revise(manifest, original, added)
            rejected = _revise(
                manifest, original, dataclasses.replace(added, title="x" * 4096)
            )
            monkeypatch.setattr(storage, "MAX_STATE_BYTES", 2048)
    return (
        host.ManifestRecord(manifest.run_id, saved=manifest),
        rejected,
        corrected,
    )


def _durable_callbacks(
    work: pathlib.Path, attempt_saves: list[host.AttemptRecord]
) -> host.SaveCallbacks:
    def save(record: host.ManifestRecord) -> None:
        work.write_text(json.dumps(host.manifest_record_data(record)))

    return host.SaveCallbacks(
        save_record=attempt_saves.append, save_manifest=save
    )


@contextlib.contextmanager
def _lost_refusal(reason: str) -> Iterator[None]:
    """Let the writer refuse each update, then lose the refusal."""
    publish = writer.publish

    def lose_refusal(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        with pytest.raises(models.ManifestRejectedError, match=reason):
            publish(destination, update)
        raise TimeoutError("Lost refusal")

    with mock.patch.object(writer, "publish", lose_refusal):
        yield


@pytest.mark.parametrize("reason", ["size limit", "retired", "another run"])
def test_definitive_manifest_refusal_can_be_corrected_after_restart(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    """Replay a lost refusal, restore prior durable intent, and correct it."""
    store = storage.StateStore(tmp_path / "root")
    record, rejected, corrected = _refusal_fixture(store, reason, monkeypatch)
    work = tmp_path / "manifest.json"
    prior = store.read_run(record.run_id)
    attempts: dict[str, host.AttemptRecord | None] = {}
    if record.saved is not None:
        attempts = {
            task.assignment_id: None for _, task in record.saved.iter_tasks()
        }
    attempt_saves: list[host.AttemptRecord] = []

    callbacks = _durable_callbacks(work, attempt_saves)

    with (
        monitor_support.server(store),
        _lost_refusal(reason),
        pytest.raises(TimeoutError, match="Lost refusal"),
    ):
        host.publish_manifest(
            store,
            record,
            rejected,
            attempts=attempts,
            callbacks=callbacks,
        )
    pending = host.parse_manifest_record(json.loads(work.read_text()))
    assert pending.pending == rejected
    assert pending.saved == record.saved
    assert store.read_run(record.run_id) == prior

    store = storage.StateStore(store.root)
    with monitor_support.server(store):
        with pytest.raises(models.ManifestRejectedError, match=reason):
            host.publish_manifest(
                store,
                pending,
                rejected,
                attempts=attempts,
                callbacks=callbacks,
            )
        restored = host.parse_manifest_record(json.loads(work.read_text()))
        assert restored == record
        assert store.read_run(record.run_id) == prior
        confirmed = host.publish_manifest(
            store,
            restored,
            corrected,
            attempts=attempts,
            callbacks=callbacks,
        )
        assert confirmed.saved == corrected
        assert confirmed.pending is None
        assert store.read_manifest(record.run_id) == corrected
        assert (
            host.parse_manifest_record(json.loads(work.read_text()))
            == confirmed
        )
    assert not attempt_saves


def test_manifest_refusal_with_ambiguous_absence_retains_intent(
    tmp_path: pathlib.Path,
) -> None:
    """A malformed candidate directory is not confirmation of an absent run."""
    store = storage.StateStore(tmp_path / "root")
    task = _assignment("task")
    with store.writer() as owner:
        owner.write_manifest(_manifest("other", task))
    rejected = _manifest("new-run", task)
    saves: list[host.ManifestRecord] = []
    publish = writer.publish

    def corrupt_after_refusal(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        with pytest.raises(models.ManifestRejectedError, match="another run"):
            publish(destination, update)
        (store.root / rejected.run_id).mkdir(mode=0o700)
        raise models.ManifestRejectedError(
            "Assignment ID already allocated in another run"
        )

    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", corrupt_after_refusal),
        pytest.raises(models.InvalidRecordError, match="invalid run state"),
    ):
        host.publish_manifest(
            store,
            host.ManifestRecord(rejected.run_id),
            rejected,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=mock.Mock(),
                save_manifest=saves.append,
            ),
        )
    assert saves == [host.ManifestRecord(rejected.run_id, pending=rejected)]


@pytest.mark.parametrize(
    "error",
    [models.InvalidRecordError("Uncertain save"), TimeoutError("No reply")],
    ids=["writer error", "no reply"],
)
def test_unproven_manifest_refusal_retains_intent(
    tmp_path: pathlib.Path, error: Exception
) -> None:
    """Only a refusal lets the host clear a manifest that was not saved."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(_manifest("other", _assignment("task")))
    manifest = _manifest("run", _assignment("task"))
    saves: list[host.ManifestRecord] = []
    with (
        mock.patch.object(writer, "publish", side_effect=error),
        pytest.raises(type(error)),
    ):
        host.publish_manifest(
            store,
            host.ManifestRecord("run"),
            manifest,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=mock.Mock(),
                save_manifest=saves.append,
            ),
        )
    assert saves == [host.ManifestRecord("run", pending=manifest)]


def _binding(store: storage.StateStore) -> host.Binding:
    task = _assignment("task")
    with store.writer() as owner:
        owner.write_manifest(_manifest("run", task))
    return host.Binding(
        "session",
        "run",
        "parent",
        task.task_id,
        task.assignment_id,
        task.revision,
        owner=task.owner,
    )


def _start(binding: host.Binding) -> host.Observation:
    return host.Observation(
        binding.session_id,
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )


@pytest.mark.parametrize(
    "field,value",
    [("owner", ""), ("owner", "  "), ("session_id", ""), ("session_id", "  ")],
)
def test_blank_typed_and_restored_bindings_rejected_before_delivery(
    tmp_path: pathlib.Path,
    field: str,
    value: str,
) -> None:
    """A typed record and its persisted equivalent need trusted identities."""
    store = storage.StateStore(tmp_path / "root")
    binding = _binding(store)
    binding = (
        dataclasses.replace(binding, owner=value)
        if field == "owner"
        else dataclasses.replace(binding, session_id=value)
    )
    empty = host.AttemptRecord(binding)
    save = mock.Mock()
    with pytest.raises(models.InvalidRecordError, match="identity"):
        host.parse_record(json.loads(json.dumps(host.record_data(empty))))
    with mock.patch.object(writer, "publish") as publish:
        with pytest.raises(models.InvalidRecordError, match="identity"):
            host.report_event(store, empty, _start(binding), save_record=save)
        with pytest.raises(models.InvalidRecordError, match="identity"):
            host.reconcile(store, empty, save_record=save)
    save.assert_not_called()
    publish.assert_not_called()
    assert (
        store.read_current_report(binding.run_id, binding.assignment_id) is None
    )


def test_owner_mismatch_blocks_publication_and_handoff_inspection(
    tmp_path: pathlib.Path,
) -> None:
    """The current manifest's owner is required when reporting and accepting."""
    store = storage.StateStore(tmp_path / "root")
    binding = _binding(store)
    wrong = dataclasses.replace(binding, owner="other-owner")
    saves: list[host.AttemptRecord] = []
    inspect = mock.Mock(return_value=True)
    handoff = host.HandoffObservation(
        binding.session_id,
        "complete",
        None,
        datetime.datetime.now(datetime.UTC),
        "Completed and checked",
        host.HandoffFacts(
            models.Handoff.COMPLETED, "Checked", evidence=("output",)
        ),
    )
    with monitor_support.server(store):
        with pytest.raises(
            models.InvalidRecordError, match="no longer current"
        ):
            host.report_event(
                store,
                host.AttemptRecord(wrong),
                handoff,
                save_record=saves.append,
            )
        assert not saves
        confirmed = host.report_event(
            store,
            host.AttemptRecord(binding),
            handoff,
            save_record=saves.append,
        )
    assert confirmed.saved is not None
    for invalid in (
        wrong,
        dataclasses.replace(binding, owner=""),
        dataclasses.replace(binding, session_id=""),
    ):
        with pytest.raises(models.InvalidRecordError):
            host.verify_saved_handoff(
                store,
                dataclasses.replace(confirmed, binding=invalid),
                inspect_evidence=inspect,
            )
    inspect.assert_not_called()
    assert (
        host.verify_saved_handoff(store, confirmed, inspect_evidence=inspect)
        == confirmed.saved.report
    )
    inspect.assert_called_once_with(confirmed.saved.report)


@pytest.mark.parametrize(
    "progress",
    [models.Progress.RUNNING, models.Progress.BLOCKED, models.Progress.DONE],
)
def test_initial_ordinary_progress_requires_lifecycle_event(
    tmp_path: pathlib.Path, progress: models.Progress
) -> None:
    """Ordinary progress cannot move a planned attempt at either boundary."""
    store = storage.StateStore(tmp_path / "root")
    binding = _binding(store)
    start = _start(binding)
    initial = dataclasses.replace(
        start, event=models.Event.PROGRESS, progress=progress
    )
    report = models.Report(
        binding.run_id,
        binding.parent_id,
        binding.task_id,
        binding.assignment_id,
        binding.revision,
        1,
        progress,
        models.Event.PROGRESS,
        initial.observed_at.isoformat(),
    )
    saves: list[host.AttemptRecord] = []
    with (
        store.writer() as owner,
        pytest.raises(
            models.InvalidRecordError, match="preserve current progress"
        ),
    ):
        owner.write_report(report)
    with monitor_support.server(store):
        with pytest.raises(
            models.InvalidRecordError, match="preserve current progress"
        ):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                initial,
                save_record=saves.append,
            )
        assert not saves
        with pytest.raises(
            models.InvalidRecordError, match="preserve current progress"
        ):
            writer.publish(store, report)
        assert (
            store.read_current_report(binding.run_id, binding.assignment_id)
            is None
        )
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=saves.append
        )
        assert saved.saved is not None
        assert saved.saved.report.progress is models.Progress.RUNNING


@contextlib.contextmanager
def _lost_manifest_receipt(work: pathlib.Path) -> Iterator[None]:
    """Publish the saved pending manifest, then lose its receipt."""
    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        pending = host.parse_manifest_record(json.loads(work.read_text()))
        assert pending.pending == fixtures.MANIFEST
        publish(destination, update)
        raise TimeoutError("Lost manifest receipt")

    with mock.patch.object(writer, "publish", lose_ack):
        yield


@contextlib.contextmanager
def _failing_sync_of(directory: os.stat_result) -> Iterator[None]:
    """Fail each sync of one directory."""
    real_fsync = os.fsync

    def fail(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (directory.st_dev, directory.st_ino):
            raise OSError("root sync interrupted")
        real_fsync(fd)

    with mock.patch.object(os, "fsync", fail):
        yield


def test_manifest_intent_survives_failed_root_sync_after_restart(
    tmp_path: pathlib.Path,
) -> None:
    """A failed manifest replay keeps supersession pending after restart."""
    store = storage.StateStore(tmp_path / "root")
    work = tmp_path / "manifest-intent.json"
    attempt_saves: list[host.AttemptRecord] = []

    callbacks = _durable_callbacks(work, attempt_saves)

    with (
        monitor_support.server(store),
        _lost_manifest_receipt(work),
        pytest.raises(TimeoutError),
    ):
        host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            fixtures.MANIFEST,
            attempts={},
            callbacks=callbacks,
        )
    pending = host.parse_manifest_record(json.loads(work.read_text()))
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        fixtures.MANIFEST,
        revision=2,
        parents=(dataclasses.replace(fixtures.PARENT, tasks=(retry,)),),
    )
    root_info = store.root.stat()
    with monitor_support.server(storage.StateStore(store.root)):
        with (
            _failing_sync_of(root_info),
            pytest.raises(
                models.InvalidRecordError, match="root sync interrupted"
            ),
        ):
            host.publish_manifest(
                store,
                pending,
                fixtures.MANIFEST,
                attempts={},
                callbacks=callbacks,
            )
        restored = host.parse_manifest_record(json.loads(work.read_text()))
        assert restored == pending
        with pytest.raises(models.InvalidRecordError, match="pending manifest"):
            host.publish_manifest(
                store,
                restored,
                replacement,
                attempts={},
                callbacks=callbacks,
            )
        assert store.read_manifest("run1") == fixtures.MANIFEST
        confirmed = host.publish_manifest(
            store,
            restored,
            fixtures.MANIFEST,
            attempts={},
            callbacks=callbacks,
        )
        assert confirmed.pending is None
        with pytest.raises(models.InvalidRecordError, match="every current"):
            host.publish_manifest(
                store,
                confirmed,
                replacement,
                attempts={},
                callbacks=callbacks,
            )
        updated = host.publish_manifest(
            store,
            confirmed,
            replacement,
            attempts={fixtures.ATTEMPT1: None},
            callbacks=callbacks,
        )
        assert updated.saved == replacement
        assert updated.pending is None


def test_manifest_transition_reconciles_pending_attempt_first(
    tmp_path: pathlib.Path,
) -> None:
    """Supersession cannot skip uncertain intent in the host record."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    records: list[host.AttemptRecord] = []
    manifest_saves: list[host.ManifestRecord] = []
    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        fixtures.MANIFEST,
        revision=2,
        parents=(dataclasses.replace(fixtures.PARENT, tasks=(retry,)),),
    )
    with monitor_support.server(store):
        manifest_record = host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            fixtures.MANIFEST,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=records.append,
                save_manifest=manifest_saves.append,
            ),
        )
        with support.lost_acknowledgment(), pytest.raises(TimeoutError):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                observation,
                save_record=records.append,
            )
    pending = host.parse_record(
        json.loads(json.dumps(host.record_data(records[-1])))
    )
    assert pending.pending is not None
    with monitor_support.server(store):
        with pytest.raises(
            models.InvalidRecordError, match="Missing bound attempt"
        ):
            host.publish_manifest(
                store,
                manifest_record,
                replacement,
                attempts={fixtures.ATTEMPT1: None},
                callbacks=host.SaveCallbacks(
                    save_record=records.append,
                    save_manifest=manifest_saves.append,
                ),
            )
        with (
            mock.patch.object(
                writer, "publish", side_effect=TimeoutError("Still uncertain")
            ),
            pytest.raises(TimeoutError),
        ):
            host.publish_manifest(
                store,
                manifest_record,
                replacement,
                attempts={fixtures.ATTEMPT1: pending},
                callbacks=host.SaveCallbacks(
                    save_record=records.append,
                    save_manifest=manifest_saves.append,
                ),
            )
        assert store.read_manifest("run1") == fixtures.MANIFEST
        assert manifest_saves[-1] == manifest_record
        result = host.publish_manifest(
            store,
            manifest_record,
            replacement,
            attempts={fixtures.ATTEMPT1: pending},
            callbacks=host.SaveCallbacks(
                save_record=records.append,
                save_manifest=manifest_saves.append,
            ),
        )
        assert result.saved == replacement
        assert records[-1].saved == pending.pending
        assert records[-1].pending is None
        assert store.read_current_report("run1", fixtures.ATTEMPT1) is None

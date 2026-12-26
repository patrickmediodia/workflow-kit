"""Pending queue saturation and durable host recovery through the writer."""

import concurrent.futures
import datetime
import json
import os
import pathlib
import queue
import threading
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def _manifest(run_id: str) -> models.Manifest:
    task = models.Assignment("task", "Task", str(uuid.uuid4()), 1, "worker")
    return models.Manifest(
        run_id, 1, (models.Parent("parent", "Parent", (task,)),)
    )


def test_full_pending_queue_preserves_host_intent(
    tmp_path: pathlib.Path,
) -> None:
    """A full queue preserves unsaved intent and drains accepted receipts."""
    store = storage.StateStore(tmp_path / "root")
    manifest, peer = _manifest("run1"), _manifest("peer")
    task = manifest.parents[0].tasks[0]
    binding = host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        task.revision,
        owner=task.owner,
    )
    with store.writer() as owner:
        owner.write_manifest(manifest)
    observation = host.Observation(
        binding.session_id,
        "start",
        None,
        datetime.datetime(2026, 12, 20, 12, tzinfo=datetime.UTC),
        models.Event.START,
        "Started",
    )
    expected = host.Prepared(
        observation.event_id,
        observation.predecessor,
        models.Report(
            binding.run_id,
            binding.parent_id,
            binding.task_id,
            binding.assignment_id,
            binding.revision,
            1,
            models.Progress.RUNNING,
            observation.event,
            observation.observed_at.isoformat(),
            summary=observation.summary,
        ),
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        with work.open("w", encoding="utf-8") as destination:
            json.dump(host.record_data(record), destination)
            destination.flush()
            os.fsync(destination.fileno())

    consumer_paused, release = threading.Event(), threading.Event()
    enqueued, overflowed = threading.Event(), threading.Event()
    consume = writer._consume

    def paused(
        owner: storage.StateWriter, pending: queue.Queue[writer._Request]
    ) -> None:
        put = pending.put

        def admit(request: writer._Request, *, timeout: float) -> None:
            assert timeout > 0
            # Expire only the queue wait immediately. The real bounded queue
            # still decides whether the request fits, independently of clocks.
            try:
                put(request, timeout=0)
            except queue.Full:
                assert pending.full()
                assert request.update == expected.report
                assert host.parse_record(json.loads(work.read_text())) == (
                    host.AttemptRecord(binding, pending=expected)
                )
                overflowed.set()
                raise
            enqueued.set()

        with mock.patch.object(pending, "put", side_effect=admit):
            consumer_paused.set()
            assert release.wait(10)
            consume(owner, pending)

    with (
        mock.patch.object(storage, "MAX_BATCH_SIZE", 1),
        mock.patch.object(writer, "_MAX_CLIENTS", 4),
        mock.patch.object(writer, "_consume", side_effect=paused),
        monitor_support.server(store) as stop,
        concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor,
    ):
        try:
            assert consumer_paused.wait(5)
            accepted = executor.submit(writer.publish, store, peer)
            assert enqueued.wait(5)
            assert not accepted.done()
            with pytest.raises(models.InvalidRecordError):
                host.report_event(
                    store,
                    host.AttemptRecord(binding),
                    observation,
                    save_record=save,
                )
            assert overflowed.is_set()
            assert not accepted.done()
            assert store.read_manifest(peer.run_id) is None
            assert (
                store.read_current_report(binding.run_id, binding.assignment_id)
                is None
            )
            stop.set()
        finally:
            release.set()
        assert records.parse_manifest(accepted.result(timeout=5)) == peer

    assert store.read_manifest(peer.run_id) == peer
    assert (
        store.read_current_report(binding.run_id, binding.assignment_id) is None
    )
    pending = host.parse_record(json.loads(work.read_text()))
    assert pending == host.AttemptRecord(binding, pending=expected)

    restarted = storage.StateStore(store.root)
    with monitor_support.server(restarted):
        confirmed = host.reconcile(restarted, pending, save_record=save)
        assert confirmed == host.AttemptRecord(binding, saved=expected)
        assert host.parse_record(json.loads(work.read_text())) == confirmed
        assert (
            records.parse_report(writer.publish(restarted, expected.report))
            == expected.report
        )
        assert (
            host.report_event(
                restarted, confirmed, observation, save_record=save
            )
            == confirmed
        )
        assert (
            restarted.read_current_report(binding.run_id, binding.assignment_id)
            == expected.report
        )

"""A full pending queue of the writer, and sending the kept update later."""

import concurrent.futures
import pathlib
import queue
import tempfile
import threading
from unittest import mock

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import commands
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def _manifest(store: storage.StateStore, run_id: str) -> models.Manifest:
    parent = named.new_task("d", "Deliverable", "T-1", "Task", "worker")
    return named.new_run(store, run_id, parent)


class _HeldConsumer:
    """Stand in for the writer's consumer and hold its queue until released.

    A request that the full queue refuses must be the expected report.
    """

    def __init__(self, expected: models.Report) -> None:
        self.paused, self.release = threading.Event(), threading.Event()
        self.enqueued, self.overflowed = threading.Event(), threading.Event()
        self._expected = expected
        self._consume = writer._consume

    def __call__(
        self,
        owner: storage.StateWriter,
        pending: queue.Queue[writer._Request],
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
                assert request.update == self._expected
                self.overflowed.set()
                raise
            self.enqueued.set()

        with mock.patch.object(pending, "put", side_effect=admit):
            self.paused.set()
            assert self.release.wait(10)
            self._consume(owner, pending)


def _assert_restart_delivers(
    root: pathlib.Path, resend: str, expected: models.Report
) -> None:
    restarted = storage.StateStore(root)
    with monitor_support.server(restarted):
        for _ in range(2):
            sent = named_support.paste(resend)
            assert sent.returncode == 0, sent.stderr
            assert monitor_support.saved_report(
                restarted, expected.run_id, expected.assignment_id
            ) == (expected)


def test_full_pending_queue_keeps_the_update(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A full queue saves nothing new and drains what it accepted."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest(store, "run1")
    with store.writer() as owner:
        owner.write_manifest(manifest)
    peer = _manifest(store, "peer")
    report = named.next_report(
        named.saved_run(store, "run1"),
        "T-1",
        models.Event.START,
        named.Facts(summary="Started"),
    )
    consumer = _HeldConsumer(report)

    with (
        mock.patch.object(storage, "MAX_BATCH_SIZE", 1),
        mock.patch.object(writer, "_MAX_CLIENTS", 4),
        mock.patch.object(writer, "_consume", side_effect=consumer),
        monitor_support.server(store) as stop,
        concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor,
    ):
        try:
            assert consumer.paused.wait(5)
            accepted = executor.submit(writer.publish, store, peer)
            assert consumer.enqueued.wait(5)
            assert not accepted.done()
            with pytest.raises(commands.UnconfirmedError) as error:
                commands.send(store, report, None)
            assert consumer.overflowed.is_set()
            assert not accepted.done()
            assert monitor_support.saved_manifest(store, peer.run_id) is None
            assert (
                monitor_support.saved_report(
                    store, "run1", report.assignment_id
                )
                is None
            )
            stop.set()
        finally:
            consumer.release.set()
        accepted.result(timeout=5)

    assert monitor_support.saved_manifest(store, peer.run_id) == peer
    assert (
        monitor_support.saved_report(store, "run1", report.assignment_id)
        is None
    )
    resend = named_support.printed_command(str(error.value))
    _assert_restart_delivers(store.root, resend, report)

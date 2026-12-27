"""Tests of the writer service and of publishing to it."""

from collections.abc import Sequence
import concurrent.futures
import dataclasses
import json
import os
import pathlib
import queue
import socket
import stat
import threading
import time
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def test_same_run_batch_and_isolated_outcomes(tmp_path: pathlib.Path) -> None:
    """A queued burst shares replacements and isolates invalid updates."""
    store = storage.StateStore(tmp_path / "root")
    left, right = support.new_manifest(count=3), support.new_manifest("peer")
    requests = [
        support.handoff_report(left, 0),
        support.handoff_report(left, 1),
        dataclasses.replace(support.handoff_report(left, 2), sequence=2),
        support.handoff_report(right),
    ]
    with store.writer() as owner:
        owner.write_manifest(left)
        owner.write_manifest(right)
        pending: queue.Queue[writer._Request] = queue.Queue()
        queued = [writer._Request(report) for report in requests]
        for request in queued:
            pending.put(request)
        pending.shutdown()
        with mock.patch.object(
            storage, "_publish_json", wraps=storage._publish_json
        ) as replace:
            writer._consume(owner, pending)
            assert replace.call_count == 2
        assert queued[0].receipt.result() == requests[0]
        assert queued[1].receipt.result() == requests[1]
        assert isinstance(queued[2].receipt.result(), models.InvalidRecordError)
        assert queued[3].receipt.result() == requests[3]
    assert (
        monitor_support.saved_report(
            store, left.run_id, requests[0].assignment_id
        )
        == requests[0]
    )
    assert (
        monitor_support.saved_report(
            store, right.run_id, requests[3].assignment_id
        )
        == requests[3]
    )


def test_shutdown_drains_disconnect(tmp_path: pathlib.Path) -> None:
    """Stop waits for an accepted update even if its client disappears."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    with store.writer() as owner:
        owner.write_manifest(manifest)
    report = support.handoff_report(manifest)
    accepted, release = threading.Event(), threading.Event()
    original = storage.StateWriter.commit_batch

    def paused(
        owner: storage.StateWriter, updates: Sequence[writer.Update]
    ) -> tuple[writer.Outcome, ...]:
        accepted.set()
        assert release.wait(5)
        return original(owner, updates)

    with (
        mock.patch.object(storage.StateWriter, "commit_batch", paused),
        monitor_support.server(store) as stop,
    ):
        with store.open_root() as fd, socket.socket(socket.AF_UNIX) as sock:
            sock.connect(writer._socket_path(fd))
            writer._send(
                sock,
                {"command": "publish", "record": records.report_data(report)},
                time.monotonic() + 5,
            )
            assert accepted.wait(5)
        stop.set()
        release.set()
    assert (
        monitor_support.saved_report(store, report.run_id, report.assignment_id)
        == report
    )


def test_invalid_frame_and_client_saturation(tmp_path: pathlib.Path) -> None:
    """Bound connection capacity and reject oversized frames promptly."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    with (
        mock.patch.object(writer, "_MAX_CLIENTS", 1),
        monitor_support.server(store),
        store.open_root() as fd,
        socket.socket(socket.AF_UNIX) as sock,
    ):
        sock.connect(writer._socket_path(fd))
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(writer.publish, store, manifest)
            # The first connection must finish before the next is served.
            sock.sendall(writer._FRAME_HEADER.pack(writer._MAX_FRAME_BYTES + 1))
            result = writer._receive(sock, time.monotonic() + 5)
            assert "error" in result
            task.result(timeout=5)
    assert monitor_support.saved_manifest(store, manifest.run_id) == manifest


def test_stop_waits_for_a_client_that_is_still_sending(
    tmp_path: pathlib.Path,
) -> None:
    """The writer ends only after it has answered every client."""
    store = storage.StateStore(tmp_path / "root")
    raw = json.dumps(
        {
            "command": "manifest",
            "record": records.manifest_data(fixtures.MANIFEST),
        }
    ).encode()
    frame = writer._FRAME_HEADER.pack(len(raw)) + raw
    ready, stop, accepted = (threading.Event() for _ in range(3))
    receive = writer._receive

    def note(connection: socket.socket, deadline: float) -> dict[str, object]:
        accepted.set()
        return receive(connection, deadline)

    with (
        mock.patch.object(writer, "_receive", note),
        concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor,
        socket.socket(socket.AF_UNIX) as sock,
    ):
        serving = executor.submit(
            writer.serve, store, stop=stop, ready=ready.set
        )
        try:
            assert ready.wait(5)
            with store.open_root() as fd:
                sock.connect(writer._socket_path(fd))
            sock.sendall(frame[:8])
            assert accepted.wait(5)
            stop.set()
            with pytest.raises(TimeoutError):
                serving.result(timeout=1)
            sock.sendall(frame[8:])
            assert "record" in receive(sock, time.monotonic() + 5)
            serving.result(timeout=10)
        finally:
            stop.set()


def test_request_too_large_to_send_is_refused_for_good(
    tmp_path: pathlib.Path,
) -> None:
    """An update that does not fit in a request can never be saved."""
    store = storage.StateStore(tmp_path / "root")
    with (
        monitor_support.server(store),
        mock.patch.object(writer, "_MAX_FRAME_BYTES", 16),
        pytest.raises(models.RefusedError, match="exceeds bounds"),
    ):
        writer.publish(store, fixtures.MANIFEST)


def test_uncertain_directory_sync_replay(tmp_path: pathlib.Path) -> None:
    """A visible image after failed directory sync needs explicit replay."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    report = support.handoff_report(manifest)
    original = os.fsync

    def fail_directory(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("Uncertain directory sync")
        original(fd)

    with monitor_support.server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(os, "fsync", fail_directory),
            pytest.raises(models.InvalidRecordError, match="Uncertain"),
        ):
            writer.publish(store, report)
        assert (
            monitor_support.saved_report(
                store, report.run_id, report.assignment_id
            )
            == report
        )
        with mock.patch.object(os, "fsync", wraps=os.fsync) as sync:
            writer.publish(store, report)
            assert sync.call_count >= 1


def _assert_only_the_exact_report_is_confirmed(
    root: pathlib.Path,
    report: models.Report,
    previous: models.Report | None,
) -> None:
    """Refuse a misaddressed report, then confirm and save the exact one."""
    store = storage.StateStore(root)
    wrong = dataclasses.replace(report, parent_id="parent2")
    with pytest.raises(models.InvalidRecordError, match="current assignment"):
        writer.publish(store, wrong)
    restarted = storage.StateStore(root)
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        == previous
    )
    writer.publish(store, report)
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        == report
    )


def _assert_replay_is_exact(
    store: storage.StateStore, report: models.Report
) -> None:
    """The saved report replays, and a changed one at its sequence does not."""
    writer.publish(store, report)
    conflict = dataclasses.replace(report, summary="Conflicting replay")
    with pytest.raises(models.InvalidRecordError, match="sequence"):
        writer.publish(store, conflict)


def _publish_successors(
    store: storage.StateStore,
    manifest: models.Manifest,
    handoff: models.Report,
) -> None:
    """Only the newest report of a current assignment stays saved.

    Publishes a newer handoff and then a retry of the task.
    """
    newer = dataclasses.replace(handoff, sequence=handoff.sequence + 1)
    writer.publish(store, newer)
    with pytest.raises(models.InvalidRecordError, match="sequence"):
        writer.publish(store, handoff)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) == newer
    )
    retry_task = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    retry = dataclasses.replace(
        manifest,
        revision=2,
        parents=(
            dataclasses.replace(fixtures.PARENT, tasks=(retry_task,)),
            manifest.parents[1],
        ),
    )
    writer.publish(store, retry)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) is None
    )
    with pytest.raises(models.InvalidRecordError, match="current assignment"):
        writer.publish(store, newer)


def test_client_publishes_full_reports(tmp_path: pathlib.Path) -> None:
    """A client publishes and confirms full reports with the viewer closed."""
    root = tmp_path / "root"
    store = storage.StateStore(root)
    other_task = models.Assignment(
        "task2", "Task two", str(uuid.uuid4()), 1, "other"
    )
    other_parent = models.Parent("parent2", "Parent two", (other_task,))
    manifest = dataclasses.replace(
        fixtures.MANIFEST, parents=(fixtures.PARENT, other_parent)
    )
    with monitor_support.server(store):
        writer.publish(store, manifest)
        assert (
            monitor_support.saved_manifest(storage.StateStore(root), "run1")
            == manifest
        )
        reports = (
            fixtures.START,
            dataclasses.replace(
                fixtures.START, sequence=2, event=models.Event.PROGRESS
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=3,
                event=models.Event.BLOCK,
                progress=models.Progress.BLOCKED,
            ),
            dataclasses.replace(
                fixtures.START, sequence=4, event=models.Event.RESUME
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=5,
                event=models.Event.EARLY_EXIT,
                progress=models.Progress.BLOCKED,
                blockers=("worker exited",),
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=6,
                event=models.Event.HANDOFF,
                progress=models.Progress.BLOCKED,
                handoff=models.Handoff.NEEDS_DECISION,
                summary="Decision needed",
                evidence=("host proxy log",),
            ),
        )
        previous = None
        for report in reports:
            _assert_only_the_exact_report_is_confirmed(root, report, previous)
            previous = report
        _assert_replay_is_exact(store, reports[-1])
        _publish_successors(store, manifest, reports[-1])


def test_report_lost_confirmation_requires_inspection(
    tmp_path: pathlib.Path,
) -> None:
    """A replacement may succeed despite a failed publication."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    handoff = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    replace = os.replace

    def replace_then_fail(
        src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == models.STATE_NAME:
            raise OSError("injected failure after replacement")

    with (
        monitor_support.server(store),
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace",
            side_effect=replace_then_fail,
        ),
        pytest.raises(models.InvalidRecordError, match="injected"),
    ):
        writer.publish(store, handoff)
    restarted = storage.StateStore(store.root)
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        == handoff
    )
    with monitor_support.server(restarted):
        writer.publish(restarted, handoff)

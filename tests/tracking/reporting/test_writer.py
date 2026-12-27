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
from workflow_kit.tracking.reporting import cli
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions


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
        store.read_current_report(left.run_id, requests[0].assignment_id)
        == requests[0]
    )
    assert (
        store.read_current_report(right.run_id, requests[3].assignment_id)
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
        store.read_current_report(report.run_id, report.assignment_id) == report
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
            assert records.parse_manifest(task.result(timeout=5)) == manifest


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
            store.read_current_report(report.run_id, report.assignment_id)
            == report
        )
        with mock.patch.object(os, "fsync", wraps=os.fsync) as sync:
            assert records.parse_report(writer.publish(store, report)) == report
            assert sync.call_count >= 1


def _assert_only_the_exact_report_is_confirmed(
    root: pathlib.Path,
    input_file: pathlib.Path,
    manifest: models.Manifest,
    report: models.Report,
    previous: models.Report | None,
) -> None:
    """Refuse a misaddressed report, then confirm and save the exact one."""
    wrong = dataclasses.replace(report, parent_id="parent2")
    input_file.write_text(json.dumps(records.report_data(wrong)))
    rejected = support.run_report(root, "publish", str(input_file))
    assert rejected.returncode == 1
    assert not rejected.stdout
    assert "current assignment" in rejected.stderr
    restarted = storage.StateStore(root)
    assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == previous
    input_file.write_text(json.dumps(records.report_data(report)))
    saved = support.run_report(root, "publish", str(input_file))
    assert saved.returncode == 0, saved.stderr
    confirmed = records.parse_report(json.loads(saved.stdout))
    # A worker acknowledges a proxy confirmation only when the full
    # normalized report matches the one it requested.
    assert confirmed == report
    wrong_confirmation = records.report_data(confirmed)
    wrong_confirmation["parent_id"] = wrong.parent_id
    received = records.parse_report(json.loads(json.dumps(wrong_confirmation)))
    assert received == wrong
    assert received != report
    assert not transitions.match_report(
        manifest, fixtures.PARENT, fixtures.ASSIGNMENT, received
    )
    assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == confirmed


def _assert_replay_is_exact(
    root: pathlib.Path, input_file: pathlib.Path, report: models.Report
) -> None:
    """The saved report replays, and a changed one at its sequence does not."""
    input_file.write_text(json.dumps(records.report_data(report)))
    replay = support.run_report(root, "publish", str(input_file))
    assert replay.returncode == 0
    assert records.parse_report(json.loads(replay.stdout)) == report
    conflict = dataclasses.replace(report, summary="Conflicting replay")
    input_file.write_text(json.dumps(records.report_data(conflict)))
    rejected = support.run_report(root, "publish", str(input_file))
    assert rejected.returncode == 1
    assert not rejected.stdout
    assert "sequence" in rejected.stderr


def _verify_then_publish_successors(
    root: pathlib.Path,
    input_file: pathlib.Path,
    manifest: models.Manifest,
    earlier: models.Report,
    handoff: models.Report,
) -> None:
    """Verify only the newest handoff of an assignment that is still current.

    Publishes a newer handoff and then a retry of the task.
    """
    wrong_handoff = dataclasses.replace(handoff, parent_id="parent2")
    assert support.verify_cli(root, wrong_handoff).returncode == 1
    assert support.verify_cli(root, earlier).returncode == 1
    verified = support.verify_cli(root, handoff)
    assert verified.returncode == 0, verified.stderr
    assert records.parse_report(json.loads(verified.stdout)) == handoff
    assert "Acceptance remains pending" in verified.stderr
    newer = dataclasses.replace(handoff, sequence=handoff.sequence + 1)
    input_file.write_text(json.dumps(records.report_data(newer)))
    assert support.run_report(root, "publish", str(input_file)).returncode == 0
    # The earlier handoff cannot authorize acceptance.
    assert support.verify_cli(root, handoff).returncode == 1
    assert support.verify_cli(root, newer).returncode == 0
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
    input_file.write_text(json.dumps(records.manifest_data(retry)))
    assert support.run_report(root, "manifest", str(input_file)).returncode == 0
    assert support.verify_cli(root, newer).returncode == 1


def test_host_proxy_cli(tmp_path: pathlib.Path) -> None:
    """A proxy publishes and confirms full reports with the viewer closed."""
    root = tmp_path / "root"
    input_file = tmp_path / "report-input.json"
    other_task = models.Assignment(
        "task2", "Task two", str(uuid.uuid4()), 1, "other"
    )
    other_parent = models.Parent("parent2", "Parent two", (other_task,))
    manifest = dataclasses.replace(
        fixtures.MANIFEST, parents=(fixtures.PARENT, other_parent)
    )
    with monitor_support.server(storage.StateStore(root)):
        input_file.write_text(json.dumps(records.manifest_data(manifest)))
        saved = support.run_report(root, "manifest", str(input_file))
        assert saved.returncode == 0, saved.stderr
        assert records.parse_manifest(json.loads(saved.stdout)) == manifest
        assert storage.StateStore(root).read_manifest("run1") == manifest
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
            _assert_only_the_exact_report_is_confirmed(
                root, input_file, manifest, report, previous
            )
            previous = report
        _assert_replay_is_exact(root, input_file, reports[-1])
        _verify_then_publish_successors(
            root, input_file, manifest, reports[-2], reports[-1]
        )


def test_report_lost_confirmation_requires_inspection(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A replacement may succeed despite a failed publishing command."""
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
    source = tmp_path / "handoff.json"
    source.write_text(json.dumps(records.report_data(handoff)))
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
    ):
        assert (
            cli.main(["--root", str(store.root), "publish", str(source)]) == 1
        )
    captured = capsys.readouterr()
    assert not captured.out
    assert "injected" in captured.err
    restarted = storage.StateStore(store.root)
    assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == handoff
    with monitor_support.server(restarted):
        retry = support.run_report(store.root, "publish", str(source))
        assert retry.returncode == 0, retry.stderr
        assert records.parse_report(json.loads(retry.stdout)) == handoff
    assert support.verify_cli(store.root, handoff).returncode == 0
    assert (
        support.verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )

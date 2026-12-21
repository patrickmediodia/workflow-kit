"""Private writer lifecycle, transport and host delivery tests."""

from collections.abc import Iterator, Sequence
import concurrent.futures
import contextlib
import dataclasses
import datetime
import json
import os
import pathlib
import queue
import select
import socket
import stat
import subprocess
import sys
import threading
import time
from unittest import mock
import uuid

import pytest

from workflow_monitor import host
from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import writer


def _manifest(run_id: str = "run", count: int = 1) -> state.Manifest:
    tasks = tuple(
        state.Assignment(
            f"task{i}", f"Task {i}", str(uuid.uuid4()), 1, "worker"
        )
        for i in range(count)
    )
    return state.Manifest(run_id, 1, (state.Parent("parent", "Parent", tasks),))


def _report(manifest: state.Manifest, index: int = 0) -> state.Report:
    parent = manifest.parents[0]
    task = parent.tasks[index]
    return state.Report(
        manifest.run_id,
        parent.parent_id,
        task.task_id,
        task.assignment_id,
        task.revision,
        1,
        state.Progress.DONE,
        state.Event.HANDOFF,
        "2026-12-20T12:00:00+00:00",
        summary="Checked work",
        handoff=state.Handoff.COMPLETED,
        evidence=("check output",),
    )


def _command(root: pathlib.Path, *args: str) -> list[str]:
    return [
        str(pathlib.Path(sys.executable).with_name("workflow-monitor-report")),
        "--root",
        str(root),
        *args,
    ]


def _cli(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _command(root, *args),
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def _ready(process: subprocess.Popen[str]) -> None:
    assert process.stdout is not None
    assert select.select([process.stdout], [], [], 10)[0]
    assert json.loads(process.stdout.readline()) == {"ready": True}


@contextlib.contextmanager
def _server(store: storage.StateStore) -> Iterator[threading.Event]:
    ready, stop = threading.Event(), threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        result = executor.submit(
            writer.serve, store, stop=stop, ready=ready.set
        )
        try:
            assert ready.wait(5)
            yield stop
        finally:
            stop.set()
            result.result(timeout=10)


def test_cli_writer_required_and_exclusive(tmp_path: pathlib.Path) -> None:
    """CLI processes share a writer; read-only verification survives it."""
    root = tmp_path / "root"
    manifest = _manifest()
    report = _report(manifest)
    input_file = tmp_path / "request.json"
    input_file.write_text(json.dumps(state.manifest_data(manifest)))
    assert _cli(root, "manifest", str(input_file)).returncode != 0
    assert not root.exists()
    with subprocess.Popen(
        _command(root, "serve"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            _ready(process)
            assert _cli(root, "serve").returncode != 0
            result = _cli(root, "manifest", str(input_file))
            assert result.returncode == 0, result.stderr
            assert state.parse_manifest(json.loads(result.stdout)) == manifest
            input_file.write_text(json.dumps(state.report_data(report)))
            saved = _cli(root, "publish", str(input_file))
            assert saved.returncode == 0, saved.stderr
            assert state.parse_report(json.loads(saved.stdout)) == report
            # Only the next writer may remove the socket after a crash.
            process.kill()
            process.wait(timeout=10)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    assert (root / ".writer.sock").is_socket()
    assert _cli(root, "publish", str(input_file)).returncode != 0
    verified = _cli(
        root,
        "verify",
        "--run-id",
        report.run_id,
        "--parent-id",
        report.parent_id,
        "--task-id",
        report.task_id,
        "--assignment-id",
        report.assignment_id,
        "--revision",
        "1",
        "--sequence",
        "1",
    )
    assert verified.returncode == 0, verified.stderr
    assert state.parse_report(json.loads(verified.stdout)) == report
    with _server(storage.StateStore(root)):
        replay = _cli(root, "publish", str(input_file))
        assert replay.returncode == 0, replay.stderr
        assert replay.stdout == saved.stdout
    assert not (root / ".writer.sock").exists()


def test_same_run_batch_and_isolated_outcomes(tmp_path: pathlib.Path) -> None:
    """A queued burst shares replacements and isolates invalid updates."""
    store = storage.StateStore(tmp_path / "root")
    left, right = _manifest(count=3), _manifest("peer")
    requests = [
        _report(left, 0),
        _report(left, 1),
        dataclasses.replace(_report(left, 2), sequence=2),
        _report(right),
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
            storage, "_write_json", wraps=storage._write_json
        ) as replace:
            writer._consume(owner, pending)
            assert replace.call_count == 2
        assert queued[0].receipt.result() == requests[0]
        assert queued[1].receipt.result() == requests[1]
        assert isinstance(queued[2].receipt.result(), state.InvalidRecordError)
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
    manifest = _manifest()
    store.write_manifest(manifest)
    report = _report(manifest)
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
        _server(store) as stop,
    ):
        with store.open_root() as fd, socket.socket(socket.AF_UNIX) as sock:
            sock.connect(writer._socket_path(fd))
            writer._send(
                sock,
                {"command": "publish", "record": state.report_data(report)},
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
    manifest = _manifest()
    with (
        mock.patch.object(writer, "_MAX_CLIENTS", 1),
        _server(store),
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
            assert state.parse_manifest(task.result(timeout=5)) == manifest


def test_host_pending_replay_and_evidence(tmp_path: pathlib.Path) -> None:
    """Restart reconciles a lost ack and rejects obsolete messages."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    task = manifest.parents[0].tasks[0]
    binding = host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        1,
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        with work.open("w") as destination:
            json.dump(host.record_data(record), destination)
            destination.flush()
            os.fsync(destination.fileno())

    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    original = writer.publish

    def lose_ack(
        store: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        assert (
            host.parse_record(json.loads(work.read_text())).pending is not None
        )
        original(store, update)
        raise TimeoutError("Lost acknowledgment")

    with _server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
    pending = host.parse_record(json.loads(work.read_text()))
    assert pending.pending is not None
    with _server(store):
        saved = host.reconcile(store, pending, save_record=save)
        assert saved.saved == pending.pending
        assert (
            host.report_event(store, saved, observation, save_record=save)
            == saved
        )
        with pytest.raises(state.InvalidRecordError):
            host.report_event(
                store,
                saved,
                dataclasses.replace(observation, session_id="detached"),
                save_record=save,
            )
        handoff = dataclasses.replace(
            observation,
            event_id="handoff",
            predecessor="start",
            event=state.Event.HANDOFF,
            summary="Finished checks",
            progress=state.Progress.DONE,
            handoff=state.Handoff.COMPLETED,
        )
        with pytest.raises(state.InvalidRecordError):
            host.report_event(store, saved, handoff, save_record=save)
        handoff = dataclasses.replace(
            handoff, evidence=("current check output",)
        )
        done = host.report_event(store, saved, handoff, save_record=save)
        with pytest.raises(state.InvalidRecordError):
            host.report_event(store, done, observation, save_record=save)
        with pytest.raises(state.InvalidRecordError):
            host.verify_saved_handoff(
                store, done, inspect_evidence=lambda _: False
            )
        assert (
            host.verify_saved_handoff(
                store, done, inspect_evidence=lambda _: True
            ).sequence
            == 2
        )
        retry = dataclasses.replace(
            task, assignment_id=str(uuid.uuid4()), revision=2
        )
        replacement = dataclasses.replace(
            manifest,
            revision=2,
            parents=(dataclasses.replace(manifest.parents[0], tasks=(retry,)),),
        )

        def supersede(report: state.Report) -> bool:
            assert report.sequence == 2
            writer.publish(store, replacement)
            return True

        with pytest.raises(state.InvalidRecordError):
            host.verify_saved_handoff(store, done, inspect_evidence=supersede)


def test_uncertain_directory_sync_replay(tmp_path: pathlib.Path) -> None:
    """A visible image after failed directory sync needs explicit replay."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    report = _report(manifest)
    original = os.fsync

    def fail_directory(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("Uncertain directory sync")
        original(fd)

    with _server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(os, "fsync", fail_directory),
            pytest.raises(state.InvalidRecordError, match="Uncertain"),
        ):
            writer.publish(store, report)
        assert (
            store.read_current_report(report.run_id, report.assignment_id)
            == report
        )
        with mock.patch.object(os, "fsync", wraps=os.fsync) as sync:
            assert state.parse_report(writer.publish(store, report)) == report
            assert sync.call_count >= 1


def test_blocked_handoff_and_proxy_resume(tmp_path: pathlib.Path) -> None:
    """A blocked handoff preserves progress and resumes on demand."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    task = manifest.parents[0].tasks[0]
    binding = host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        1,
    )
    blocked = host.Observation(
        "session",
        "blocked",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.HANDOFF,
        "Missing input",
        progress=state.Progress.BLOCKED,
        blockers=("Need a decision",),
        handoff=state.Handoff.BLOCKED,
        details="- Waiting for input\n- Work is preserved",
    )
    recorded: list[host.AttemptRecord] = []
    with _server(store):
        writer.publish(store, manifest)
        record = host.report_event(
            store,
            host.AttemptRecord(binding),
            blocked,
            save_record=recorded.append,
        )
        verified = host.verify_saved_handoff(
            store, record, inspect_evidence=lambda report: bool(report.blockers)
        )
        assert verified.handoff == state.Handoff.BLOCKED
        assert verified.details == blocked.details
        resume = dataclasses.replace(
            blocked,
            event_id="resume",
            predecessor="blocked",
            event=state.Event.RESUME,
            summary="Input arrived",
            progress=None,
            handoff=None,
            blockers=(),
        )
        confirmed = host.report_event(
            store, record, resume, save_record=recorded.append
        )
        assert confirmed.saved is not None
        assert confirmed.saved.report.progress == state.Progress.RUNNING
        with pytest.raises(state.InvalidRecordError):
            host.verify_saved_handoff(
                store, confirmed, inspect_evidence=lambda _: True
            )

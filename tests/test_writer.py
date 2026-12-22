"""Private writer lifecycle, transport and host delivery tests."""

from collections.abc import Sequence
import concurrent.futures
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

from tests import monitor_support
from workflow_monitor import host
from workflow_monitor import report as report_module
from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import writer

_ATTEMPT1 = "2034bfc9-0e38-497e-b976-d5d7cf0d0c74"
_ATTEMPT2 = "d401b46f-bfcd-41c6-9f6f-8c07202d70fc"
_ASSIGNMENT = state.Assignment("task1", "Task one", _ATTEMPT1, 1, "worker")
_PARENT = state.Parent("parent1", "Parent one", (_ASSIGNMENT,))
_MANIFEST = state.Manifest("run1", 1, (_PARENT,))
_START = state.Report(
    run_id="run1",
    parent_id="parent1",
    task_id="task1",
    assignment_id=_ATTEMPT1,
    revision=1,
    sequence=1,
    progress=state.Progress.RUNNING,
    event=state.Event.START,
    updated_at="2026-12-20T12:00:00+00:00",
)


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
    with monitor_support.server(storage.StateStore(root)):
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
            storage, "_publish_json", wraps=storage._publish_json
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
    with store.writer() as owner:
        owner.write_manifest(manifest)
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
        monitor_support.server(store) as stop,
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
        owner=task.owner,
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

    with monitor_support.server(store):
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
    with monitor_support.server(store):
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
        loose = dataclasses.replace(
            observation,
            event_id="handoff",
            predecessor="start",
            event=state.Event.HANDOFF,
            summary="Finished checks",
            progress=state.Progress.DONE,
            evidence=("current check output",),
        )
        with pytest.raises(
            state.InvalidRecordError,
            match="original prose and interpreted facts",
        ):
            host.report_event(store, saved, loose, save_record=save)
        handoff = host.HandoffObservation(
            "session",
            "handoff",
            "start",
            observation.observed_at,
            "Finished checks.",
            host.HandoffFacts(state.Handoff.COMPLETED, "Finished checks"),
        )
        with pytest.raises(state.InvalidRecordError):
            host.report_event(store, saved, handoff, save_record=save)
        handoff = dataclasses.replace(
            handoff,
            raw_handoff="Finished checks. Evidence: current check output.",
            facts=host.HandoffFacts(
                state.Handoff.COMPLETED,
                "Finished checks",
                evidence=("current check output",),
            ),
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


@pytest.mark.parametrize(
    "summary",
    ("x" * state.MAX_REPORT_BYTES, "界" * (state.MAX_REPORT_BYTES // 6)),
    ids=("ascii", "escaped-unicode"),
)
def test_host_oversized_observation_can_be_corrected(
    tmp_path: pathlib.Path, summary: str
) -> None:
    """Reject oversized normalized reports before persisting pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", wraps=writer.publish) as submit,
    ):
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        progress = dataclasses.replace(
            start,
            event_id="progress",
            predecessor=start.event_id,
            event=state.Event.PROGRESS,
            progress=state.Progress.RUNNING,
            summary=summary,
        )
        with pytest.raises(state.InvalidRecordError, match="size limit"):
            host.report_event(store, saved, progress, save_record=save)
        assert submit.call_count == 1
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", _ATTEMPT1) == saved.saved.report
        )

        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        corrected = host.report_event(
            storage.StateStore(store.root),
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert store.read_current_report("run1", _ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_aggregate_rejection_can_be_corrected(
    tmp_path: pathlib.Path,
) -> None:
    """A definitive socket rejection leaves the prior record resumable."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=state.Event.PROGRESS,
        progress=state.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, _MANIFEST)
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        limit = (store.root / "run1" / state.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                storage.AggregateSizeRejectedError, match="size limit"
            ),
        ):
            host.report_event(store, saved, progress, save_record=save)
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", _ATTEMPT1) == saved.saved.report
        )

    restarted = storage.StateStore(store.root)
    with (
        mock.patch.object(storage, "MAX_STATE_BYTES", limit),
        monitor_support.server(restarted),
    ):
        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        assert host.reconcile(restarted, reloaded, save_record=save) == saved
        corrected = host.report_event(
            restarted,
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert restarted.read_current_report("run1", _ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_uncertain_write_retains_intent_on_size_error(
    tmp_path: pathlib.Path,
) -> None:
    """Neither I/O failures nor rejected uncertain retries clear intent."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    records: list[host.AttemptRecord] = []
    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=state.Event.PROGRESS,
        progress=state.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, _MANIFEST)
        saved = host.report_event(
            store,
            host.AttemptRecord(binding),
            start,
            save_record=records.append,
        )
        assert saved.saved is not None
        with (
            mock.patch.object(
                storage,
                "_publish_json",
                side_effect=OSError("Record exceeds the size limit"),
            ),
            pytest.raises(
                state.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.report_event(
                store, saved, progress, save_record=records.append
            )
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        pending = records[-1]
        assert pending.saved == saved.saved
        assert pending.pending is not None
        assert (
            store.read_current_report("run1", _ATTEMPT1) == saved.saved.report
        )
        limit = (store.root / "run1" / state.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                state.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.reconcile(store, pending, save_record=records.append)
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        assert records[-1] == pending
        confirmed = host.reconcile(store, pending, save_record=records.append)
        assert confirmed.saved == pending.pending
        assert confirmed.pending is None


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

    with monitor_support.server(store):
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
        owner=task.owner,
    )
    details = "- Waiting for input\n- Work is preserved"
    blocked = host.HandoffObservation(
        "session",
        "blocked",
        None,
        datetime.datetime.now(datetime.UTC),
        "Blocked on a decision. " + details,
        host.HandoffFacts(
            state.Handoff.BLOCKED,
            "Missing input",
            blockers=("Need a decision",),
            details=details,
        ),
    )
    recorded: list[host.AttemptRecord] = []
    with monitor_support.server(store):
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
        assert details in verified.details
        resume = host.Observation(
            "session",
            "resume",
            "blocked",
            datetime.datetime.now(datetime.UTC),
            state.Event.RESUME,
            "Input arrived",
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


def test_blocked_progress_preserves_status_until_resume(
    tmp_path: pathlib.Path,
) -> None:
    """Both host and writer reject progress that clears a current blocker."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    saves: list[host.AttemptRecord] = []

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    blocked = dataclasses.replace(
        start,
        event_id="block",
        predecessor="start",
        event=state.Event.BLOCK,
        blockers=("Missing input",),
        summary="Waiting for input",
    )
    progress = dataclasses.replace(
        blocked,
        event_id="progress",
        predecessor="block",
        event=state.Event.PROGRESS,
        progress=state.Progress.BLOCKED,
        summary="Checked again; still waiting",
    )
    with monitor_support.server(store):
        record = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=saves.append
        )
        record = host.report_event(
            store, record, blocked, save_record=saves.append
        )
        assert record.saved is not None
        before = record.saved.report
        saved_count = len(saves)
        for change in (
            {"progress": state.Progress.RUNNING},
            {"blockers": ()},
        ):
            with pytest.raises(state.InvalidRecordError, match="must preserve"):
                host.report_event(
                    store,
                    record,
                    dataclasses.replace(progress, **change),
                    save_record=saves.append,
                )
            with pytest.raises(state.InvalidRecordError, match="must preserve"):
                writer.publish(
                    store,
                    dataclasses.replace(
                        before, sequence=3, event=state.Event.PROGRESS, **change
                    ),
                )
            assert len(saves) == saved_count
            assert store.read_current_report("run1", _ATTEMPT1) == before
        record = host.report_event(
            store, record, progress, save_record=saves.append
        )
        assert record.saved is not None
        saved = record.saved.report
        assert saved.sequence == 3
        assert saved.progress is state.Progress.BLOCKED
        assert saved.blockers == blocked.blockers
        assert (
            host.report_event(store, record, progress, save_record=saves.append)
            == record
        )
        writer.publish(store, saved)
        assert store.read_current_report("run1", _ATTEMPT1) == saved
        resume = dataclasses.replace(
            progress,
            event_id="resume",
            predecessor="progress",
            event=state.Event.RESUME,
            progress=state.Progress.RUNNING,
            blockers=(),
            summary="Input arrived",
        )
        resumed = host.report_event(
            store, record, resume, save_record=saves.append
        )
        assert resumed.saved is not None
        assert resumed.saved.report.progress is state.Progress.RUNNING
        assert resumed.saved.report.sequence == 4
        assert resumed.saved.report.blockers == ()
        assert (
            host.report_event(store, resumed, resume, save_record=saves.append)
            == resumed
        )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            "Completed. Checked the output in log 測試.",
            host.HandoffFacts(
                state.Handoff.COMPLETED, "Checked", evidence=("log 測試",)
            ),
            False,
            (),
        ),
        (
            "Blocked while waiting for input.",
            host.HandoffFacts(
                state.Handoff.BLOCKED, "Waiting", blockers=("Input",)
            ),
            False,
            (),
        ),
        (
            "Please choose a path.\n- Option A\n- Option B",
            host.HandoffFacts(
                state.Handoff.NEEDS_DECISION,
                "Choose a path",
                details="- Option A\n- Option B",
            ),
            False,
            (),
        ),
        (
            (
                "## Review complete\nAC-1 passes; verified output in log.\n"
                "Approved."
            ),
            host.HandoffFacts(
                state.Handoff.COMPLETED,
                "Reviewed",
                details="Review Markdown",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.PASS, "Verified output"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
    ids=("completed", "blocked", "decision", "review"),
)
def test_raw_handoff_direct_proxy_restart(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Direct and proxy delivery persist the exact original prose and facts."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        _ATTEMPT1,
        1,
        role="reviewer" if review else "implementer",
        settings="verified settings",
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    direct = storage.StateStore(tmp_path / "direct")
    proxy = storage.StateStore(tmp_path / "proxy")
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    with monitor_support.server(direct):
        writer.publish(direct, _MANIFEST)
        first = host.report_event(
            direct,
            host.AttemptRecord(binding),
            observation,
            save_record=save,
        )
    assert first.saved is not None
    assert first.saved.facts == facts
    assert first.saved.raw_handoff == raw_handoff
    direct_report = first.saved.report
    assert direct_report.handoff == facts.status
    assert direct_report.summary == facts.summary
    assert direct_report.blockers == facts.blockers
    assert direct_report.details == facts.details
    assert direct_report.evidence == (
        *facts.evidence,
        *(row.evidence for row in facts.criterion_evidence),
    )

    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        publish(destination, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(proxy):
        publish(proxy, _MANIFEST)
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                proxy,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
        pending = host.parse_record(json.loads(work.read_text()))
        assert pending.pending == first.saved
        with pytest.raises(state.InvalidRecordError, match="confirmed"):
            host.verify_saved_handoff(
                proxy, pending, inspect_evidence=lambda _: True
            )
    with monitor_support.server(storage.StateStore(proxy.root)):
        reloaded = host.parse_record(json.loads(work.read_text()))
        saved = host.report_event(
            proxy, reloaded, observation, save_record=save
        )
        assert saved == first
        restored = host.parse_record(json.loads(work.read_text()))
        assert restored == first
        assert (
            host.verify_saved_handoff(
                proxy,
                restored,
                inspect_evidence=lambda report: report == direct_report,
            )
            == direct_report
        )
        assert (
            host.report_event(proxy, restored, observation, save_record=save)
            == first
        )
        tampered = dataclasses.replace(
            first.saved,
            facts=dataclasses.replace(facts, summary="Different facts"),
        )
        with pytest.raises(state.InvalidRecordError, match="facts mismatch"):
            host.parse_record(
                host.record_data(dataclasses.replace(first, saved=tampered))
            )


@pytest.mark.parametrize("char", ("界", "😀"))
def test_handoff_report_bound(tmp_path: pathlib.Path, char: str) -> None:
    """The normalized report bound holds even for escaped Unicode evidence."""
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    raw = "Completed. See the evidence reference."
    reference = char * 5000
    facts = host.HandoffFacts(
        state.Handoff.COMPLETED, "Completed", evidence=(reference,)
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw,
        facts,
    )
    store = storage.StateStore(tmp_path / "root")
    saves: list[host.AttemptRecord] = []
    record = host.AttemptRecord(binding)
    with monitor_support.server(store):
        writer.publish(store, _MANIFEST)
        oversized = dataclasses.replace(facts, evidence=(reference * 3,))
        with pytest.raises(state.InvalidRecordError, match="size limit"):
            host.report_event(
                store,
                record,
                dataclasses.replace(observation, facts=oversized),
                save_record=saves.append,
            )
        assert saves == []
        confirmed = host.report_event(
            store, record, observation, save_record=saves.append
        )
    assert confirmed.saved is not None
    assert confirmed.saved.raw_handoff == raw
    assert confirmed.saved.report.evidence == (reference,)
    assert (
        host.parse_record(json.loads(json.dumps(host.record_data(confirmed))))
        == confirmed
    )
    assert (
        host.verify_saved_handoff(
            store,
            confirmed,
            inspect_evidence=lambda report: report.evidence == (reference,),
        )
        == confirmed.saved.report
    )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            " ",
            host.HandoffFacts(
                state.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(state.Handoff.COMPLETED, "Checked"),
            False,
            (),
        ),
        (
            "Waiting",
            host.HandoffFacts(state.Handoff.BLOCKED, "Waiting"),
            False,
            (),
        ),
        (
            "Please decide",
            host.HandoffFacts(state.Handoff.NEEDS_DECISION, "   "),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                state.Handoff.COMPLETED, "Checked", evidence=("log\x1b",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                state.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                state.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-2", host.CriterionResult.PASS, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                state.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.FAIL, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
)
def test_invalid_handoff_facts_never_persisted(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Missing or invalid interpreted facts cannot become pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        _ATTEMPT1,
        1,
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    record = host.AttemptRecord(binding)
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    saves: list[host.AttemptRecord] = []
    with pytest.raises(state.InvalidRecordError):
        host.report_event(store, record, observation, save_record=saves.append)
    assert saves == []
    assert store.read_current_report("run1", _ATTEMPT1) is None


def test_restored_loose_handoff_cannot_be_accepted() -> None:
    """A normalized snapshot alone cannot prove validated worker facts."""
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    prepared = host.Prepared("handoff", None, _report(_MANIFEST))
    for record in (
        host.AttemptRecord(binding, saved=prepared),
        host.AttemptRecord(binding, pending=prepared),
    ):
        with pytest.raises(
            state.InvalidRecordError, match="Unvalidated saved handoff"
        ):
            host.parse_record(host.record_data(record))


def _verify_cli(
    root: pathlib.Path, handoff: state.Report
) -> subprocess.CompletedProcess[str]:
    return _cli(
        root,
        "verify",
        "--run-id",
        handoff.run_id,
        "--parent-id",
        handoff.parent_id,
        "--task-id",
        handoff.task_id,
        "--assignment-id",
        handoff.assignment_id,
        "--revision",
        str(handoff.revision),
        "--sequence",
        str(handoff.sequence),
    )


def test_host_proxy_cli(tmp_path: pathlib.Path) -> None:
    """A proxy publishes and confirms full reports with the viewer closed."""
    root = tmp_path / "root"
    input_file = tmp_path / "report-input.json"
    other_task = state.Assignment(
        "task2", "Task two", str(uuid.uuid4()), 1, "other"
    )
    other_parent = state.Parent("parent2", "Parent two", (other_task,))
    manifest = dataclasses.replace(_MANIFEST, parents=(_PARENT, other_parent))
    with monitor_support.server(storage.StateStore(root)):
        input_file.write_text(json.dumps(state.manifest_data(manifest)))
        saved = _cli(root, "manifest", str(input_file))
        assert saved.returncode == 0, saved.stderr
        assert state.parse_manifest(json.loads(saved.stdout)) == manifest
        assert storage.StateStore(root).read_manifest("run1") == manifest
        reports = (
            _START,
            dataclasses.replace(_START, sequence=2, event=state.Event.PROGRESS),
            dataclasses.replace(
                _START,
                sequence=3,
                event=state.Event.BLOCK,
                progress=state.Progress.BLOCKED,
            ),
            dataclasses.replace(_START, sequence=4, event=state.Event.RESUME),
            dataclasses.replace(
                _START,
                sequence=5,
                event=state.Event.EARLY_EXIT,
                progress=state.Progress.BLOCKED,
                blockers=("worker exited",),
            ),
            dataclasses.replace(
                _START,
                sequence=6,
                event=state.Event.HANDOFF,
                progress=state.Progress.BLOCKED,
                handoff=state.Handoff.NEEDS_DECISION,
                summary="Decision needed",
                evidence=("host proxy log",),
            ),
        )
        previous = None
        for report in reports:
            wrong = dataclasses.replace(report, parent_id="parent2")
            input_file.write_text(json.dumps(state.report_data(wrong)))
            rejected = _cli(root, "publish", str(input_file))
            assert rejected.returncode == 1
            assert not rejected.stdout
            assert "current assignment" in rejected.stderr
            restarted = storage.StateStore(root)
            assert restarted.read_current_report("run1", _ATTEMPT1) == previous
            input_file.write_text(json.dumps(state.report_data(report)))
            saved = _cli(root, "publish", str(input_file))
            assert saved.returncode == 0, saved.stderr
            confirmed = state.parse_report(json.loads(saved.stdout))
            # A worker acknowledges a proxy confirmation only when the full
            # normalized report matches the one it requested.
            assert confirmed == report
            wrong_confirmation = state.report_data(confirmed)
            wrong_confirmation["parent_id"] = wrong.parent_id
            received = state.parse_report(
                json.loads(json.dumps(wrong_confirmation))
            )
            assert received == wrong
            assert received != report
            assert not state.match_report(
                manifest, _PARENT, _ASSIGNMENT, received
            )
            assert restarted.read_current_report("run1", _ATTEMPT1) == confirmed
            previous = report
        replay = _cli(root, "publish", str(input_file))
        assert replay.returncode == 0
        assert state.parse_report(json.loads(replay.stdout)) == reports[-1]
        conflict = dataclasses.replace(
            reports[-1], summary="Conflicting replay"
        )
        input_file.write_text(json.dumps(state.report_data(conflict)))
        rejected = _cli(root, "publish", str(input_file))
        assert rejected.returncode == 1
        assert not rejected.stdout
        assert "sequence" in rejected.stderr

        handoff = reports[-1]
        wrong_handoff = dataclasses.replace(handoff, parent_id="parent2")
        assert _verify_cli(root, wrong_handoff).returncode == 1
        assert _verify_cli(root, reports[-2]).returncode == 1
        verified = _verify_cli(root, handoff)
        assert verified.returncode == 0, verified.stderr
        assert state.parse_report(json.loads(verified.stdout)) == handoff
        assert "Acceptance remains pending" in verified.stderr
        newer = dataclasses.replace(handoff, sequence=handoff.sequence + 1)
        input_file.write_text(json.dumps(state.report_data(newer)))
        assert _cli(root, "publish", str(input_file)).returncode == 0
        # The earlier handoff cannot authorize acceptance.
        assert _verify_cli(root, handoff).returncode == 1
        assert _verify_cli(root, newer).returncode == 0
        retry_task = dataclasses.replace(
            _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
        )
        retry = dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(_PARENT, tasks=(retry_task,)),
                other_parent,
            ),
        )
        input_file.write_text(json.dumps(state.manifest_data(retry)))
        assert _cli(root, "manifest", str(input_file)).returncode == 0
        assert _verify_cli(root, newer).returncode == 1


def test_handoff_verify_does_not_write(tmp_path: pathlib.Path) -> None:
    """No verification receipt is persisted on success or failure."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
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
    assert _verify_cli(store.root, handoff).returncode == 0
    assert (
        _verify_cli(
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


def test_report_lost_confirmation_requires_inspection(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A replacement may succeed despite a failed publishing command."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    handoff = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    source = tmp_path / "handoff.json"
    source.write_text(json.dumps(state.report_data(handoff)))
    replace = os.replace

    def replace_then_fail(
        src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == state.STATE_NAME:
            raise OSError("injected failure after replacement")

    with (
        monitor_support.server(store),
        mock.patch(
            "workflow_monitor.storage.os.replace", side_effect=replace_then_fail
        ),
    ):
        assert (
            report_module.main(
                ["--root", str(store.root), "publish", str(source)]
            )
            == 1
        )
    captured = capsys.readouterr()
    assert not captured.out
    assert "injected" in captured.err
    restarted = storage.StateStore(store.root)
    assert restarted.read_current_report("run1", _ATTEMPT1) == handoff
    with monitor_support.server(restarted):
        retry = _cli(store.root, "publish", str(source))
        assert retry.returncode == 0, retry.stderr
        assert state.parse_report(json.loads(retry.stdout)) == handoff
    assert _verify_cli(store.root, handoff).returncode == 0
    assert (
        _verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )


@pytest.mark.parametrize("damage", ["missing", "sequence", "digest", "report"])
def test_handoff_without_freshness_is_unverified_after_restart(
    tmp_path: pathlib.Path, damage: str
) -> None:
    """Missing or incomplete committed receipts receive no credit."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        _START,
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        handoff=state.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
        owner.write_report(handoff)
    path = store.root / handoff.run_id / state.STATE_NAME
    if damage == "missing":
        path.unlink()
    else:
        data = json.loads(path.read_text())
        del data["reports"][_ATTEMPT1][damage]
        path.write_text(json.dumps(data))
    result = _verify_cli(store.root, handoff)
    assert result.returncode == 1
    assert not result.stdout


@pytest.mark.parametrize("handoff", list(state.Handoff))
def test_handoff_separate_from_acceptance(
    tmp_path: pathlib.Path, handoff: state.Handoff
) -> None:
    """Verification matches handoff identity without granting gate authority."""
    store = storage.StateStore(tmp_path / "root")
    report = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        handoff=handoff,
        progress=state.Progress.DONE,
        summary="Outcome reported",
        evidence=("check results",),
        blockers=("missing input",),
    )
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
        assert _verify_cli(store.root, report).returncode == 1
        owner.write_report(report)
        newer = dataclasses.replace(report, sequence=2)
        owner.write_report(newer)
    assert _verify_cli(store.root, report).returncode == 1
    result = _verify_cli(store.root, newer)
    assert result.returncode == 0, result.stderr
    assert state.parse_report(json.loads(result.stdout)) == newer
    assert "Acceptance remains pending" in result.stderr
    assert store.read_report("run1", _ATTEMPT1) == newer
    data = state.report_data(newer)
    data["acceptance"] = "approved"
    with pytest.raises(state.InvalidRecordError, match="fields"):
        state.parse_report(data)


def test_manifest_intent_survives_failed_root_sync_after_restart(
    tmp_path: pathlib.Path,
) -> None:
    """A failed manifest replay keeps supersession pending after restart."""
    store = storage.StateStore(tmp_path / "root")
    work = tmp_path / "manifest-intent.json"
    attempt_saves: list[host.AttemptRecord] = []

    def save(record: host.ManifestRecord) -> None:
        work.write_text(json.dumps(host.manifest_record_data(record)))

    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        pending = host.parse_manifest_record(json.loads(work.read_text()))
        assert pending.pending == _MANIFEST
        publish(destination, update)
        raise TimeoutError("Lost manifest receipt")

    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", lose_ack),
        pytest.raises(TimeoutError),
    ):
        host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            _MANIFEST,
            attempts={},
            save_record=attempt_saves.append,
            save_manifest=save,
        )
    pending = host.parse_manifest_record(json.loads(work.read_text()))
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        _MANIFEST,
        revision=2,
        parents=(dataclasses.replace(_PARENT, tasks=(retry,)),),
    )
    root_info = store.root.stat()
    real_fsync = os.fsync

    def fail_root(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (root_info.st_dev, root_info.st_ino):
            raise OSError("root sync interrupted")
        real_fsync(fd)

    with monitor_support.server(storage.StateStore(store.root)):
        with (
            mock.patch.object(os, "fsync", fail_root),
            pytest.raises(
                state.InvalidRecordError, match="root sync interrupted"
            ),
        ):
            host.publish_manifest(
                store,
                pending,
                _MANIFEST,
                attempts={},
                save_record=attempt_saves.append,
                save_manifest=save,
            )
        restored = host.parse_manifest_record(json.loads(work.read_text()))
        assert restored == pending
        with pytest.raises(state.InvalidRecordError, match="pending manifest"):
            host.publish_manifest(
                store,
                restored,
                replacement,
                attempts={},
                save_record=attempt_saves.append,
                save_manifest=save,
            )
        assert store.read_manifest("run1") == _MANIFEST
        confirmed = host.publish_manifest(
            store,
            restored,
            _MANIFEST,
            attempts={},
            save_record=attempt_saves.append,
            save_manifest=save,
        )
        assert confirmed.pending is None
        with pytest.raises(state.InvalidRecordError, match="every current"):
            host.publish_manifest(
                store,
                confirmed,
                replacement,
                attempts={},
                save_record=attempt_saves.append,
                save_manifest=save,
            )
        updated = host.publish_manifest(
            store,
            confirmed,
            replacement,
            attempts={_ATTEMPT1: None},
            save_record=attempt_saves.append,
            save_manifest=save,
        )
        assert updated.saved == replacement
        assert updated.pending is None


def test_manifest_transition_reconciles_pending_attempt_first(
    tmp_path: pathlib.Path,
) -> None:
    """Supersession cannot skip uncertain intent in the host record."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session", "run1", "parent1", "task1", _ATTEMPT1, 1, owner="worker"
    )
    records: list[host.AttemptRecord] = []
    manifest_saves: list[host.ManifestRecord] = []
    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        state.Event.START,
        "Started",
    )
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        _MANIFEST,
        revision=2,
        parents=(dataclasses.replace(_PARENT, tasks=(retry,)),),
    )
    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        publish(destination, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(store):
        manifest_record = host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            _MANIFEST,
            attempts={},
            save_record=records.append,
            save_manifest=manifest_saves.append,
        )
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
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
            state.InvalidRecordError, match="Missing bound attempt"
        ):
            host.publish_manifest(
                store,
                manifest_record,
                replacement,
                attempts={_ATTEMPT1: None},
                save_record=records.append,
                save_manifest=manifest_saves.append,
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
                attempts={_ATTEMPT1: pending},
                save_record=records.append,
                save_manifest=manifest_saves.append,
            )
        assert store.read_manifest("run1") == _MANIFEST
        assert manifest_saves[-1] == manifest_record
        result = host.publish_manifest(
            store,
            manifest_record,
            replacement,
            attempts={_ATTEMPT1: pending},
            save_record=records.append,
            save_manifest=manifest_saves.append,
        )
        assert result.saved == replacement
        assert records[-1].saved == pending.pending
        assert records[-1].pending is None
        assert store.read_current_report("run1", _ATTEMPT1) is None

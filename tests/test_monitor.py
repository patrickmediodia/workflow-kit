"""Test filesystem reconstruction, incremental updates and event recovery."""

from collections.abc import Generator
import dataclasses
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import signal
import sys
import threading
import time

import pytest
import watchfiles

from workflow_monitor import __main__ as cli
from workflow_monitor import monitor as monitor_module
from workflow_monitor import report as report_module
from workflow_monitor import state
from workflow_monitor import storage


def _manifest(run_id: str = "one") -> state.Manifest:
    return state.Manifest(
        run_id,
        1,
        (
            state.Parent(
                "deliverable",
                "Deliverable",
                (
                    state.Assignment("first", "first", "first-v1", 1, "Alice"),
                    state.Assignment("second", "second", "second-v1", 1, "Bob"),
                ),
            ),
        ),
    )


def _report(
    *,
    run_id: str = "one",
    sequence: int = 1,
    task_id: str = "first",
    parent_id: str = "deliverable",
) -> state.Report:
    return state.Report(
        run_id=run_id,
        parent_id=parent_id,
        task_id=task_id,
        assignment_id=f"{task_id}-v1",
        revision=1,
        sequence=sequence,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )


def _replace_record(path: pathlib.Path, record: state.Report) -> None:
    """Simulate delayed or invalid external records bypassing the writer."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state.report_data(record)))
    temporary.chmod(0o600)
    temporary.replace(path)


def _hierarchical_manifest() -> state.Manifest:
    manifest = _manifest()
    parent = manifest.parents[0]
    return dataclasses.replace(
        manifest,
        parents=(
            dataclasses.replace(parent, tasks=tuple(reversed(parent.tasks))),
            state.Parent(
                "first",
                "A second deliverable",
                (
                    state.Assignment("third", "Third", "third-v1", 1, "Carol"),
                    state.Assignment("fourth", "Fourth", "fourth-v1", 1, "Dan"),
                    state.Assignment("fifth", "Fifth", "fifth-v1", 1, "Eve"),
                ),
            ),
        ),
    )


def test_parent_projection_and_deltas(tmp_path: pathlib.Path) -> None:
    """Use manifest order and derive summaries from only current leaves."""
    store = storage.StateStore(tmp_path)
    manifest = _hierarchical_manifest()
    store.write_manifest(manifest)
    reader = monitor_module.Monitor(tmp_path)
    initial = reader.scan()
    assert initial.changed_parents == (("one", "deliverable"), ("one", "first"))
    run = initial.snapshot.runs[0]
    assert [parent.parent_id for parent in run.parents] == [
        "deliverable",
        "first",
    ]
    assert [task.task_id for task in run.tasks] == [
        "second",
        "first",
        "third",
        "fourth",
        "fifth",
    ]
    assert run.parents[0] == monitor_module.ParentSnapshot(
        parent_id="deliverable",
        title="Deliverable",
        task_ids=("second", "first"),
        counts=monitor_module.Counts(planned=2),
        total=2,
        blocked_task_ids=(),
    )
    assert run.counts == monitor_module.Counts(planned=5)
    first = _report()
    second = _report(task_id="second")
    third = _report(task_id="third", parent_id="first")
    fourth = _report(task_id="fourth", parent_id="first")
    for report in (first, second, third, fourth):
        store.write_report(report)
    blocked = dataclasses.replace(
        first,
        sequence=2,
        progress=state.Progress.BLOCKED,
        event=state.Event.BLOCK,
    )
    completed = dataclasses.replace(
        fourth,
        sequence=2,
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        handoff=state.Handoff.NEEDS_DECISION,
    )
    store.write_report(blocked)
    store.write_report(completed)
    # All notifications were lost. Periodic reconciliation derives the same
    # mixed-state summary a reader starting from disk would obtain.
    delta = reader.scan()
    run = delta.snapshot.runs[0]
    assert run.counts == monitor_module.Counts(
        planned=1, running=2, blocked=1, done=1
    )
    assert run.parents[0].counts == monitor_module.Counts(running=1, blocked=1)
    assert run.parents[0].blocked_task_ids == ("first",)
    assert run.parents[1] == monitor_module.ParentSnapshot(
        parent_id="first",
        title="A second deliverable",
        task_ids=("third", "fourth", "fifth"),
        counts=monitor_module.Counts(planned=1, running=1, done=1),
        total=3,
        blocked_task_ids=(),
    )
    assert run.tasks[2].parent_id == "first"
    assert run.tasks[2].title == "Third"
    assert run.tasks[2].owner == "Carol"
    assert delta.changed_parents == initial.changed_parents
    # A blocker can move between tasks without changing any state counts.
    store.write_report(
        dataclasses.replace(first, sequence=3, event=state.Event.RESUME)
    )
    store.write_report(
        dataclasses.replace(
            blocked, task_id="second", assignment_id="second-v1"
        )
    )
    changed = reader.apply_changes(
        [
            tmp_path / "one" / "first-v1.json",
            tmp_path / "one" / "second-v1.json",
        ]
    )
    assert changed.changed_parents == (("one", "deliverable"),)
    assert changed.snapshot.runs[0].counts == run.counts
    assert changed.snapshot.runs[0].parents[0].blocked_task_ids == ("second",)
    assert changed.snapshot.runs[0].parents[1] == run.parents[1]
    assert monitor_module.Monitor(tmp_path).scan().snapshot == changed.snapshot
    assert not reader.scan().changed
    store.write_report(dataclasses.replace(blocked, sequence=4))
    both_blocked = reader.scan(force=True).snapshot.runs[0].parents[0]
    assert both_blocked.counts == monitor_module.Counts(blocked=2)
    assert both_blocked.blocked_task_ids == ("second", "first")
    store.write_report(
        dataclasses.replace(blocked, sequence=5, blockers=("new",))
    )
    detail_delta = reader.scan()
    assert detail_delta.changed_tasks == (("one", "first"),)
    assert detail_delta.changed_parents == ()
    # The older view is immutable and retains its original counts and IDs.
    assert initial.snapshot.runs[0].parents[0].counts.planned == 2
    assert run.parents[0].blocked_task_ids == ("first",)


def test_parent_reassignment_and_unavailable_manifest(
    tmp_path: pathlib.Path,
) -> None:
    """Revoke old credit and rebuild all summaries when a manifest recovers."""
    store = storage.StateStore(tmp_path)
    manifest = _hierarchical_manifest()
    store.write_manifest(manifest)
    report = _report(task_id="second")
    store.write_report(report)
    store.write_report(
        dataclasses.replace(
            report,
            sequence=2,
            event=state.Event.BLOCK,
            progress=state.Progress.BLOCKED,
        )
    )
    reader = monitor_module.Monitor(tmp_path)
    previous = reader.scan().snapshot.runs[0]
    assert previous.parents[0].blocked_task_ids == ("second",)
    parent = manifest.parents[0]
    replacement = state.Assignment(
        "second", "second", "second-v2", 2, "New owner"
    )
    extra = state.Assignment("sixth", "Sixth", "sixth-v1", 1, "Frank")
    store.write_manifest(
        dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(
                    parent, tasks=(replacement, parent.tasks[1], extra)
                ),
                manifest.parents[1],
            ),
        )
    )
    updated = reader.scan()
    assert updated.changed_parents == (("one", "deliverable"),)
    assert updated.changed_tasks == (("one", "second"), ("one", "sixth"))
    run = updated.snapshot.runs[0]
    assert run.parents[0].counts == monitor_module.Counts(planned=3)
    assert run.parents[0].total == 3
    assert run.parents[0].task_ids == ("second", "first", "sixth")
    assert run.parents[0].blocked_task_ids == ()
    assert run.tasks[0].assignment_id == "second-v2"
    assert run.tasks[0].owner == "New owner"
    assert run.tasks[0].report is None
    path = tmp_path / "one" / state.MANIFEST_NAME
    raw = path.read_bytes()
    path.write_text("invalid manifest")
    missing = reader.apply_changes([path])
    assert missing.removed_runs == ("one",)
    assert not missing.snapshot.runs
    assert monitor_module.Monitor(tmp_path).scan().snapshot == missing.snapshot
    path.write_bytes(raw)
    restored = reader.scan()
    assert restored.snapshot == updated.snapshot
    assert restored.changed_parents == (
        ("one", "deliverable"),
        ("one", "first"),
    )
    assert monitor_module.Monitor(tmp_path).scan().snapshot == restored.snapshot


def test_headless_parent_projection(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One-shot and streaming JSON expose the same hierarchy and counts."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_hierarchical_manifest())
    store.write_report(_report())
    latest = dataclasses.replace(
        _report(),
        sequence=2,
        event=state.Event.BLOCK,
        progress=state.Progress.BLOCKED,
    )
    reader = monitor_module.Monitor(tmp_path)
    initial = reader.scan().snapshot
    expected = json.loads(json.dumps(dataclasses.asdict(initial)))
    monkeypatch.setattr(signal, "signal", lambda *_args: None)
    monkeypatch.setattr(
        sys, "argv", ["workflow-monitor", "--root", str(tmp_path), "--once"]
    )
    cli.main()
    assert json.loads(capsys.readouterr().out) == expected

    def updates(
        self: monitor_module.Monitor,
        *,
        stop: threading.Event,
        reconcile: threading.Event | None = None,
    ) -> Generator[monitor_module.Delta]:
        yield self.scan()
        yield self.scan()  # unchanged views are not emitted again
        store.write_report(latest)
        yield self.scan()

    monkeypatch.setattr(monitor_module.Monitor, "updates", updates)
    monkeypatch.setattr(
        sys, "argv", ["workflow-monitor", "--root", str(tmp_path), "--headless"]
    )
    cli.main()
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(rows) == 2
    assert rows[0] == expected
    run = rows[1]["runs"][0]
    assert run["parents"][0] == {
        "parent_id": "deliverable",
        "title": "Deliverable",
        "task_ids": ["second", "first"],
        "counts": {"planned": 1, "running": 0, "blocked": 1, "done": 0},
        "total": 2,
        "blocked_task_ids": ["first"],
    }
    assert run["tasks"][1]["parent_id"] == "deliverable"
    assert run["tasks"][1]["owner"] == "Alice"
    assert rows[1] == json.loads(
        json.dumps(dataclasses.asdict(reader.scan().snapshot))
    )


def test_multiple_runs_and_restart(tmp_path: pathlib.Path) -> None:
    """Planned tasks precede dispatch and valid updates change run counts."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    store.write_manifest(_manifest("two"))
    monitor = monitor_module.Monitor(tmp_path)
    initial = monitor.scan().snapshot
    assert [run.run_id for run in initial.runs] == ["one", "two"]
    assert [run.counts for run in initial.runs] == [
        monitor_module.Counts(planned=2)
    ] * 2
    report = _report()
    store.write_report(report)
    path = tmp_path / "one" / "first-v1.json"
    delta = monitor.apply_changes([path, path])
    assert delta.changed_runs == ("one",)
    assert delta.changed_tasks == (("one", "first"),)
    assert delta.snapshot.runs[0].counts == monitor_module.Counts(
        planned=1, running=1
    )
    assert delta.snapshot.runs[1] is initial.runs[1]
    assert not monitor.apply_changes([path]).changed
    store.write_report(
        dataclasses.replace(
            report,
            sequence=2,
            progress=state.Progress.BLOCKED,
            event=state.Event.BLOCK,
            blockers=("Waiting for decision",),
        )
    )
    assert monitor.apply_changes([path]).snapshot.runs[
        0
    ].counts == monitor_module.Counts(planned=1, blocked=1)
    store.write_report(
        dataclasses.replace(
            report,
            sequence=3,
            progress=state.Progress.DONE,
            event=state.Event.HANDOFF,
            handoff=state.Handoff.NEEDS_DECISION,
        )
    )
    final = monitor.apply_changes([path]).snapshot
    assert final.runs[0].counts == monitor_module.Counts(planned=1, done=1)
    assert final.runs[0].tasks[0].report is not None
    assert final.runs[0].tasks[0].report.handoff == state.Handoff.NEEDS_DECISION
    assert monitor_module.Monitor(tmp_path).scan().snapshot == final


def test_incremental_and_monotonic_reader(tmp_path: pathlib.Path) -> None:
    """Duplicate, delayed and superseded reports cannot advance state."""
    store = storage.StateStore(tmp_path)
    manifest = _manifest()
    store.write_manifest(manifest)
    first = _report(sequence=1)
    second = dataclasses.replace(
        first,
        sequence=2,
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        handoff=state.Handoff.COMPLETED,
    )
    store.write_report(first)
    store.write_report(second)
    monitor = monitor_module.Monitor(tmp_path)
    current = monitor.scan().snapshot
    path = tmp_path / "one" / "first-v1.json"
    _replace_record(path, first)
    delayed = monitor.apply_changes([path]).snapshot.runs[0]
    assert delayed.tasks[0].report is None
    assert delayed.counts == monitor_module.Counts(planned=2)
    _replace_record(path, second)
    assert monitor.apply_changes([path]).snapshot == current
    _replace_record(path, dataclasses.replace(second, evidence=("different",)))
    assert monitor.apply_changes([path]).snapshot.runs[0] == delayed
    _replace_record(path, dataclasses.replace(second, revision=2, sequence=3))
    mismatched = monitor.apply_changes([path]).snapshot.runs[0]
    assert mismatched.tasks[0].report is None
    assert mismatched.counts == monitor_module.Counts(planned=2)
    _replace_record(path, first)
    assert monitor.apply_changes([path]).snapshot.runs[0] == mismatched
    retry = state.Assignment("first", "first", "first-v2", 2, "Carol")
    store.write_manifest(
        dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(
                    manifest.parents[0],
                    tasks=(retry, manifest.parents[0].tasks[1]),
                ),
            ),
        )
    )
    manifest_path = path.parent / "manifest.json"
    delta = monitor.apply_changes([manifest_path, path])
    task = delta.snapshot.runs[0].tasks[0]
    assert task.owner == "Carol"
    assert task.assignment_id == "first-v2"
    assert task.report is None
    _replace_record(path, dataclasses.replace(second, sequence=99))
    assert not monitor.apply_changes([path]).changed
    new_report = dataclasses.replace(
        second, assignment_id="first-v2", revision=2, sequence=1
    )
    store.write_report(new_report)
    assert monitor.apply_changes([path.parent / "first-v2.json"]).changed


def test_snapshot_loss_rejects_replayed_reports(tmp_path: pathlib.Path) -> None:
    """Missing snapshots cannot reset sequence checks across reader restarts."""
    store = storage.StateStore(tmp_path / "state")
    store.write_manifest(_manifest())
    previous = dataclasses.replace(
        _report(sequence=2),
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        evidence=("earlier evidence",),
    )
    current = dataclasses.replace(
        previous,
        sequence=3,
        event=state.Event.BLOCK,
        progress=state.Progress.BLOCKED,
        handoff=None,
        blockers=("Missing input",),
    )
    store.write_report(_report())
    store.write_report(previous)
    store.write_report(current)
    reader = monitor_module.Monitor(store.root)
    blocked = reader.scan().snapshot.runs[0]
    assert blocked.tasks[0].report == current
    assert blocked.parents[0].blocked_task_ids == ("first",)
    path = store.root / "one" / "first-v1.json"
    path.unlink()
    delta = reader.apply_changes([path])
    missing = delta.snapshot
    assert delta.changed_parents == (("one", "deliverable"),)
    assert missing.runs[0].tasks[0].report is None
    assert missing.runs[0].parents[0].blocked_task_ids == ()
    assert missing.runs[0].parents[0].counts == monitor_module.Counts(planned=2)
    assert monitor_module.Monitor(store.root).scan().snapshot == missing
    input_path = tmp_path / "input.json"
    for replay in (previous, current):
        input_path.write_text(json.dumps(state.report_data(replay)))
        assert (
            report_module.main(
                ["--root", str(store.root), "publish", str(input_path)]
            )
            == 1
        )
    assert not path.exists()
    _replace_record(path, previous)
    assert reader.scan(force=True).snapshot == missing
    assert monitor_module.Monitor(store.root).scan().snapshot == missing
    with pytest.raises(state.InvalidRecordError, match="unavailable"):
        report_module.verify_handoff(
            store,
            run_id="one",
            parent_id="deliverable",
            task_id="first",
            assignment_id="first-v1",
            revision=1,
            sequence=2,
        )
    _replace_record(path, dataclasses.replace(current, blockers=("Different",)))
    assert reader.apply_changes([path]).snapshot == missing
    assert monitor_module.Monitor(store.root).scan().snapshot == missing
    _replace_record(path, current)
    assert (
        reader.apply_changes([path]).snapshot.runs[0].tasks[0].report == current
    )
    assert (
        monitor_module.Monitor(store.root).scan().snapshot == reader.snapshot()
    )
    path.unlink()
    resumed = dataclasses.replace(
        current,
        sequence=4,
        blockers=(),
        event=state.Event.RESUME,
        progress=state.Progress.RUNNING,
    )
    store.write_report(resumed)
    final = reader.apply_changes([path]).snapshot
    assert final.runs[0].tasks[0].report == resumed
    assert monitor_module.Monitor(store.root).scan().snapshot == final


def test_interrupted_publication_reconciles_watermark_only(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Advance the durable floor before replacing the report snapshot."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    report = _report()
    store.write_report(report)
    reader = monitor_module.Monitor(tmp_path)
    saved = reader.scan().snapshot
    polling_reader = monitor_module.Monitor(tmp_path)
    assert polling_reader.scan().snapshot == saved
    path = tmp_path / "one" / "first-v1.json"
    watermark = path.with_name(f"{storage.WATERMARK_PREFIX}first-v1")
    original = storage._write_json

    def fail_snapshot(directory: int, name: str, raw: bytes) -> None:
        if name == path.name:
            raise OSError("injected report replacement failure")
        original(directory, name, raw)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "_write_json", fail_snapshot)
        with pytest.raises(OSError, match="injected"):
            store.write_report(dataclasses.replace(report, sequence=2))
    assert state.parse_report(json.loads(path.read_text())) == report
    delta = reader.apply_changes([watermark])
    missing = delta.snapshot
    assert delta.changed_parents == (("one", "deliverable"),)
    assert missing != saved
    assert missing.runs[0].tasks[0].report is None
    assert missing.runs[0].parents[0].counts == monitor_module.Counts(planned=2)
    assert polling_reader.scan().snapshot == missing
    assert monitor_module.Monitor(tmp_path).scan().snapshot == missing
    with pytest.raises(state.InvalidRecordError, match="sequence"):
        store.write_report(dataclasses.replace(report, sequence=2))
    latest = dataclasses.replace(report, sequence=3)
    store.write_report(latest)
    assert reader.scan().snapshot.runs[0].tasks[0].report == latest
    assert monitor_module.Monitor(tmp_path).scan().snapshot == reader.snapshot()


def test_lost_watermark_cannot_revive_completed_handoff(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Loss of the reserved sequence leaves completion unavailable."""
    store = storage.StateStore(tmp_path)
    manifest = _manifest()
    store.write_manifest(manifest)
    completed = dataclasses.replace(
        _report(sequence=2),
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        evidence=("old evidence",),
    )
    store.write_report(_report())
    store.write_report(completed)
    blocked = dataclasses.replace(
        completed,
        sequence=3,
        progress=state.Progress.BLOCKED,
        event=state.Event.BLOCK,
        handoff=None,
    )
    reader = monitor_module.Monitor(tmp_path)
    assert reader.scan().snapshot.runs[0].tasks[0].report == completed
    original = storage._write_json

    def fail_snapshot(directory: int, name: str, raw: bytes) -> None:
        if name == "first-v1.json":
            raise OSError("injected snapshot failure")
        original(directory, name, raw)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "_write_json", fail_snapshot)
        with pytest.raises(OSError, match="injected"):
            store.write_report(blocked)
    watermark = tmp_path / "one" / ".watermark-first-v1"
    missing = reader.apply_changes([watermark]).snapshot
    assert missing.runs[0].tasks[0].report is None
    watermark.unlink()
    assert reader.apply_changes([watermark]).snapshot == missing
    assert monitor_module.Monitor(tmp_path).scan().snapshot == missing
    with pytest.raises(state.InvalidRecordError, match="unavailable"):
        report_module.verify_handoff(
            store,
            run_id="one",
            parent_id="deliverable",
            task_id="first",
            assignment_id="first-v1",
            revision=1,
            sequence=2,
        )
    for report in (blocked, dataclasses.replace(blocked, sequence=4)):
        with pytest.raises(state.InvalidRecordError, match="watermark"):
            store.write_report(report)
    (tmp_path / "one" / "first-v1.json").unlink()
    with pytest.raises(state.InvalidRecordError, match="watermark"):
        store.write_report(blocked)

    retry = state.Assignment("first", "first", "first-v2", 2, "Carol")
    store.write_manifest(
        dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(
                    manifest.parents[0],
                    tasks=(retry, manifest.parents[0].tasks[1]),
                ),
            ),
        )
    )
    fresh = dataclasses.replace(_report(), assignment_id="first-v2", revision=2)
    store.write_report(fresh)
    assert reader.scan().snapshot.runs[0].tasks[0].report == fresh
    assert monitor_module.Monitor(tmp_path).scan().snapshot == reader.snapshot()


def test_held_writer_lock_does_not_stall_unrelated_runs(
    tmp_path: pathlib.Path,
) -> None:
    """A busy report read is deferred without marking its files as read."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    store.write_manifest(_manifest("two"))
    first = _report()
    store.write_report(first)
    reader = monitor_module.Monitor(tmp_path)
    assert reader.scan().snapshot.runs[0].tasks[0].report == first
    fd = os.open(tmp_path / "one", os.O_RDONLY | os.O_DIRECTORY)
    updates: list[monitor_module.Delta] = []
    thread = threading.Thread(
        target=lambda: updates.append(reader.scan(force=True)),
    )
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        other = _report(run_id="two")
        store.write_report(other)
        thread.start()
        thread.join(timeout=1)
        assert not thread.is_alive()
        snapshot = updates[0].snapshot
        assert snapshot.runs[0].tasks[0].report == first
        assert snapshot.runs[1].tasks[0].report == other
        assert store.read_current_report("one", "first-v1") is None
        # A reservation without its snapshot cannot leave the old report valid.
        watermark = tmp_path / "one" / ".watermark-first-v1"
        latest = dataclasses.replace(first, sequence=2)
        raw = json.dumps(state.report_data(latest), ensure_ascii=True).encode(
            "ascii"
        )
        watermark.write_text(
            json.dumps(
                {
                    "run_id": latest.run_id,
                    "parent_id": latest.parent_id,
                    "task_id": latest.task_id,
                    "assignment_id": latest.assignment_id,
                    "revision": latest.revision,
                    "sequence": 2,
                    "digest": hashlib.sha256(raw).hexdigest(),
                }
            )
        )
        assert (
            reader.apply_changes([watermark]).snapshot.runs[0].tasks[0].report
            is None
        )
        path = tmp_path / "one" / "first-v1.json"
        _replace_record(path, latest)
        assert (
            reader.apply_changes([path]).snapshot.runs[0].tasks[0].report
            is None
        )
    finally:
        os.close(fd)
        if thread.is_alive():
            thread.join(timeout=1)
    # The last fingerprint observation happened during contention.
    assert reader.scan().snapshot.runs[0].tasks[0].report == latest


def test_uncommitted_snapshot_remains_unavailable(
    tmp_path: pathlib.Path,
) -> None:
    """A snapshot without its committed watermark is always unavailable."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    report = _report()
    path = tmp_path / "one" / "first-v1.json"
    _replace_record(path, report)
    reader = monitor_module.Monitor(tmp_path)
    polling = monitor_module.Monitor(tmp_path)
    assert reader.scan().snapshot.runs[0].tasks[0].report is None
    assert polling.scan().snapshot == reader.snapshot()
    marker = path.with_name(".required-first-v1")
    marker.touch(mode=0o600)
    missing = reader.apply_changes([marker]).snapshot
    assert missing.runs[0].tasks[0].report is None
    assert polling.scan().snapshot == missing
    assert monitor_module.Monitor(tmp_path).scan().snapshot == missing


def test_invalid_and_missing_records(tmp_path: pathlib.Path) -> None:
    """Unreadable records remain unknown without affecting valid siblings."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    report = _report()
    store.write_report(report)
    other = _report(task_id="second")
    store.write_report(other)
    monitor = monitor_module.Monitor(tmp_path)
    monitor.scan()
    path = tmp_path / "one" / "first-v1.json"
    path.write_text("broken")
    assert monitor.apply_changes([path]).snapshot.runs[
        0
    ].counts == monitor_module.Counts(planned=1, running=1)
    path.write_bytes(b"x" * (state.MAX_REPORT_BYTES + 1))
    assert not monitor.apply_changes([path]).changed
    path.unlink()
    outside = tmp_path.parent / "outside-record.json"
    _replace_record(outside, report)
    path.symlink_to(outside)
    run = monitor.apply_changes([path]).snapshot.runs[0]
    assert run.tasks[0].report is None
    assert run.tasks[1].report == other
    assert run.parents[0].counts == monitor_module.Counts(planned=1, running=1)
    assert run.parents[0].blocked_task_ids == ()
    assert monitor_module.Monitor(tmp_path).scan().snapshot.runs[0] == run


def test_dropped_notifications_and_explicit_rescan(
    tmp_path: pathlib.Path,
) -> None:
    """Periodic metadata reconciliation and forced scans recover lost events."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    monitor = monitor_module.Monitor(tmp_path)
    monitor.scan()
    store.write_report(_report())
    assert monitor.scan().snapshot.runs[0].counts == monitor_module.Counts(
        planned=1, running=1
    )
    store.write_report(_report(task_id="second"))
    assert monitor.scan(force=True).snapshot.runs[
        0
    ].counts == monitor_module.Counts(running=2)
    assert not monitor.scan().changed


def test_reconciliation_reuses_only_current_report_paths(
    tmp_path: pathlib.Path,
) -> None:
    """Reuse bounded path objects while still observing fresh file metadata."""
    store = storage.StateStore(tmp_path / "state")
    manifest = _manifest()
    store.write_manifest(manifest)
    report = _report()
    store.write_report(report)
    reader = monitor_module.Monitor(store.root)
    initial = reader.scan().snapshot
    directory = store.root / "one"
    path = directory / "first-v1.json"
    paths = reader._runs["one"].report_paths["first-v1"]
    assert not reader.scan().changed
    assert reader._runs["one"].report_paths["first-v1"] is paths

    # A direct same-size edit without a directory change must be detected
    # through fresh file stats even without a watch notification.
    original = path.read_bytes()
    directory_mtime = directory.stat().st_mtime_ns
    path.write_bytes(b" " * len(original))
    assert directory.stat().st_mtime_ns == directory_mtime
    assert reader.scan().snapshot.runs[0].tasks[0].report is None
    path.write_bytes(original)
    assert reader.scan().snapshot == initial

    retry = state.Assignment("first", "first", "first-v2", 2, "Carol")
    store.write_manifest(
        dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(
                    manifest.parents[0],
                    tasks=(retry, manifest.parents[0].tasks[1]),
                ),
            ),
        )
    )
    new_report = dataclasses.replace(
        report, assignment_id="first-v2", revision=2
    )
    store.write_report(new_report)
    assert reader.scan().snapshot.runs[0].tasks[0].report == new_report
    assert set(reader._runs["one"].report_paths) == {"first-v2", "second-v1"}
    assert all(path not in reader._fingerprints for path in paths)

    # A removed run releases its cache. A new run at the same path uses its
    # own manifest and reports, even if it has a different assignment list.
    directory.rename(tmp_path / "old-run")
    assert reader.scan().snapshot == monitor_module.Snapshot()
    assert not reader._runs
    assert not reader._fingerprints
    store.write_manifest(
        state.Manifest(
            "one",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (manifest.parents[0].tasks[1],),
                ),
            ),
        )
    )
    second = _report(task_id="second")
    store.write_report(second)
    snapshot = reader.scan().snapshot
    assert snapshot.runs[0].tasks[0].report == second
    assert snapshot == monitor_module.Monitor(store.root).scan().snapshot
    assert set(reader._runs["one"].report_paths) == {"second-v1"}


def test_live_watch_observes_atomic_replacement(tmp_path: pathlib.Path) -> None:
    """The watcher reads current reports published as sibling replacements."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    stop = threading.Event()
    reconcile = threading.Event()
    monitor = monitor_module.Monitor(tmp_path)
    updates = monitor.updates(stop=stop, reconcile=reconcile)
    try:
        initial = next(updates)
        assert initial.snapshot.runs[0].counts == monitor_module.Counts(
            planned=2
        )
        store.write_report(_report())
        # Explicit request covers the race before native watching starts.
        reconcile.set()
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            planned=1, running=1
        )
        store.write_report(_report(task_id="second"))
        start = time.monotonic()
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            running=2
        )
        assert time.monotonic() - start < monitor_module.RECONCILE_SECONDS
    finally:
        stop.set()
        updates.close()


def test_watch_retries_busy_report_without_another_file_event(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A timeout retries a deferred, unchanged fingerprint after unlock."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    first = _report()
    store.write_report(first)
    latest = dataclasses.replace(first, sequence=2)
    fd = os.open(tmp_path / "one", os.O_RDONLY | os.O_DIRECTORY)
    path = tmp_path / "one" / "first-v1.json"

    def busy(*_args: object, **_kwargs: object) -> Generator[set[object]]:
        store.write_report(latest)
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield {(watchfiles.Change.modified, str(path))}
        fcntl.flock(fd, fcntl.LOCK_UN)
        yield set()

    monkeypatch.setattr(watchfiles, "watch", busy)
    stop = threading.Event()
    updates = monitor_module.Monitor(tmp_path).updates(stop=stop)
    try:
        assert next(updates).snapshot.runs[0].tasks[0].report == first
        assert next(updates).snapshot.runs[0].tasks[0].report is None
        assert not next(updates).changed
        assert next(updates).snapshot.runs[0].tasks[0].report == latest
    finally:
        stop.set()
        updates.close()
        os.close(fd)


def test_watch_failure_and_polling_recovery(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed watcher rebuilds state and retries without discarding data."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    stop = threading.Event()

    def overflow(*_args: object, **_kwargs: object) -> None:
        store.write_report(_report())
        raise OSError("event queue overflow")

    monkeypatch.setattr(watchfiles, "watch", overflow)
    updates = monitor_module.Monitor(tmp_path).updates(stop=stop)
    try:
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            planned=2
        )
        recovered = next(updates)
        assert recovered.changed_parents == (("one", "deliverable"),)
        run = recovered.snapshot.runs[0]
        assert run.counts == monitor_module.Counts(planned=1, running=1)
        assert run.parents[0].counts == run.counts
        assert (
            monitor_module.Monitor(tmp_path).scan().snapshot
            == recovered.snapshot
        )
    finally:
        stop.set()
        updates.close()


def test_periodic_reconciliation_recovers_silent_event_loss(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty native watcher batch eventually discovers an unseen write."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(_manifest())
    stop = threading.Event()

    def dropped(*_args: object, **_kwargs: object) -> Generator[set[object]]:
        store.write_report(_report())
        time.sleep(0.02)
        yield set()

    monkeypatch.setattr(watchfiles, "watch", dropped)
    monkeypatch.setattr(monitor_module, "RECONCILE_SECONDS", 0.01)
    updates = monitor_module.Monitor(tmp_path).updates(stop=stop)
    try:
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            planned=2
        )
        assert not next(updates).changed
        recovered = next(updates)
        assert recovered.changed_parents == (("one", "deliverable"),)
        run = recovered.snapshot.runs[0]
        assert run.counts == monitor_module.Counts(planned=1, running=1)
        assert run.parents[0].counts == run.counts
        assert (
            monitor_module.Monitor(tmp_path).scan().snapshot
            == recovered.snapshot
        )
    finally:
        stop.set()
        updates.close()

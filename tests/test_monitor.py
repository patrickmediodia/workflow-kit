"""Test filesystem reconstruction, incremental updates and event recovery."""

from collections.abc import Generator
import dataclasses
import datetime
import json
import pathlib
import threading
import time

import pytest
import watchfiles

from workflow_monitor import monitor as monitor_module
from workflow_monitor import state
from workflow_monitor import storage


def _manifest(run_id: str = "one") -> state.Manifest:
    return state.Manifest(
        run_id,
        1,
        (
            state.Assignment("first", "first-v1", 1, "Alice"),
            state.Assignment("second", "second-v1", 1, "Bob"),
        ),
    )


def _report(
    *, run_id: str = "one", sequence: int = 1, task_id: str = "first"
) -> state.Report:
    return state.Report(
        run_id=run_id,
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
    retry = state.Assignment("first", "first-v2", 2, "Carol")
    store.write_manifest(
        dataclasses.replace(
            manifest, revision=2, tasks=(retry, manifest.tasks[1])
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
        second, assignment_id="first-v2", revision=2
    )
    store.write_report(new_report)
    assert monitor.apply_changes([path.parent / "first-v2.json"]).changed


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
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            planned=1, running=1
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
        assert next(updates).snapshot.runs[0].counts == monitor_module.Counts(
            planned=1, running=1
        )
    finally:
        stop.set()
        updates.close()

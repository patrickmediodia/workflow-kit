"""Test run reconstruction, incremental updates and event recovery."""

from collections.abc import Generator
import dataclasses
import datetime
import pathlib
import threading
import time
import uuid

import pytest
import watchfiles

from workflow_kit.monitoring import backend
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_FIRST = str(uuid.uuid4())
_SECOND = str(uuid.uuid4())


def _manifest(run_id: str = "one") -> models.Manifest:
    tasks = (
        models.Assignment(
            "first",
            "first",
            _FIRST if run_id == "one" else str(uuid.uuid4()),
            1,
            "Alice",
        ),
        models.Assignment(
            "second",
            "second",
            _SECOND if run_id == "one" else str(uuid.uuid4()),
            1,
            "Bob",
        ),
    )
    return models.Manifest(
        run_id, 1, (models.Parent("deliverable", "Deliverable", tasks),)
    )


def _report(*, task_id: str = "first", sequence: int = 1) -> models.Report:
    return models.Report(
        run_id="one",
        parent_id="deliverable",
        task_id=task_id,
        assignment_id=_FIRST if task_id == "first" else _SECOND,
        revision=1,
        sequence=sequence,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )


def test_multiple_runs_and_restart(tmp_path: pathlib.Path) -> None:
    """Reader deltas affect only the changed run and task."""
    store = storage.StateStore(tmp_path)
    with store.writer() as writer:
        writer.write_manifest(_manifest())
        writer.write_manifest(_manifest("two"))
        reader = backend.Monitor(tmp_path)
        initial = reader.scan().snapshot
        assert [run.counts for run in initial.runs] == [
            backend.Counts(planned=2)
        ] * 2
        report = _report()
        writer.write_report(report)
        path = tmp_path / "one" / models.STATE_NAME
        delta = reader.apply_changes([path, path])
        assert delta.changed_runs == ("one",)
        assert delta.changed_tasks == (("one", "first"),)
        assert delta.snapshot.runs[0].counts == backend.Counts(
            planned=1, running=1
        )
        assert delta.snapshot.runs[1] is initial.runs[1]
        assert not reader.apply_changes([path]).changed
        writer.write_report(
            dataclasses.replace(
                report,
                sequence=2,
                progress=models.Progress.BLOCKED,
                event=models.Event.BLOCK,
                blockers=("Waiting for decision",),
            )
        )
        assert reader.apply_changes([path]).snapshot.runs[
            0
        ].counts == backend.Counts(planned=1, blocked=1)
        writer.write_report(
            dataclasses.replace(
                report,
                sequence=3,
                progress=models.Progress.DONE,
                event=models.Event.HANDOFF,
                handoff=models.Handoff.NEEDS_DECISION,
                summary="Review requested",
            )
        )
        final = reader.apply_changes([path]).snapshot
        assert final.runs[0].counts == backend.Counts(planned=1, done=1)
        assert backend.Monitor(tmp_path).scan().snapshot == final


def test_incremental_and_monotonic_reader(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """A previously observed sequence cannot regress within the reader."""
    manifest = _manifest()
    state_writer.write_manifest(manifest)
    start = _report()
    state_writer.write_report(start)
    path = tmp_path / "one" / models.STATE_NAME
    old = path.read_bytes()
    finished = dataclasses.replace(
        start,
        sequence=2,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        handoff=models.Handoff.COMPLETED,
        summary="Done",
        evidence=("checks",),
    )
    state_writer.write_report(finished)
    latest = path.read_bytes()
    reader = backend.Monitor(tmp_path)
    current = reader.scan().snapshot
    tmp_path.chmod(0o755)
    try:
        assert reader.apply_changes([path]).removed_runs == ("one",)
    finally:
        tmp_path.chmod(0o700)
    path.write_bytes(old)
    assert reader.apply_changes([path]).snapshot.runs[
        0
    ].counts == backend.Counts(planned=2)
    path.write_bytes(latest)
    assert reader.apply_changes([path]).snapshot == current
    retry = dataclasses.replace(
        manifest.parents[0].tasks[0],
        assignment_id=str(uuid.uuid4()),
        revision=2,
        owner="Carol",
    )
    state_writer.write_manifest(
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
    assert reader.apply_changes([path]).snapshot.runs[
        0
    ].counts == backend.Counts(planned=2)
    state_writer.write_report(
        dataclasses.replace(
            start, assignment_id=retry.assignment_id, revision=2
        )
    )
    assert reader.apply_changes([path]).snapshot.runs[
        0
    ].counts == backend.Counts(planned=1, running=1)


@pytest.mark.parametrize("damage", ["corrupt", "missing"])
def test_invalid_or_missing_run_is_isolated(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter, damage: str
) -> None:
    """An invalidated run loses completion while healthy runs stay visible."""
    state_writer.write_manifest(_manifest())
    state_writer.write_manifest(_manifest("two"))
    state_writer.write_report(_report())
    reader = backend.Monitor(tmp_path)
    current = reader.scan().snapshot
    path = tmp_path / "one" / models.STATE_NAME
    saved = path.read_bytes()
    if damage == "missing":
        path.unlink()
    else:
        path.write_bytes(b" " * len(saved))
    delta = reader.apply_changes([path])
    assert delta.removed_runs == ("one",)
    assert delta.snapshot.runs == (current.runs[1],)
    assert backend.Monitor(tmp_path).scan().snapshot == delta.snapshot
    path.write_bytes(saved)
    path.chmod(0o600)
    assert reader.scan().snapshot == current


def test_dropped_notifications_and_explicit_rescan(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Metadata and force reconciliation discover unannounced replacements."""
    state_writer.write_manifest(_manifest())
    reader = backend.Monitor(tmp_path)
    reader.scan()
    state_writer.write_report(_report())
    assert reader.scan().snapshot.runs[0].counts == backend.Counts(
        planned=1, running=1
    )
    state_writer.write_report(_report(task_id="second"))
    assert reader.scan(force=True).snapshot.runs[0].counts == backend.Counts(
        running=2
    )
    assert not reader.scan().changed


def test_reconciliation_tracks_run_directory_privacy(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Missed directory mode changes invalidate and restore completed work."""
    state_writer.write_manifest(_manifest())
    state_writer.write_manifest(_manifest("two"))
    report = _report()
    state_writer.write_report(report)
    state_writer.write_report(
        dataclasses.replace(
            report,
            sequence=2,
            progress=models.Progress.DONE,
            event=models.Event.HANDOFF,
            handoff=models.Handoff.COMPLETED,
            summary="Done",
            evidence=("checks",),
        )
    )
    reader = backend.Monitor(tmp_path)
    initial = reader.scan().snapshot
    assert initial.runs[0].counts == backend.Counts(planned=1, done=1)

    directory = tmp_path / "one"
    directory.chmod(0o755)
    removed = reader.scan()
    assert removed.removed_runs == ("one",)
    assert removed.snapshot.runs == (initial.runs[1],)
    assert backend.Monitor(tmp_path).scan().snapshot == removed.snapshot
    assert not reader.scan().changed

    directory.chmod(0o700)
    recovered = reader.scan()
    assert recovered.changed_runs == ("one",)
    assert recovered.snapshot == initial
    assert backend.Monitor(tmp_path).scan().snapshot == initial
    assert not reader.scan().changed


def _fail_the_first_read_of_run_one(
    monkeypatch: pytest.MonkeyPatch, root: pathlib.Path
) -> list[str]:
    """Make one real read fail, and note each run read.

    Returns:
        The IDs of the runs read, filled in as reads happen.
    """
    reads: list[str] = []
    fail_next = True
    original_read = storage.StateStore.read_run

    def read_run(
        store: storage.StateStore, run_id: str
    ) -> models.RunState | None:
        nonlocal fail_next
        reads.append(run_id)
        if run_id == "one" and fail_next:
            fail_next = False
            # Fail the real validated read without changing the run's file
            # or directory metadata. The recovery notification is lost.
            root.chmod(0o755)
            try:
                return original_read(store, run_id)
            finally:
                root.chmod(0o700)
        return original_read(store, run_id)

    monkeypatch.setattr(storage.StateStore, "read_run", read_run)
    return reads


@pytest.mark.parametrize("previously_seen", [False, True])
def test_reconciliation_retries_failed_read(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
    previously_seen: bool,
) -> None:
    """A transient root failure cannot hide unchanged, readable state."""
    state_writer.write_manifest(_manifest())
    state_writer.write_manifest(_manifest("two"))
    state_writer.write_report(_report())
    expected = backend.Monitor(tmp_path).scan().snapshot
    reader = backend.Monitor(tmp_path)
    if previously_seen:
        assert reader.scan().snapshot == expected

    reads = _fail_the_first_read_of_run_one(monkeypatch, tmp_path)
    path = tmp_path / "one" / models.STATE_NAME
    failed = reader.apply_changes([path]) if previously_seen else reader.scan()
    assert failed.snapshot.runs == (expected.runs[1],)
    if previously_seen:
        assert failed.removed_runs == ("one",)
    assert reads.count("one") == 1
    reads.clear()

    recovered = reader.scan()
    assert recovered.changed_runs == ("one",)
    assert recovered.changed_parents == (("one", "deliverable"),)
    assert recovered.snapshot == expected
    assert recovered.snapshot.runs[1] is failed.snapshot.runs[0]
    assert reads == ["one"]
    reads.clear()
    assert not reader.scan().changed
    assert not reads


def test_live_watch_observes_atomic_replacement(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """The watcher reads current reports published as sibling replacements."""
    state_writer.write_manifest(_manifest())
    stop = threading.Event()
    reconcile = threading.Event()
    monitor = backend.Monitor(tmp_path)
    updates = monitor.updates(stop=stop, reconcile=reconcile)
    try:
        initial = next(updates)
        assert initial.snapshot.runs[0].counts == backend.Counts(planned=2)
        state_writer.write_report(_report())
        # Explicit request covers the race before native watching starts.
        reconcile.set()
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            planned=1, running=1
        )
        state_writer.write_report(_report(task_id="second"))
        start = time.monotonic()
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            running=2
        )
        assert time.monotonic() - start < backend.RECONCILE_SECONDS
    finally:
        stop.set()
        updates.close()


def test_watch_failure_and_polling_recovery(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed watcher rebuilds state and retries without discarding data."""
    state_writer.write_manifest(_manifest())
    stop = threading.Event()

    def overflow(*_args: object, **_kwargs: object) -> None:
        state_writer.write_report(_report())
        raise OSError("event queue overflow")

    monkeypatch.setattr(watchfiles, "watch", overflow)
    updates = backend.Monitor(tmp_path).updates(stop=stop)
    try:
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            planned=2
        )
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            planned=1, running=1
        )
    finally:
        stop.set()
        updates.close()


def test_periodic_reconciliation_recovers_silent_event_loss(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty native watcher batch eventually discovers an unseen write."""
    state_writer.write_manifest(_manifest())
    stop = threading.Event()

    def dropped(*_args: object, **_kwargs: object) -> Generator[set[object]]:
        state_writer.write_report(_report())
        time.sleep(0.02)
        yield set()

    monkeypatch.setattr(watchfiles, "watch", dropped)
    monkeypatch.setattr(backend, "RECONCILE_SECONDS", 0.01)
    updates = backend.Monitor(tmp_path).updates(stop=stop)
    try:
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            planned=2
        )
        assert not next(updates).changed
        assert next(updates).snapshot.runs[0].counts == backend.Counts(
            planned=1, running=1
        )
    finally:
        stop.set()
        updates.close()

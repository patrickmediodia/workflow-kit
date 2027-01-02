"""Test filesystem reconstruction, incremental updates and event recovery."""

from collections.abc import Generator
import dataclasses
import datetime
import hashlib
import json
import pathlib
import signal
import sys
import threading
import uuid

import pytest

from workflow_kit.monitoring import backend
from workflow_kit.monitoring import cli
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def _attempt(label: str) -> str:
    """Build named UUID4 attempt fixtures.

    Returns:
        A deterministic UUID4 string derived from the label.
    """
    return str(
        uuid.UUID(bytes=hashlib.sha256(label.encode()).digest()[:16], version=4)
    )


def _manifest(run_id: str = "one") -> models.Manifest:
    return models.Manifest(
        run_id,
        1,
        (
            models.Parent(
                "deliverable",
                "Deliverable",
                (
                    models.Assignment(
                        "first", "first", _attempt("first-v1"), 1, "Alice"
                    ),
                    models.Assignment(
                        "second", "second", _attempt("second-v1"), 1, "Bob"
                    ),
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
) -> models.Report:
    return models.Report(
        run_id=run_id,
        parent_id=parent_id,
        task_id=task_id,
        assignment_id=_attempt(f"{task_id}-v1"),
        revision=1,
        sequence=sequence,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )


def _hierarchical_manifest() -> models.Manifest:
    manifest = _manifest()
    parent = manifest.parents[0]
    return dataclasses.replace(
        manifest,
        parents=(
            dataclasses.replace(parent, tasks=tuple(reversed(parent.tasks))),
            models.Parent(
                "first",
                "A second deliverable",
                (
                    models.Assignment(
                        "third", "Third", _attempt("third-v1"), 1, "Carol"
                    ),
                    models.Assignment(
                        "fourth", "Fourth", _attempt("fourth-v1"), 1, "Dan"
                    ),
                    models.Assignment(
                        "fifth", "Fifth", _attempt("fifth-v1"), 1, "Eve"
                    ),
                ),
            ),
        ),
    )


def _assert_initial_projection(initial: backend.Delta) -> None:
    """Check order, ownership and counts before any report."""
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
    assert run.parents[0] == backend.ParentSnapshot(
        parent_id="deliverable",
        title="Deliverable",
        task_ids=("second", "first"),
        counts=backend.Counts(planned=2),
        total=2,
        blocked_task_ids=(),
    )
    assert run.counts == backend.Counts(planned=5)


def _report_one_blocked_and_one_done(
    state_writer: storage.StateWriter,
) -> tuple[models.Report, models.Report]:
    """Start four tasks, then block one and complete another.

    Returns:
        The first task's running report and the second task's block.
    """
    first = _report()
    second = _report(task_id="second")
    third = _report(task_id="third", parent_id="first")
    fourth = _report(task_id="fourth", parent_id="first")
    for report in (first, second, third, fourth):
        state_writer.write_report(report)
    blocked = dataclasses.replace(
        first,
        sequence=2,
        progress=models.Progress.BLOCKED,
        event=models.Event.BLOCK,
    )
    completed = dataclasses.replace(
        fourth,
        sequence=2,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        handoff=models.Handoff.NEEDS_DECISION,
        summary="Decision pending",
    )
    state_writer.write_report(blocked)
    state_writer.write_report(completed)
    return first, blocked


def _assert_mixed_summary(delta: backend.Delta, initial: backend.Delta) -> None:
    """Check the counts and the parents that mixed reports give."""
    run = delta.snapshot.runs[0]
    assert run.counts == backend.Counts(planned=1, running=2, blocked=1, done=1)
    assert run.parents[0].counts == backend.Counts(running=1, blocked=1)
    assert run.parents[0].blocked_task_ids == ("first",)
    assert run.parents[1] == backend.ParentSnapshot(
        parent_id="first",
        title="A second deliverable",
        task_ids=("third", "fourth", "fifth"),
        counts=backend.Counts(planned=1, running=1, done=1),
        total=3,
        blocked_task_ids=(),
    )
    assert run.tasks[2].parent_id == "first"
    assert run.tasks[2].title == "Third"
    assert run.tasks[2].owner == "Carol"
    assert delta.changed_parents == initial.changed_parents


def _move_the_blocker(
    state_writer: storage.StateWriter,
    first: models.Report,
    blocked: models.Report,
) -> None:
    """Resume the blocked task and block its sibling."""
    # A blocker can move between tasks without changing any state counts.
    state_writer.write_report(
        dataclasses.replace(first, sequence=3, event=models.Event.RESUME)
    )
    state_writer.write_report(
        dataclasses.replace(
            blocked, task_id="second", assignment_id=_attempt("second-v1")
        )
    )


def _assert_only_the_blocker_moved(
    reader: backend.Monitor, root: pathlib.Path, run: backend.RunSnapshot
) -> None:
    """Check an update that changes no counts."""
    changed = reader.apply_changes(
        [
            root / "one" / models.STATE_NAME,
            root / "one" / models.STATE_NAME,
        ]
    )
    assert changed.changed_parents == (("one", "deliverable"),)
    assert changed.snapshot.runs[0].counts == run.counts
    assert changed.snapshot.runs[0].parents[0].blocked_task_ids == ("second",)
    assert changed.snapshot.runs[0].parents[1] == run.parents[1]
    assert backend.Monitor(root).scan().snapshot == changed.snapshot
    assert not reader.scan().changed


def _assert_detail_changes_keep_parents(
    reader: backend.Monitor,
    state_writer: storage.StateWriter,
    blocked: models.Report,
) -> None:
    """Block both tasks, then change only one task's blockers."""
    state_writer.write_report(dataclasses.replace(blocked, sequence=4))
    both_blocked = reader.scan(force=True).snapshot.runs[0].parents[0]
    assert both_blocked.counts == backend.Counts(blocked=2)
    assert both_blocked.blocked_task_ids == ("second", "first")
    state_writer.write_report(
        dataclasses.replace(blocked, sequence=5, blockers=("new",))
    )
    detail_delta = reader.scan()
    assert detail_delta.changed_tasks == (("one", "first"),)
    assert detail_delta.changed_parents == ()


def test_parent_projection_and_deltas(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Use manifest order and derive summaries from only current leaves."""
    manifest = _hierarchical_manifest()
    state_writer.write_manifest(manifest)
    reader = backend.Monitor(tmp_path)
    initial = reader.scan()
    _assert_initial_projection(initial)
    first, blocked = _report_one_blocked_and_one_done(state_writer)
    # All notifications were lost. Periodic reconciliation derives the same
    # mixed-state summary a reader starting from disk would obtain.
    delta = reader.scan()
    run = delta.snapshot.runs[0]
    _assert_mixed_summary(delta, initial)
    _move_the_blocker(state_writer, first, blocked)
    _assert_only_the_blocker_moved(reader, tmp_path, run)
    _assert_detail_changes_keep_parents(reader, state_writer, blocked)
    # The older view is immutable and retains its original counts and IDs.
    assert initial.snapshot.runs[0].parents[0].counts.planned == 2
    assert run.parents[0].blocked_task_ids == ("first",)


def _retry_one_task_and_add_another(
    state_writer: storage.StateWriter, manifest: models.Manifest
) -> None:
    """Revise the first parent of the manifest."""
    parent = manifest.parents[0]
    replacement = models.Assignment(
        "second", "second", _attempt("second-v2"), 2, "New owner"
    )
    extra = models.Assignment(
        "sixth", "Sixth", _attempt("sixth-v1"), 1, "Frank"
    )
    state_writer.write_manifest(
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


def _assert_the_retry_lost_its_credit(updated: backend.Delta) -> None:
    """Check the summary of the revised parent."""
    assert updated.changed_parents == (("one", "deliverable"),)
    assert updated.changed_tasks == (("one", "second"), ("one", "sixth"))
    run = updated.snapshot.runs[0]
    assert run.parents[0].counts == backend.Counts(planned=3)
    assert run.parents[0].total == 3
    assert run.parents[0].task_ids == ("second", "first", "sixth")
    assert run.parents[0].blocked_task_ids == ()
    assert run.tasks[0].assignment_id == _attempt("second-v2")
    assert run.tasks[0].owner == "New owner"
    assert run.tasks[0].report is None


def _assert_an_invalid_image_recovers(
    reader: backend.Monitor, root: pathlib.Path, updated: backend.Delta
) -> None:
    """Lose the run to an invalid file, then restore it."""
    path = root / "one" / models.STATE_NAME
    raw = path.read_bytes()
    path.write_text("invalid run image")
    missing = reader.apply_changes([path])
    assert missing.removed_runs == ("one",)
    assert not missing.snapshot.runs
    assert backend.Monitor(root).scan().snapshot == missing.snapshot
    path.write_bytes(raw)
    restored = reader.scan()
    assert restored.snapshot == updated.snapshot
    assert restored.changed_parents == (
        ("one", "deliverable"),
        ("one", "first"),
    )
    assert backend.Monitor(root).scan().snapshot == restored.snapshot


def test_parent_reassignment_and_unavailable_manifest(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Revoke old credit and rebuild all summaries when a manifest recovers."""
    manifest = _hierarchical_manifest()
    state_writer.write_manifest(manifest)
    report = _report(task_id="second")
    state_writer.write_report(report)
    state_writer.write_report(
        dataclasses.replace(
            report,
            sequence=2,
            event=models.Event.BLOCK,
            progress=models.Progress.BLOCKED,
        )
    )
    reader = backend.Monitor(tmp_path)
    previous = reader.scan().snapshot.runs[0]
    assert previous.parents[0].blocked_task_ids == ("second",)
    _retry_one_task_and_add_another(state_writer, manifest)
    updated = reader.scan()
    _assert_the_retry_lost_its_credit(updated)
    _assert_an_invalid_image_recovers(reader, tmp_path, updated)


def test_headless_parent_projection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One-shot and streaming JSON expose the same hierarchy and counts."""
    state_writer.write_manifest(_hierarchical_manifest())
    state_writer.write_report(_report())
    latest = dataclasses.replace(
        _report(),
        sequence=2,
        event=models.Event.BLOCK,
        progress=models.Progress.BLOCKED,
    )
    reader = backend.Monitor(tmp_path)
    initial = reader.scan().snapshot
    expected = json.loads(json.dumps(dataclasses.asdict(initial)))
    monkeypatch.setattr(signal, "signal", lambda *_args: None)
    monkeypatch.setattr(
        sys, "argv", ["workflow-monitor", "--root", str(tmp_path), "--once"]
    )
    cli.main()
    assert json.loads(capsys.readouterr().out) == expected

    def updates(
        self: backend.Monitor,
        *,
        stop: threading.Event,
        reconcile: threading.Event | None = None,
    ) -> Generator[backend.Delta]:
        yield self.scan()
        yield self.scan()  # unchanged views are not emitted again
        state_writer.write_report(latest)
        yield self.scan()

    monkeypatch.setattr(backend.Monitor, "updates", updates)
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
        "counts": {
            "planned": 1,
            "running": 0,
            "blocked": 1,
            "done": 0,
            "cancelled": 0,
        },
        "total": 2,
        "blocked_task_ids": ["first"],
    }
    assert run["tasks"][1]["parent_id"] == "deliverable"
    assert run["tasks"][1]["owner"] == "Alice"
    assert rows[1] == json.loads(
        json.dumps(dataclasses.asdict(reader.scan().snapshot))
    )


def _record_run_reads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Note the ID of each run that is read from disk.

    Returns:
        The IDs of the runs read, filled in as reads happen.
    """
    calls: list[str] = []
    read_run = storage.StateStore.read_run

    def read_once(
        store: storage.StateStore, run_id: str
    ) -> models.RunState | None:
        calls.append(run_id)
        return read_run(store, run_id)

    monkeypatch.setattr(storage.StateStore, "read_run", read_once)
    return calls


def test_coalesced_run_reads_and_invalid_sibling_recovery(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read each changed run once while retaining unrelated healthy views."""
    store = storage.StateStore(tmp_path)
    manifest = _hierarchical_manifest()
    other = models.Manifest(
        "two",
        1,
        (
            models.Parent(
                "other",
                "Other",
                (
                    models.Assignment(
                        "task", "Task", str(uuid.uuid4()), 1, "Bob"
                    ),
                ),
            ),
        ),
    )
    with store.writer() as writer:
        writer.write_manifest(manifest)
        writer.write_manifest(other)
        reader = backend.Monitor(tmp_path)
        initial = reader.scan().snapshot
        first = _report()
        writer.write_report(first)
        path = tmp_path / "one" / models.STATE_NAME
        calls = _record_run_reads(monkeypatch)
        delta = reader.apply_changes(
            [path, path, path.parent, path.with_suffix(".tmp")]
        )
        assert calls == ["one"]
        assert delta.changed_parents == (("one", "deliverable"),)
        assert delta.snapshot.runs[1] is initial.runs[1]
        assert delta.snapshot.runs[0].tasks[1].report == first
        saved = path.read_bytes()
        path.write_text("broken")
        missing = reader.apply_changes([path])
        assert missing.removed_runs == ("one",)
        assert missing.snapshot.runs == (initial.runs[1],)
        assert backend.Monitor(tmp_path).scan().snapshot == missing.snapshot
        path.write_bytes(saved)
        # No event reached this observer for the recovery.
        recovered = reader.scan()
        assert recovered.snapshot == delta.snapshot
        assert backend.Monitor(tmp_path).scan().snapshot == recovered.snapshot

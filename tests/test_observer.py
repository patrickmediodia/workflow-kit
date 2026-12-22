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

from workflow_monitor import __main__ as cli
from workflow_monitor import monitor as monitor_module
from workflow_monitor import state
from workflow_monitor import storage


def _attempt(label: str) -> str:
    """Build named UUID4 attempt fixtures."""
    return str(
        uuid.UUID(bytes=hashlib.sha256(label.encode()).digest()[:16], version=4)
    )


def _manifest(run_id: str = "one") -> state.Manifest:
    return state.Manifest(
        run_id,
        1,
        (
            state.Parent(
                "deliverable",
                "Deliverable",
                (
                    state.Assignment(
                        "first", "first", _attempt("first-v1"), 1, "Alice"
                    ),
                    state.Assignment(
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
) -> state.Report:
    return state.Report(
        run_id=run_id,
        parent_id=parent_id,
        task_id=task_id,
        assignment_id=_attempt(f"{task_id}-v1"),
        revision=1,
        sequence=sequence,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )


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
                    state.Assignment(
                        "third", "Third", _attempt("third-v1"), 1, "Carol"
                    ),
                    state.Assignment(
                        "fourth", "Fourth", _attempt("fourth-v1"), 1, "Dan"
                    ),
                    state.Assignment(
                        "fifth", "Fifth", _attempt("fifth-v1"), 1, "Eve"
                    ),
                ),
            ),
        ),
    )


def test_parent_projection_and_deltas(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Use manifest order and derive summaries from only current leaves."""
    manifest = _hierarchical_manifest()
    state_writer.write_manifest(manifest)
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
        state_writer.write_report(report)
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
        summary="Decision pending",
    )
    state_writer.write_report(blocked)
    state_writer.write_report(completed)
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
    state_writer.write_report(
        dataclasses.replace(first, sequence=3, event=state.Event.RESUME)
    )
    state_writer.write_report(
        dataclasses.replace(
            blocked, task_id="second", assignment_id=_attempt("second-v1")
        )
    )
    changed = reader.apply_changes(
        [
            tmp_path / "one" / state.STATE_NAME,
            tmp_path / "one" / state.STATE_NAME,
        ]
    )
    assert changed.changed_parents == (("one", "deliverable"),)
    assert changed.snapshot.runs[0].counts == run.counts
    assert changed.snapshot.runs[0].parents[0].blocked_task_ids == ("second",)
    assert changed.snapshot.runs[0].parents[1] == run.parents[1]
    assert monitor_module.Monitor(tmp_path).scan().snapshot == changed.snapshot
    assert not reader.scan().changed
    state_writer.write_report(dataclasses.replace(blocked, sequence=4))
    both_blocked = reader.scan(force=True).snapshot.runs[0].parents[0]
    assert both_blocked.counts == monitor_module.Counts(blocked=2)
    assert both_blocked.blocked_task_ids == ("second", "first")
    state_writer.write_report(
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
            event=state.Event.BLOCK,
            progress=state.Progress.BLOCKED,
        )
    )
    reader = monitor_module.Monitor(tmp_path)
    previous = reader.scan().snapshot.runs[0]
    assert previous.parents[0].blocked_task_ids == ("second",)
    parent = manifest.parents[0]
    replacement = state.Assignment(
        "second", "second", _attempt("second-v2"), 2, "New owner"
    )
    extra = state.Assignment("sixth", "Sixth", _attempt("sixth-v1"), 1, "Frank")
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
    updated = reader.scan()
    assert updated.changed_parents == (("one", "deliverable"),)
    assert updated.changed_tasks == (("one", "second"), ("one", "sixth"))
    run = updated.snapshot.runs[0]
    assert run.parents[0].counts == monitor_module.Counts(planned=3)
    assert run.parents[0].total == 3
    assert run.parents[0].task_ids == ("second", "first", "sixth")
    assert run.parents[0].blocked_task_ids == ()
    assert run.tasks[0].assignment_id == _attempt("second-v2")
    assert run.tasks[0].owner == "New owner"
    assert run.tasks[0].report is None
    path = tmp_path / "one" / state.STATE_NAME
    raw = path.read_bytes()
    path.write_text("invalid run image")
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
        state_writer.write_report(latest)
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


def test_coalesced_run_reads_and_invalid_sibling_recovery(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read each changed run once while retaining unrelated healthy views."""
    store = storage.StateStore(tmp_path)
    manifest = _hierarchical_manifest()
    other = state.Manifest(
        "two",
        1,
        (
            state.Parent(
                "other",
                "Other",
                (
                    state.Assignment(
                        "task", "Task", str(uuid.uuid4()), 1, "Bob"
                    ),
                ),
            ),
        ),
    )
    with store.writer() as writer:
        writer.write_manifest(manifest)
        writer.write_manifest(other)
        reader = monitor_module.Monitor(tmp_path)
        initial = reader.scan().snapshot
        first = _report()
        writer.write_report(first)
        path = tmp_path / "one" / state.STATE_NAME
        calls: list[str] = []
        read_run = storage.StateStore.read_run

        def read_once(
            store: storage.StateStore, run_id: str
        ) -> storage.RunState | None:
            calls.append(run_id)
            return read_run(store, run_id)

        monkeypatch.setattr(storage.StateStore, "read_run", read_once)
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
        assert (
            monitor_module.Monitor(tmp_path).scan().snapshot == missing.snapshot
        )
        path.write_bytes(saved)
        # No event reached this observer for the recovery.
        recovered = reader.scan()
        assert recovered.snapshot == delta.snapshot
        assert (
            monitor_module.Monitor(tmp_path).scan().snapshot
            == recovered.snapshot
        )

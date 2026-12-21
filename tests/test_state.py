"""Headless contract, state persistence and reporting tests."""

import concurrent.futures
import dataclasses
import json
import os
import pathlib
import subprocess
import sys
import threading
from unittest import mock

import pytest

from workflow_monitor import report as report_module
from workflow_monitor import state
from workflow_monitor import storage

_ASSIGNMENT = state.Assignment("task1", "Task one", "attempt1", 1, "worker")
_PARENT = state.Parent("parent1", "Parent one", (_ASSIGNMENT,))
_MANIFEST = state.Manifest("run1", 1, (_PARENT,))
_START = state.Report(
    run_id="run1",
    parent_id="parent1",
    task_id="task1",
    assignment_id="attempt1",
    revision=1,
    sequence=1,
    progress=state.Progress.RUNNING,
    event=state.Event.START,
    updated_at="2026-12-20T12:00:00+00:00",
)


def _manifest_with_tasks(
    revision: int, tasks: tuple[state.Assignment, ...]
) -> state.Manifest:
    return dataclasses.replace(
        _MANIFEST,
        revision=revision,
        parents=(dataclasses.replace(_PARENT, tasks=tasks),),
    )


@pytest.fixture
def store(tmp_path: pathlib.Path) -> storage.StateStore:
    """Create an isolated run with a planned assignment."""
    result = storage.StateStore(tmp_path / "state")
    result.write_manifest(_MANIFEST)
    return result


def test_restart_and_lifecycle(store: storage.StateStore) -> None:
    """Reports persist without a viewer through all lifecycle events."""
    assert store.read_manifest("run1") == _MANIFEST
    assert store.read_report("run1", "attempt1") is None
    reports = (
        _START,
        dataclasses.replace(
            _START,
            sequence=2,
            event=state.Event.PROGRESS,
            evidence=("work tree inspection",),
            next_steps=("run checks",),
        ),
        dataclasses.replace(
            _START,
            sequence=3,
            event=state.Event.BLOCK,
            progress=state.Progress.BLOCKED,
            blockers=("missing input",),
        ),
        dataclasses.replace(_START, sequence=4, event=state.Event.RESUME),
        dataclasses.replace(
            _START,
            sequence=5,
            progress=state.Progress.DONE,
            event=state.Event.HANDOFF,
            handoff=state.Handoff.COMPLETED,
            evidence=("checks passed",),
        ),
    )
    for report in reports:
        store.write_report(report)
        restarted = storage.StateStore(store.root)
        assert restarted.read_manifest("run1") == _MANIFEST
        assert restarted.read_report("run1", "attempt1") == report
    assert sorted(path.name for path in (store.root / "run1").iterdir()) == [
        ".required-attempt1",
        ".watermark-attempt1",
        "attempt1.json",
        "manifest.json",
    ]
    assert (store.root.stat().st_mode & 0o777) == 0o700
    assert ((store.root / "run1").stat().st_mode & 0o777) == 0o700
    assert ((store.root / "run1/attempt1.json").stat().st_mode & 0o777) == 0o600
    watermark = store.root / "run1/.watermark-attempt1"
    assert (watermark.stat().st_mode & 0o777) == 0o600
    marker = store.root / "run1/.required-attempt1"
    assert (marker.stat().st_mode & 0o777) == 0o600
    assert marker.read_bytes() == b""


def _cli(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the installed reporting command in a fresh process."""
    return subprocess.run(
        [
            str(
                pathlib.Path(sys.executable).with_name(
                    "workflow-monitor-report"
                )
            ),
            "--root",
            str(root),
            *args,
        ],
        check=False,
        capture_output=True,
        text=True,
    )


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
    other_task = state.Assignment("task2", "Task two", "other1", 1, "other")
    other_parent = state.Parent("parent2", "Parent two", (other_task,))
    manifest = dataclasses.replace(_MANIFEST, parents=(_PARENT, other_parent))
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
        assert restarted.read_current_report("run1", "attempt1") == previous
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
        assert not state.match_report(manifest, _PARENT, _ASSIGNMENT, received)
        assert restarted.read_current_report("run1", "attempt1") == confirmed
        previous = report
    replay = _cli(root, "publish", str(input_file))
    assert replay.returncode == 1
    assert not replay.stdout
    assert "sequence" in replay.stderr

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
    # Evidence inspected using the earlier handoff cannot authorize acceptance.
    assert _verify_cli(root, handoff).returncode == 1
    assert _verify_cli(root, newer).returncode == 0
    retry_task = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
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


def test_handoff_verify_does_not_write(store: storage.StateStore) -> None:
    """No verification receipt is persisted on success or failure."""
    handoff = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        evidence=("revision checks",),
    )
    store.write_report(handoff)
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
    store: storage.StateStore,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A replacement may succeed despite a failed publishing command."""
    handoff = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        evidence=("revision checks",),
    )
    source = tmp_path / "handoff.json"
    source.write_text(json.dumps(state.report_data(handoff)))
    replace = os.replace

    def replace_then_fail(
        src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == "attempt1.json":
            raise OSError("injected failure after replacement")

    with mock.patch(
        "workflow_monitor.storage.os.replace", side_effect=replace_then_fail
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
    assert restarted.read_current_report("run1", "attempt1") == handoff
    assert _cli(store.root, "publish", str(source)).returncode == 1
    assert _verify_cli(store.root, handoff).returncode == 0
    assert (
        _verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )


@pytest.mark.parametrize("missing_marker", [False, True])
def test_handoff_without_freshness_is_unverified_after_restart(
    store: storage.StateStore, missing_marker: bool
) -> None:
    """A matching report lacking independent freshness receives no credit."""
    handoff = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
        evidence=("revision checks",),
    )
    store.write_report(handoff)
    (store.root / "run1/.watermark-attempt1").unlink()
    if missing_marker:
        (store.root / "run1/.required-attempt1").unlink()
    result = _verify_cli(store.root, handoff)
    assert result.returncode == 1
    assert not result.stdout


def test_failed_replacement_preserves_previous(
    store: storage.StateStore,
) -> None:
    """The previous complete report survived a failed atomic replacement."""
    store.write_report(_START)
    with (
        mock.patch(
            "workflow_monitor.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
    ):
        store.write_report(dataclasses.replace(_START, sequence=2))
    assert store.read_report("run1", "attempt1") == _START
    assert not list((store.root / "run1").glob("*.tmp"))


def test_snapshot_without_watermark_fails_closed(
    store: storage.StateStore,
) -> None:
    """An unreserved snapshot cannot receive credit or seed a watermark."""
    path = store.root / "run1/attempt1.json"
    path.write_text(json.dumps(state.report_data(_START)))
    path.chmod(0o600)
    assert store.read_report("run1", "attempt1") is None
    assert store.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="watermark"):
        store.write_report(dataclasses.replace(_START, sequence=2))


def test_watermark_survives_missing_requirement_marker(
    store: storage.StateStore,
) -> None:
    """A retained watermark protects freshness and reseeds the marker."""
    store.write_report(_START)
    marker = store.root / "run1/.required-attempt1"
    marker.unlink()
    assert store.read_report("run1", "attempt1") == _START
    with pytest.raises(state.InvalidRecordError, match="sequence"):
        store.write_report(_START)
    latest = dataclasses.replace(_START, sequence=2)
    store.write_report(latest)
    assert marker.is_file()
    assert store.read_report("run1", "attempt1") == latest


def test_first_watermark_failure_requires_fresh_attempt(
    store: storage.StateStore,
) -> None:
    """An interrupted initialization with uncertain freshness fails closed."""
    with (
        mock.patch(
            "workflow_monitor.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
    ):
        store.write_report(_START)
    assert (store.root / "run1/.required-attempt1").is_file()
    assert not (store.root / "run1/.watermark-attempt1").exists()
    assert store.read_report("run1", "attempt1") is None
    assert store.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="watermark"):
        store.write_report(_START)
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    store.write_manifest(_manifest_with_tasks(2, (retry,)))
    latest = dataclasses.replace(_START, assignment_id="attempt2", revision=2)
    store.write_report(latest)
    assert store.read_current_report("run1", "attempt2") == latest


@pytest.mark.parametrize(
    "raw",
    [
        b"{bad json",
        b"x" * state.MAX_REPORT_BYTES,
        b'{"sequence":true,"digest":"wrong"}',
        b'{"sequence":2,"digest":"not SHA256"}',
    ],
)
def test_invalid_watermarks_are_unavailable(
    store: storage.StateStore, raw: bytes
) -> None:
    """Malformed freshness metadata cannot authorize a report or update."""
    store.write_report(_START)
    watermark = store.root / "run1/.watermark-attempt1"
    watermark.write_bytes(raw)
    assert store.read_report("run1", "attempt1") is None
    assert store.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError):
        store.write_report(dataclasses.replace(_START, sequence=2))


def test_watermark_symlink_does_not_redirect(
    store: storage.StateStore, tmp_path: pathlib.Path
) -> None:
    """Use the existing private no-follow file checks for watermarks."""
    store.write_report(_START)
    watermark = store.root / "run1/.watermark-attempt1"
    outside = tmp_path / "outside"
    original = watermark.read_bytes()
    watermark.rename(outside)
    watermark.symlink_to(outside)
    assert store.read_report("run1", "attempt1") is None
    assert store.read_current_report("run1", "attempt1") is None
    with pytest.raises(OSError):
        store.write_report(dataclasses.replace(_START, sequence=2))
    assert outside.read_bytes() == original


def test_oversized_update_does_not_advance_watermark(
    store: storage.StateStore,
) -> None:
    """Check canonical report bounds before reserving the sequence."""
    store.write_report(_START)
    with pytest.raises(state.InvalidRecordError, match="size limit"):
        store.write_report(
            dataclasses.replace(
                _START, sequence=2, evidence=("x" * state.MAX_REPORT_BYTES,)
            )
        )
    assert store.read_report("run1", "attempt1") == _START
    latest = dataclasses.replace(_START, sequence=2)
    store.write_report(latest)
    assert store.read_report("run1", "attempt1") == latest


@pytest.mark.parametrize(
    "change",
    [
        {"parent_id": "another"},
        {"task_id": "another"},
        {"run_id": "another"},
        {"assignment_id": "another"},
        {"revision": 2},
        {"sequence": 1},
        {"sequence": 2},
    ],
)
def test_duplicate_out_of_order_and_wrong_identity(
    store: storage.StateStore, change: dict[str, object]
) -> None:
    """Invalid updates do not overwrite a currently valid snapshot."""
    store.write_report(_START)
    current = dataclasses.replace(_START, sequence=3)
    store.write_report(current)
    data = state.report_data(current)
    data.update(change)
    with pytest.raises((state.InvalidRecordError, FileNotFoundError)):
        store.write_report(state.parse_report(data))
    assert store.read_report("run1", "attempt1") == current


def test_retry_and_manifest_revision(store: storage.StateStore) -> None:
    """A retry advances attempt identity and protects obsolete records."""
    store.write_report(_START)
    with pytest.raises(state.InvalidRecordError, match="increase"):
        store.write_manifest(_MANIFEST)
    with pytest.raises(state.InvalidRecordError, match="nonempty parents"):
        store.write_manifest(state.Manifest("run1", 2, ()))
    assert store.read_manifest("run1") == _MANIFEST
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    store.write_manifest(_manifest_with_tasks(2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        store.write_report(dataclasses.replace(_START, sequence=2))
    with pytest.raises(state.InvalidRecordError, match="requires"):
        store.write_manifest(_manifest_with_tasks(3, (_ASSIGNMENT,)))
    new = dataclasses.replace(_START, assignment_id="attempt2", revision=2)
    store.write_report(new)
    assert store.read_report("run1", "attempt1") == _START
    assert store.read_current_report("run1", "attempt1") is None
    assert store.read_current_report("run1", "attempt2") == new


def test_quiet_retired_assignment_cannot_be_reused(
    store: storage.StateStore,
) -> None:
    """Reserve unreported attempt IDs across restarts."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    current = _manifest_with_tasks(2, (retry,))
    store.write_manifest(current)
    restarted = storage.StateStore(store.root)
    recycled = dataclasses.replace(_ASSIGNMENT, revision=3)
    with pytest.raises(state.InvalidRecordError, match="already published"):
        restarted.write_manifest(_manifest_with_tasks(3, (recycled,)))
    cross_task = dataclasses.replace(recycled, task_id="task2", revision=1)
    with pytest.raises(state.InvalidRecordError, match="already published"):
        restarted.write_manifest(_manifest_with_tasks(3, (retry, cross_task)))
    assert restarted.read_manifest("run1") == current
    assert restarted.read_report("run1", "attempt1") is None


def test_failed_manifest_replacement_allows_current_attempt(
    store: storage.StateStore,
) -> None:
    """Keep current attempts writable until replacement is published."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    current = _manifest_with_tasks(2, (retry,))
    with (
        mock.patch(
            "workflow_monitor.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
    ):
        store.write_manifest(current)
    restarted = storage.StateStore(store.root)
    assert restarted.read_manifest("run1") == _MANIFEST
    restarted.write_report(_START)
    restarted.write_manifest(current)
    assert restarted.read_manifest("run1") == current
    assert restarted.read_current_report("run1", "attempt1") is None


@pytest.mark.parametrize("handoff", list(state.Handoff))
def test_handoff_separate_from_acceptance(
    store: storage.StateStore,
    handoff: state.Handoff,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Matching reports preserve outcomes without granting gate authority."""
    completed = dataclasses.replace(
        _START,
        event=state.Event.HANDOFF,
        handoff=handoff,
        progress=state.Progress.DONE,
    )
    verify_args = {
        "run_id": "run1",
        "parent_id": "parent1",
        "task_id": "task1",
        "assignment_id": "attempt1",
        "revision": 1,
        "sequence": 1,
    }
    with pytest.raises(state.InvalidRecordError, match="unavailable"):
        main_report_verification(store)
    store.write_report(completed)
    with pytest.raises(state.InvalidRecordError, match="evidence"):
        main_report_verification(store)
    valid = dataclasses.replace(
        completed, evidence=("check results",), sequence=2
    )
    store.write_report(valid)
    with pytest.raises(state.InvalidRecordError, match="current handoff"):
        main_report_verification(store)
    verify_args["sequence"] = 2
    cli = ["--root", str(store.root), "verify"]
    for name, value in verify_args.items():
        cli.extend(["--" + name.replace("_", "-"), str(value)])
    assert report_module.main(cli) == 0
    captured = capsys.readouterr()
    assert state.parse_report(json.loads(captured.out)) == valid
    assert "Acceptance remains pending" in captured.err
    assert store.read_report("run1", "attempt1") == valid
    data = state.report_data(valid)
    data["acceptance"] = "approved"
    with pytest.raises(state.InvalidRecordError, match="fields"):
        state.parse_report(data)


def main_report_verification(store: storage.StateStore) -> state.Report:
    """Verify the original attempt and sequence."""
    return report_module.verify_handoff(
        store,
        run_id="run1",
        parent_id="parent1",
        task_id="task1",
        assignment_id="attempt1",
        revision=1,
        sequence=1,
    )


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"parent_id": "../escape"},
        {"run_id": "../escape"},
        {"sequence": False},
        {"revision": 0},
        {"event": "unknown"},
        {"event": "handoff"},
        {"updated_at": "2026-12-20"},
        {"progress": "planned"},
        {"evidence": [123]},
    ],
)
def test_reject_invalid_report_fields(change: dict[str, object]) -> None:
    """Validate every contract field used for lifecycle and identity."""
    data = state.report_data(_START)
    data.update(change)
    with pytest.raises(state.InvalidRecordError):
        state.parse_report(data)


def test_manifest_validation() -> None:
    """Require one schema and run-wide uniqueness across parents."""
    data = state.manifest_data(_MANIFEST)
    data["schema_version"] = 1
    with pytest.raises(state.InvalidRecordError, match="fields"):
        state.parse_manifest(data)
    with pytest.raises(state.InvalidRecordError, match="Duplicate parent"):
        state.parse_manifest(
            state.manifest_data(
                dataclasses.replace(_MANIFEST, parents=(_PARENT, _PARENT))
            )
        )
    second = state.Parent("parent2", "Parent two", (_ASSIGNMENT,))
    with pytest.raises(state.InvalidRecordError, match="Duplicate task"):
        state.parse_manifest(
            state.manifest_data(
                dataclasses.replace(_MANIFEST, parents=(_PARENT, second))
            )
        )
    other = dataclasses.replace(_ASSIGNMENT, task_id="task2")
    with pytest.raises(state.InvalidRecordError, match="Duplicate assignment"):
        state.parse_manifest(
            state.manifest_data(
                dataclasses.replace(
                    _MANIFEST,
                    parents=(
                        _PARENT,
                        dataclasses.replace(second, tasks=(other,)),
                    ),
                )
            )
        )


@pytest.mark.parametrize(
    "raw",
    [
        b"{bad json",
        b"null",
        b"{" + b" " * state.MAX_REPORT_BYTES,
        b"[" * 50000,
        b'{"run_id":"run1","run_id":"run1"}',
        json.dumps({**state.report_data(_START), "run_id": "another"}).encode(),
        json.dumps(
            {**state.report_data(_START), "assignment_id": "other"}
        ).encode(),
    ],
)
def test_bad_records_are_unavailable_and_isolated(
    store: storage.StateStore, raw: bytes
) -> None:
    """Bounded parsing protects other valid records from invalid input."""
    second = state.Assignment("task2", "Task two", "attempt2", 1, "worker2")
    store.write_manifest(_manifest_with_tasks(2, (_ASSIGNMENT, second)))
    other_report = dataclasses.replace(
        _START, task_id="task2", assignment_id="attempt2"
    )
    store.write_report(_START)
    store.write_report(other_report)
    path = store.root / "run1/attempt1.json"
    path.write_bytes(raw)
    assert store.read_report("run1", "attempt1") is None
    assert store.read_report("run1", "attempt2") == other_report


def test_missing_files_and_unavailable_root(tmp_path: pathlib.Path) -> None:
    """Missing state is available for future publication but has no progress."""
    root = tmp_path / "missing"
    store = storage.StateStore(root)
    assert store.list_runs() == ()
    assert store.read_manifest("run1") is None
    assert store.read_report("run1", "attempt1") is None
    assert not root.exists()


def test_symlinks_do_not_redirect(
    store: storage.StateStore, tmp_path: pathlib.Path
) -> None:
    """File, run and root symlinks cannot redirect operations."""
    external = tmp_path / "external.json"
    original = json.dumps(state.report_data(_START)).encode()
    external.write_bytes(original)
    external.chmod(0o600)
    link = store.root / "run1/attempt1.json"
    link.symlink_to(external)
    assert store.read_report("run1", "attempt1") is None
    with pytest.raises(OSError):
        store.write_report(_START)
    assert external.read_bytes() == original

    aliased = storage.StateStore(tmp_path / "aliased")
    aliased.root.symlink_to(store.root, target_is_directory=True)
    assert aliased.read_manifest("run1") is None
    with pytest.raises(OSError):
        aliased.write_manifest(_MANIFEST)

    linked_run = store.root / "other"
    linked_run.symlink_to(store.root / "run1", target_is_directory=True)
    assert store.read_manifest("other") is None
    with pytest.raises(OSError):
        store.write_manifest(dataclasses.replace(_MANIFEST, run_id="other"))
    assert store.read_manifest("run1") == _MANIFEST


def test_root_requires_private_outside_checkout(tmp_path: pathlib.Path) -> None:
    """A public root or a root within a checkout is rejected."""
    root = tmp_path / "public"
    root.mkdir(mode=0o755)
    store = storage.StateStore(root)
    assert store.list_runs() == ()
    with pytest.raises(PermissionError):
        store.write_manifest(_MANIFEST)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / ".git").mkdir()
    (checkout / ".git/HEAD").write_text("ref: refs/heads/main")
    with pytest.raises(state.InvalidRecordError, match="outside"):
        storage.StateStore(checkout / "reports")


def test_hardlinks_and_fifo_are_unavailable(
    store: storage.StateStore, tmp_path: pathlib.Path
) -> None:
    """Special nodes and hardlinks cannot expose or block on external data."""
    path = store.root / "run1/attempt1.json"
    external = tmp_path / "external"
    external.write_text(json.dumps(state.report_data(_START)))
    external.chmod(0o600)
    os.link(external, path)
    assert store.read_report("run1", "attempt1") is None
    path.unlink()
    os.mkfifo(path, 0o600)
    assert store.read_report("run1", "attempt1") is None


def test_controls_are_sanitized(store: storage.StateStore) -> None:
    """Untrusted controls cannot survive in display fields."""
    unsafe = "\x1b]52;c;base64\x07\x9b31m\u202efake"
    manifest = _manifest_with_tasks(
        2,
        (
            dataclasses.replace(
                _ASSIGNMENT, assignment_id="attempt2", revision=2, owner=unsafe
            ),
        ),
    )
    store.write_manifest(manifest)
    store.write_report(
        dataclasses.replace(
            _START,
            assignment_id="attempt2",
            revision=2,
            evidence=(unsafe,),
            next_steps=(unsafe,),
            blockers=(unsafe,),
        )
    )
    parsed_manifest = store.read_manifest("run1")
    assert parsed_manifest is not None
    parsed_report = store.read_report("run1", "attempt2")
    assert parsed_report is not None
    for value in (
        parsed_manifest.parents[0].tasks[0].owner,
        *parsed_report.evidence,
        *parsed_report.next_steps,
        *parsed_report.blockers,
    ):
        assert all(char.isprintable() for char in value)


@pytest.mark.parametrize(
    "parents",
    [
        [],
        [{"parent_id": "parent1", "title": "Parent", "tasks": []}],
        [{"parent_id": "../escape", "title": "Parent", "tasks": []}],
        [{**dataclasses.asdict(_PARENT), "title": "  "}],
        [{**dataclasses.asdict(_PARENT), "title": "inject\x1b"}],
        [{**dataclasses.asdict(_PARENT), "parents": []}],
        [{**dataclasses.asdict(_PARENT), "tasks": [{"task_id": "task1"}]}],
        [
            {
                **dataclasses.asdict(_PARENT),
                "tasks": [
                    {**dataclasses.asdict(_ASSIGNMENT), "owner": " "},
                ],
            }
        ],
        [
            {
                **dataclasses.asdict(_PARENT),
                "tasks": [
                    {**dataclasses.asdict(_ASSIGNMENT), "title": "\u202efake"},
                ],
            }
        ],
        [
            {
                **dataclasses.asdict(_PARENT),
                "tasks": [
                    {**dataclasses.asdict(_ASSIGNMENT), "revision": True},
                ],
            }
        ],
    ],
)
def test_invalid_manifest_parents(parents: object) -> None:
    """Reject incomplete, malformed and unsafe hierarchy fields."""
    with pytest.raises(state.InvalidRecordError):
        state.parse_manifest(
            {"run_id": "run1", "revision": 1, "parents": parents}
        )


def test_manifest_additions_preserve_current_attempts_and_order(
    store: storage.StateStore,
) -> None:
    """Add new work without disturbing existing progress or traversal."""
    store.write_report(_START)
    second = state.Assignment("task2", "Task two", "attempt2", 1, "worker2")
    third = state.Assignment("task3", "Task three", "attempt3", 1, "worker3")
    extra = state.Parent("parent2", "Parent two", (third,))
    updated = state.Manifest(
        "run1",
        2,
        (dataclasses.replace(_PARENT, tasks=(second, _ASSIGNMENT)), extra),
    )
    store.write_manifest(updated)
    assert store.read_report("run1", "attempt1") == _START
    assert store.read_current_report("run1", "attempt1") == _START
    assert list(updated.iter_tasks()) == [
        (updated.parents[0], second),
        (updated.parents[0], _ASSIGNMENT),
        (extra, third),
    ]
    with pytest.raises(state.InvalidRecordError, match="parent order"):
        store.write_manifest(
            state.Manifest("run1", 3, tuple(reversed(updated.parents)))
        )
    with pytest.raises(state.InvalidRecordError, match="task order"):
        store.write_manifest(
            state.Manifest(
                "run1",
                3,
                (
                    dataclasses.replace(_PARENT, tasks=(_ASSIGNMENT, second)),
                    extra,
                ),
            )
        )
    assert store.read_manifest("run1") == updated


def test_manifest_cannot_remove_retitle_or_reparent(
    store: storage.StateStore,
) -> None:
    """Keep every existing task, its parent and both titles stable."""
    second = state.Assignment("task2", "Task two", "attempt2", 1, "worker2")
    other = state.Parent("parent2", "Parent two", (second,))
    updated = state.Manifest("run1", 2, (_PARENT, other))
    store.write_manifest(updated)
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt3", revision=2
    )
    invalid = (
        (_PARENT,),
        (dataclasses.replace(_PARENT, title="Other"), other),
        (
            dataclasses.replace(
                _PARENT, tasks=(dataclasses.replace(retry, title="Other"),)
            ),
            other,
        ),
        (
            dataclasses.replace(_PARENT, tasks=(second,)),
            dataclasses.replace(other, tasks=(retry,)),
        ),
        (
            dataclasses.replace(_PARENT, tasks=(_ASSIGNMENT, second)),
            dataclasses.replace(
                other, tasks=(dataclasses.replace(retry, task_id="task3"),)
            ),
        ),
    )
    for parents in invalid:
        with pytest.raises(state.InvalidRecordError):
            store.write_manifest(state.Manifest("run1", 3, parents))
    assert store.read_manifest("run1") == updated
    store.write_manifest(
        state.Manifest(
            "run1", 3, (dataclasses.replace(_PARENT, tasks=(retry,)), other)
        )
    )


def test_first_sequence_and_reserved_gap(store: storage.StateStore) -> None:
    """Require sequence one initially; a reserved failure permits advancing."""
    with pytest.raises(state.InvalidRecordError, match="sequence must be 1"):
        store.write_report(dataclasses.replace(_START, sequence=2))
    assert not (store.root / "run1/.required-attempt1").exists()
    write_json = storage._write_json  # Inject snapshot failure only.

    def fail_snapshot(directory: int, name: str, raw: bytes) -> None:
        if name == "attempt1.json":
            raise OSError("injected snapshot failure")
        write_json(directory, name, raw)

    with (
        mock.patch(
            "workflow_monitor.storage._write_json", side_effect=fail_snapshot
        ),
        pytest.raises(OSError, match="injected"),
    ):
        store.write_report(_START)
    restarted = storage.StateStore(store.root)
    assert restarted.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="sequence"):
        restarted.write_report(_START)
    latest = dataclasses.replace(_START, sequence=3)
    restarted.write_report(latest)
    assert restarted.read_current_report("run1", "attempt1") == latest


def test_parent_bound_watermark_and_report(store: storage.StateStore) -> None:
    """A parent-only mismatch fails closed after restarting the store."""
    store.write_report(_START)
    watermark = store.root / "run1/.watermark-attempt1"
    raw = watermark.read_bytes()
    watermark.write_bytes(raw.replace(b"parent1", b"parent2"))
    restarted = storage.StateStore(store.root)
    assert restarted.read_report("run1", "attempt1") is None
    assert restarted.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="watermark identity"):
        restarted.write_report(dataclasses.replace(_START, sequence=2))
    watermark.write_bytes(raw)
    report_path = store.root / "run1/attempt1.json"
    report_path.write_text(
        json.dumps(
            state.report_data(dataclasses.replace(_START, parent_id="parent2"))
        )
    )
    assert restarted.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="identity"):
        restarted.write_report(dataclasses.replace(_START, sequence=2))


def test_racing_report_and_manifest_update(store: storage.StateStore) -> None:
    """Whichever writer wins, a retry has no old progress credit."""
    barrier = threading.Barrier(2)
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    manifest = _manifest_with_tasks(2, (retry,))

    def publish_report() -> bool:
        barrier.wait(timeout=5)
        try:
            storage.StateStore(store.root).write_report(_START)
        except state.InvalidRecordError:
            return False
        return True

    def publish_manifest() -> None:
        barrier.wait(timeout=5)
        storage.StateStore(store.root).write_manifest(manifest)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        report_result = executor.submit(publish_report)
        manifest_result = executor.submit(publish_manifest)
        manifest_result.result(timeout=10)
        assert (
            store.read_report("run1", "attempt1") == _START
        ) == report_result.result(timeout=10)
    assert store.read_manifest("run1") == manifest
    assert store.read_current_report("run1", "attempt1") is None
    latest = dataclasses.replace(_START, assignment_id="attempt2", revision=2)
    with pytest.raises(state.InvalidRecordError, match="sequence must be 1"):
        store.write_report(dataclasses.replace(latest, sequence=2))
    store.write_report(latest)
    assert store.read_current_report("run1", "attempt2") == latest


def test_owner_change_requires_new_attempt(store: storage.StateStore) -> None:
    """An owner change retires the original attempt even without a report."""
    changed = dataclasses.replace(_ASSIGNMENT, owner="another worker")
    with pytest.raises(state.InvalidRecordError, match="higher revision"):
        store.write_manifest(_manifest_with_tasks(2, (changed,)))
    with pytest.raises(state.InvalidRecordError, match="new assignment ID"):
        store.write_manifest(
            _manifest_with_tasks(2, (dataclasses.replace(changed, revision=2),))
        )
    retry = dataclasses.replace(changed, assignment_id="attempt2", revision=2)
    store.write_manifest(_manifest_with_tasks(2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        store.write_report(_START)
    assert store.read_current_report("run1", "attempt1") is None


@pytest.mark.parametrize(
    "raw",
    [
        b'{"run_id":"run1","revision":1,"tasks":[],"schema_version":1}',
        b'{"run_id":"run1","run_id":"run1","revision":1,"parents":[]}',
        b"x" * (state.MAX_MANIFEST_BYTES + 1),
    ],
)
def test_invalid_manifest_blocks_publication(
    store: storage.StateStore,
    raw: bytes,
) -> None:
    """A malformed, old or oversized manifest cannot authorize changes."""
    path = store.root / "run1/manifest.json"
    path.write_bytes(raw)
    assert store.read_manifest("run1") is None
    assert store.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError):
        store.write_manifest(dataclasses.replace(_MANIFEST, revision=2))
    with pytest.raises(state.InvalidRecordError):
        store.write_report(_START)
    assert path.read_bytes() == raw


def test_competing_manifest_retries(store: storage.StateStore) -> None:
    """Concurrent updates cannot both replace a manifest at one revision."""
    barrier = threading.Barrier(2)
    attempts = tuple(
        _manifest_with_tasks(
            2,
            (
                dataclasses.replace(
                    _ASSIGNMENT, assignment_id=attempt, revision=2
                ),
            ),
        )
        for attempt in ("attempt2", "attempt3")
    )

    def publish(manifest: state.Manifest) -> bool:
        barrier.wait(timeout=5)
        try:
            storage.StateStore(store.root).write_manifest(manifest)
        except state.InvalidRecordError:
            return False
        return True

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        results = tuple(executor.map(publish, attempts, timeout=10))
    assert results.count(True) == 1
    assert store.read_manifest("run1") == attempts[results.index(True)]
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        store.write_report(_START)


def test_manifest_lost_save_confirmation_requires_inspection(
    store: storage.StateStore,
) -> None:
    """A post-replacement failure can leave the new assignment current."""
    store.write_report(_START)
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    manifest = _manifest_with_tasks(2, (retry,))
    replace = os.replace

    def replace_then_fail(
        src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == state.MANIFEST_NAME:
            raise OSError("injected failure after replacement")

    with (
        mock.patch(
            "workflow_monitor.storage.os.replace", side_effect=replace_then_fail
        ),
        pytest.raises(OSError, match="injected"),
    ):
        store.write_manifest(manifest)
    restarted = storage.StateStore(store.root)
    assert restarted.read_manifest("run1") == manifest
    assert restarted.read_current_report("run1", "attempt1") is None
    with pytest.raises(state.InvalidRecordError, match="increase"):
        restarted.write_manifest(manifest)

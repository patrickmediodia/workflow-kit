"""Headless contract, state persistence and reporting tests."""

import dataclasses
import json
import os
import pathlib
from unittest import mock

import pytest

from workflow_monitor import report as report_module
from workflow_monitor import state
from workflow_monitor import storage

_ASSIGNMENT = state.Assignment("task1", "attempt1", 1, "worker")
_MANIFEST = state.Manifest("run1", 1, (_ASSIGNMENT,))
_START = state.Report(
    run_id="run1",
    task_id="task1",
    assignment_id="attempt1",
    revision=1,
    sequence=1,
    progress=state.Progress.RUNNING,
    event=state.Event.START,
    updated_at="2026-12-20T12:00:00+00:00",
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


def test_host_proxy_cli(tmp_path: pathlib.Path) -> None:
    """A host can publish all lifecycle events on behalf of a worker."""
    root = tmp_path / "root"
    input_file = tmp_path / "report-input.json"
    args = ["--root", str(root)]
    input_file.write_text(json.dumps(state.manifest_data(_MANIFEST)))
    assert report_module.main([*args, "manifest", str(input_file)]) == 0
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
    for report in reports:
        input_file.write_text(json.dumps(state.report_data(report)))
        assert report_module.main([*args, "publish", str(input_file)]) == 0
        assert (
            storage.StateStore(root).read_report("run1", "attempt1") == report
        )
    assert report_module.main([*args, "publish", str(input_file)]) == 1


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


def test_legacy_snapshot_seeds_watermark_on_next_publication(
    store: storage.StateStore,
) -> None:
    """Version 1 records written before watermarks remain readable."""
    path = store.root / "run1/attempt1.json"
    path.write_text(json.dumps(state.report_data(_START)))
    path.chmod(0o600)
    assert store.read_report("run1", "attempt1") == _START
    assert store.read_current_report("run1", "attempt1") == _START
    with pytest.raises(state.InvalidRecordError, match="sequence"):
        store.write_report(_START)
    latest = dataclasses.replace(_START, sequence=2)
    store.write_report(latest)
    assert store.read_report("run1", "attempt1") == latest
    path.unlink()
    with pytest.raises(state.InvalidRecordError, match="sequence"):
        store.write_report(_START)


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
    store.write_manifest(state.Manifest("run1", 2, (retry,)))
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
    with pytest.raises(state.InvalidRecordError, match="cannot remove"):
        store.write_manifest(state.Manifest("run1", 2, ()))
    assert store.read_manifest("run1") == _MANIFEST
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    store.write_manifest(state.Manifest("run1", 2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        store.write_report(dataclasses.replace(_START, sequence=2))
    with pytest.raises(state.InvalidRecordError, match="requires"):
        store.write_manifest(state.Manifest("run1", 3, (_ASSIGNMENT,)))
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
    current = state.Manifest("run1", 2, (retry,))
    store.write_manifest(current)
    restarted = storage.StateStore(store.root)
    recycled = dataclasses.replace(_ASSIGNMENT, revision=3)
    with pytest.raises(state.InvalidRecordError, match="already published"):
        restarted.write_manifest(state.Manifest("run1", 3, (recycled,)))
    cross_task = dataclasses.replace(recycled, task_id="task2", revision=1)
    with pytest.raises(state.InvalidRecordError, match="already published"):
        restarted.write_manifest(state.Manifest("run1", 3, (retry, cross_task)))
    assert restarted.read_manifest("run1") == current
    assert restarted.read_report("run1", "attempt1") is None


def test_failed_manifest_replacement_allows_current_attempt(
    store: storage.StateStore,
) -> None:
    """Keep current attempts writable until replacement is published."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id="attempt2", revision=2
    )
    current = state.Manifest("run1", 2, (retry,))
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
    assert "Acceptance remains pending" in capsys.readouterr().out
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
    """Version and unique IDs are mandatory for manifests."""
    data = state.manifest_data(_MANIFEST)
    data["schema_version"] = 2
    with pytest.raises(state.InvalidRecordError):
        state.parse_manifest(data)
    with pytest.raises(state.InvalidRecordError, match="Duplicate task"):
        state.parse_manifest(
            state.manifest_data(
                dataclasses.replace(_MANIFEST, tasks=(_ASSIGNMENT, _ASSIGNMENT))
            )
        )
    second = dataclasses.replace(_ASSIGNMENT, task_id="task2")
    with pytest.raises(state.InvalidRecordError, match="Duplicate assignment"):
        state.parse_manifest(
            state.manifest_data(
                dataclasses.replace(_MANIFEST, tasks=(_ASSIGNMENT, second))
            )
        )


@pytest.mark.parametrize(
    "raw",
    [
        b"{bad json",
        b"null",
        b"{" + b" " * state.MAX_REPORT_BYTES,
        b"[" * 50000,
        b'{"schema_version":1,"schema_version":1}',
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
    second = state.Assignment("task2", "attempt2", 1, "worker2")
    store.write_manifest(state.Manifest("run1", 2, (_ASSIGNMENT, second)))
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
    manifest = state.Manifest(
        "run1",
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
        parsed_manifest.tasks[0].owner,
        *parsed_report.evidence,
        *parsed_report.next_steps,
        *parsed_report.blockers,
    ):
        assert all(char.isprintable() for char in value)

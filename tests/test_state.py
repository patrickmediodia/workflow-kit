"""Headless contract, state persistence and reporting tests."""

from collections.abc import Iterator
import dataclasses
import json
import os
import pathlib
import stat
import subprocess
import sys
from unittest import mock

import pytest

from workflow_monitor import report as report_module
from workflow_monitor import state
from workflow_monitor import storage

_ATTEMPT1 = "2034bfc9-0e38-497e-b976-d5d7cf0d0c74"
_ATTEMPT2 = "d401b46f-bfcd-41c6-9f6f-8c07202d70fc"
_ATTEMPT3 = "f617b3d3-61ef-41a2-a7c9-6ef81fa5b956"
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
    with result.writer() as owner:
        owner.write_manifest(_MANIFEST)
    return result


@pytest.fixture
def owner(store: storage.StateStore) -> Iterator[storage.StateWriter]:
    """Keep one writer for tests that mutate the seeded run."""
    with store.writer() as active:
        yield active


def test_restart_and_lifecycle(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """Reports persist without a viewer through all lifecycle events."""
    assert store.read_manifest("run1") == _MANIFEST
    assert store.read_report("run1", _ATTEMPT1) is None
    reports = (
        _START,
        dataclasses.replace(
            _START,
            sequence=2,
            event=state.Event.PROGRESS,
            evidence=("work tree inspection",),
            details="run checks",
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
            summary="Checks completed",
            evidence=("checks passed",),
        ),
    )
    for report in reports:
        owner.write_report(report)
        restarted = storage.StateStore(store.root)
        assert restarted.read_manifest("run1") == _MANIFEST
        assert restarted.read_report("run1", _ATTEMPT1) == report
    assert [path.name for path in (store.root / "run1").iterdir()] == [
        state.STATE_NAME
    ]
    assert (store.root.stat().st_mode & 0o777) == 0o700
    assert ((store.root / "run1").stat().st_mode & 0o777) == 0o700
    assert (
        (store.root / "run1" / state.STATE_NAME).stat().st_mode & 0o777
    ) == 0o600


def test_failed_replacement_preserves_previous(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """The previous complete report survived a failed atomic replacement."""
    owner.write_report(_START)
    with (
        mock.patch(
            "workflow_monitor.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
    ):
        owner.write_report(dataclasses.replace(_START, sequence=2))
    assert store.read_report("run1", _ATTEMPT1) == _START
    assert not list((store.root / "run1").glob("*.tmp"))


def test_oversized_update_does_not_advance_sequence(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """Check canonical report bounds before reserving the sequence."""
    owner.write_report(_START)
    with pytest.raises(state.InvalidRecordError, match="size limit"):
        owner.write_report(
            dataclasses.replace(
                _START, sequence=2, evidence=("x" * state.MAX_REPORT_BYTES,)
            )
        )
    assert store.read_report("run1", _ATTEMPT1) == _START
    latest = dataclasses.replace(_START, sequence=2)
    owner.write_report(latest)
    assert store.read_report("run1", _ATTEMPT1) == latest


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
    store: storage.StateStore,
    owner: storage.StateWriter,
    change: dict[str, object],
) -> None:
    """Invalid updates do not overwrite a currently valid snapshot."""
    owner.write_report(_START)
    owner.write_report(dataclasses.replace(_START, sequence=2))
    current = dataclasses.replace(_START, sequence=3)
    owner.write_report(current)
    data = state.report_data(current)
    data.update(change)
    with pytest.raises((state.InvalidRecordError, FileNotFoundError)):
        owner.write_report(state.parse_report(data))
    assert store.read_report("run1", _ATTEMPT1) == current


def test_retry_and_manifest_revision(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """A retry advances attempt identity and protects obsolete records."""
    owner.write_report(_START)
    owner.write_manifest(_MANIFEST)
    with pytest.raises(state.InvalidRecordError, match="nonempty parents"):
        owner.write_manifest(state.Manifest("run1", 2, ()))
    assert store.read_manifest("run1") == _MANIFEST
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    owner.write_manifest(_manifest_with_tasks(2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        owner.write_report(dataclasses.replace(_START, sequence=2))
    with pytest.raises(state.InvalidRecordError, match="requires"):
        owner.write_manifest(_manifest_with_tasks(3, (_ASSIGNMENT,)))
    new = dataclasses.replace(_START, assignment_id=_ATTEMPT2, revision=2)
    owner.write_report(new)
    assert store.read_report("run1", _ATTEMPT1) is None
    assert store.read_current_report("run1", _ATTEMPT1) is None
    assert store.read_current_report("run1", _ATTEMPT2) == new


def test_quiet_retired_assignment_cannot_be_reused(
    store: storage.StateStore,
) -> None:
    """Reserve unreported attempt IDs across restarts."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    current = _manifest_with_tasks(2, (retry,))
    with store.writer() as owner:
        owner.write_manifest(current)
    restarted = storage.StateStore(store.root)
    recycled = dataclasses.replace(_ASSIGNMENT, revision=3)
    cross_task = dataclasses.replace(recycled, task_id="task2", revision=1)
    with restarted.writer() as owner:
        with pytest.raises(state.InvalidRecordError, match="already retired"):
            owner.write_manifest(_manifest_with_tasks(3, (recycled,)))
        with pytest.raises(state.InvalidRecordError, match="already retired"):
            owner.write_manifest(_manifest_with_tasks(3, (retry, cross_task)))
    assert restarted.read_manifest("run1") == current
    assert restarted.read_report("run1", _ATTEMPT1) is None


def test_failed_manifest_replacement_allows_current_attempt(
    store: storage.StateStore,
) -> None:
    """Keep current attempts writable until replacement is published."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    current = _manifest_with_tasks(2, (retry,))
    with (
        mock.patch(
            "workflow_monitor.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
        store.writer() as owner,
    ):
        owner.write_manifest(current)
    restarted = storage.StateStore(store.root)
    assert restarted.read_manifest("run1") == _MANIFEST
    with restarted.writer() as owner:
        owner.write_report(_START)
        owner.write_manifest(current)
    assert restarted.read_manifest("run1") == current
    assert restarted.read_current_report("run1", _ATTEMPT1) is None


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


def test_root_requires_private_outside_checkout(tmp_path: pathlib.Path) -> None:
    """A public root or a root within a checkout is rejected."""
    root = tmp_path / "public"
    root.mkdir(mode=0o755)
    store = storage.StateStore(root)
    assert store.list_runs() == ()
    with pytest.raises(PermissionError), store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / ".git").mkdir()
    (checkout / ".git/HEAD").write_text("ref: refs/heads/main")
    with pytest.raises(state.InvalidRecordError, match="outside"):
        storage.StateStore(checkout / "reports")


def test_controls_are_sanitized(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """Untrusted controls cannot survive in display fields."""
    unsafe = "\x1b]52;c;base64\x07\x9b31m\u202efake"
    manifest = _manifest_with_tasks(
        2,
        (
            dataclasses.replace(
                _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2, owner=unsafe
            ),
        ),
    )
    owner.write_manifest(manifest)
    owner.write_report(
        dataclasses.replace(
            _START,
            assignment_id=_ATTEMPT2,
            revision=2,
            evidence=(unsafe,),
            details=unsafe,
            blockers=(unsafe,),
        )
    )
    parsed_manifest = store.read_manifest("run1")
    assert parsed_manifest is not None
    parsed_report = store.read_report("run1", _ATTEMPT2)
    assert parsed_report is not None
    for value in (
        parsed_manifest.parents[0].tasks[0].owner,
        *parsed_report.evidence,
        parsed_report.details,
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
    owner: storage.StateWriter,
) -> None:
    """Add new work without disturbing existing progress or traversal."""
    owner.write_report(_START)
    second = state.Assignment("task2", "Task two", _ATTEMPT2, 1, "worker2")
    third = state.Assignment("task3", "Task three", _ATTEMPT3, 1, "worker3")
    extra = state.Parent("parent2", "Parent two", (third,))
    updated = state.Manifest(
        "run1",
        2,
        (dataclasses.replace(_PARENT, tasks=(second, _ASSIGNMENT)), extra),
    )
    owner.write_manifest(updated)
    assert store.read_report("run1", _ATTEMPT1) == _START
    assert store.read_current_report("run1", _ATTEMPT1) == _START
    assert list(updated.iter_tasks()) == [
        (updated.parents[0], second),
        (updated.parents[0], _ASSIGNMENT),
        (extra, third),
    ]
    with pytest.raises(state.InvalidRecordError, match="parent order"):
        owner.write_manifest(
            state.Manifest("run1", 3, tuple(reversed(updated.parents)))
        )
    with pytest.raises(state.InvalidRecordError, match="task order"):
        owner.write_manifest(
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
    owner: storage.StateWriter,
) -> None:
    """Keep every existing task, its parent and both titles stable."""
    second = state.Assignment("task2", "Task two", _ATTEMPT2, 1, "worker2")
    other = state.Parent("parent2", "Parent two", (second,))
    updated = state.Manifest("run1", 2, (_PARENT, other))
    owner.write_manifest(updated)
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT3, revision=2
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
            owner.write_manifest(state.Manifest("run1", 3, parents))
    assert store.read_manifest("run1") == updated
    owner.write_manifest(
        state.Manifest(
            "run1", 3, (dataclasses.replace(_PARENT, tasks=(retry,)), other)
        )
    )


def test_owner_change_requires_new_attempt(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """An owner change retires the original attempt even without a report."""
    changed = dataclasses.replace(_ASSIGNMENT, owner="another worker")
    with pytest.raises(state.InvalidRecordError, match="higher revision"):
        owner.write_manifest(_manifest_with_tasks(2, (changed,)))
    with pytest.raises(state.InvalidRecordError, match="new assignment ID"):
        owner.write_manifest(
            _manifest_with_tasks(2, (dataclasses.replace(changed, revision=2),))
        )
    retry = dataclasses.replace(changed, assignment_id=_ATTEMPT2, revision=2)
    owner.write_manifest(_manifest_with_tasks(2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="current assignment"):
        owner.write_report(_START)
    assert store.read_current_report("run1", _ATTEMPT1) is None


def test_exact_replay_and_first_sequence(store: storage.StateStore) -> None:
    """Only an exact current receipt can be replayed without a new sequence."""
    with store.writer() as writer:
        assert writer.write_manifest(_MANIFEST) == _MANIFEST
        with pytest.raises(state.InvalidRecordError, match="sequence"):
            writer.write_report(dataclasses.replace(_START, sequence=2))
        assert writer.write_report(_START) == _START
        with mock.patch("workflow_monitor.storage.os.replace") as replace:
            assert writer.write_report(_START) == _START
            replace.assert_not_called()
        with pytest.raises(state.InvalidRecordError, match="sequence"):
            writer.write_report(dataclasses.replace(_START, details="conflict"))
        newer = dataclasses.replace(_START, sequence=2)
        assert writer.write_report(newer) == newer
        with pytest.raises(state.InvalidRecordError, match="sequence"):
            writer.write_report(_START)


def test_one_owner_and_independent_reads(store: storage.StateStore) -> None:
    """The root lock lasts for the owner context, never blocks readers."""
    with store.writer() as writer:
        writer.write_report(_START)
        assert (
            store.read_current_report("run1", _ASSIGNMENT.assignment_id)
            == _START
        )
        with pytest.raises(BlockingIOError), store.writer():
            pytest.fail("Second writer acquired the same root")
    with pytest.raises(RuntimeError, match="ownership"):
        writer.write_report(_START)
    with store.writer() as successor:
        assert successor.write_report(_START) == _START


def test_owner_process_exit_releases_root(store: storage.StateStore) -> None:
    """A crashed process releases flock and durable state remains available."""
    command = (
        "from workflow_monitor import storage; import pathlib, sys, time; "
        "store = storage.StateStore(pathlib.Path(sys.argv[1])); "
        "owner = store.writer(); owner.__enter__(); "
        "print('ready', flush=True); "
        "time.sleep(60)"
    )
    with subprocess.Popen(
        [sys.executable, "-c", command, str(store.root)],
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout is not None
            assert process.stdout.readline().strip() == "ready"
            with pytest.raises(BlockingIOError), store.writer():
                pytest.fail("Second process acquired the same root")
        finally:
            process.kill()
            process.wait(timeout=5)
    with store.writer() as writer:
        assert writer.write_report(_START) == _START


def test_batch_one_replacement_and_isolation(store: storage.StateStore) -> None:
    """Valid updates share one replacement per run despite errors."""
    second = state.Assignment("task2", "Task two", _ATTEMPT2, 1, "worker2")
    other = state.Assignment("task3", "Task three", _ATTEMPT3, 1, "worker3")
    other_run = state.Manifest(
        "run2", 1, (state.Parent("parent1", "Parent one", (other,)),)
    )
    with store.writer() as writer:
        writer.write_manifest(_manifest_with_tasks(2, (_ASSIGNMENT, second)))
        writer.write_manifest(other_run)
        second_report = dataclasses.replace(
            _START, task_id=second.task_id, assignment_id=second.assignment_id
        )
        other_report = dataclasses.replace(
            _START,
            run_id="run2",
            task_id=other.task_id,
            assignment_id=other.assignment_id,
        )
        invalid = dataclasses.replace(
            _START, sequence=2, assignment_id=_ATTEMPT3
        )
        with mock.patch(
            "workflow_monitor.storage.os.replace", wraps=os.replace
        ) as replace:
            results = writer.commit_batch(
                (_START, invalid, other_report, second_report)
            )
            assert replace.call_count == 2
        assert results[0] == _START
        assert isinstance(results[1], state.InvalidRecordError)
        assert results[2:] == (other_report, second_report)
        run = store.read_run("run1")
        assert run is not None
        assert run.reports == (_START, second_report)
        assert (
            store.read_current_report("run2", other.assignment_id)
            == other_report
        )


def test_batch_replacement_failure_isolated_by_run(
    store: storage.StateStore,
) -> None:
    """An uncertain save in one run does not fail an independent run."""
    other = dataclasses.replace(_ASSIGNMENT, assignment_id=_ATTEMPT2)
    other_manifest = dataclasses.replace(
        _manifest_with_tasks(1, (other,)), run_id="run2"
    )
    other_report = dataclasses.replace(
        _START, run_id="run2", assignment_id=_ATTEMPT2
    )
    with store.writer() as writer:
        writer.write_manifest(other_manifest)
        real_replace = os.replace
        calls = 0

        def replace(
            src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
        ) -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError("first run failed")
            real_replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)

        with mock.patch(
            "workflow_monitor.storage.os.replace", side_effect=replace
        ):
            results = writer.commit_batch((_START, other_report))
        assert isinstance(results[0], OSError)
        assert results[1] == other_report
        assert store.read_current_report("run1", _ATTEMPT1) is None
        assert writer.write_report(_START) == _START


def test_sync_failure_requires_resync_on_replay(
    store: storage.StateStore,
) -> None:
    """A replaced image is uncertain until its directory sync succeeds."""
    real_fsync = os.fsync

    def fsync(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("directory sync failed")
        real_fsync(fd)

    with store.writer() as writer:
        with (
            mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
            pytest.raises(OSError, match="sync failed"),
        ):
            writer.write_report(_START)
        assert store.read_current_report("run1", _ATTEMPT1) == _START
        with mock.patch(
            "workflow_monitor.storage.os.fsync", wraps=os.fsync
        ) as sync:
            assert writer.write_report(_START) == _START
            assert sync.call_count == 1


@pytest.mark.parametrize(
    "damage",
    [
        "missing",
        "malformed",
        "digest",
        "sequence",
        "identity",
        "hardlink",
        "fifo",
        "symlink",
        "public",
    ],
)
def test_lost_or_corrupt_run_fails_closed(
    store: storage.StateStore, damage: str
) -> None:
    """No repair or reinitialization can silently reset the current attempt."""
    with store.writer() as owner:
        owner.write_report(_START)
    path = store.root / "run1" / state.STATE_NAME
    original = path.read_bytes()
    if damage == "missing":
        path.unlink()
    elif damage == "malformed":
        path.write_text('{"manifest": null, "manifest": null}')
    elif damage == "hardlink":
        os.link(path, path.with_name("alias"))
    elif damage == "fifo":
        path.unlink()
        os.mkfifo(path, 0o600)
    elif damage == "symlink":
        target = path.with_name("target")
        path.rename(target)
        path.symlink_to(target)
    elif damage == "public":
        path.chmod(0o644)
    else:
        raw = json.loads(original)
        entry = raw["reports"][_ATTEMPT1]
        if damage == "identity":
            entry["report"]["parent_id"] = "wrong"
        else:
            entry[damage] = "wrong"
        path.write_text(json.dumps(raw))
    restarted = storage.StateStore(store.root)
    assert restarted.read_run("run1") is None
    with restarted.writer() as writer:
        with pytest.raises((state.InvalidRecordError, OSError)):
            writer.write_manifest(_MANIFEST)
        with pytest.raises((state.InvalidRecordError, OSError)):
            writer.write_report(_START)


def test_global_ids_across_runs_and_retirement(
    owner: storage.StateWriter,
) -> None:
    """Both current and retired UUIDs may only be allocated once in a root."""
    with pytest.raises(state.InvalidRecordError, match="another run"):
        owner.write_manifest(dataclasses.replace(_MANIFEST, run_id="run2"))
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    owner.write_manifest(_manifest_with_tasks(2, (retry,)))
    with pytest.raises(state.InvalidRecordError, match="another run"):
        owner.write_manifest(dataclasses.replace(_MANIFEST, run_id="run2"))


@pytest.mark.parametrize("handoff", list(state.Handoff))
def test_minimal_handoff_and_verification(
    store: storage.StateStore,
    owner: storage.StateWriter,
    handoff: state.Handoff,
) -> None:
    """Worker outcome and facts survive independently of progress."""
    result = dataclasses.replace(
        _START, event=state.Event.HANDOFF, handoff=handoff
    )
    with pytest.raises(state.InvalidRecordError, match="summary"):
        owner.write_report(result)
    result = dataclasses.replace(
        result, summary="Work reported", details="First line\nSecond line"
    )
    if handoff is state.Handoff.COMPLETED:
        with pytest.raises(state.InvalidRecordError, match="evidence"):
            owner.write_report(result)
    elif handoff is state.Handoff.BLOCKED:
        with pytest.raises(state.InvalidRecordError, match="blockers"):
            owner.write_report(result)
    result = dataclasses.replace(
        result, evidence=("result file",), blockers=("missing input",)
    )
    owner.write_report(result)
    assert (
        report_module.verify_handoff(
            store,
            run_id="run1",
            parent_id="parent1",
            task_id="task1",
            assignment_id=_ATTEMPT1,
            revision=1,
            sequence=1,
        )
        == result
    )
    assert state.report_digest(result) == state.report_digest(
        state.parse_report(state.report_data(result))
    )


def test_uncertain_batch_blocks_supersession(store: storage.StateStore) -> None:
    """Reconfirm every affected receipt before further changes to its run."""
    second = state.Assignment("task2", "Task two", _ATTEMPT2, 1, "worker2")
    second_report = dataclasses.replace(
        _START, task_id=second.task_id, assignment_id=second.assignment_id
    )
    with store.writer() as writer:
        writer.write_manifest(_manifest_with_tasks(2, (_ASSIGNMENT, second)))
        real_fsync = os.fsync

        def fsync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("uncertain save")
            real_fsync(fd)

        with mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync):
            results = writer.commit_batch((_START, second_report))
            assert all(isinstance(result, OSError) for result in results)
        next_report = dataclasses.replace(_START, sequence=2)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(next_report)
        assert writer.write_report(_START) == _START
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(next_report)
        assert writer.write_report(second_report) == second_report
        assert writer.write_report(next_report) == next_report


@pytest.mark.parametrize("operation", ["replace", "rename"])
@pytest.mark.parametrize("restart", [False, True])
def test_interrupted_initial_publication_can_retry(
    tmp_path: pathlib.Path, operation: str, *, restart: bool
) -> None:
    """Initial publication failure leaves no known run with missing state."""
    store = storage.StateStore(tmp_path)
    other = dataclasses.replace(_ASSIGNMENT, assignment_id=_ATTEMPT2)
    other_manifest = dataclasses.replace(
        _manifest_with_tasks(1, (other,)), run_id="run2"
    )
    with store.writer() as writer:
        with (
            mock.patch(
                f"workflow_monitor.storage.os.{operation}",
                side_effect=OSError("interrupted"),
            ),
            pytest.raises(OSError, match="interrupted"),
        ):
            writer.write_manifest(_MANIFEST)
        assert store.list_runs() == ()
        assert not (tmp_path / "run1").exists()
        assert list(tmp_path.iterdir()) == []
        if not restart:
            assert writer.write_manifest(other_manifest) == other_manifest
            assert writer.write_manifest(_MANIFEST) == _MANIFEST
    if restart:
        with store.writer() as writer:
            assert writer.write_manifest(other_manifest) == other_manifest
            assert writer.write_manifest(_MANIFEST) == _MANIFEST
    assert store.read_manifest("run1") == _MANIFEST
    assert store.read_manifest("run2") == other_manifest


def test_abandoned_staging_directory_is_ignored(
    tmp_path: pathlib.Path,
) -> None:
    """A process crash before rename cannot allocate a run or assignment ID."""
    store = storage.StateStore(tmp_path)
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    stage = tmp_path / ".00112233445566778899aabbccddeeff.run"
    (tmp_path / "run1").rename(stage)
    assert store.list_runs() == ()
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    assert store.read_manifest("run1") == _MANIFEST
    assert store.list_runs() == ("run1",)


def test_lost_run_blocks_new_assignment_ids(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """A known run with lost state still prevents uncertain ID allocations."""
    (store.root / "run1" / state.STATE_NAME).unlink()
    other = dataclasses.replace(_ASSIGNMENT, assignment_id=_ATTEMPT2)
    other_manifest = dataclasses.replace(
        _manifest_with_tasks(1, (other,)), run_id="run2"
    )
    with pytest.raises(state.InvalidRecordError, match="Missing or invalid"):
        owner.write_manifest(other_manifest)
    assert store.read_manifest("run2") is None


@pytest.mark.parametrize("initial", [True, False])
def test_private_staging_failure_does_not_block_other_updates(
    tmp_path: pathlib.Path, *, initial: bool
) -> None:
    """File sync fails before state can become visible at its public path."""
    store = storage.StateStore(tmp_path)
    real_fsync = os.fsync

    def fsync(fd: int) -> None:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("file sync interrupted")
        real_fsync(fd)

    with store.writer() as writer:
        if not initial:
            writer.write_manifest(_MANIFEST)
        with (
            mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
            pytest.raises(OSError, match="file sync interrupted"),
        ):
            if initial:
                writer.write_manifest(_MANIFEST)
            else:
                writer.write_report(_START)
        if initial:
            assert store.list_runs() == ()
            other = dataclasses.replace(_ASSIGNMENT, assignment_id=_ATTEMPT2)
            manifest = _manifest_with_tasks(1, (other,))
            assert writer.write_manifest(manifest) == manifest
        else:
            assert store.read_current_report("run1", _ATTEMPT1) is None
            report = dataclasses.replace(_START, details="Updated detail")
            assert writer.write_report(report) == report


def test_failed_replay_after_restart_blocks_supersession(
    store: storage.StateStore,
) -> None:
    """An already replaced receipt needs successful replay after restart."""
    real_fsync = os.fsync

    def fsync(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("directory sync interrupted")
        real_fsync(fd)

    with (
        store.writer() as writer,
        mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
        pytest.raises(OSError, match="directory sync interrupted"),
    ):
        writer.write_report(_START)
    assert store.read_current_report("run1", _ATTEMPT1) == _START
    with store.writer() as writer:
        with (
            mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
            pytest.raises(OSError, match="directory sync interrupted"),
        ):
            writer.write_report(_START)
        next_report = dataclasses.replace(_START, sequence=2)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(next_report)
        assert writer.write_report(_START) == _START
        assert writer.write_report(next_report) == next_report


def test_manifest_uncertainty_survives_preflight_failure_on_replay(
    store: storage.StateStore,
) -> None:
    """A failed retry preserves the receipt of an already replaced manifest."""
    current = _manifest_with_tasks(2, (_ASSIGNMENT,))
    with store.writer() as writer:
        directory = (store.root / "run1").stat()
        real_fsync = os.fsync

        def fsync(fd: int) -> None:
            info = os.fstat(fd)
            if (info.st_dev, info.st_ino) == (
                directory.st_dev,
                directory.st_ino,
            ):
                raise OSError("directory sync interrupted")
            real_fsync(fd)

        with (
            mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
            pytest.raises(OSError, match="directory sync interrupted"),
        ):
            writer.write_manifest(current)
        assert store.read_manifest("run1") == current
        with (
            mock.patch(
                "workflow_monitor.storage.os.fsync",
                side_effect=OSError("root sync interrupted"),
            ),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(current)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(_START)
        assert writer.write_manifest(current) == current
        assert writer.write_report(_START) == _START


def test_failed_manifest_preflight_does_not_block_valid_updates(
    store: storage.StateStore,
) -> None:
    """A pre-publication error cannot leave an invalid receipt pending."""
    current = _manifest_with_tasks(2, (_ASSIGNMENT,))
    with store.writer() as writer:
        writer.write_manifest(current)
        with (
            mock.patch(
                "workflow_monitor.storage.os.fsync",
                side_effect=OSError("root sync interrupted"),
            ),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(_MANIFEST)
        with pytest.raises(state.InvalidRecordError, match="revision"):
            writer.write_manifest(_MANIFEST)
        assert writer.write_report(_START) == _START
        assert store.read_manifest("run1") == current


@pytest.mark.parametrize("candidate", ["symlink", "file", "fifo"])
def test_unavailable_run_candidate_blocks_new_ids_after_restart(
    store: storage.StateStore, candidate: str
) -> None:
    """Unsafe names hide neither current nor retired allocation history."""
    retry = dataclasses.replace(
        _ASSIGNMENT, assignment_id=_ATTEMPT2, revision=2
    )
    current = _manifest_with_tasks(2, (retry,))
    with store.writer() as owner:
        owner.write_manifest(current)
    directory = store.root / "run1"
    original = store.root / ".original"
    directory.rename(original)
    if candidate == "symlink":
        directory.symlink_to(original, target_is_directory=True)
    elif candidate == "file":
        directory.touch(mode=0o600)
    else:
        os.mkfifo(directory, 0o600)

    restarted = storage.StateStore(store.root)
    assert restarted.list_runs() == ()
    assert restarted.read_run("run1") is None
    other_manifests = (
        dataclasses.replace(_MANIFEST, run_id="run2"),
        dataclasses.replace(current, run_id="run2"),
    )
    with restarted.writer() as writer:
        for other in other_manifests:
            with pytest.raises((state.InvalidRecordError, OSError)):
                writer.write_manifest(other)
        assert restarted.read_manifest("run2") is None
        directory.unlink()
        original.rename(directory)
        assert restarted.read_manifest("run1") == current
        for other in other_manifests:
            with pytest.raises(state.InvalidRecordError, match="another run"):
                writer.write_manifest(other)
        unused = dataclasses.replace(_ASSIGNMENT, assignment_id=_ATTEMPT3)
        other = dataclasses.replace(
            _manifest_with_tasks(1, (unused,)), run_id="run2"
        )
        assert writer.write_manifest(other) == other


def test_root_creation_retry_syncs_existing_parent(
    tmp_path: pathlib.Path,
) -> None:
    """Retry root creation after mkdir succeeds but syncing its parent fails."""
    store = storage.StateStore(tmp_path / "state")
    parent = tmp_path.stat()
    real_fsync = os.fsync

    def fsync(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (parent.st_dev, parent.st_ino):
            raise OSError("parent sync interrupted")
        real_fsync(fd)

    with (
        mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
        pytest.raises(OSError, match="parent sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without durable root")
    assert store.root.is_dir()
    with (
        mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
        pytest.raises(OSError, match="parent sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without retrying parent sync")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    assert store.read_manifest("run1") == _MANIFEST


def test_run_publication_retry_syncs_root_after_restart(
    tmp_path: pathlib.Path,
) -> None:
    """A successful rename followed by failed root sync stays uncertain."""
    store = storage.StateStore(tmp_path)
    root = tmp_path.stat()
    real_fsync = os.fsync

    def fsync(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (root.st_dev, root.st_ino):
            raise OSError("root sync interrupted")
        real_fsync(fd)

    with store.writer() as writer:
        with (
            mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(_MANIFEST)
        assert store.read_manifest("run1") == _MANIFEST
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(_START)
    with (
        mock.patch("workflow_monitor.storage.os.fsync", side_effect=fsync),
        pytest.raises(OSError, match="root sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without retrying root sync")
    with store.writer() as writer:
        assert writer.write_manifest(_MANIFEST) == _MANIFEST
        assert writer.write_report(_START) == _START


def test_private_root_and_run_symlinks(tmp_path: pathlib.Path) -> None:
    """A symlink cannot redirect writer or reader directory traversal."""
    store = storage.StateStore(tmp_path / "state")
    with store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    alias = tmp_path / "alias"
    alias.symlink_to(store.root, target_is_directory=True)
    linked = storage.StateStore(alias)
    assert linked.read_run("run1") is None
    with pytest.raises(OSError), linked.writer():
        pytest.fail("Symlink root was opened")
    directory = store.root / "run1"
    directory.rename(tmp_path / "original")
    directory.symlink_to(tmp_path / "original", target_is_directory=True)
    assert store.read_run("run1") is None
    with pytest.raises(OSError), store.writer() as owner:
        owner.write_manifest(_MANIFEST)
    assert (tmp_path / "original" / state.STATE_NAME).is_file()


def test_batch_and_state_size_limits(store: storage.StateStore) -> None:
    """Reject excess updates and oversized state before changing the image."""
    with store.writer() as writer:
        with pytest.raises(state.InvalidRecordError, match="batch size"):
            writer.commit_batch((_START,) * (storage.MAX_BATCH_SIZE + 1))
        initial_size = (store.root / "run1" / state.STATE_NAME).stat().st_size
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", initial_size),
            pytest.raises(state.InvalidRecordError, match="size limit"),
        ):
            writer.write_report(_START)
        assert store.read_current_report("run1", _ATTEMPT1) is None
        assert writer.write_report(_START) == _START

"""Durable state, lifecycle and recovery tests."""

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

from tests import monitor_support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


@pytest.fixture
def store(tmp_path: pathlib.Path) -> storage.StateStore:
    """Create an isolated run with a planned assignment.

    Returns:
        The state store containing the initial manifest.
    """
    result = storage.StateStore(tmp_path / "state")
    with result.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    return result


@pytest.fixture
def owner(store: storage.StateStore) -> Iterator[storage.StateWriter]:
    """Keep one writer for tests that mutate the seeded run."""
    with store.writer() as active:
        yield active


def test_new_run_folder_is_synced_before_it_is_named(
    tmp_path: pathlib.Path,
) -> None:
    """A run whose folder, holding its image, is not synced gets no name."""
    store = storage.StateStore(tmp_path / "root")
    fsync = os.fsync

    def holds_image(fd: int) -> bool:
        # Look up the name: on btrfs, a listing through a handle that was
        # opened before the file was added can leave the file out.
        try:
            os.stat(models.STATE_NAME, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return False
        return True

    def fail(fd: int) -> None:
        info = os.fstat(fd)
        if (
            stat.S_ISDIR(info.st_mode)
            and info.st_ino != store.root.stat().st_ino
            and holds_image(fd)
        ):
            raise OSError("folder sync interrupted")
        fsync(fd)

    with (
        store.writer() as owner,
        mock.patch.object(os, "fsync", fail),
        pytest.raises(OSError, match="folder sync interrupted"),
    ):
        owner.write_manifest(fixtures.MANIFEST)
    assert store.list_runs() == ()


def test_restart_and_lifecycle(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """Reports persist without a viewer through all lifecycle events."""
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) is None
    )
    reports = (
        fixtures.START,
        dataclasses.replace(
            fixtures.START,
            sequence=2,
            event=models.Event.PROGRESS,
            evidence=("work tree inspection",),
            details="run checks",
        ),
        dataclasses.replace(
            fixtures.START,
            sequence=3,
            event=models.Event.BLOCK,
            progress=models.Progress.BLOCKED,
            blockers=("missing input",),
        ),
        dataclasses.replace(
            fixtures.START, sequence=4, event=models.Event.RESUME
        ),
        dataclasses.replace(
            fixtures.START,
            sequence=5,
            progress=models.Progress.DONE,
            event=models.Event.HANDOFF,
            handoff=models.Handoff.COMPLETED,
            summary="Checks completed",
            evidence=("checks passed",),
        ),
    )
    for report in reports:
        owner.write_report(report)
        restarted = storage.StateStore(store.root)
        assert (
            monitor_support.saved_manifest(restarted, "run1")
            == fixtures.MANIFEST
        )
        assert (
            monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
            == report
        )
    assert [path.name for path in (store.root / "run1").iterdir()] == [
        models.STATE_NAME
    ]
    assert (store.root.stat().st_mode & 0o777) == 0o700
    assert ((store.root / "run1").stat().st_mode & 0o777) == 0o700
    assert (
        (store.root / "run1" / models.STATE_NAME).stat().st_mode & 0o777
    ) == 0o600


def test_failed_replacement_preserves_previous(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """The previous complete report survived a failed atomic replacement."""
    owner.write_report(fixtures.START)
    with (
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
    ):
        owner.write_report(dataclasses.replace(fixtures.START, sequence=2))
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )
    assert not list((store.root / "run1").glob("*.tmp"))


def test_oversized_update_does_not_advance_sequence(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """Check canonical report bounds before reserving the sequence."""
    owner.write_report(fixtures.START)
    with pytest.raises(models.InvalidRecordError, match="size limit"):
        owner.write_report(
            dataclasses.replace(
                fixtures.START,
                sequence=2,
                evidence=("x" * models.MAX_REPORT_BYTES,),
            )
        )
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )
    latest = dataclasses.replace(fixtures.START, sequence=2)
    owner.write_report(latest)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) == latest
    )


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
    owner.write_report(fixtures.START)
    owner.write_report(dataclasses.replace(fixtures.START, sequence=2))
    current = dataclasses.replace(fixtures.START, sequence=3)
    owner.write_report(current)
    data = records.report_data(current)
    data.update(change)
    with pytest.raises((models.InvalidRecordError, FileNotFoundError)):
        owner.write_report(records.parse_report(data))
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == current
    )


def test_retry_and_manifest_revision(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """A retry advances attempt identity and protects obsolete records."""
    owner.write_report(fixtures.START)
    owner.write_manifest(fixtures.MANIFEST)
    with pytest.raises(models.InvalidRecordError, match="nonempty parents"):
        owner.write_manifest(models.Manifest("run1", 2, ()))
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    owner.write_manifest(fixtures.manifest_with_tasks(2, (retry,)))
    with pytest.raises(models.InvalidRecordError, match="current assignment"):
        owner.write_report(dataclasses.replace(fixtures.START, sequence=2))
    with pytest.raises(models.InvalidRecordError, match="requires"):
        owner.write_manifest(
            fixtures.manifest_with_tasks(3, (fixtures.ASSIGNMENT,))
        )
    new = dataclasses.replace(
        fixtures.START, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    owner.write_report(new)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) is None
    )
    assert monitor_support.saved_report(store, "run1", fixtures.ATTEMPT2) == new


def test_quiet_retired_assignment_cannot_be_reused(
    store: storage.StateStore,
) -> None:
    """Reserve unreported attempt IDs across restarts."""
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    current = fixtures.manifest_with_tasks(2, (retry,))
    with store.writer() as owner:
        owner.write_manifest(current)
    restarted = storage.StateStore(store.root)
    recycled = dataclasses.replace(fixtures.ASSIGNMENT, revision=3)
    cross_task = dataclasses.replace(recycled, task_id="task2", revision=1)
    with restarted.writer() as owner:
        with pytest.raises(models.InvalidRecordError, match="already retired"):
            owner.write_manifest(fixtures.manifest_with_tasks(3, (recycled,)))
        with pytest.raises(models.InvalidRecordError, match="already retired"):
            owner.write_manifest(
                fixtures.manifest_with_tasks(3, (retry, cross_task))
            )
    assert monitor_support.saved_manifest(restarted, "run1") == current
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        is None
    )


def test_failed_manifest_replacement_allows_current_attempt(
    store: storage.StateStore,
) -> None:
    """Keep current attempts writable until replacement is published."""
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    current = fixtures.manifest_with_tasks(2, (retry,))
    with (
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace",
            side_effect=OSError("injected replacement failure"),
        ),
        pytest.raises(OSError, match="injected"),
        store.writer() as owner,
    ):
        owner.write_manifest(current)
    restarted = storage.StateStore(store.root)
    assert (
        monitor_support.saved_manifest(restarted, "run1") == fixtures.MANIFEST
    )
    with restarted.writer() as owner:
        owner.write_report(fixtures.START)
        owner.write_manifest(current)
    assert monitor_support.saved_manifest(restarted, "run1") == current
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        is None
    )


def test_root_requires_private_outside_checkout(tmp_path: pathlib.Path) -> None:
    """A public root or a root within a checkout is rejected."""
    root = tmp_path / "public"
    root.mkdir()
    root.chmod(0o755)
    store = storage.StateStore(root)
    assert store.list_runs() == ()
    with pytest.raises(PermissionError), store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / ".git").mkdir()
    (checkout / ".git/HEAD").write_text("ref: refs/heads/main")
    with pytest.raises(models.InvalidRecordError, match="outside"):
        storage.StateStore(checkout / "reports")


def test_controls_are_sanitized(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """Untrusted controls cannot survive in display fields."""
    unsafe = "\x1b]52;c;base64\x07\x9b31m\u202efake"
    manifest = fixtures.manifest_with_tasks(
        2,
        (
            dataclasses.replace(
                fixtures.ASSIGNMENT,
                assignment_id=fixtures.ATTEMPT2,
                revision=2,
                owner=unsafe,
            ),
        ),
    )
    owner.write_manifest(manifest)
    owner.write_report(
        dataclasses.replace(
            fixtures.START,
            assignment_id=fixtures.ATTEMPT2,
            revision=2,
            evidence=(unsafe,),
            details=unsafe,
            blockers=(unsafe,),
        )
    )
    parsed_manifest = monitor_support.saved_manifest(store, "run1")
    assert parsed_manifest is not None
    parsed_report = monitor_support.saved_report(
        store, "run1", fixtures.ATTEMPT2
    )
    assert parsed_report is not None
    for value in (
        parsed_manifest.parents[0].tasks[0].owner,
        *parsed_report.evidence,
        parsed_report.details,
        *parsed_report.blockers,
    ):
        assert all(char.isprintable() for char in value)


def test_narrative_whitespace_replay_and_restart(
    store: storage.StateStore,
) -> None:
    """Keep canonical narrative formatting and replay after recovery."""
    request = dataclasses.replace(
        fixtures.START,
        summary="Note\tproof\r\nline\nend\r\x1b\u202e",
        details="\titem\r\n\t\tnext\nend\r\x1b\u202e",
        evidence=("\titem\r\nend",),
        blockers=("\titem\r\nend",),
    )
    expected = dataclasses.replace(
        request,
        summary="Note    proof�line�end���",
        details="    item\n        next\nend���",
        evidence=("�item��end",),
        blockers=("�item��end",),
    )
    with store.writer() as writer:
        assert writer.write_report(request) == expected
    restarted = storage.StateStore(store.root)
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        == expected
    )
    with restarted.writer() as writer:
        assert writer.write_report(request) == expected
        assert writer.write_report(expected) == expected
    assert (
        monitor_support.saved_report(restarted, "run1", fixtures.ATTEMPT1)
        == expected
    )


def test_tab_expansion_respects_report_bound(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """Reject a report whose expanded narrative exceeds the size limit."""
    owner.write_report(fixtures.START)
    request = dataclasses.replace(
        fixtures.START,
        sequence=2,
        event=models.Event.PROGRESS,
        details="\t" * (models.MAX_REPORT_BYTES // 4),
    )
    with pytest.raises(models.InvalidRecordError, match="size limit"):
        owner.write_report(request)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )


def test_manifest_additions_preserve_current_attempts_and_order(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """Add new work without disturbing existing progress or traversal."""
    owner.write_report(fixtures.START)
    second = models.Assignment(
        "task2", "Task two", fixtures.ATTEMPT2, 1, "worker2"
    )
    third = models.Assignment(
        "task3", "Task three", fixtures.ATTEMPT3, 1, "worker3"
    )
    extra = models.Parent("parent2", "Parent two", (third,))
    updated = models.Manifest(
        "run1",
        2,
        (
            dataclasses.replace(
                fixtures.PARENT, tasks=(second, fixtures.ASSIGNMENT)
            ),
            extra,
        ),
    )
    owner.write_manifest(updated)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )
    assert list(updated.iter_tasks()) == [
        (updated.parents[0], second),
        (updated.parents[0], fixtures.ASSIGNMENT),
        (extra, third),
    ]
    with pytest.raises(models.InvalidRecordError, match="parent order"):
        owner.write_manifest(
            models.Manifest("run1", 3, tuple(reversed(updated.parents)))
        )
    with pytest.raises(models.InvalidRecordError, match="task order"):
        owner.write_manifest(
            models.Manifest(
                "run1",
                3,
                (
                    dataclasses.replace(
                        fixtures.PARENT, tasks=(fixtures.ASSIGNMENT, second)
                    ),
                    extra,
                ),
            )
        )
    assert monitor_support.saved_manifest(store, "run1") == updated


def test_manifest_cannot_remove_retitle_or_reparent(
    store: storage.StateStore,
    owner: storage.StateWriter,
) -> None:
    """Keep every existing task, its parent and both titles stable."""
    second = models.Assignment(
        "task2", "Task two", fixtures.ATTEMPT2, 1, "worker2"
    )
    other = models.Parent("parent2", "Parent two", (second,))
    updated = models.Manifest("run1", 2, (fixtures.PARENT, other))
    owner.write_manifest(updated)
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT3, revision=2
    )
    invalid = (
        (fixtures.PARENT,),
        (dataclasses.replace(fixtures.PARENT, title="Other"), other),
        (
            dataclasses.replace(
                fixtures.PARENT,
                tasks=(dataclasses.replace(retry, title="Other"),),
            ),
            other,
        ),
        (
            dataclasses.replace(fixtures.PARENT, tasks=(second,)),
            dataclasses.replace(other, tasks=(retry,)),
        ),
        (
            dataclasses.replace(
                fixtures.PARENT, tasks=(fixtures.ASSIGNMENT, second)
            ),
            dataclasses.replace(
                other, tasks=(dataclasses.replace(retry, task_id="task3"),)
            ),
        ),
    )
    for parents in invalid:
        with pytest.raises(models.InvalidRecordError):
            owner.write_manifest(models.Manifest("run1", 3, parents))
    assert monitor_support.saved_manifest(store, "run1") == updated
    owner.write_manifest(
        models.Manifest(
            "run1",
            3,
            (dataclasses.replace(fixtures.PARENT, tasks=(retry,)), other),
        )
    )


def test_owner_change_requires_new_attempt(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """An owner change retires the original attempt even without a report."""
    changed = dataclasses.replace(fixtures.ASSIGNMENT, owner="another worker")
    with pytest.raises(models.InvalidRecordError, match="higher revision"):
        owner.write_manifest(fixtures.manifest_with_tasks(2, (changed,)))
    with pytest.raises(models.InvalidRecordError, match="new assignment ID"):
        owner.write_manifest(
            fixtures.manifest_with_tasks(
                2, (dataclasses.replace(changed, revision=2),)
            )
        )
    retry = dataclasses.replace(
        changed, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    owner.write_manifest(fixtures.manifest_with_tasks(2, (retry,)))
    with pytest.raises(models.InvalidRecordError, match="current assignment"):
        owner.write_report(fixtures.START)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) is None
    )


def test_exact_replay_and_first_sequence(store: storage.StateStore) -> None:
    """Only an exact current receipt can be replayed without a new sequence."""
    with store.writer() as writer:
        assert writer.write_manifest(fixtures.MANIFEST) == fixtures.MANIFEST
        with pytest.raises(models.InvalidRecordError, match="sequence"):
            writer.write_report(dataclasses.replace(fixtures.START, sequence=2))
        assert writer.write_report(fixtures.START) == fixtures.START
        with mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace"
        ) as replace:
            assert writer.write_report(fixtures.START) == fixtures.START
            replace.assert_not_called()
        with pytest.raises(models.InvalidRecordError, match="sequence"):
            writer.write_report(
                dataclasses.replace(fixtures.START, details="conflict")
            )
        newer = dataclasses.replace(fixtures.START, sequence=2)
        assert writer.write_report(newer) == newer
        with pytest.raises(models.InvalidRecordError, match="sequence"):
            writer.write_report(fixtures.START)


def test_one_owner_and_independent_reads(store: storage.StateStore) -> None:
    """The root lock lasts for the owner context, never blocks readers."""
    with store.writer() as writer:
        writer.write_report(fixtures.START)
        assert (
            monitor_support.saved_report(
                store, "run1", fixtures.ASSIGNMENT.assignment_id
            )
            == fixtures.START
        )
        with pytest.raises(BlockingIOError), store.writer():
            pytest.fail("Second writer acquired the same root")
    with pytest.raises(RuntimeError, match="ownership"):
        writer.write_report(fixtures.START)
    with store.writer() as successor:
        assert successor.write_report(fixtures.START) == fixtures.START


def test_owner_process_exit_releases_root(store: storage.StateStore) -> None:
    """A crashed process releases flock and durable state remains available."""
    command = (
        "from workflow_kit.tracking.persistence import storage; "
        "import pathlib, sys, time; "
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
        assert writer.write_report(fixtures.START) == fixtures.START


def test_batch_one_replacement_and_isolation(store: storage.StateStore) -> None:
    """Valid updates share one replacement per run despite errors."""
    second = models.Assignment(
        "task2", "Task two", fixtures.ATTEMPT2, 1, "worker2"
    )
    other = models.Assignment(
        "task3", "Task three", fixtures.ATTEMPT3, 1, "worker3"
    )
    other_run = models.Manifest(
        "run2", 1, (models.Parent("parent1", "Parent one", (other,)),)
    )
    with store.writer() as writer:
        writer.write_manifest(
            fixtures.manifest_with_tasks(2, (fixtures.ASSIGNMENT, second))
        )
        writer.write_manifest(other_run)
        second_report = dataclasses.replace(
            fixtures.START,
            task_id=second.task_id,
            assignment_id=second.assignment_id,
        )
        other_report = dataclasses.replace(
            fixtures.START,
            run_id="run2",
            task_id=other.task_id,
            assignment_id=other.assignment_id,
        )
        invalid = dataclasses.replace(
            fixtures.START, sequence=2, assignment_id=fixtures.ATTEMPT3
        )
        with mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace",
            wraps=os.replace,
        ) as replace:
            results = writer.commit_batch(
                (fixtures.START, invalid, other_report, second_report)
            )
            assert replace.call_count == 2
        assert results[0] == fixtures.START
        assert isinstance(results[1], models.InvalidRecordError)
        assert results[2:] == (other_report, second_report)
        run = store.read_run("run1")
        assert run is not None
        assert run.reports == (fixtures.START, second_report)
        assert (
            monitor_support.saved_report(store, "run2", other.assignment_id)
            == other_report
        )


def test_batch_replacement_failure_isolated_by_run(
    store: storage.StateStore,
) -> None:
    """An uncertain save in one run does not fail an independent run."""
    other = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2
    )
    other_manifest = dataclasses.replace(
        fixtures.manifest_with_tasks(1, (other,)), run_id="run2"
    )
    other_report = dataclasses.replace(
        fixtures.START, run_id="run2", assignment_id=fixtures.ATTEMPT2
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
            "workflow_kit.tracking.persistence.storage.os.replace",
            side_effect=replace,
        ):
            results = writer.commit_batch((fixtures.START, other_report))
        assert isinstance(results[0], OSError)
        assert results[1] == other_report
        assert (
            monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
            is None
        )
        assert writer.write_report(fixtures.START) == fixtures.START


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
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=fsync,
            ),
            pytest.raises(OSError, match="sync failed"),
        ):
            writer.write_report(fixtures.START)
        assert (
            monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
            == fixtures.START
        )
        with mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync", wraps=os.fsync
        ) as sync:
            assert writer.write_report(fixtures.START) == fixtures.START
            assert sync.call_count == 1


def _damage(path: pathlib.Path, damage: str) -> None:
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
        entry = raw["reports"][fixtures.ATTEMPT1]
        if damage == "identity":
            entry["report"]["parent_id"] = "wrong"
        else:
            entry[damage] = "wrong"
        path.write_text(json.dumps(raw))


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
        owner.write_report(fixtures.START)
    _damage(store.root / "run1" / models.STATE_NAME, damage)
    restarted = storage.StateStore(store.root)
    assert restarted.read_run("run1") is None
    with restarted.writer() as writer:
        with pytest.raises((models.InvalidRecordError, OSError)):
            writer.write_manifest(fixtures.MANIFEST)
        with pytest.raises((models.InvalidRecordError, OSError)):
            writer.write_report(fixtures.START)


def test_global_ids_across_runs_and_retirement(
    owner: storage.StateWriter,
) -> None:
    """Both current and retired UUIDs may only be allocated once in a root."""
    with pytest.raises(models.InvalidRecordError, match="another run"):
        owner.write_manifest(
            dataclasses.replace(fixtures.MANIFEST, run_id="run2")
        )
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    owner.write_manifest(fixtures.manifest_with_tasks(2, (retry,)))
    with pytest.raises(models.InvalidRecordError, match="another run"):
        owner.write_manifest(
            dataclasses.replace(fixtures.MANIFEST, run_id="run2")
        )


@pytest.mark.parametrize("handoff", list(models.Handoff))
def test_minimal_handoff(
    store: storage.StateStore,
    owner: storage.StateWriter,
    handoff: models.Handoff,
) -> None:
    """Worker outcome and facts survive independently of progress."""
    result = dataclasses.replace(
        fixtures.START, event=models.Event.HANDOFF, handoff=handoff
    )
    with pytest.raises(models.InvalidRecordError, match="summary"):
        owner.write_report(result)
    result = dataclasses.replace(
        result, summary="Work reported", details="First line\nSecond line"
    )
    if handoff is models.Handoff.COMPLETED:
        with pytest.raises(models.InvalidRecordError, match="evidence"):
            owner.write_report(result)
    elif handoff is models.Handoff.BLOCKED:
        with pytest.raises(models.InvalidRecordError, match="blockers"):
            owner.write_report(result)
    result = dataclasses.replace(
        result, evidence=("result file",), blockers=("missing input",)
    )
    owner.write_report(result)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1) == result
    )
    assert records.report_digest(result) == records.report_digest(
        records.parse_report(records.report_data(result))
    )


def test_uncertain_batch_blocks_supersession(store: storage.StateStore) -> None:
    """Reconfirm every affected receipt before further changes to its run."""
    second = models.Assignment(
        "task2", "Task two", fixtures.ATTEMPT2, 1, "worker2"
    )
    second_report = dataclasses.replace(
        fixtures.START,
        task_id=second.task_id,
        assignment_id=second.assignment_id,
    )
    with store.writer() as writer:
        writer.write_manifest(
            fixtures.manifest_with_tasks(2, (fixtures.ASSIGNMENT, second))
        )
        real_fsync = os.fsync

        def fsync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("uncertain save")
            real_fsync(fd)

        with mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync",
            side_effect=fsync,
        ):
            results = writer.commit_batch((fixtures.START, second_report))
            assert all(isinstance(result, OSError) for result in results)
        next_report = dataclasses.replace(fixtures.START, sequence=2)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(next_report)
        assert writer.write_report(fixtures.START) == fixtures.START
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
    other = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2
    )
    other_manifest = dataclasses.replace(
        fixtures.manifest_with_tasks(1, (other,)), run_id="run2"
    )
    with store.writer() as writer:
        with (
            mock.patch(
                f"workflow_kit.tracking.persistence.storage.os.{operation}",
                side_effect=OSError("interrupted"),
            ),
            pytest.raises(OSError, match="interrupted"),
        ):
            writer.write_manifest(fixtures.MANIFEST)
        assert store.list_runs() == ()
        assert not (tmp_path / "run1").exists()
        assert list(tmp_path.iterdir()) == []
        if not restart:
            assert writer.write_manifest(other_manifest) == other_manifest
            assert writer.write_manifest(fixtures.MANIFEST) == fixtures.MANIFEST
    if restart:
        with store.writer() as writer:
            assert writer.write_manifest(other_manifest) == other_manifest
            assert writer.write_manifest(fixtures.MANIFEST) == fixtures.MANIFEST
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST
    assert monitor_support.saved_manifest(store, "run2") == other_manifest


def test_abandoned_staging_directory_is_ignored(
    tmp_path: pathlib.Path,
) -> None:
    """A process crash before rename cannot allocate a run or assignment ID."""
    store = storage.StateStore(tmp_path)
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    stage = tmp_path / ".00112233445566778899aabbccddeeff.run"
    (tmp_path / "run1").rename(stage)
    assert store.list_runs() == ()
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST
    assert store.list_runs() == ("run1",)


def test_lost_run_blocks_new_assignment_ids(
    store: storage.StateStore, owner: storage.StateWriter
) -> None:
    """A known run with lost state still prevents uncertain ID allocations."""
    (store.root / "run1" / models.STATE_NAME).unlink()
    other = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2
    )
    other_manifest = dataclasses.replace(
        fixtures.manifest_with_tasks(1, (other,)), run_id="run2"
    )
    with pytest.raises(models.InvalidRecordError, match="Missing or invalid"):
        owner.write_manifest(other_manifest)
    assert monitor_support.saved_manifest(store, "run2") is None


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
            writer.write_manifest(fixtures.MANIFEST)
        with (
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=fsync,
            ),
            pytest.raises(OSError, match="file sync interrupted"),
        ):
            if initial:
                writer.write_manifest(fixtures.MANIFEST)
            else:
                writer.write_report(fixtures.START)
        if initial:
            assert store.list_runs() == ()
            other = dataclasses.replace(
                fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2
            )
            manifest = fixtures.manifest_with_tasks(1, (other,))
            assert writer.write_manifest(manifest) == manifest
        else:
            assert (
                monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
                is None
            )
            report = dataclasses.replace(
                fixtures.START, details="Updated detail"
            )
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
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync",
            side_effect=fsync,
        ),
        pytest.raises(OSError, match="directory sync interrupted"),
    ):
        writer.write_report(fixtures.START)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )
    with store.writer() as writer:
        with (
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=fsync,
            ),
            pytest.raises(OSError, match="directory sync interrupted"),
        ):
            writer.write_report(fixtures.START)
        next_report = dataclasses.replace(fixtures.START, sequence=2)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(next_report)
        assert writer.write_report(fixtures.START) == fixtures.START
        assert writer.write_report(next_report) == next_report


def test_manifest_uncertainty_survives_preflight_failure_on_replay(
    store: storage.StateStore,
) -> None:
    """A failed retry preserves the receipt of an already replaced manifest."""
    current = fixtures.manifest_with_tasks(2, (fixtures.ASSIGNMENT,))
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
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=fsync,
            ),
            pytest.raises(OSError, match="directory sync interrupted"),
        ):
            writer.write_manifest(current)
        assert monitor_support.saved_manifest(store, "run1") == current
        with (
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=OSError("root sync interrupted"),
            ),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(current)
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(fixtures.START)
        assert writer.write_manifest(current) == current
        assert writer.write_report(fixtures.START) == fixtures.START


def test_failed_manifest_preflight_does_not_block_valid_updates(
    store: storage.StateStore,
) -> None:
    """A pre-publication error cannot leave an invalid receipt pending."""
    current = fixtures.manifest_with_tasks(2, (fixtures.ASSIGNMENT,))
    with store.writer() as writer:
        writer.write_manifest(current)
        with (
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=OSError("root sync interrupted"),
            ),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(fixtures.MANIFEST)
        with pytest.raises(models.InvalidRecordError, match="revision"):
            writer.write_manifest(fixtures.MANIFEST)
        assert writer.write_report(fixtures.START) == fixtures.START
        assert monitor_support.saved_manifest(store, "run1") == current


@pytest.mark.parametrize("candidate", ["symlink", "file", "fifo"])
def test_unavailable_run_candidate_blocks_new_ids_after_restart(
    store: storage.StateStore, candidate: str
) -> None:
    """Unsafe names hide neither current nor retired allocation history."""
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    current = fixtures.manifest_with_tasks(2, (retry,))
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
        dataclasses.replace(fixtures.MANIFEST, run_id="run2"),
        dataclasses.replace(current, run_id="run2"),
    )
    with restarted.writer() as writer:
        for other in other_manifests:
            with pytest.raises((models.InvalidRecordError, OSError)):
                writer.write_manifest(other)
        assert monitor_support.saved_manifest(restarted, "run2") is None
        directory.unlink()
        original.rename(directory)
        assert monitor_support.saved_manifest(restarted, "run1") == current
        for other in other_manifests:
            with pytest.raises(models.InvalidRecordError, match="another run"):
                writer.write_manifest(other)
        unused = dataclasses.replace(
            fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT3
        )
        other = dataclasses.replace(
            fixtures.manifest_with_tasks(1, (unused,)), run_id="run2"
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
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync",
            side_effect=fsync,
        ),
        pytest.raises(OSError, match="parent sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without durable root")
    assert store.root.is_dir()
    with (
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync",
            side_effect=fsync,
        ),
        pytest.raises(OSError, match="parent sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without retrying parent sync")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST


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
            mock.patch(
                "workflow_kit.tracking.persistence.storage.os.fsync",
                side_effect=fsync,
            ),
            pytest.raises(OSError, match="root sync interrupted"),
        ):
            writer.write_manifest(fixtures.MANIFEST)
        assert (
            monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST
        )
        with pytest.raises(OSError, match="reconcile"):
            writer.write_report(fixtures.START)
    with (
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.fsync",
            side_effect=fsync,
        ),
        pytest.raises(OSError, match="root sync interrupted"),
        store.writer(),
    ):
        pytest.fail("Acquired writer without retrying root sync")
    with store.writer() as writer:
        assert writer.write_manifest(fixtures.MANIFEST) == fixtures.MANIFEST
        assert writer.write_report(fixtures.START) == fixtures.START


def test_private_root_and_run_symlinks(tmp_path: pathlib.Path) -> None:
    """A symlink cannot redirect writer or reader directory traversal."""
    store = storage.StateStore(tmp_path / "state")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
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
        owner.write_manifest(fixtures.MANIFEST)
    assert (tmp_path / "original" / models.STATE_NAME).is_file()


def test_batch_and_state_size_limits(store: storage.StateStore) -> None:
    """Reject excess updates and oversized state before changing the image."""
    with store.writer() as writer:
        with pytest.raises(models.InvalidRecordError, match="batch size"):
            writer.commit_batch(
                (fixtures.START,) * (storage.MAX_BATCH_SIZE + 1)
            )
        initial_size = (store.root / "run1" / models.STATE_NAME).stat().st_size
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", initial_size),
            pytest.raises(models.InvalidRecordError, match="size limit"),
        ):
            writer.write_report(fixtures.START)
        assert (
            monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
            is None
        )
        assert writer.write_report(fixtures.START) == fixtures.START

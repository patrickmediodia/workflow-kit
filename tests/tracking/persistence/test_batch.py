"""Batch validation, save grouping and pending intent."""

from collections.abc import Iterator, Sequence
import dataclasses
import os
import pathlib
from unittest import mock

import pytest

from tests import monitor_support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_SECOND = models.Assignment(
    "task2", "Task two", fixtures.ATTEMPT2, 1, "worker2"
)
_BOTH = fixtures.manifest_with_tasks(2, (fixtures.ASSIGNMENT, _SECOND))
_A1 = fixtures.START
_A2 = dataclasses.replace(_A1, sequence=2)
_B1 = dataclasses.replace(_A1, task_id="task2", assignment_id=fixtures.ATTEMPT2)
_B2 = dataclasses.replace(_B1, sequence=2)
_OTHER_RUN = dataclasses.replace(
    fixtures.manifest_with_tasks(
        1,
        (
            dataclasses.replace(
                fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT3
            ),
        ),
    ),
    run_id="run2",
)
_C1 = dataclasses.replace(_A1, run_id="run2", assignment_id=fixtures.ATTEMPT3)


@pytest.fixture
def owner(state_writer: storage.StateWriter) -> storage.StateWriter:
    """Seed one run with two planned assignments.

    Returns:
        The exclusive writer of the seeded run.
    """
    state_writer.write_manifest(_BOTH)
    return state_writer


@pytest.fixture
def replace() -> Iterator[mock.MagicMock]:
    """Observe each replacement of a saved run image."""
    with mock.patch.object(os, "replace", wraps=os.replace) as wrapped:
        yield wrapped


@pytest.mark.parametrize("updates", [(), (_A1,)])
def test_ended_writer_is_reported_before_batch_contents(
    tmp_path: pathlib.Path, updates: Sequence[models.Report]
) -> None:
    """Ownership is checked before the batch size and each update."""
    with storage.StateStore(tmp_path).writer() as ended:
        pass
    with pytest.raises(RuntimeError, match="Writer ownership has ended"):
        ended.commit_batch(updates)


@pytest.mark.parametrize("size", [0, storage.MAX_BATCH_SIZE + 1])
def test_batch_size_bounds(owner: storage.StateWriter, size: int) -> None:
    """A batch holds at least one update and at most the maximum."""
    with pytest.raises(models.InvalidRecordError, match="Invalid batch size"):
        owner.commit_batch((_A1,) * size)


@pytest.mark.parametrize(
    ("updates", "saves"),
    [
        ((_A1, _B1), 1),
        ((_A1, _A2), 2),
        ((_A1, _A2, dataclasses.replace(_A1, sequence=3)), 3),
        ((_A1, _B1, _A2, _B2), 2),
        ((_A1, _BOTH, _B1, _A2), 2),
    ],
)
def test_batch_saves_once_per_group_of_distinct_attempts(
    owner: storage.StateWriter,
    replace: mock.MagicMock,
    updates: Sequence[storage.Update],
    saves: int,
) -> None:
    """A repeated attempt or a manifest saves the receipts before it."""
    assert owner.commit_batch(updates) == tuple(updates)
    assert replace.call_count == saves


def test_repeated_attempt_confirms_the_earlier_receipt_first(
    owner: storage.StateWriter,
) -> None:
    """A failed later save leaves the earlier report confirmed."""
    real_replace = os.replace
    outcomes = iter((None, OSError("second save failed")))

    def fail_second(
        source: str, target: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        error = next(outcomes)
        if error is not None:
            raise error
        real_replace(
            source, target, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd
        )

    with mock.patch.object(os, "replace", side_effect=fail_second):
        first, second = owner.commit_batch((_A1, _A2))
    assert first == _A1
    assert isinstance(second, OSError)


def test_manifest_saves_the_receipts_before_it(
    owner: storage.StateWriter,
) -> None:
    """A report queued before its attempt is retired is still confirmed."""
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT,
        assignment_id=fixtures.ATTEMPT3,
        revision=2,
    )
    replacement = fixtures.manifest_with_tasks(3, (retry, _SECOND))
    assert owner.commit_batch((_A1, replacement)) == (_A1, replacement)


@pytest.mark.parametrize(
    ("updates", "order"),
    [
        ((_C1, _A1, _A2), ["run2", "run1", "run1"]),
        ((_C1, dataclasses.replace(_BOTH, revision=3)), ["run2", "run1"]),
        (
            (_A1, _C1, dataclasses.replace(_OTHER_RUN, revision=2)),
            ["run1", "run2", "run2"],
        ),
    ],
)
def test_receipts_of_every_run_are_saved_together(
    owner: storage.StateWriter,
    tmp_path: pathlib.Path,
    updates: Sequence[storage.Update],
    order: list[str],
) -> None:
    """A repeated attempt or a manifest saves all queued runs in order."""
    owner.write_manifest(_OTHER_RUN)
    runs = {(tmp_path / run).stat().st_ino: run for run in ("run1", "run2")}
    real_replace = os.replace
    saved: list[str] = []

    def record(
        source: str, target: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        saved.append(runs[os.fstat(dst_dir_fd).st_ino])
        real_replace(
            source, target, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd
        )

    with mock.patch.object(os, "replace", side_effect=record):
        assert owner.commit_batch(updates) == tuple(updates)
    assert saved == order


def test_unreadable_run_state_is_returned_for_each_report(
    owner: storage.StateWriter, tmp_path: pathlib.Path
) -> None:
    """Invalid saved state rejects the run's reports, not the batch."""
    (tmp_path / "run1" / models.STATE_NAME).write_text("{}")
    results = owner.commit_batch((_A1, _B1))
    assert all(
        isinstance(result, models.InvalidRecordError) for result in results
    )
    assert [str(result) for result in results] == [
        "Missing or invalid run state"
    ] * 2


def test_invalid_report_keeps_its_own_error_when_the_save_fails(
    owner: storage.StateWriter,
) -> None:
    """A rejected report is not reported as an uncertain save."""
    with mock.patch.object(os, "replace", side_effect=OSError("failed save")):
        rejected, unsaved = owner.commit_batch((_B2, _A1))
    assert isinstance(rejected, models.InvalidRecordError)
    assert "sequence" in str(rejected)
    assert isinstance(unsaved, OSError)


def test_invalid_update_does_not_stop_the_batch(
    owner: storage.StateWriter, tmp_path: pathlib.Path
) -> None:
    """A record that fails validation leaves its neighbors committed."""
    invalid = dataclasses.replace(_B1, sequence=0)
    rejected, saved = owner.commit_batch((invalid, _A1))
    assert isinstance(rejected, models.InvalidRecordError)
    assert saved == _A1
    store = storage.StateStore(tmp_path)
    assert monitor_support.saved_report(store, "run1", _A1.assignment_id) == _A1


def test_invalid_update_neither_saves_nor_drops_the_queued_reports(
    owner: storage.StateWriter,
    tmp_path: pathlib.Path,
    replace: mock.MagicMock,
) -> None:
    """Reports on both sides of an invalid update share one save."""
    invalid = dataclasses.replace(_B1, sequence=0)
    first, rejected, last = owner.commit_batch((_A1, invalid, _B1))
    assert (first, last) == (_A1, _B1)
    assert isinstance(rejected, models.InvalidRecordError)
    assert replace.call_count == 1
    store = storage.StateStore(tmp_path)
    assert monitor_support.saved_report(store, "run1", _A1.assignment_id) == _A1
    assert monitor_support.saved_report(store, "run1", _B1.assignment_id) == _B1


def test_uncertain_run_refuses_an_invalid_report_before_staging_it(
    owner: storage.StateWriter,
) -> None:
    """The unreconciled receipt is reported, not the new report's fault."""
    with (
        mock.patch.object(os, "replace", side_effect=OSError("uncertain")),
        pytest.raises(OSError, match="uncertain"),
    ):
        owner.write_report(_A1)
    with pytest.raises(OSError, match="reconcile pending updates"):
        owner.write_report(_B2)


def test_uncertain_report_blocks_the_next_manifest(
    owner: storage.StateWriter,
) -> None:
    """A manifest waits until the uncertain receipt is reconciled."""
    with (
        mock.patch.object(os, "replace", side_effect=OSError("uncertain")),
        pytest.raises(OSError, match="uncertain"),
    ):
        owner.write_report(_A1)
    newer = dataclasses.replace(_BOTH, revision=3)
    with pytest.raises(OSError, match="reconcile pending updates"):
        owner.write_manifest(newer)
    assert owner.write_report(_A1) == _A1
    assert owner.write_manifest(newer) == newer


def test_refused_replay_of_an_uncertain_manifest_is_not_definitive(
    state_writer: storage.StateWriter,
) -> None:
    """Only a manifest that was never at risk may be dropped by its host."""
    with (
        mock.patch.object(os, "rename", side_effect=OSError("uncertain")),
        pytest.raises(OSError, match="uncertain"),
    ):
        state_writer.write_manifest(fixtures.MANIFEST)
    with (
        mock.patch.object(storage, "MAX_STATE_BYTES", 1),
        pytest.raises(models.InvalidRecordError, match="size limit") as error,
    ):
        state_writer.write_manifest(fixtures.MANIFEST)
    assert not isinstance(error.value, models.RefusedError)

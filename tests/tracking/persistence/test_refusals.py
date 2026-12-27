"""Which failed updates the writer refuses for good."""

from collections.abc import Callable, Iterator
import dataclasses
import json
import os
import pathlib
from unittest import mock

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_TWO = models.Assignment("task2", "Task two", fixtures.ATTEMPT2, 1, "worker")
_PARENT = dataclasses.replace(
    fixtures.PARENT, tasks=(fixtures.ASSIGNMENT, _TWO)
)
_OTHER = models.Parent(
    "parent2",
    "Parent two",
    (models.Assignment("task3", "Task three", fixtures.ATTEMPT3, 1, "worker"),),
)
_SEED = models.Manifest("run1", 1, (_PARENT, _OTHER))
_RETIRED = "8f0d7c43-2a07-4c37-8c59-bb0ab47bd1f8"
_FRESH = "b1b4a8e4-55f4-4d0b-8a2a-6e1d0f3c9a51"
# The saved list, in which the first attempt of task3 is retired.
_SAVED = models.Manifest(
    "run1",
    3,
    (
        _PARENT,
        dataclasses.replace(
            _OTHER,
            tasks=(
                dataclasses.replace(
                    _OTHER.tasks[0], assignment_id=_RETIRED, revision=2
                ),
            ),
        ),
    ),
)
_BLOCKED = dataclasses.replace(
    fixtures.START,
    sequence=2,
    event=models.Event.BLOCK,
    progress=models.Progress.BLOCKED,
    blockers=("Missing input",),
)
_PROGRESS = dataclasses.replace(
    _BLOCKED, sequence=3, event=models.Event.PROGRESS
)


def _next(*parents: models.Parent) -> models.Manifest:
    return models.Manifest("run1", _SAVED.revision + 1, parents)


def _tasks(*tasks: models.Assignment) -> models.Manifest:
    first, second = _SAVED.parents
    return _next(dataclasses.replace(first, tasks=tasks), second)


def _changed(task: models.Assignment) -> models.Manifest:
    """Replace the first saved task.

    Returns:
        The next task list.
    """
    return _tasks(task, _TWO)


_FIRST, _SECOND = _SAVED.parents
_REFUSED: dict[str, tuple[storage.Update, str]] = {
    "revision": (
        dataclasses.replace(_SAVED, revision=2),
        "revision must increase",
    ),
    "parent removed": (_next(_FIRST), "cannot remove existing parents"),
    "parent title": (
        _next(dataclasses.replace(_FIRST, title="New"), _SECOND),
        "Parent title",
    ),
    "parent order": (_next(_SECOND, _FIRST), "parent order"),
    "task removed": (_tasks(fixtures.ASSIGNMENT), "cannot remove existing"),
    "task order": (_tasks(_TWO, fixtures.ASSIGNMENT), "task order"),
    "same attempt ID": (
        _changed(
            dataclasses.replace(fixtures.ASSIGNMENT, owner="other", revision=2)
        ),
        "new assignment ID",
    ),
    "task moved": (
        _next(
            dataclasses.replace(_FIRST, tasks=(fixtures.ASSIGNMENT,)),
            dataclasses.replace(_SECOND, tasks=(_TWO, *_SECOND.tasks)),
        ),
        "Task parent",
    ),
    "task title": (
        _changed(dataclasses.replace(fixtures.ASSIGNMENT, title="New")),
        "Task title",
    ),
    "task revision": (
        _changed(
            dataclasses.replace(fixtures.ASSIGNMENT, assignment_id=_FRESH)
        ),
        "higher revision",
    ),
    "retired ID": (
        _changed(
            dataclasses.replace(
                fixtures.ASSIGNMENT,
                assignment_id=fixtures.ATTEMPT3,
                revision=2,
            )
        ),
        "already retired",
    ),
    "new run with a used ID": (
        dataclasses.replace(fixtures.MANIFEST, run_id="run2"),
        "another run",
    ),
    "wrong attempt": (
        dataclasses.replace(fixtures.START, parent_id="parent2"),
        "current assignment",
    ),
    "sequence": (dataclasses.replace(_BLOCKED, sequence=4), "sequence"),
    "progress": (
        dataclasses.replace(_PROGRESS, progress=models.Progress.RUNNING),
        "preserve current progress",
    ),
    "blockers": (
        dataclasses.replace(_PROGRESS, blockers=()),
        "preserve current blockers",
    ),
}


@pytest.fixture(name="owner")
def fixture_owner(tmp_path: pathlib.Path) -> Iterator[storage.StateWriter]:
    """Own a root with one saved run.

    Yields:
        The writer, with a started and blocked task and a retired attempt.
    """
    with storage.StateStore(tmp_path / "root").writer() as owner:
        owner.write_manifest(_SEED)
        owner.write_manifest(_SAVED)
        owner.write_report(fixtures.START)
        owner.write_report(_BLOCKED)
        yield owner


def _failure(owner: storage.StateWriter, update: storage.Update) -> Exception:
    (result,) = owner.commit_batch((update,))
    assert isinstance(result, Exception)
    return result


@pytest.mark.parametrize("case", _REFUSED)
def test_failed_check_is_refused_for_good(
    owner: storage.StateWriter, case: str
) -> None:
    """Sending an update that fails a check again can never save it."""
    update, reason = _REFUSED[case]
    error = _failure(owner, update)
    assert isinstance(error, models.RefusedError), error
    assert reason in str(error)


_ADDED = _tasks(
    fixtures.ASSIGNMENT,
    _TWO,
    models.Assignment("task4", "x" * 4096, _FRESH, 1, "worker"),
)
_LARGE = dataclasses.replace(_PROGRESS, summary="x" * 4096)
_NEW_RUN = models.Manifest(
    "run2",
    1,
    (
        models.Parent(
            "p", "P", (models.Assignment("t", "x" * 4096, _FRESH, 1, "w"),)
        ),
    ),
)


@pytest.mark.parametrize("update", [_ADDED, _LARGE, _NEW_RUN])
def test_run_without_room_refuses_for_good(
    owner: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
    update: storage.Update,
) -> None:
    """The size of the whole run is limited."""
    monkeypatch.setattr(storage, "MAX_STATE_BYTES", 3000)
    error = _failure(owner, update)
    assert isinstance(error, models.RefusedError), error
    assert "size limit" in str(error)


def test_oversized_task_list_is_refused_for_good(
    owner: storage.StateWriter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The size of a task list is limited."""
    monkeypatch.setattr(models, "MAX_MANIFEST_BYTES", 3000)
    error = _failure(owner, _ADDED)
    assert isinstance(error, models.RefusedError), error


def _damage(owner: storage.StateWriter, run_id: str) -> None:
    fd = os.open(
        f"{run_id}/{models.STATE_NAME}",
        os.O_WRONLY | os.O_TRUNC,
        dir_fd=owner.root_fd,
    )
    with os.fdopen(fd, "w") as image:
        json.dump({}, image)


def _full_disk(owner: storage.StateWriter, update: storage.Update) -> Exception:
    with mock.patch.object(os, "fsync", side_effect=OSError("disk full")):
        return _failure(owner, update)


def _damaged_run(
    owner: storage.StateWriter, update: storage.Update
) -> Exception:
    _damage(owner, "run1")
    return _failure(owner, update)


def _damaged_other_run(
    owner: storage.StateWriter, update: storage.Update
) -> Exception:
    other = models.Manifest(
        "run2",
        1,
        (
            models.Parent(
                "p", "P", (models.Assignment("t", "T", _FRESH, 1, "w"),)
            ),
        ),
    )
    owner.write_manifest(other)
    _damage(owner, "run2")
    return _failure(owner, update)


def _oversized_saved_run(
    owner: storage.StateWriter, update: storage.Update
) -> Exception:
    """Fail the size check of the saved list, not of the update."""
    with mock.patch.object(models, "MAX_MANIFEST_BYTES", 500):
        return _failure(owner, update)


def _uncertain_run(
    owner: storage.StateWriter, update: storage.Update
) -> Exception:
    with mock.patch.object(os, "replace", side_effect=OSError("failed")):
        _failure(owner, _PROGRESS)
    return _failure(owner, update)


_ONE_MORE = _tasks(
    fixtures.ASSIGNMENT,
    _TWO,
    models.Assignment(
        "task4",
        "Task four",
        "0c9d3a52-93f4-4b53-9b1c-6c3c6a2e7d11",
        1,
        "worker",
    ),
)


@pytest.mark.parametrize(
    "fail",
    [
        _full_disk,
        _damaged_run,
        _damaged_other_run,
        _uncertain_run,
    ],
)
def test_other_failures_are_not_for_good(
    owner: storage.StateWriter,
    fail: Callable[[storage.StateWriter, storage.Update], Exception],
) -> None:
    """The same list can be saved once the fault is gone."""
    error = fail(owner, _ONE_MORE)
    assert not isinstance(error, models.RefusedError), error


def test_saved_list_over_its_limit_is_damaged_state(
    owner: storage.StateWriter,
) -> None:
    """A size check of the saved state does not refuse the update."""
    error = _oversized_saved_run(owner, _PROGRESS)
    assert not isinstance(error, models.RefusedError), error


def test_update_that_may_be_saved_is_not_refused_for_its_id(
    tmp_path: pathlib.Path,
) -> None:
    """A run whose save is uncertain keeps its list, though its ID is taken."""
    with storage.StateStore(tmp_path / "root").writer() as owner:
        with mock.patch.object(os, "rename", side_effect=OSError("uncertain")):
            _failure(owner, fixtures.MANIFEST)
        owner.write_manifest(
            dataclasses.replace(fixtures.MANIFEST, run_id="run2")
        )
        error = _failure(owner, fixtures.MANIFEST)
    assert "another run" in str(error)
    assert not isinstance(error, models.RefusedError)

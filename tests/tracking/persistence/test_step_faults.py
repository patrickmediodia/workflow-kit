"""Fail each file operation of saving a step, then restart and send again."""

from collections.abc import Callable, Iterator
import contextlib
import os
import pathlib
import shutil
from typing import cast, Protocol
from unittest import mock

import pytest

from tests.tracking.state import books
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.state import models

# Every call of the writer that reaches the disk while it saves.
_OPERATIONS = (
    "open",
    "fdopen",
    "fstat",
    "stat",
    "fsync",
    "replace",
    "unlink",
)


class _Call(Protocol):
    def __call__(self, *args: object, **kwargs: object) -> object: ...


@contextlib.contextmanager
def _failing(
    point: int, fail: Callable[[], None], *, lasting: bool
) -> Iterator[list[int]]:
    """Fail the numbered file operation, and yield the count of calls."""
    calls = [0]

    def wrap(real: _Call) -> _Call:
        def call(*args: object, **kwargs: object) -> object:
            calls[0] += 1
            if calls[0] == point or (lasting and calls[0] > point):
                fail()
            return real(*args, **kwargs)

        return call

    with contextlib.ExitStack() as patches:
        for name in _OPERATIONS:
            real = cast(_Call, getattr(os, name))
            patches.enter_context(mock.patch.object(os, name, wrap(real)))
        yield calls


def _raise() -> None:
    raise OSError("disk fault")


def _accept() -> tuple[books.Book, Callable[[], models.Manifest]]:
    book = books.Book(books.Plan("task"))
    book.finish("task")
    said = steps.Said(covers="c", update=2)
    return book, lambda: steps.accept(book.run, "task", said)


def _answer() -> tuple[books.Book, Callable[[], models.Manifest]]:
    book = books.Book(books.Plan("task", models.Kind.APPROVAL))
    book.request("task")
    said = steps.Said(record="r", by=models.Approver.HUMAN)
    return book, lambda: steps.answer(book.run, "task", said)


def _withdraw() -> tuple[books.Book, Callable[[], models.Manifest]]:
    book, build = _accept()
    book.save(build())
    return book, lambda: steps.withdraw(book.run, "task")


def _seed(root: pathlib.Path, book: books.Book) -> None:
    """Save the book's run, its reports included, through a writer."""
    store = storage.StateStore(root)
    manifest = book.run.manifest
    store.turn_on_states()
    with store.writer() as writer:
        bare = models.Manifest(
            "run", 1, manifest.parents, manifest.dependencies
        )
        writer.write_manifest(bare)
        report = next(iter(book.run.reports), None)
        if report is not None:
            for sequence in range(1, report.sequence + 1):
                writer.write_report(
                    report
                    if sequence == report.sequence
                    else models.Report(
                        report.run_id,
                        report.parent_id,
                        report.task_id,
                        report.assignment_id,
                        report.revision,
                        sequence,
                        models.Progress.RUNNING,
                        models.Event.START,
                        report.updated_at,
                    )
                )
        if manifest.decisions:
            writer.write_manifest(manifest)


def _saved(store: storage.StateStore) -> models.Manifest:
    run = store.read_run("run")
    assert run is not None, "The saved file cannot be read"
    return run.manifest


@pytest.mark.parametrize("build", [_accept, _answer, _withdraw])
@pytest.mark.parametrize("fault", ["passing", "lasting", "killed"])
def test_a_fault_at_every_point_of_a_save(
    tmp_path: pathlib.Path,
    build: Callable[[], tuple[books.Book, Callable[[], models.Manifest]]],
    fault: str,
) -> None:
    """The run holds the old or the new state, and resending saves it once."""
    book, next_manifest = build()
    seeded = tmp_path / "seeded"
    _seed(seeded, book)
    old = _saved(storage.StateStore(seeded))
    new = next_manifest()
    assert old != new
    for point in range(1, 100):
        root = tmp_path / str(point)
        shutil.copytree(seeded, root)
        store = storage.StateStore(root)
        hit, claimed = (
            _killed(store, new, point)
            if fault == "killed"
            else _faulted(store, new, point, lasting=fault == "lasting")
        )
        assert _saved(store) in ((new,) if claimed else (old, new))
        with store.writer() as writer:
            assert writer.write_manifest(new) == new
            assert writer.write_manifest(new) == new
        assert _saved(store) == new
        names = {path.name for path in (root / "run").iterdir()}
        # A writer that could not remove its temporary file leaves it.
        assert names == {models.STATE_NAME} or fault != "passing"
        if not hit:
            assert point > 5, "No operation was failed"
            return
    pytest.fail("The save never ran out of operations")


def _faulted(
    store: storage.StateStore,
    new: models.Manifest,
    point: int,
    *,
    lasting: bool,
) -> tuple[bool, bool]:
    """Save with a fault at one point.

    Returns:
        Whether the point was reached, and whether the save was claimed.
    """
    claimed = True
    with store.writer() as writer:
        with _failing(point, _raise, lasting=lasting) as calls:
            try:
                writer.write_manifest(new)
            except OSError, models.InvalidRecordError:
                claimed = False
        if not lasting and not claimed:
            assert writer.write_manifest(new) == new
    return calls[0] >= point, claimed


def _killed(
    store: storage.StateStore, new: models.Manifest, point: int
) -> tuple[bool, bool]:
    """Kill a writer process at one point of the save.

    Returns:
        Whether the point was reached, and whether the save was claimed.
    """
    child = os.fork()
    if child == 0:
        status = 2
        try:
            with (
                store.writer() as writer,
                _failing(point, lambda: os._exit(1), lasting=False),
            ):
                writer.write_manifest(new)
            status = 0
        finally:
            os._exit(status)
    _, result = os.waitpid(child, 0)
    status = os.waitstatus_to_exitcode(result)
    assert status in (0, 1)
    return status == 1, status == 0

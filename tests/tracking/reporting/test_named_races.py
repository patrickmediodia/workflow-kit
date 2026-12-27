"""Two sessions that record one run at the same time."""

import concurrent.futures
import pathlib
import tempfile
import threading
from unittest import mock

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def _race(store: storage.StateStore, *commands: list[str]) -> list[int]:
    """Run commands so that each builds its update before any is sent.

    Returns:
        Their exit statuses.
    """
    publish = writer.publish
    built = threading.Barrier(len(commands), timeout=10)

    def together(
        destination: storage.StateStore, update: storage.Update
    ) -> dict[str, object]:
        built.wait()
        return publish(destination, update)

    with (
        mock.patch.object(writer, "publish", together),
        concurrent.futures.ThreadPoolExecutor() as executor,
    ):
        return list(
            executor.map(lambda args: named_support.run(store, *args), commands)
        )


_START = named_support.on("record start")
_HANDOFF = [
    *named_support.on("record handoff"),
    "--outcome=Needs decision",
    "--summary=Choose",
]


@pytest.mark.parametrize(
    ("setup", "commands"),
    [
        ([], [named_support.new("create"), named_support.new("create", "B")]),
        (
            [named_support.new("create")],
            [named_support.new("add", "A"), named_support.new("add", "B")],
        ),
        ([named_support.new("create")], [_START, _START]),
        (
            [named_support.new("create"), _START],
            [named_support.on("record progress"), _HANDOFF],
        ),
    ],
)
def test_one_wins_and_the_other_is_told(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    setup: list[list[str]],
    commands: list[list[str]],
) -> None:
    """The saved run holds what succeeded, and nothing that was refused."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        for args in setup:
            assert named_support.run(store, *args) == 0
        earlier = store.read_run("r")
        capsys.readouterr()
        assert sorted(_race(store, *commands)) == [0, 1]
    output = capsys.readouterr()
    assert "Save not confirmed" in output.err
    assert "record only what is still missing" in output.err
    (reason,) = [
        line.removeprefix("Save not confirmed: ")
        for line in output.err.splitlines()
        if line.startswith("Save not confirmed: ")
    ]
    assert f'"{reason}"' in output.err
    after = named_support.saved(store)
    (success,) = output.out.splitlines()
    saved_numbers = sum(report.sequence for report in after.reports)
    before_numbers = sum(r.sequence for r in earlier.reports) if earlier else 0
    before_revision = earlier.manifest.revision if earlier else 0
    changes = after.manifest.revision - before_revision
    assert changes + saved_numbers - before_numbers == 1
    for _, task in after.manifest.iter_tasks():
        assert task.title == f"Title {task.task_id}"
    assert "attempt 1" in success


def test_run_read_while_saved_is_never_unknown(
    tmp_path: pathlib.Path,
) -> None:
    """Reads during saves either work or say to run the command again."""
    store = named_support.state_store(tmp_path)
    stop = threading.Event()
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        assert named_support.run(store, *_START) == 0

        def read_until_stopped() -> list[str]:
            errors = []
            while not stop.is_set():
                try:
                    named.saved_run(store, "r")
                except models.InvalidRecordError as error:
                    errors.append(str(error))
            return errors

        with concurrent.futures.ThreadPoolExecutor() as executor:
            reads = executor.submit(read_until_stopped)
            for _ in range(100):
                args = named_support.on("record progress")
                assert named_support.run(store, *args) in (0, 1)
            stop.set()
            errors = reads.result(timeout=10)
    assert not [error for error in errors if "Unknown" in error]


def test_failed_read_of_a_saved_run(tmp_path: pathlib.Path) -> None:
    """One failed read is reported as a change, not as an unknown run."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
    with (
        mock.patch.object(store, "read_run", return_value=None),
        pytest.raises(models.InvalidRecordError, match="Run the command again"),
    ):
        named.saved_run(store, "r")

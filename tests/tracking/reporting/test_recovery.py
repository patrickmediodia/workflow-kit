"""What the writer refuses or cannot confirm, and recovery after a restart."""

from collections.abc import Iterator
import contextlib
import dataclasses
import json
import os
import pathlib
import socket
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def _assignment(task_id: str, revision: int = 1) -> models.Assignment:
    return models.Assignment(
        task_id, task_id, str(uuid.uuid4()), revision, "owner"
    )


def _manifest(run_id: str, *tasks: models.Assignment) -> models.Manifest:
    return models.Manifest(
        run_id, 1, (models.Parent("parent", "Parent", tasks),)
    )


def _revise(
    manifest: models.Manifest, *tasks: models.Assignment
) -> models.Manifest:
    return dataclasses.replace(
        manifest,
        revision=manifest.revision + 1,
        parents=(dataclasses.replace(manifest.parents[0], tasks=tasks),),
    )


def _refusal_fixture(
    store: storage.StateStore,
    reason: str,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[models.Manifest, models.Manifest]:
    """Save a run, and build a task list that the writer must refuse.

    Returns:
        The refused task list and a corrected one.
    """
    original = _assignment("task")
    manifest = _manifest("run", original)
    with store.writer() as owner:
        owner.write_manifest(manifest)
        if reason == "another run":
            rejected = _manifest("new-run", original)
            return rejected, _manifest("new-run", _assignment("task"))
        if reason == "retired":
            manifest = _revise(manifest, _assignment("task", revision=2))
            owner.write_manifest(manifest)
            rejected = _revise(
                manifest, dataclasses.replace(original, revision=3)
            )
            return rejected, _revise(manifest, _assignment("task", revision=3))
    added = _assignment("new-task")
    rejected = _revise(
        manifest, original, dataclasses.replace(added, title="x" * 4096)
    )
    monkeypatch.setattr(storage, "MAX_STATE_BYTES", 2048)
    return rejected, _revise(manifest, original, added)


@pytest.mark.parametrize("reason", ["size limit", "retired", "another run"])
def test_refused_manifest_can_be_corrected_after_restart(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    """A refusal is definitive, saves nothing and repeats after a restart."""
    store = storage.StateStore(tmp_path / "root")
    rejected, corrected = _refusal_fixture(store, reason, monkeypatch)
    prior = store.read_run(rejected.run_id)
    runs = store.list_runs()
    for _ in range(2):
        store = storage.StateStore(store.root)
        with (
            monitor_support.server(store),
            pytest.raises(models.RefusedError, match=reason),
        ):
            writer.publish(store, rejected)
        assert store.read_run(rejected.run_id) == prior
        assert store.list_runs() == runs
    with monitor_support.server(store):
        writer.publish(store, corrected)
    assert monitor_support.saved_manifest(store, corrected.run_id) == corrected


_PROGRESS = dataclasses.replace(
    fixtures.START,
    sequence=2,
    event=models.Event.PROGRESS,
    summary="x" * 1024,
)


def _publish_started_run(store: storage.StateStore) -> int:
    """Save a started task.

    Returns:
        A state size limit that leaves room for a short report only.
    """
    writer.publish(store, fixtures.MANIFEST)
    writer.publish(store, fixtures.START)
    return (store.root / "run1" / models.STATE_NAME).stat().st_size + 128


def test_report_without_room_is_refused_and_can_be_corrected(
    tmp_path: pathlib.Path,
) -> None:
    """A size refusal is definitive, so a smaller report takes its number."""
    store = storage.StateStore(tmp_path / "root")
    with monitor_support.server(store):
        limit = _publish_started_run(store)
    with mock.patch.object(storage, "MAX_STATE_BYTES", limit):
        for _ in range(2):
            restarted = storage.StateStore(store.root)
            with (
                monitor_support.server(restarted),
                pytest.raises(models.RefusedError, match="size limit"),
            ):
                writer.publish(restarted, _PROGRESS)
            assert (
                monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
                == fixtures.START
            )
        smaller = dataclasses.replace(_PROGRESS, summary="Progress made")
        with monitor_support.server(store):
            writer.publish(store, smaller)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == smaller
    )


def test_uncertain_report_is_never_refused_for_its_size(
    tmp_path: pathlib.Path,
) -> None:
    """Neither an I/O failure nor its failed retry may discard the report."""
    store = storage.StateStore(tmp_path / "root")
    with monitor_support.server(store):
        limit = _publish_started_run(store)
        with (
            mock.patch.object(
                storage,
                "_publish_json",
                side_effect=OSError("Record exceeds the size limit"),
            ),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            writer.publish(store, _PROGRESS)
        assert not isinstance(error.value, models.RefusedError)
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            writer.publish(store, _PROGRESS)
        assert not isinstance(error.value, models.RefusedError)
        writer.publish(store, _PROGRESS)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == _PROGRESS
    )


@pytest.mark.parametrize(
    "progress",
    [models.Progress.RUNNING, models.Progress.BLOCKED, models.Progress.DONE],
)
def test_initial_ordinary_progress_requires_lifecycle_event(
    tmp_path: pathlib.Path, progress: models.Progress
) -> None:
    """Ordinary progress cannot move a planned attempt at either boundary."""
    store = storage.StateStore(tmp_path / "root")
    report = dataclasses.replace(
        fixtures.START, event=models.Event.PROGRESS, progress=progress
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        with pytest.raises(
            models.InvalidRecordError, match="preserve current progress"
        ):
            owner.write_report(report)
    with monitor_support.server(store):
        with pytest.raises(
            models.InvalidRecordError, match="preserve current progress"
        ):
            writer.publish(store, report)
        assert (
            monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
            is None
        )
        writer.publish(store, fixtures.START)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == fixtures.START
    )


def test_blocked_progress_preserves_status_until_resume(
    tmp_path: pathlib.Path,
) -> None:
    """The writer refuses progress that clears a current blocker."""
    store = storage.StateStore(tmp_path / "root")
    blocked = dataclasses.replace(
        fixtures.START,
        sequence=2,
        event=models.Event.BLOCK,
        progress=models.Progress.BLOCKED,
        blockers=("Missing input",),
    )
    progress = dataclasses.replace(
        blocked, sequence=3, event=models.Event.PROGRESS
    )
    resumed = dataclasses.replace(
        fixtures.START, sequence=4, event=models.Event.RESUME
    )
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        writer.publish(store, fixtures.START)
        writer.publish(store, blocked)
        for wrong in (
            dataclasses.replace(progress, progress=models.Progress.RUNNING),
            dataclasses.replace(progress, blockers=()),
        ):
            with pytest.raises(
                models.InvalidRecordError, match="must preserve"
            ):
                writer.publish(store, wrong)
            assert (
                monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
                == blocked
            )
        writer.publish(store, progress)
        writer.publish(store, progress)
        assert (
            monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
            == progress
        )
        writer.publish(store, resumed)
    assert (
        monitor_support.saved_report(store, "run1", fixtures.ATTEMPT1)
        == resumed
    )


@contextlib.contextmanager
def _failing_sync_of(directory: os.stat_result) -> Iterator[None]:
    """Fail each sync of one directory."""
    real_fsync = os.fsync

    def fail(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (directory.st_dev, directory.st_ino):
            raise OSError("folder sync interrupted")
        real_fsync(fd)

    with mock.patch.object(os, "fsync", fail):
        yield


@pytest.mark.parametrize("folder", [".", "run1"], ids=["root", "run"])
def test_manifest_replay_after_restart_needs_the_syncs(
    tmp_path: pathlib.Path, folder: str
) -> None:
    """A new writer confirms a new run's list only after syncing it."""
    store = storage.StateStore(tmp_path / "root")
    with (
        monitor_support.server(store),
        support.lost_acknowledgment(),
        pytest.raises(TimeoutError),
    ):
        writer.publish(store, fixtures.MANIFEST)
    restarted = storage.StateStore(store.root)
    with monitor_support.server(restarted):
        with (
            _failing_sync_of((store.root / folder).stat()),
            pytest.raises(
                models.InvalidRecordError, match="folder sync interrupted"
            ),
        ):
            writer.publish(restarted, fixtures.MANIFEST)
        writer.publish(restarted, fixtures.MANIFEST)
    assert monitor_support.saved_manifest(store, "run1") == fixtures.MANIFEST


def test_replaced_manifest_replay_needs_the_run_sync(
    tmp_path: pathlib.Path,
) -> None:
    """A new writer confirms a replaced task list only after syncing it."""
    store = storage.StateStore(tmp_path / "root")
    newer = dataclasses.replace(fixtures.MANIFEST, revision=2)
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        run = (store.root / "run1").stat()
        with _failing_sync_of(run), pytest.raises(models.InvalidRecordError):
            writer.publish(store, newer)
    assert monitor_support.saved_manifest(store, "run1") == newer
    restarted = storage.StateStore(store.root)
    with monitor_support.server(restarted):
        with _failing_sync_of(run), pytest.raises(models.InvalidRecordError):
            writer.publish(restarted, newer)
        writer.publish(restarted, newer)
    assert monitor_support.saved_manifest(store, "run1") == newer


@contextlib.contextmanager
def _answering(answer: bytes) -> Iterator[None]:
    """Let the writer send these bytes instead of its answer."""
    send = writer._send

    def replace_answer(
        connection: socket.socket,
        payload: dict[str, object],
        deadline: float,
    ) -> None:
        if "command" in payload:
            send(connection, payload, deadline)
        else:
            connection.sendall(answer)

    with mock.patch.object(writer, "_send", replace_answer):
        yield


@pytest.mark.parametrize(
    "answer",
    [b"", writer._FRAME_HEADER.pack(16) + b"{"],
    ids=["empty", "cut"],
)
def test_incomplete_answer_is_not_a_confirmation(
    tmp_path: pathlib.Path, answer: bytes
) -> None:
    """A writer that closes before a whole answer leaves the save unknown."""
    store = storage.StateStore(tmp_path / "root")
    with (
        monitor_support.server(store),
        _answering(answer),
        pytest.raises(ConnectionError, match="Incomplete writer frame"),
    ):
        writer.publish(store, fixtures.MANIFEST)


def test_confirmation_of_another_record_is_not_accepted(
    tmp_path: pathlib.Path,
) -> None:
    """The writer must confirm exactly what was sent."""
    other = dataclasses.replace(fixtures.MANIFEST, revision=2)
    raw = json.dumps({"record": records.manifest_data(other)}).encode()
    store = storage.StateStore(tmp_path / "root")
    with (
        monitor_support.server(store),
        _answering(writer._FRAME_HEADER.pack(len(raw)) + raw),
        pytest.raises(models.InvalidRecordError, match="does not match"),
    ):
        writer.publish(store, fixtures.MANIFEST)

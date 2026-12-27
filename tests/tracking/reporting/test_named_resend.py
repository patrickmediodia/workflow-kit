"""Updates that a command cannot confirm, and sending them again."""

from collections.abc import Callable, Iterator, Sequence
import contextlib
import errno
import json
import os
import pathlib
import stat
import subprocess
import tempfile
import threading
from unittest import mock

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


@pytest.fixture(autouse=True)
def kept_folder(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    """Keep the files of this test in its own folder.

    Returns:
        The folder.
    """
    folder = tmp_path / "kept files"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


@contextlib.contextmanager
def _failing_replace(*, after: bool) -> Iterator[None]:
    """Fail the replacement of the saved run, before or after it happens."""
    replace = os.replace

    def fail(src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int) -> None:
        if after or dst != models.STATE_NAME:
            replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == models.STATE_NAME:
            raise OSError("injected")

    with mock.patch.object(os, "replace", fail):
        yield


@contextlib.contextmanager
def _failing_write() -> Iterator[None]:
    """Fail as a full disk does, while the run's new image is written."""
    fsync = os.fsync

    def fail(fd: int) -> None:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(errno.ENOSPC, "No space left on device")
        fsync(fd)

    with mock.patch.object(os, "fsync", fail):
        yield


@contextlib.contextmanager
def _failing_folder_sync() -> Iterator[None]:
    """Fail the sync of a folder, after the file in it was replaced."""
    fsync, replace = os.fsync, os.replace
    replaced = threading.Event()

    def note(src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        replaced.set()

    def fail(fd: int) -> None:
        if replaced.is_set() and stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError(errno.EIO, "Input/output error")
        fsync(fd)

    with (
        mock.patch.object(os, "replace", note),
        mock.patch.object(os, "fsync", fail),
    ):
        yield


_FAULTS = (
    (support.lost_acknowledgment, True),
    (_failing_write, False),
    (lambda: _failing_replace(after=False), False),
    (lambda: _failing_replace(after=True), True),
)
_START = named_support.on("record start")
_UPDATES = (
    _START,
    named_support.new("add", "T-2"),
)


@pytest.mark.parametrize(("fault", "on_disk"), _FAULTS)
@pytest.mark.parametrize("args", _UPDATES)
def test_kept_update_is_saved_once(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    fault: Callable[[], contextlib.AbstractContextManager[None]],
    on_disk: bool,
    args: list[str],
) -> None:
    """The printed command saves or confirms it, without a restart."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        before = named_support.saved(store)
        with fault():
            assert named_support.run(store, *args) == 1
        assert (named_support.saved(store) != before) is on_disk
        error = capsys.readouterr().err
        assert f"\nRun folder: {store.root / 'r'}\n" in error
        line = named_support.printed_command(error)
        result = named_support.paste(line)
        assert result.returncode == 0, result.stderr
        assert result.stdout.endswith("You may delete the file.\n")
        assert '"Title T-' in result.stdout
        assert "(implementer), attempt 1" in result.stdout
        after = named_support.saved(store)
        assert named_support.paste(line).returncode == 0
    assert named_support.saved(store) == after
    manifest_revision = after.manifest.revision
    reports = [report.sequence for report in after.reports]
    assert (manifest_revision, reports) in [(1, [1]), (2, [])]


def test_stopped_writer_keeps_a_private_exact_update(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    kept_folder: pathlib.Path,
) -> None:
    """The kept file is private, and a later save makes it refused."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
    assert named_support.run(store, *named_support.on("record start")) == 1
    error = capsys.readouterr().err
    assert "start it and leave it running:" in error
    (kept,) = kept_folder.iterdir()
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    line = named_support.printed_command(error)
    assert f"--root '{store.root}' resend '{kept}'" in line
    with monitor_support.server(store):
        assert named_support.paste(line).returncode == 0
        (report,) = named_support.saved(store).reports
        assert report.event is models.Event.START
        args = named_support.on("record progress")
        assert named_support.run(store, *args) == 0
        refused = named_support.paste(line)
    assert refused.returncode == 1
    assert "Refused for good: Report sequence mismatch" in refused.stderr
    check = refused.stderr.index("record only what is still missing and true")
    assert check < refused.stderr.index("Then delete its file.")
    # A refused resend keeps no second copy.
    assert " resend " not in refused.stderr
    assert named_support.saved(store).reports[0].sequence == 2
    assert list(kept_folder.iterdir()) == [kept]


def test_confirmation_that_the_saved_run_does_not_show(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    kept_folder: pathlib.Path,
) -> None:
    """A writer's confirmation alone is not success."""
    store = named_support.state_store(tmp_path)
    with mock.patch.object(writer, "publish"):
        assert named_support.run(store, *named_support.new("create")) == 1
    output = capsys.readouterr()
    assert "the saved run does not show it" in output.err
    assert not output.out
    assert len(list(kept_folder.iterdir())) == 1


def test_file_that_cannot_be_written(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The command says so instead of printing resend."""
    store = named_support.state_store(tmp_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "missing"))
    assert named_support.run(store, *named_support.new("create")) == 1
    error = capsys.readouterr().err
    assert "The update could not be kept" in error
    assert "show --run r" in error
    assert " resend " not in error


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.pop("details"),
        lambda data: data.update(summary="a\tb"),
        lambda data: data.update(extra=1),
        lambda data: data.pop("last"),
        lambda data: data.update(last="1"),
    ],
)
def test_resend_refuses_a_changed_file(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    kept_folder: pathlib.Path,
    change: Callable[[dict[str, object]], object],
) -> None:
    """A file that parsing would change, or refuse, is not sent."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        with mock.patch.object(os, "replace", side_effect=OSError("injected")):
            args = named_support.on("record start")
            assert named_support.run(store, *args) == 1
        (kept,) = kept_folder.iterdir()
        data = json.loads(kept.read_text())
        change(data)
        kept.write_text(json.dumps(data))
        capsys.readouterr()
        assert named_support.run(store, "resend", str(kept)) == 1
    error = capsys.readouterr().err
    assert error.startswith("Nothing was sent: ")
    assert "Give the file that an unconfirmed save kept, unchanged." in error
    assert not named_support.saved(store).reports


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (r'{"\u001b\nfield":0,"\u001b\nfield":1}', "Malformed JSON record"),
        ('{"last": null}{"last": null}', "Malformed JSON record"),
    ],
    ids=("duplicate fields", "two objects"),
)
def test_resend_refuses_malformed_json(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    text: str,
    message: str,
) -> None:
    """Nothing is sent, and the file's control characters are not printed."""
    store = named_support.state_store(tmp_path)
    kept = tmp_path / "update.json"
    kept.write_text(text)
    assert named_support.run(store, "resend", str(kept)) == 1
    error = capsys.readouterr().err
    assert error.startswith(f"Nothing was sent: {message}")
    assert "\x1b" not in error
    assert not store.root.exists()


def _paused_commit(
    reached: threading.Event, release: threading.Event
) -> Callable[
    [storage.StateWriter, Sequence[storage.Update]],
    tuple[storage.CommitResult, ...],
]:
    commit = storage.StateWriter.commit_batch

    def paused(
        owner: storage.StateWriter, updates: Sequence[storage.Update]
    ) -> tuple[storage.CommitResult, ...]:
        reached.set()
        assert release.wait(10)
        return commit(owner, updates)

    return paused


@contextlib.contextmanager
def _release_on_publish(release: threading.Event) -> Iterator[None]:
    """Let the paused save go on when the next update is sent."""
    publish = writer.publish

    def release_first(
        destination: storage.StateStore, update: storage.Update
    ) -> None:
        release.set()
        publish(destination, update)

    with mock.patch.object(writer, "publish", release_first):
        yield


def test_killed_command_leaves_the_update_to_show(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An update that was sent is saved, and a rerun is refused."""
    store = named_support.state_store(tmp_path)
    reached, release = threading.Event(), threading.Event()
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        paused = _paused_commit(reached, release)
        with mock.patch.object(storage.StateWriter, "commit_batch", paused):
            args = named_support.on("record start")
            with subprocess.Popen(support.command(store.root, *args)) as child:
                assert reached.wait(10)
                child.kill()
                child.wait(timeout=10)
            capsys.readouterr()
            # The save ends only after show has read the run once.
            with _release_on_publish(release):
                show = named_support.on("show")
                assert named_support.run(store, *show) == 0
            assert "running, update 1" in capsys.readouterr().out
        assert named_support.run(store, *args) == 1
    assert "it is running and takes" in capsys.readouterr().err


_BLOCKED = [
    *named_support.on("record handoff"),
    "--outcome=Blocked",
    "--summary=Stuck",
    "--blocker=No access",
]
_COMPLETED = [
    *named_support.on("record handoff"),
    "--outcome=Completed",
    "--summary=Done",
    "--evidence=Tests pass",
]
_LATE_RETRIES: tuple[tuple[list[list[str]], list[str], list[str]], ...] = (
    ([_START, _BLOCKED], named_support.on("retry"), _COMPLETED),
    ([], [*named_support.on("retry"), "--owner=reviewer"], _START),
)


def _unsent(
    store: storage.StateStore,
    capsys: pytest.CaptureFixture[str],
    setup: Sequence[list[str]],
    args: list[str],
) -> str:
    """Build an update while the writer is stopped.

    Returns:
        The printed command that sends it again.
    """
    with monitor_support.server(store):
        for earlier in (named_support.new("create"), *setup):
            assert named_support.run(store, *earlier) == 0
    assert named_support.run(store, *args) == 1
    return named_support.printed_command(capsys.readouterr().err)


@pytest.mark.parametrize(("setup", "retry", "result"), _LATE_RETRIES)
def test_retry_does_not_drop_a_later_result(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    setup: list[list[str]],
    retry: list[str],
    result: list[str],
) -> None:
    """A retry is refused once the attempt that it replaces has moved on."""
    store = named_support.state_store(tmp_path)
    line = _unsent(store, capsys, setup, retry)
    with monitor_support.server(store):
        assert named_support.run(store, *result) == 0
        before = named_support.saved(store)
        refused = named_support.paste(line)
    assert refused.returncode == 1
    assert "Refused for good: a result was saved after" in refused.stderr
    assert "Then delete its file." in refused.stderr
    assert f"--root '{store.root}' show --run r" in refused.stderr
    assert named_support.saved(store) == before


@pytest.mark.parametrize(("setup", "retry", "result"), _LATE_RETRIES)
def test_saved_retry_is_confirmed_again(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    setup: list[list[str]],
    retry: list[str],
    result: list[str],
) -> None:
    """A retry that was saved is confirmed, before and after new work."""
    del result
    store = named_support.state_store(tmp_path)
    line = _unsent(store, capsys, setup, retry)
    with monitor_support.server(store):
        assert named_support.paste(line).returncode == 0
        assert named_support.paste(line).returncode == 0
        assert named_support.run(store, *_START) == 0
        again = named_support.paste(line)
    assert again.returncode == 0, again.stderr
    assert "attempt 2" in again.stdout


@pytest.mark.parametrize("saved_first", [True, False])
@pytest.mark.parametrize(
    ("setup", "retry"), [case[:2] for case in _LATE_RETRIES]
)
def test_retry_behind_the_task_list_gives_that_reason(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    setup: list[list[str]],
    retry: list[str],
    saved_first: bool,
) -> None:
    """A retry that is older than the saved list blames no saved result."""
    store = named_support.state_store(tmp_path)
    line = _unsent(store, capsys, setup, retry)
    with monitor_support.server(store):
        if saved_first:
            assert named_support.paste(line).returncode == 0
        for args in (
            named_support.new("add", "T-2"),
            named_support.new("add", "T-3"),
            named_support.on("record start", "T-2"),
        ):
            assert named_support.run(store, *args) == 0
        before = named_support.saved(store)
        refused = named_support.paste(line)
    assert refused.returncode == 1
    assert "Manifest revision must increase" in refused.stderr
    assert "a result was saved" not in refused.stderr
    assert named_support.saved(store) == before


@pytest.mark.parametrize(("setup", "retry", "result"), _LATE_RETRIES)
def test_retry_after_a_failed_replace(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    setup: list[list[str]],
    retry: list[str],
    result: list[str],
) -> None:
    """The kept retry is saved without a writer restart."""
    del result
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        for earlier in (named_support.new("create"), *setup):
            assert named_support.run(store, *earlier) == 0
        with _failing_replace(after=False):
            assert named_support.run(store, *retry) == 1
        line = named_support.printed_command(capsys.readouterr().err)
        result_of_resend = named_support.paste(line)
    assert result_of_resend.returncode == 0, result_of_resend.stderr
    assert named_support.saved(store).manifest.revision == 2


@pytest.mark.parametrize("args", [_START, named_support.new("create", "B")])
def test_steps_with_a_stopped_writer(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
) -> None:
    """The file is kept until the writer runs, then the update is saved."""
    store = named_support.state_store(tmp_path)
    creates = "create" in args
    if not creates:
        with monitor_support.server(store):
            assert named_support.run(store, *named_support.new("create")) == 0
    assert named_support.run(store, *args) == 1
    error = capsys.readouterr().err
    assert f"--root '{store.root}' serve" in error
    assert named_support.follow(error) == "show failed"
    with monitor_support.server(store):
        assert named_support.follow(error) == "confirmed"
        after = named_support.saved(store)
    assert after.manifest.revision == 1
    assert len(after.reports) == (0 if creates else 1)


@pytest.mark.parametrize(
    ("fault", "during"),
    [
        (support.lost_acknowledgment, "confirmed"),
        (lambda: _failing_replace(after=False), "show failed"),
        (_failing_folder_sync, "show failed"),
        (_failing_write, "open"),
    ],
)
def test_steps_keep_the_file_while_the_fault_lasts(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    fault: Callable[[], contextlib.AbstractContextManager[None]],
    during: str,
) -> None:
    """The steps never give up an update that can still be saved."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        with fault():
            assert named_support.run(store, *_START) == 1
            error = capsys.readouterr().err
            assert named_support.follow(error) == during
        assert named_support.follow(error) == "confirmed"
        (report,) = named_support.saved(store).reports
    assert report.sequence == 1


def test_steps_on_a_full_disk_without_a_run(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unknown run does not end the steps or lose the first task."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        with _failing_write():
            assert named_support.run(store, *named_support.new("create")) == 1
            error = capsys.readouterr().err
            assert named_support.follow(error) == "open"
        assert named_support.follow(error) == "confirmed"
        assert named_support.saved(store).manifest.revision == 1


def test_steps_behind_another_uncertain_update(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """It is saved after the other session sends its own update again."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        assert named_support.run(store, *named_support.new("add", "T-2")) == 0
        with _failing_replace(after=False):
            assert named_support.run(store, *_START) == 1
        first = capsys.readouterr().err
        other = named_support.on("record start", "T-2")
        assert named_support.run(store, *other) == 1
        second = capsys.readouterr().err
        assert named_support.follow(second) == "show failed"
        assert named_support.follow(first) == "confirmed"
        assert named_support.follow(second) == "confirmed"
        assert len(named_support.saved(store).reports) == 2


@pytest.mark.parametrize(
    "later",
    [
        [named_support.on("record progress")],
        [_BLOCKED, named_support.on("retry")],
    ],
)
def test_steps_end_for_an_update_that_is_behind(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    later: list[list[str]],
) -> None:
    """A newer report or attempt ends the steps and stays as saved."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        assert named_support.run(store, *_START) == 0
    assert named_support.run(store, *named_support.on("record progress")) == 1
    error = capsys.readouterr().err
    with monitor_support.server(store):
        for args in later:
            assert named_support.run(store, *args) == 0
        before = named_support.saved(store)
        assert named_support.follow(error) == "refused"
        assert named_support.saved(store) == before


def test_steps_end_for_a_run_without_room(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A report that does not fit is refused, not repeated for ever."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        before = named_support.saved(store)
        image = store.root / "r" / models.STATE_NAME
        monkeypatch.setattr(storage, "MAX_STATE_BYTES", image.stat().st_size)
        assert named_support.run(store, *_START) == 1
        error = capsys.readouterr().err
        assert "Refused for good: Record exceeds the size limit" in error
        assert " resend " not in error
        assert named_support.saved(store) == before


def test_suggested_commands_name_the_state_folder(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The show and serve lines can be pasted as they are."""
    store = named_support.state_store(tmp_path)
    line = _unsent(store, capsys, (), _START)
    assert named_support.run(store, *named_support.on("show")) == 1
    assert f"--root '{store.root}' serve" in capsys.readouterr().err
    with monitor_support.server(store):
        assert named_support.paste(line).returncode == 0
        args = named_support.on("record progress")
        assert named_support.run(store, *args) == 0
        refused = named_support.paste(line).stderr
        shown = named_support.paste(named_support.printed_show(refused))
    assert shown.returncode == 0, shown.stderr
    assert "running, update 2" in shown.stdout


@pytest.mark.parametrize("args", [_START, named_support.new("add", "T-2")])
def test_damaged_state_of_another_run_keeps_the_update(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
) -> None:
    """A new task waits for the repair, and then it is saved."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        for run_id in ("r", "other"):
            create = named_support.new("create", run_id=run_id)
            assert named_support.run(store, *create) == 0
        image = store.root / "other" / models.STATE_NAME
        whole = image.read_bytes()
        image.write_bytes(b"{}")
        status = named_support.run(store, *args)
        # A report allocates no attempt ID, so it reads no other run.
        assert status == (0 if args is _START else 1)
        if args is _START:
            return
        error = capsys.readouterr().err
        assert "Cannot check run other: Missing or invalid run state" in error
        assert named_support.follow(error) == "open"
        image.write_bytes(whole)
        assert named_support.follow(error) == "confirmed"
    assert named_support.saved(store).manifest.revision == 2


def test_refused_update_keeps_no_file(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    kept_folder: pathlib.Path,
) -> None:
    """A run without room says to record only what is missing."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        before = named_support.saved(store)
        image = store.root / "r" / models.STATE_NAME
        monkeypatch.setattr(storage, "MAX_STATE_BYTES", image.stat().st_size)
        create = named_support.new("create", run_id="other")
        title = f"--title={'x' * 1000}"
        assert named_support.run(store, *create, title) == 1
    error = capsys.readouterr().err
    assert "Refused for good: Record exceeds the size limit: " in error
    assert f" bytes, limit {storage.MAX_STATE_BYTES}\n" in error
    assert "Do not send it again." in error
    assert "delete its file" not in error
    assert f"--root '{store.root}' show --run other" in error
    assert not list(kept_folder.iterdir())
    assert named_support.saved(store) == before
    assert store.list_runs() == ("r",)

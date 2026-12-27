"""Updates that a command cannot confirm, and sending them again."""

from collections.abc import Callable, Iterator, Sequence
import contextlib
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


def _paste(line: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        line,
        shell=True,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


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
    """Fail while the new image of the run is being written."""
    fsync = os.fsync

    def fail(fd: int) -> None:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("injected")
        fsync(fd)

    with mock.patch.object(os, "fsync", fail):
        yield


_FAULTS = (
    (support.lost_acknowledgment, True),
    (_failing_write, False),
    (lambda: _failing_replace(after=False), False),
    (lambda: _failing_replace(after=True), True),
)
_UPDATES = (
    named_support.on("record start"),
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
        line = named_support.printed_command(capsys.readouterr().err)
        result = _paste(line)
        assert result.returncode == 0, result.stderr
        assert '"Title T-' in result.stdout
        assert "(implementer), attempt 1" in result.stdout
        after = named_support.saved(store)
        assert _paste(line).returncode == 0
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
    assert "Start the writer if it is stopped" in error
    (kept,) = kept_folder.iterdir()
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    line = named_support.printed_command(error)
    assert f"--root '{store.root}' resend '{kept}'" in line
    with monitor_support.server(store):
        assert _paste(line).returncode == 0
        (report,) = named_support.saved(store).reports
        assert report.event is models.Event.START
        args = named_support.on("record progress")
        assert named_support.run(store, *args) == 0
        refused = _paste(line)
    assert refused.returncode == 1
    assert "Report sequence mismatch" in refused.stderr
    assert "run show --run r and record only what is still" in refused.stderr
    # A refused resend keeps no second copy, so it names the same file.
    assert named_support.printed_command(refused.stderr) == line
    assert named_support.saved(store).reports[0].sequence == 2
    assert list(kept_folder.iterdir()) == [kept]


def test_confirmation_that_the_saved_run_does_not_show(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    kept_folder: pathlib.Path,
) -> None:
    """A writer's confirmation alone is not success."""
    store = named_support.state_store(tmp_path)
    with mock.patch.object(writer, "publish", return_value={}):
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
    assert "run show --run r" in error
    assert " resend " not in error


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.pop("details"),
        lambda data: data.update(summary="a\tb"),
        lambda data: data.update(extra=1),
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
    ) -> dict[str, object]:
        release.set()
        return publish(destination, update)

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

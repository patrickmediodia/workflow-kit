"""What the commands that take names refuse, and what they then say."""

import json
import pathlib

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_BLOCK = ("record block", "--blocker=key")
_DONE = (
    "record handoff",
    "--outcome=Completed",
    "--summary=Done",
    "--evidence=log",
)
_REACH = {
    models.Progress.PLANNED: (),
    models.Progress.RUNNING: (("record start",),),
    models.Progress.BLOCKED: (("record start",), _BLOCK),
    models.Progress.DONE: (("record start",), _DONE),
}
_REFUSED = {
    models.Progress.PLANNED: (
        "progress",
        "block",
        "resume",
        "handoff",
        "early-exit",
    ),
    models.Progress.RUNNING: ("start", "resume"),
    models.Progress.BLOCKED: ("start",),
    models.Progress.DONE: tuple(models.Event),
}


def _record(store: storage.StateStore, *steps: tuple[str, ...]) -> None:
    for command, *options in steps:
        args = [*named_support.on(command), *options]
        assert named_support.run(store, *args) == 0


@pytest.mark.parametrize("progress", _REACH)
def test_event_that_progress_does_not_allow(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    progress: models.Progress,
) -> None:
    """The refusal names the progress and saves nothing."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, *_REACH[progress])
        before = named_support.saved(store)
        for event in _REFUSED[progress]:
            args = named_support.on(f"record {event}")
            assert named_support.run(store, *args) == 1, event
            error = capsys.readouterr().err
            assert f"Cannot record {event} for r / T-1" in error
            assert f"it is {progress} and takes " in error
    assert named_support.saved(store) == before


@pytest.mark.parametrize(
    "steps",
    [
        (("record start",),),
        (("record start",), ("record progress",)),
        (("record start",), _BLOCK),
        (("record start",), _BLOCK, ("record resume",)),
    ],
)
def test_retry_of_an_attempt_that_has_not_ended(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    steps: tuple[tuple[str, ...], ...],
) -> None:
    """A running or blocked attempt keeps its ID, even for a new owner."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, *steps)
        before = named_support.saved(store)
        args = named_support.on("retry")
        assert named_support.run(store, *args, "--owner=other") == 1
    assert "handoff or early-exit first" in capsys.readouterr().err
    assert named_support.saved(store) == before


_PARENT = ("--parent=d", "--title=T", "--owner=o")

_WRONG = (
    (["show", "--run=rr"], "Unknown run 'rr'. Known: r. To start a new run"),
    (named_support.on("record start", run_id="rr"), "use create."),
    (
        named_support.on("record start", "T-9"),
        "Known: T-1. To add it, use add.",
    ),
    (named_support.on("show", "T-9"), "Unknown task 'T-9' in run r."),
    (named_support.on("retry", "T-9"), "To add it, use add."),
    (named_support.new("create", "T-2"), "Run r exists. Use add."),
    (
        named_support.new("add"),
        '"Title T-1" (implementer), attempt 1. Run show, or use another name.',
    ),
    (
        [*named_support.on("add", "T-2"), *_PARENT[1:], "--parent=x"],
        "Known: d. For a new parent, also give --parent-title.",
    ),
    (
        [*named_support.on("add", "T-2"), *_PARENT, "--parent-title=Other"],
        'Parent d is titled "Deliverable". Leave out --parent-title',
    ),
    (
        [*named_support.on("add", "T-2"), *_PARENT, "--title=\x1b[2J"],
        "Title must be nonblank and safe to display",
    ),
    (named_support.on("record handoff"), "takes start"),
    (
        named_support.on("retry"),
        "Before a task starts, retry only changes its --owner or --kind.",
    ),
)


@pytest.mark.parametrize(("args", "message"), _WRONG)
def test_wrong_name_or_value(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    message: str,
) -> None:
    """Only create starts a run, and each refusal says what to do."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        before = named_support.saved(store)
        capsys.readouterr()
        assert named_support.run(store, *args) == 1
    output = capsys.readouterr()
    assert message in output.err
    assert "\x1b" not in output.err
    assert not output.out
    assert named_support.saved(store) == before
    assert store.list_runs() == ("r",)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ((), "Give --outcome for a handoff"),
        (("--outcome=Completed",), "Handoff requires a meaningful summary"),
        (("--outcome=Completed", "--summary=s"), "requires evidence"),
        (("--outcome=Blocked", "--summary=s"), "requires blockers"),
    ],
)
def test_incomplete_handoff(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
    message: str,
) -> None:
    """A handoff without what it needs is not saved, nor is a stray outcome."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, ("record start",))
        before = named_support.saved(store)
        args = named_support.on("record handoff")
        assert named_support.run(store, *args, *options) == 1
        assert message in capsys.readouterr().err
        args = named_support.on("record progress")
        assert named_support.run(store, *args, "--outcome=Completed") == 1
        assert "Leave out --outcome" in capsys.readouterr().err
    assert named_support.saved(store) == before


# Each character below takes six bytes in the saved form.
@pytest.mark.parametrize(
    "option",
    [
        "--summary=" + "x" * models.MAX_REPORT_BYTES,
        "--summary=" + "\u754c" * (models.MAX_REPORT_BYTES // 6),
        "--evidence=" + "\U0001f600" * (models.MAX_REPORT_BYTES // 6),
    ],
    ids=("ascii", "escaped summary", "escaped evidence"),
)
def test_event_too_large_to_save(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    option: str,
) -> None:
    """It is refused before sending, and a smaller one takes its place."""
    store = named_support.state_store(tmp_path)
    args = named_support.on("record progress")
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, ("record start",))
        before = named_support.saved(store)
        assert named_support.run(store, *args, option) == 1
        error = capsys.readouterr().err
        assert error.startswith("Not saved: Record exceeds the size limit: ")
        assert "bytes, limit 65536. Shorten its text." in error
        assert "Save not confirmed" not in error
        assert named_support.saved(store) == before
        assert named_support.run(store, *args, option[:5000]) == 0
    (report,) = named_support.saved(store).reports
    assert report.sequence == 2


@pytest.mark.parametrize(
    "args",
    [
        named_support.on("record start", "bad\x1bname"),
        named_support.on("record start", run_id="../r"),
        named_support.on("record accept"),
        ["show", "--ru=r"],
        named_support.on("retry")[:-2],
    ],
)
def test_wrong_options(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
) -> None:
    """Invalid, abbreviated or missing options exit with status 2."""
    store = named_support.state_store(tmp_path)
    with pytest.raises(SystemExit) as stopped:
        named_support.run(store, *args)
    assert stopped.value.code == 2
    assert "\x1b" not in capsys.readouterr().err
    assert not store.root.exists()


def test_writer_that_never_ran(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing state folder is not reported as an unknown run."""
    store = named_support.state_store(tmp_path)
    assert named_support.run(store, *named_support.on("record start")) == 1
    error = capsys.readouterr().err
    assert "Cannot read run r" in error
    assert "Check --root, and that the writer runs" in error
    assert "Unknown" not in error


def test_show_needs_the_writer(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Saved tasks are not printed when the writer does not confirm them."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
    capsys.readouterr()
    assert named_support.run(store, "show", "--run=r") == 1
    output = capsys.readouterr()
    assert "Start it if it is stopped:" in output.err
    assert f"--root '{store.root}' serve" in output.err
    assert "resend any kept update of this run" in output.err
    assert not output.out


def test_folder_that_others_can_read_is_named(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The message says which folder to repair, and how."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
    (store.root / "r").chmod(0o755)
    assert named_support.run(store, *named_support.on("record start")) == 1
    error = capsys.readouterr().err
    assert f"Cannot read run r in {store.root}: " in error
    assert "State folder r must be yours, with mode 0700" in error


@pytest.mark.parametrize("damage", ["missing", "sequence", "digest", "report"])
def test_incomplete_saved_state_is_not_shown(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], damage: str
) -> None:
    """A run without its complete committed receipts gets no credit."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, ("record start",), _DONE)
        image = store.root / "r" / models.STATE_NAME
        if damage == "missing":
            image.unlink()
        else:
            data = json.loads(image.read_text())
            (entry,) = data["reports"].values()
            del entry[damage]
            image.write_text(json.dumps(data))
        capsys.readouterr()
        assert named_support.run(store, *named_support.on("show")) == 1
    output = capsys.readouterr()
    assert "Cannot read run r" in output.err
    assert not output.out


_CORRECTIONS = {
    "block": ((("record start",), _BLOCK), (("record resume",),)),
    "start": (
        (("record start",),),
        (("record early-exit",), ("retry",)),
    ),
    "handoff": (
        (("record start",), _DONE),
        (("retry",), ("record start",)),
    ),
    "owner of a planned task": (
        (("retry", "--owner=reviewer"),),
        (("retry", "--owner=implementer"),),
    ),
    "owner of a finished task": (
        (("record start",), _DONE, ("retry", "--owner=reviewer")),
        (("retry", "--owner=implementer"), ("record start",), _DONE),
    ),
}


@pytest.mark.parametrize(
    ("wrong", "progress"),
    [
        ("block", models.Progress.RUNNING),
        ("start", models.Progress.PLANNED),
        ("handoff", models.Progress.RUNNING),
        ("owner of a planned task", models.Progress.PLANNED),
        ("owner of a finished task", models.Progress.DONE),
    ],
)
def test_wrong_event_can_be_corrected(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    wrong: str,
    progress: models.Progress,
) -> None:
    """The documented correction brings the task back."""
    store = named_support.state_store(tmp_path)
    mistake, correction = _CORRECTIONS[wrong]
    with monitor_support.server(store):
        assert named_support.run(store, *named_support.new("create")) == 0
        _record(store, *mistake, *correction)
        capsys.readouterr()
        assert named_support.run(store, *named_support.on("show")) == 0
    line = capsys.readouterr().out.partition("\n")[0]
    assert "(implementer), attempt " in line
    assert f", {progress}" in line

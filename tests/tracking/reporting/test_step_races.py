"""Two processes that change one run at the same moment."""

from collections.abc import Callable
import pathlib
import subprocess
import sys
import time

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import records

# Holds a command after it has read the run and built its update.
_HELD = """
import pathlib, sys, time
from workflow_kit.tracking.reporting import cli, writer
held, go = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
publish = writer.publish

def hold(store, update):
    held.touch()
    while not go.exists():
        time.sleep(0.01)
    publish(store, update)

writer.publish = hold
sys.exit(cli.main(sys.argv[3:]))
"""
_COMPLETED = ["--outcome=Completed", "--summary=Done", "--evidence=check"]
_ACCEPT = [
    *named_support.on("accept", "build"),
    "--covers=c",
    "--update=2",
]
_ANSWER = [
    *named_support.on("answer", "approve"),
    "approved",
    "--by=human",
    "--record=r",
]
_REQUEST = [
    *named_support.on("request", "approve"),
    "--covers=c",
    "--record=r",
]


def _later_report(store: storage.StateStore) -> None:
    """Send another report for the done task, which no command does."""
    report = named.find(named_support.saved(store), "build").report
    assert report is not None
    writer.publish(
        store,
        records.parse_report(
            records.report_data(report) | {"sequence": report.sequence + 1}
        ),
    )


def _set_up(store: storage.StateStore, *, asked: bool, accepted: bool) -> None:
    commands = [
        named_support.new("create", "build"),
        [
            *named_support.new("add", "approve"),
            "--kind=approval",
            "--depends-on=build",
        ],
        named_support.on("record start", "build"),
        [*named_support.on("record handoff", "build"), *_COMPLETED],
    ]
    if accepted:
        commands.append(_ACCEPT)
    if asked:
        commands.append(_REQUEST)
    for command in commands:
        assert named_support.run(store, *command) == 0


def _start_held(
    tmp_path: pathlib.Path, store: storage.StateStore, command: list[str]
) -> subprocess.Popen[str]:
    """Start a command, and wait until it has built its update.

    Returns:
        The held process.
    """
    held = tmp_path / "held"
    process = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _HELD,
            str(held),
            str(tmp_path / "go"),
            "--root",
            str(store.root),
            *command,
        ],
        env=support.outside_environment() | {"TMPDIR": str(tmp_path)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.monotonic() + 10
    while not held.exists():
        if process.poll() is not None or time.monotonic() > deadline:
            process.kill()
            pytest.fail(f"Not held: {process.communicate()}")
        time.sleep(0.01)
    return process


@pytest.mark.parametrize(
    "race",
    [
        (False, False, _ACCEPT, _later_report, "update number"),
        (
            False,
            False,
            _ACCEPT,
            named_support.on("retry", "build"),
            "revision must increase",
        ),
        (
            True,
            True,
            _ANSWER,
            named_support.on("retry", "build"),
            "revision must increase",
        ),
        (
            True,
            True,
            _ANSWER,
            named_support.on("set-dependencies", "approve"),
            "revision must increase",
        ),
        (True, True, _ANSWER, _ANSWER, "revision must increase"),
        (
            False,
            True,
            _REQUEST,
            named_support.on("withdraw", "build"),
            "revision must increase",
        ),
        # A report changes no revision, so only the rules can refuse this.
        (True, True, _ANSWER, _later_report, "out of date"),
    ],
    ids=[
        "accept and a new report",
        "accept and retry",
        "answer and retry of an earlier task",
        "answer and set-dependencies",
        "two answers",
        "request and withdraw",
        "answer and a new report",
    ],
)
def test_a_step_built_on_a_changed_run_is_refused(
    tmp_path: pathlib.Path,
    race: tuple[
        bool,
        bool,
        list[str],
        list[str] | Callable[[storage.StateStore], None],
        str,
    ],
) -> None:
    """The held command reads first and sends after the other has saved."""
    asked, accepted, first, second, reason = race
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _set_up(store, asked=asked, accepted=accepted)
        process = _start_held(tmp_path, store, first)
        try:
            if callable(second):
                second(store)
            else:
                other = support.run_report(store.root, *second)
                assert other.returncode == 0, other.stderr
            after_second = named_support.saved(store)
            (tmp_path / "go").touch()
            _, error = process.communicate(timeout=20)
        finally:
            process.kill()
    assert process.returncode == 1
    assert "Refused for good: " in error
    assert reason in error
    run = named_support.saved(store)
    assert run == after_second
    # Only the other answer may leave an approval that counts.
    approved = decisions.states(run)["approve"] is decisions.State.APPROVED
    assert approved == (second == _ANSWER)

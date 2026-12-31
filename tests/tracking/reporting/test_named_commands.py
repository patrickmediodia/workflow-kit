"""The normal flow of the commands that take names."""

import argparse
import json
import pathlib

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def _step(
    store: storage.StateStore,
    capsys: pytest.CaptureFixture[str],
    *args: str,
) -> str:
    assert named_support.run(store, *args) == 0, capsys.readouterr().err
    output = capsys.readouterr()
    assert not output.err
    return output.out


_EVENTS = (
    (("record start",), models.Progress.RUNNING),
    (("record progress", "--summary=Half"), models.Progress.RUNNING),
    (("record block", "--blocker=key"), models.Progress.BLOCKED),
    (("record progress", "--blocker=disk"), models.Progress.BLOCKED),
    (("record resume",), models.Progress.RUNNING),
    (
        (
            "record handoff",
            "--outcome=Needs decision",
            "--summary=Choose",
        ),
        models.Progress.BLOCKED,
    ),
    (("record resume",), models.Progress.RUNNING),
    (("record early-exit", "--details=a\nb"), models.Progress.BLOCKED),
    (
        (
            "record handoff",
            "--outcome=Completed",
            "--summary=Done",
            "--evidence=commit 1",
            "--evidence=log",
        ),
        models.Progress.DONE,
    ),
)


def test_every_event_is_saved_with_supplied_numbers(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each event succeeds, prints the task and saves what was said."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _step(store, capsys, *named_support.new("create"))
        for number, ((command, *options), progress) in enumerate(_EVENTS, 1):
            out = _step(store, capsys, *named_support.on(command), *options)
            assert 'r / T-1 "Title T-1" (implementer), attempt 1' in out
            assert f"-> {progress}" in out
            (report,) = named_support.saved(store).reports
            assert (report.sequence, report.progress) == (number, progress)
            if number == 4:
                assert report.blockers == ("key", "disk")
    assert report.event is models.Event.HANDOFF
    assert report.handoff is models.Handoff.COMPLETED
    assert report.evidence == ("commit 1", "log")
    assert report.summary == "Done"


def test_create_add_retry_and_show_print_each_task(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A review and two retries keep names while the tool changes IDs."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        out = _step(store, capsys, *named_support.new("create"))
        assert '"Title T-1" (implementer), attempt 1, planned' in out
        out = _step(store, capsys, *named_support.new("add", "review"))
        first = named_support.saved(store).manifest.parents[0].tasks
        assert first[1].assignment_id in out
        for event in (
            ["record start"],
            ["record early-exit"],
        ):
            _step(store, capsys, *named_support.on(*event))
        out = _step(store, capsys, *named_support.on("retry"))
        assert "(implementer), attempt 2, planned, attempt ID" in out
        out = _step(
            store,
            capsys,
            *named_support.on("retry", "review"),
            "--owner=reviewer",
        )
        assert "(reviewer), attempt 2, planned, attempt ID" in out
        _step(store, capsys, *named_support.on("record start", "review"))
        out = _step(
            store,
            capsys,
            *named_support.on("record handoff", "review"),
            "--outcome=Blocked",
            "--summary=Changes requested",
            "--blocker=one finding",
        )
        assert "running -> blocked" in out
        before = named_support.saved(store)
        out = _step(store, capsys, "show", "--run=r")
        review = 'r / review "Title review" (reviewer), attempt 2'
        assert [line.split(", attempt ID")[0] for line in out.splitlines()] == [
            'r / T-1 "Title T-1" (implementer), attempt 2, planned',
            f"{review}, blocked, update 2",
        ]
        out = _step(store, capsys, *named_support.on("show", "review"))
        line, _, report = out.partition("\n")
        assert '"Title review" (reviewer), attempt 2' in line
        assert json.loads(report)["summary"] == "Changes requested"
    assert named_support.saved(store) == before
    tasks = before.manifest.parents[0].tasks
    assert [task.revision for task in tasks] == [2, 2]
    assert not {task.assignment_id for task in tasks} & {
        task.assignment_id for task in first
    }
    assert before.manifest.revision == 4


def test_add_to_a_saved_parent_and_to_a_new_one(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A saved parent needs no title, and a new one keeps its own."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _step(store, capsys, *named_support.new("create"))
        for task, parent in (("T-2", ["d"]), ("T-3", ["e", "Second"])):
            title = [f"--parent-title={name}" for name in parent[1:]]
            _step(
                store,
                capsys,
                *named_support.on("add", task),
                f"--parent={parent[0]}",
                "--title=T",
                "--owner=o",
                *title,
            )
    parents = named_support.saved(store).manifest.parents
    assert [(item.parent_id, item.title) for item in parents] == [
        ("d", "Deliverable"),
        ("e", "Second"),
    ]
    assert [[task.task_id for task in item.tasks] for item in parents] == [
        ["T-1", "T-2"],
        ["T-3"],
    ]


@pytest.mark.parametrize("outcome", list(models.Handoff))
def test_show_prints_the_saved_handoff(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    outcome: models.Handoff,
) -> None:
    """What show prints for a task is the whole saved report."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _step(store, capsys, *named_support.new("create"))
        _step(store, capsys, *named_support.on("record start"))
        _step(
            store,
            capsys,
            *named_support.on("record handoff"),
            f"--outcome={outcome}",
            "--summary=Reported",
            "--evidence=check results",
            "--blocker=missing input",
        )
        out = _step(store, capsys, *named_support.on("show"))
    printed = records.parse_report(json.loads(out.partition("\n")[2]))
    assert (printed,) == named_support.saved(store).reports
    assert printed.handoff is outcome


# Every argument of every command. None is an ID: the commands look IDs up.
_TASK = ("--run", "--task")
_NEW_TASK = (*_TASK, "--parent", "--parent-title", "--title", "--owner")
_ARGUMENTS = {
    "serve": (),
    "create": (*_NEW_TASK, "--kind"),
    "add": (*_NEW_TASK, "--kind", "--depends-on"),
    "record": (
        *_TASK,
        "event",
        "--summary",
        "--details",
        "--evidence",
        "--blocker",
        "--outcome",
        "--early",
    ),
    "retry": (*_TASK, "--owner", "--kind"),
    "show": _TASK,
    "resend": ("file",),
    "accept": (*_TASK, "--update", "--covers", "--verdict", "--note"),
    "request": (*_TASK, "--covers", "--record", "--early"),
    "answer": (*_TASK, "answer", "--by", "--record", "--covers"),
    "cancel": (*_TASK, "--record"),
    "withdraw": _TASK,
    "set-dependencies": (*_TASK, "--depends-on"),
    "turn-on-states": (),
}


def _arguments(parser: argparse.ArgumentParser) -> set[str]:
    return {
        name
        for action in parser._actions
        if not isinstance(
            action, argparse._HelpAction | argparse._SubParsersAction
        )
        for name in action.option_strings or [action.dest]
    }


def test_no_command_has_an_option_for_an_id() -> None:
    """A new argument must be listed here, and an ID must not be one."""
    parser = cli._parser()
    (commands,) = [
        action
        for action in parser._actions
        if isinstance(action, argparse._SubParsersAction)
    ]
    assert _arguments(parser) == {"--root"}
    assert {
        name: _arguments(command) for name, command in commands.choices.items()
    } == {name: set(expected) for name, expected in _ARGUMENTS.items()}

"""Test what the reader and export show of states."""

import collections
import json
import pathlib

from tests.monitoring import step_samples
from workflow_kit.monitoring import backend
from workflow_kit.monitoring import cli
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models


def _runs(root: pathlib.Path) -> dict[str, backend.RunSnapshot]:
    snapshot = backend.Monitor(root).scan(force=True).snapshot
    return {run.run_id: run for run in snapshot.runs}


def test_reader_shows_the_states_that_the_writer_works_out(
    states_root: pathlib.Path,
) -> None:
    """Every state is there, from the same rules as the commands."""
    store = storage.StateStore(states_root)
    found: set[decisions.State] = set()
    for name, run in _runs(states_root).items():
        saved = store.read_run(name)
        assert saved is not None
        states = {task.task_id: task.state for task in run.tasks}
        if name == "help":
            assert set(states.values()) == {None}
        else:
            assert states == decisions.states(saved)
            found.update(decisions.states(saved).values())

    assert found == set(decisions.State)


def test_counts_follow_the_answer_to_an_approval(
    states_root: pathlib.Path,
) -> None:
    """Waiting counts as blocked, an answer as done, the rest as planned."""
    runs = _runs(states_root)
    counted = {
        task.task_id: task.counted_as
        for run in runs.values()
        for task in run.tasks
    }
    for task_id in ("approve-plan", "ticket", "pilot", "wallet"):
        assert counted[task_id] is models.Progress.DONE
    assert counted["release"] is models.Progress.BLOCKED
    assert counted["launch"] is models.Progress.PLANNED
    assert counted["gift"] is None
    assert counted["card"] is None
    checkout = runs["checkout"]
    assert checkout.counts == backend.Counts(
        planned=2, running=1, blocked=2, done=6, cancelled=2
    )
    assert checkout.parents[0].blocked_task_ids == ("release", "copy")


def _exported(root: pathlib.Path, folder: pathlib.Path) -> str:
    arguments = ["--root", str(root), "--export", str(folder)]
    for run in step_samples.RUNS:
        arguments += ["--run", run]
    cli.main(arguments)
    return (folder / "data.json").read_text()


def test_export_adds_only_the_listed_facts(
    states_root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """State, approval, step time and coverage leave, and no other fact."""
    written = _exported(states_root, tmp_path / "out")

    for private in ("marker-record", "marker-note", "marker-covers", "owner"):
        assert private not in written
    tasks = {
        task["title"]: task
        for run in json.loads(written)["runs"]
        for task in run["tasks"]
    }
    assert {task["state"] for task in tasks.values()} == {
        None,
        *decisions.State,
    }
    saved = {
        task.title: task
        for run in _runs(states_root).values()
        for task in run.tasks
    }
    for title, task in tasks.items():
        source = saved[title]
        step, report = source.decision, source.report
        approval = source.kind is models.Kind.APPROVAL
        assert task["approval"] is approval
        assert task["state"] == source.state
        if approval:
            assert task["covers"] == ((step and step.covers) or "")
            assert task["updated_at"] == (step.decided_at if step else None)
        else:
            assert task["covers"] == ""
            assert task["updated_at"] == (report.updated_at if report else None)
    assert collections.Counter(t["approval"] for t in tasks.values())[True] == 7

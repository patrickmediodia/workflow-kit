"""Test what the reader, export and viewer show of states."""

import asyncio
import collections
import dataclasses
import json
import pathlib

import pytest

from tests.monitoring import step_samples
from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring import cli
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import tree
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """Save the made-up runs once, since no test changes them.

    Returns:
        The state root that holds them.
    """
    state = tmp_path_factory.mktemp("states") / "state"
    step_samples.save(state)
    return state


def _runs(root: pathlib.Path) -> dict[str, backend.RunSnapshot]:
    snapshot = backend.Monitor(root).scan(force=True).snapshot
    return {run.run_id: run for run in snapshot.runs}


def test_reader_shows_the_states_that_the_writer_works_out(
    root: pathlib.Path,
) -> None:
    """Every state is there, from the same rules as the commands."""
    store = storage.StateStore(root)
    found: set[decisions.State] = set()
    for name, run in _runs(root).items():
        saved = store.read_run(name)
        assert saved is not None
        states = {task.task_id: task.state for task in run.tasks}
        if name == "help":
            assert set(states.values()) == {None}
        else:
            assert states == decisions.states(saved)
            found.update(decisions.states(saved).values())

    assert found == set(decisions.State)


def test_counts_follow_the_answer_to_an_approval(root: pathlib.Path) -> None:
    """Waiting counts as blocked, an answer as done, the rest as planned."""
    runs = _runs(root)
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
    checkout = runs["checkout"]
    assert checkout.counts == backend.Counts(
        planned=2, running=1, blocked=2, done=6, cancelled=1
    )
    assert checkout.parents[0].blocked_task_ids == ("release", "copy")


def test_asking_again_reopens_a_closed_group(root: pathlib.Path) -> None:
    """An approval has no progress, so its state says that it needs you."""
    asked = _runs(root)["checkout"]
    answered = dataclasses.replace(
        asked,
        tasks=tuple(
            dataclasses.replace(task, state=decisions.State.APPROVED)
            if task.task_id == "release"
            else task
            for task in asked.tasks
        ),
    )
    groups = tree.Tree()
    parents = {parent.parent_id: parent for parent in answered.parents}
    groups.project(
        parents, tree.Selection(answered.run_id, None), changed=set()
    )
    groups.toggle(answered.run_id, tree.parent_key("work"))

    reopened = groups.reveal_renewed_work(
        tree.RunIndex.build(answered),
        tree.RunIndex.build(asked),
        {"release"},
    )

    assert reopened == {"work"}


def _exported(root: pathlib.Path, folder: pathlib.Path) -> str:
    arguments = ["--root", str(root), "--export", str(folder)]
    for run in step_samples.RUNS:
        arguments += ["--run", run]
    cli.main(arguments)
    return (folder / "data.json").read_text()


def test_export_adds_only_the_listed_facts(
    root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """State, approval, step time and coverage leave, and no other fact."""
    written = _exported(root, tmp_path / "out")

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
        task.title: task for run in _runs(root).values() for task in run.tasks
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
    assert collections.Counter(t["approval"] for t in tasks.values())[True] == 6


_SHOWN = {
    "approve-plan": (
        "approved (as recorded)",
        "approved, by human (as recorded)",
        "plan (accepted)",
    ),
    "release": ("waiting for approval", "requested", "Nothing saved"),
    "gift": ("cancelled", "cancelled", "Nothing saved"),
    "note": ("ready", "Not recorded", "plan (accepted)"),
}


def test_viewer_shows_states_and_saved_steps(root: pathlib.Path) -> None:
    """Rows and details give the state, the step and the dependencies."""

    async def scenario() -> None:
        app = ui.MonitorApp(root)
        async with app.run_test(size=(160, 60)) as pilot:
            await support.wait_until(
                pilot, lambda: len(app.task_table.rows) > 1
            )
            for task_id, (state, step, needed) in _SHOWN.items():
                assert app.task_table.get_cell(task_id, "Progress").plain == (
                    state
                )
                app.task_table.move_cursor(
                    row=app.task_table.get_row_index(task_id)
                )
                await pilot.pause()
                detail = " ".join(support.detail_text(app).split())
                assert f"Progress: {state} " in detail
                assert f"Decision: {step} " in detail
                assert f"Depends on: {needed} " in detail
                assert "Approvals show what the session recorded" in detail
                assert "Acceptance" not in detail
            assert "Covers: The issue draft" not in detail
            assert support.width(app, "Progress") == len(
                "approved by the orchestrator (as recorded)"
            )
            await pilot.press("down")
            app.run_table.move_cursor(row=app.run_table.get_row_index("help"))
            await pilot.pause()
            assert support.width(app, "Progress") == 10
            assert "Approvals show" not in support.detail_text(app)

    asyncio.run(scenario())

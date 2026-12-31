"""Test what the viewer shows of states."""

import asyncio
import dataclasses
import pathlib

from tests import monitor_support
from tests.monitoring import step_samples
from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import tree
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli
from workflow_kit.tracking.state import decisions


def test_asking_again_reopens_a_closed_group(
    states_root: pathlib.Path,
) -> None:
    """An approval has no progress, so its state says that it needs you."""
    snapshot = backend.Monitor(states_root).scan(force=True).snapshot
    asked = next(run for run in snapshot.runs if run.run_id == "checkout")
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


_SHOWN = {
    "approve-plan": (
        "approved (as recorded)",
        "approved, by human (as recorded)",
        "plan (accepted)",
    ),
    "pilot": (
        "approved early (as recorded)",
        "approved early, by human (as recorded)",
        "Nothing saved",
    ),
    "release": ("waiting for approval", "requested", "Nothing saved"),
    "gift": ("cancelled", "cancelled", "Nothing saved"),
    "note": ("ready", "Not recorded", "plan (accepted)"),
}


def test_viewer_shows_states_and_saved_steps(
    states_root: pathlib.Path,
) -> None:
    """Rows and details give the state, the step and the dependencies."""

    async def scenario() -> None:
        app = ui.MonitorApp(states_root)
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


def _command(store: storage.StateStore, *arguments: str) -> None:
    """Run a command about the last task of the help run."""
    named = ["--run", "help", "--task", "publish"]
    with monitor_support.server(store):
        assert cli.main(["--root", str(store.root), *arguments, *named]) == 0


def test_live_update_widens_the_progress_column(
    tmp_path: pathlib.Path,
) -> None:
    """A longer state fits when only its own row changes."""
    store = storage.StateStore(tmp_path / "state")
    step_samples.save(store.root)
    _command(store, "retry", "--kind=approval")

    async def scenario() -> None:
        app = ui.MonitorApp(store.root)
        async with app.run_test(size=(160, 60)) as pilot:
            await support.wait_until(
                pilot, lambda: app.run_table.row_count == 3
            )
            app.run_table.move_cursor(row=app.run_table.get_row_index("help"))
            await pilot.pause()
            assert support.width(app, "Progress") == 10

            _command(
                store,
                "answer",
                "approved",
                "--by=orchestrator",
                "--covers=made up",
                f"--record={step_samples.RECORD}",
            )
            await support.deliver_scan(app, pilot, backend.Monitor(store.root))

            assert support.width(app, "Progress") == len(
                "approved by the orchestrator (as recorded)"
            )

    asyncio.run(scenario())

"""Exercise the read-only terminal's navigation and live data rendering."""

import asyncio
import datetime
import pathlib

import pytest
from rich import text
from textual import widgets

from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import ui


def _detail_text(app: ui.MonitorApp) -> str:
    content = app.query_one("#details", widgets.Static).content
    assert isinstance(content, text.Text)
    return content.plain


def test_navigation_and_live_updates(tmp_path: pathlib.Path) -> None:
    """Use the keyboard to inspect assignments, unknowns and worker handoff."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(
        state.Manifest("one", 1, (state.Assignment("first", "a1", 1, "Alice"),))
    )
    store.write_manifest(
        state.Manifest(
            "two",
            1,
            (
                state.Assignment("second", "b1", 1, "Bob"),
                state.Assignment("third", "c1", 1, "[red]Carol\x1b]0;"),
            ),
        )
    )
    report = state.Report(
        run_id="two",
        task_id="third",
        assignment_id="c1",
        revision=1,
        sequence=1,
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=("checks passed [bold]",),
        next_steps=("Review independently",),
        blockers=("Waiting for approval",),
        handoff=state.Handoff.COMPLETED,
    )

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.05)
            assert app.run_table.row_count == 2
            assert app.run_table.get_row("one")[1].plain == "1"
            assert app.run_table.get_row("two")[1].plain == "2"
            assert "Owner: Alice" in _detail_text(app)
            assert "Last update: Unknown" in _detail_text(app)
            await pilot.press("down", "enter", "down", "enter")
            assert "Task: third" in _detail_text(app)
            assert "Owner: [red]Carol�]0;" in _detail_text(app)
            assert "Evidence: None reported" in _detail_text(app)
            assert "Handoff: Unknown" in _detail_text(app)
            store.write_report(report)
            for _ in range(30):
                if app.run_table.get_row("two")[4].plain == "1":
                    break
                await pilot.pause(0.1)
            assert app.run_table.get_row("two")[1].plain == "1"
            assert app.run_table.get_row("two")[4].plain == "1"
            assert app.task_table.get_row("third")[1].plain == "done"
            assert app.task_table.get_row("third")[3].plain == "Completed"
            detail = _detail_text(app)
            assert "ago" in detail
            assert report.updated_at in detail
            assert "Evidence: checks passed [bold]" in detail
            assert "Next steps: Review independently" in detail
            assert "Blockers: Waiting for approval" in detail
            assert "Acceptance: unknown" in detail
            assert "Review: unknown" in detail
            assert "Human approval: unknown" in detail
            assert "\x1b" not in detail

    asyncio.run(navigate())
    assert store.read_report("two", "c1") == report


def test_selection_survives_live_row_rebuilds(tmp_path: pathlib.Path) -> None:
    """Keep the highlighted run and task while other manifest rows change."""
    store = storage.StateStore(tmp_path)
    tasks = (
        state.Assignment("task-one", "attempt-one", 1, "Alice"),
        state.Assignment("task-two", "attempt-two", 1, "Bob"),
    )
    for run_id in ("run-three", "run-two"):
        store.write_manifest(state.Manifest(run_id, 1, tasks))

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            await pilot.pause(0.1)
            # These unselected identifiers can appear only in table cells.
            # Inspect rendered content, since table model values may be whole
            # even when the terminal clips them to their header widths.
            screenshot = app.export_screenshot()
            assert "run-two" in screenshot
            assert "task-two" in screenshot
            await pilot.press("down", "enter", "down", "enter")
            assert "Run: run-two" in _detail_text(app)
            assert "Task: task-two" in _detail_text(app)

            store.write_manifest(state.Manifest("run-one", 1, tasks))
            for _ in range(30):
                if app.run_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 3
            await pilot.pause(0.1)
            assert app.run_table.cursor_row == 2
            assert app.task_table.cursor_row == 1
            assert "Task: task-two" in _detail_text(app)

            (tmp_path / "run-three" / state.MANIFEST_NAME).unlink()
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            await pilot.pause(0.1)
            assert app.run_table.cursor_row == 1
            assert app.task_table.cursor_row == 1
            assert "Run: run-two" in _detail_text(app)
            assert "Task: task-two" in _detail_text(app)

            added_task = state.Assignment("task-new", "attempt-new", 1, "Cara")
            store.write_manifest(
                state.Manifest("run-two", 2, (added_task, *tasks))
            )
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 3
            await pilot.pause(0.1)
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "task-two"
            )
            assert "Task: task-two" in _detail_text(app)

            # Leave queued highlight events as the Pilot tears down the DOM.
            app.run_table.move_cursor(row=0)

    asyncio.run(navigate())


def test_age_clock_repaints_visible_details(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refresh age buckets at both equal and different display widths."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(
        state.Manifest("run", 1, (state.Assignment("task", "a1", 1, "Bob"),))
    )
    store.write_report(
        state.Report(
            run_id="run",
            task_id="task",
            assignment_id="a1",
            revision=1,
            sequence=1,
            progress=state.Progress.RUNNING,
            event=state.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )
    age = "<5s ago"
    monkeypatch.setattr(ui, "_age", lambda _timestamp: age)

    async def inspect() -> None:
        nonlocal age
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(42, 40)) as pilot:
            for _ in range(30):
                if app.run_table.row_count == 1:
                    break
                await pilot.pause(0.05)
            assert "<5s ago" in _detail_text(app)
            for next_age in ("5–9s ago", "10–14s ago", "1m ago"):
                age = next_age
                for _ in range(30):
                    if age in _detail_text(app):
                        break
                    await pilot.pause(0.05)
                await pilot.pause(0.1)
                assert f"Last update: {age}" in _detail_text(app)
                assert (
                    age.split()[0].replace("<", "&lt;")
                    in app.export_screenshot()
                )

    asyncio.run(inspect())


def test_age_buckets() -> None:
    """Represent elapsed time truthfully at the displayed granularity."""
    now = datetime.datetime.now(datetime.UTC)
    for seconds, expected in (
        (-5, "Unknown (future timestamp)"),
        (2, "<5s ago"),
        (7, "5–9s ago"),
        (12, "10–14s ago"),
        (57, "55–59s ago"),
        (65, "1m ago"),
        (3650, "1h ago"),
    ):
        timestamp = (now - datetime.timedelta(seconds=seconds)).isoformat()
        assert ui._age(timestamp) == expected

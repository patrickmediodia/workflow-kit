"""Exercise the read-only terminal's navigation and live data rendering."""

import asyncio
import dataclasses
import datetime
import pathlib

import pytest
from rich import text
from textual import containers
from textual import widgets
from textual.widgets import data_table

from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import ui


def _detail_text(app: ui.MonitorApp) -> str:
    content = app.query_one("#details", widgets.Static).content
    if isinstance(content, str):
        return content
    assert isinstance(content, text.Text)
    return content.plain


def test_empty_state_navigation(tmp_path: pathlib.Path) -> None:
    """Navigate either table before any workflow has been reported."""

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            assert app.focused is app.run_table
            await pilot.press("up", "down", "enter")
            assert app.focused is app.run_table
            assert app.run_table.row_count == 0

            await pilot.press("tab")
            assert app.focused is app.task_table
            await pilot.press("up", "down", "enter")
            assert app.focused is app.task_table
            assert app.task_table.row_count == 0
            assert _detail_text(app).startswith("No tasks available\n")

    asyncio.run(navigate())


def test_navigation_recovers_after_runs_removed(
    tmp_path: pathlib.Path,
) -> None:
    """Navigate after losing selected rows and again when runs reappear."""
    store = storage.StateStore(tmp_path)
    tasks = (
        state.Assignment("first", "a1", 1, "Alice"),
        state.Assignment("second", "a2", 1, "Bob"),
    )
    store.write_manifest(state.Manifest("initial", 1, tasks))

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 2
            await pilot.press("enter", "down")
            assert "Task: second" in _detail_text(app)

            (tmp_path / "initial" / state.MANIFEST_NAME).unlink()
            for _ in range(30):
                if app.run_table.row_count == 0:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 0
            assert app.task_table.row_count == 0
            assert _detail_text(app).startswith("No tasks available\n")
            await pilot.press("up", "down", "enter")
            assert app.focused is app.task_table
            await pilot.press("shift+tab", "up", "down", "enter")
            assert app.focused is app.run_table

            store.write_manifest(state.Manifest("restored", 1, ()))
            for _ in range(30):
                if app.run_table.row_count == 1:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 1
            assert app.task_table.row_count == 0
            await pilot.press("enter", "up", "down", "enter")
            assert app.focused is app.task_table
            assert _detail_text(app).startswith("No tasks available\n")

            store.write_manifest(state.Manifest("restored", 2, tasks))
            for _ in range(30):
                if app.task_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 2
            assert "Task: first" in _detail_text(app)
            await pilot.press("down", "enter")
            assert "Run: restored" in _detail_text(app)
            assert "Task: second" in _detail_text(app)

    asyncio.run(navigate())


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
            assert "Evidence  None reported" in _detail_text(app)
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
            assert "Evidence\n  • checks passed [bold]" in detail
            assert "Next steps\n  • Review independently" in detail
            assert "Blockers\n  • Waiting for approval" in detail
            assert "Acceptance: unknown" in detail
            assert "Review: unknown" in detail
            assert "Human approval: unknown" in detail
            assert "\x1b" not in detail

    asyncio.run(navigate())
    assert store.read_report("two", "c1") == report


def test_live_cell_updates_keep_layout_and_selection(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Update shorter values and retry owners with fixed-width columns."""
    store = storage.StateStore(tmp_path)
    tasks = (
        state.Assignment("first", "a1", 1, "Alice"),
        state.Assignment("second", "a2", 1, "A-long-worker-name"),
    )
    manifest = state.Manifest("run", 1, tasks)
    store.write_manifest(manifest)
    report = state.Report(
        run_id="run",
        task_id="second",
        assignment_id="a2",
        revision=1,
        sequence=1,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    store.write_report(report)

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 2
            await pilot.press("enter", "down", "enter")
            assert app.task_table.cursor_row == 1
            assert app.task_table.get_row("second")[1].plain == "running"
            # The columns belong to the layout. A content update must not
            # request Textual's potentially whole-column remeasurement.
            update_cell = widgets.DataTable.update_cell

            def fixed_width_update(
                table: widgets.DataTable[text.Text],
                row_key: data_table.RowKey | str,
                column_key: data_table.ColumnKey | str,
                value: text.Text,
                *,
                update_width: bool = False,
            ) -> None:
                assert not update_width
                update_cell(table, row_key, column_key, value)

            monkeypatch.setattr(
                widgets.DataTable, "update_cell", fixed_width_update
            )
            store.write_report(
                dataclasses.replace(
                    report,
                    sequence=2,
                    progress=state.Progress.DONE,
                    event=state.Event.HANDOFF,
                    handoff=state.Handoff.COMPLETED,
                )
            )
            for _ in range(30):
                if app.task_table.get_row("second")[1].plain == "done":
                    break
                await pilot.pause(0.1)
            assert app.task_table.get_row("second")[1].plain == "done"
            assert app.task_table.get_row("second")[3].plain == "Completed"
            assert app.run_table.get_row("run")[4].plain == "1"
            assert "Handoff: Completed" in _detail_text(app)

            await pilot.resize_terminal(80, 24)
            retry = state.Assignment("second", "a3", 2, "Bob")
            store.write_manifest(
                dataclasses.replace(
                    manifest, revision=2, tasks=(tasks[0], retry)
                )
            )
            for _ in range(30):
                if app.task_table.get_row("second")[2].plain == "Bob":
                    break
                await pilot.pause(0.1)
            assert app.task_table.get_row("second")[1].plain == "planned"
            assert app.task_table.get_row("second")[3].plain == "Unknown"
            assert app.run_table.get_row("run")[1].plain == "2"
            assert app.task_table.cursor_row == 1
            assert "Task: second" in _detail_text(app)
            assert "Owner: Bob" in _detail_text(app)

    asyncio.run(navigate())


def test_navigation_help_and_scroll(tmp_path: pathlib.Path) -> None:
    """Keep keyboard help visible and task detail scroll positions useful."""
    store = storage.StateStore(tmp_path)
    store.write_manifest(
        state.Manifest(
            "run",
            1,
            (
                state.Assignment("task-one", "a1", 1, "Alice"),
                state.Assignment("task-two", "a2", 1, "Bob"),
            ),
        )
    )
    store.write_report(
        state.Report(
            run_id="run",
            task_id="task-one",
            assignment_id="a1",
            revision=1,
            sequence=1,
            progress=state.Progress.BLOCKED,
            event=state.Event.HANDOFF,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
            evidence=("Evidence entry one", "Evidence entry two [bold]"),
            next_steps=("Run checks", "Review results"),
            blockers=("Waiting for approval",),
            handoff=state.Handoff.NEEDS_DECISION,
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            navigation = app.query_one("#navigation", widgets.Static)
            assert navigation.region.bottom == app.size.height
            assert navigation.region.height == 1
            hint = navigation.content
            assert isinstance(hint, text.Text)
            for key in (
                "↑↓",
                "←→",
                "Enter",
                "Tab/Shift+Tab",
                "PgUp/Dn",
                "Ctrl+Q",
            ):
                assert key in hint.plain

            details = app.query_one("#details", widgets.Static).content
            assert isinstance(details, text.Text)
            styles = {
                details.plain[span.start : span.end]: str(span.style)
                for span in details.spans
            }
            assert styles["task-one"] == "bold"
            assert styles["blocked"] == "bold #ff667f"
            assert styles["Needs decision"] == "bold yellow"
            assert "  • Evidence entry one\n  • Evidence entry two [bold]" in (
                details.plain
            )

            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            await pilot.press("enter", "enter", "pagedown")
            await pilot.pause(0.3)
            assert app.focused is not None
            assert app.focused.id == pane.id
            assert pane.scroll_offset.y > 0
            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Evidence&#160;entry&#160;two" in app.export_screenshot()
            assert navigation.region.bottom == app.size.height

            await pilot.press("shift+tab", "down")
            await pilot.pause(0.1)
            assert app.focused is not None
            assert app.focused.id == app.task_table.id
            assert pane.scroll_offset.y == 0
            assert "Task: task-two" in _detail_text(app)
            await pilot.press("tab")
            assert app.focused is not None
            assert app.focused.id == pane.id
            await pilot.resize_terminal(42, 24)
            assert navigation.region.height > 1
            assert navigation.region.bottom == app.size.height
            assert "Ctrl+Q" in app.export_screenshot()

    asyncio.run(inspect())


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


def test_responsive_layout_and_resize(tmp_path: pathlib.Path) -> None:
    """Reflow the workspace at runtime with the same selection and focus."""
    store = storage.StateStore(tmp_path)
    tasks = tuple(
        state.Assignment(
            f"verify-results-{index:02}",
            f"attempt-{index:02}",
            1,
            "verification-worker",
        )
        for index in range(60)
    )
    store.write_manifest(state.Manifest("demo-report-recovery", 1, tasks))
    report = state.Report(
        run_id="demo-report-recovery",
        task_id=tasks[-1].task_id,
        assignment_id=tasks[-1].assignment_id,
        revision=1,
        sequence=1,
        progress=state.Progress.BLOCKED,
        event=state.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=tuple(
            f"Evidence {index:02} from independent verification"
            for index in range(50)
        ),
        next_steps=("Resume after reviewing the long evidence list",),
        blockers=("Waiting for approval",),
        handoff=state.Handoff.NEEDS_DECISION,
    )
    store.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks):
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks)
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            navigation = app.query_one("#navigation", widgets.Static)

            for width, height in ((120, 40), (150, 36), (200, 42), (240, 42)):
                await pilot.resize_terminal(width, height)
                await pilot.pause(0.1)
                assert app.run_table.region.y == pane.region.y
                assert app.run_table.region.bottom == app.task_table.region.y
                assert app.run_table.region.right == pane.region.x
                assert app.task_table.region.right == pane.region.x
                assert app.task_table.region.bottom == pane.region.bottom
                assert pane.region.bottom == navigation.region.y
                assert navigation.region.bottom == height
                assert app.run_table.max_scroll_x == 0
                assert app.task_table.max_scroll_x == 0

            await pilot.press("enter", "ctrl+end", "enter")
            assert app.focused is pane
            assert app.task_table.cursor_row == len(tasks) - 1
            assert f"Task: {report.task_id}" in _detail_text(app)
            await pilot.press("pagedown")
            await pilot.pause(0.3)
            assert pane.scroll_offset.y > 0

            for width, height in (
                (200, 42),
                (200, 24),
                (200, 42),
                (117, 24),
                (118, 40),
                (80, 40),
                (80, 24),
                (80, 18),
                (80, 15),
                (42, 15),
                (42, 24),
                (200, 42),
            ):
                await pilot.resize_terminal(width, height)
                await pilot.pause(0.1)
                assert navigation.region.bottom == height
                table = app.task_table
                assert table.cursor_row == len(tasks) - 1
                first_visible = table.scroll_offset.y
                visible_rows = (
                    table.scrollable_content_region.height - table.header_height
                )
                assert (
                    first_visible
                    <= table.cursor_row
                    < (first_visible + visible_rows)
                )
                assert report.task_id in app.export_screenshot()
                assert app.focused is pane
                assert pane.scroll_offset.y > 0
                assert f"Task: {report.task_id}" in _detail_text(app)
                if width < ui.WIDE_TERMINAL_WIDTH:
                    assert app.run_table.region.bottom == table.region.y
                    assert pane.region.y == table.region.bottom
                    assert pane.region.width == width
                    assert pane.region.bottom == navigation.region.y
                    if (width, height) == (42, 15):
                        await pilot.press("shift+tab", "right")
                        await pilot.pause(0.3)
                        assert table.scroll_offset.x > 0
                        await pilot.press("left", "tab")
                        await pilot.pause(0.3)
                        assert app.focused is pane
                else:
                    assert pane.region.x == app.task_table.region.right
                    assert pane.region.y == app.run_table.region.y

            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Evidence&#160;49" in app.export_screenshot()
            await pilot.press("shift+tab", "up")
            assert app.task_table.cursor_row == len(tasks) - 2
            assert pane.scroll_offset.y == 0

    asyncio.run(inspect())

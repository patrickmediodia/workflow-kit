"""Exercise the read-only terminal's navigation and live data rendering."""

import asyncio
import dataclasses
import datetime
import pathlib
import uuid

import pytest
from rich import cells
from rich import text
from textual import containers
from textual import geometry
from textual import widget
from textual import widgets
from textual.widgets import data_table

from workflow_monitor import monitor
from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import ui


def _fresh_attempts(
    tasks: tuple[state.Assignment, ...],
) -> tuple[state.Assignment, ...]:
    return tuple(
        dataclasses.replace(task, assignment_id=str(uuid.uuid4()))
        for task in tasks
    )


def _detail_text(app: ui.MonitorApp) -> str:
    content = app.query_one("#details", widgets.Static).content
    if isinstance(content, str):
        return content
    assert isinstance(content, text.Text)
    return content.plain


def _rendered_lines(target: widget.Widget) -> list[str]:
    return [
        strip.text.rstrip()
        for strip in target.render_lines(
            geometry.Region(0, 0, target.size.width, target.size.height)
        )
    ]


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
        state.Assignment(
            "first", "first", "8a8bb7cd-343a-42ad-99b7-d762030857a2", 1, "Alice"
        ),
        state.Assignment(
            "second", "second", "693a9fdd-4c2f-4070-8968-fba0d07ff3c0", 1, "Bob"
        ),
    )
    with store.writer() as owner:
        owner.write_manifest(
            state.Manifest(
                "initial",
                1,
                (state.Parent("deliverable", "Deliverable", tasks),),
            )
        )

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 3
            await pilot.press("enter", "down")
            assert "Task: second" in _detail_text(app)

            (tmp_path / "initial" / state.STATE_NAME).unlink()
            (tmp_path / "initial").rmdir()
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

            with store.writer() as owner:
                owner.write_manifest(
                    state.Manifest(
                        "restored",
                        1,
                        (
                            state.Parent(
                                "deliverable",
                                "Deliverable",
                                _fresh_attempts(tasks),
                            ),
                        ),
                    )
                )
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 3
            assert "Task: first" in _detail_text(app)
            await pilot.press("enter", "down", "enter")
            assert "Run: restored" in _detail_text(app)
            assert "Task: second" in _detail_text(app)

    asyncio.run(navigate())


def test_navigation_and_live_updates(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Use the keyboard to inspect assignments, unknowns and worker handoff."""
    store = storage.StateStore(tmp_path)
    state_writer.write_manifest(
        state.Manifest(
            "one",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        state.Assignment(
                            "first",
                            "first",
                            "8a8bb7cd-343a-42ad-99b7-d762030857a2",
                            1,
                            "Alice",
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_manifest(
        state.Manifest(
            "two",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        state.Assignment(
                            "second",
                            "second",
                            "edbab455-72c7-4a5d-9440-b40bcc0500c0",
                            1,
                            "Bob",
                        ),
                        state.Assignment(
                            "third",
                            "third",
                            "a9f7e979-65d6-4f79-9a52-9102a973b8b9",
                            1,
                            "[red]Carol\x1b]0;",
                        ),
                    ),
                ),
            ),
        )
    )
    report = state.Report(
        run_id="two",
        parent_id="deliverable",
        task_id="third",
        assignment_id="a9f7e979-65d6-4f79-9a52-9102a973b8b9",
        revision=1,
        sequence=1,
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=("checks passed [bold]",),
        details="Review independently",
        blockers=("Waiting for approval",),
        summary="Worker outcome",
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
            state_writer.write_report(report)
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
            assert report.updated_at in detail.replace("\n" + " " * 16, "")
            assert "Evidence\n  • checks passed [bold]" in detail
            assert "Details\n  • Review independently" in detail
            assert "Blockers\n  • Waiting for approval" in detail
            assert "Acceptance: unknown" in detail
            assert "Review: unknown" in detail
            assert "Human approval: unknown" in detail
            assert "\x1b" not in detail

    asyncio.run(navigate())
    assert (
        store.read_report("two", "a9f7e979-65d6-4f79-9a52-9102a973b8b9")
        == report
    )


def test_live_cell_updates_keep_layout_and_selection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Update shorter values and retry owners with fixed-width columns."""
    tasks = (
        state.Assignment(
            "first", "first", "8a8bb7cd-343a-42ad-99b7-d762030857a2", 1, "Alice"
        ),
        state.Assignment(
            "second",
            "second",
            "693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
            1,
            "A-long-worker-name",
        ),
    )
    manifest = state.Manifest(
        "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
    )
    state_writer.write_manifest(manifest)
    report = state.Report(
        run_id="run",
        parent_id="deliverable",
        task_id="second",
        assignment_id="693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
        revision=1,
        sequence=1,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    state_writer.write_report(report)

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 4:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 4
            await pilot.press("enter", "enter")
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "second"
            )
            assert app.task_table.get_row("second")[1].plain == "⚙️ running"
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
            state_writer.write_report(
                dataclasses.replace(
                    report,
                    sequence=2,
                    progress=state.Progress.DONE,
                    event=state.Event.HANDOFF,
                    summary="Worker outcome",
                    evidence=("checks",),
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
            retry = state.Assignment(
                "second",
                "second",
                "9d607a66-3f3e-4b0a-90c3-c8d4426640dc",
                2,
                "Bob",
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(
                            manifest.parents[0], tasks=(tasks[0], retry)
                        ),
                    ),
                )
            )
            for _ in range(30):
                if app.task_table.get_row("second")[2].plain == "Bob":
                    break
                await pilot.pause(0.1)
            assert app.task_table.get_row("second")[1].plain == "planned"
            assert app.task_table.get_row("second")[3].plain == "Unknown"
            assert app.run_table.get_row("run")[1].plain == "2"
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "second"
            )
            assert "Task: second" in _detail_text(app)
            assert "Owner: Bob" in _detail_text(app)

    asyncio.run(navigate())


def test_navigation_help_and_scroll(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep keyboard help visible and task detail scroll positions useful."""
    state_writer.write_manifest(
        state.Manifest(
            "run",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        state.Assignment(
                            "task-one",
                            "task-one",
                            "8a8bb7cd-343a-42ad-99b7-d762030857a2",
                            1,
                            "Alice",
                        ),
                        state.Assignment(
                            "task-two",
                            "task-two",
                            "693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
                            1,
                            "Bob",
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_report(
        state.Report(
            run_id="run",
            parent_id="deliverable",
            task_id="task-one",
            assignment_id="8a8bb7cd-343a-42ad-99b7-d762030857a2",
            revision=1,
            sequence=1,
            progress=state.Progress.BLOCKED,
            event=state.Event.HANDOFF,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
            evidence=("Evidence entry one", "Evidence entry two [bold]"),
            details="Run checks\nReview results",
            blockers=("Waiting for approval",),
            summary="Worker outcome",
            handoff=state.Handoff.NEEDS_DECISION,
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 4:
                    break
                await pilot.pause(0.1)
            navigation = app.query_one("#navigation", widgets.Static)
            assert navigation.region.bottom == app.size.height
            assert navigation.region.height <= 2
            hint = navigation.content
            assert isinstance(hint, text.Text)
            for key in (
                "↑↓",
                "←→",
                "Enter",
                "G",
                "R",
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

            await pilot.press("shift+tab", "down", "down")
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
        state.Assignment(
            "task-one",
            "task-one",
            "212f4c05-db67-46d8-b3b2-f25e59cbfa22",
            1,
            "Alice",
        ),
        state.Assignment(
            "task-two",
            "task-two",
            "e90efb8c-ad08-4f7b-8db1-1134e5bf2409",
            1,
            "Bob",
        ),
    )
    with store.writer() as owner:
        for run_id in ("run-three", "run-two"):
            owner.write_manifest(
                state.Manifest(
                    run_id,
                    1,
                    (
                        state.Parent(
                            "deliverable",
                            "Deliverable",
                            _fresh_attempts(tasks)
                            if run_id in {"run-three", "two"}
                            else tasks,
                        ),
                    ),
                )
            )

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

            with store.writer() as owner:
                owner.write_manifest(
                    state.Manifest(
                        "run-one",
                        1,
                        (
                            state.Parent(
                                "deliverable",
                                "Deliverable",
                                _fresh_attempts(tasks),
                            ),
                        ),
                    )
                )
            for _ in range(30):
                if app.run_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 3
            await pilot.pause(0.1)
            assert app.run_table.cursor_row == 2
            assert app.task_table.cursor_row == 2
            assert "Task: task-two" in _detail_text(app)

            (tmp_path / "run-three" / state.STATE_NAME).unlink()
            (tmp_path / "run-three").rmdir()
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            await pilot.pause(0.1)
            assert app.run_table.cursor_row == 1
            assert app.task_table.cursor_row == 2
            assert "Run: run-two" in _detail_text(app)
            assert "Task: task-two" in _detail_text(app)

            added_task = state.Assignment(
                "task-new",
                "task-new",
                "83f5a1e4-4251-4dea-89c3-8f84e56fcc6f",
                1,
                "Cara",
            )
            with store.writer() as owner:
                owner.write_manifest(
                    state.Manifest(
                        "run-two",
                        2,
                        (
                            state.Parent(
                                "deliverable",
                                "Deliverable",
                                (added_task, *tasks),
                            ),
                        ),
                    )
                )
            for _ in range(30):
                if app.task_table.row_count == 4:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 4
            await pilot.pause(0.1)
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "task-two"
            )
            assert "Task: task-two" in _detail_text(app)

            # Leave queued highlight events as the Pilot tears down the DOM.
            app.run_table.move_cursor(row=0)

    asyncio.run(navigate())


def test_age_clock_repaints_visible_details(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refresh age buckets at both equal and different display widths."""
    state_writer.write_manifest(
        state.Manifest(
            "run",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        state.Assignment(
                            "task",
                            "task",
                            "8a8bb7cd-343a-42ad-99b7-d762030857a2",
                            1,
                            "Bob",
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_report(
        state.Report(
            run_id="run",
            parent_id="deliverable",
            task_id="task",
            assignment_id="8a8bb7cd-343a-42ad-99b7-d762030857a2",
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


def test_responsive_layout_and_resize(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Reflow the workspace at runtime with the same selection and focus."""
    tasks = tuple(
        state.Assignment(
            f"verify-results-{index:02}",
            f"verify-results-{index:02}",
            str(uuid.uuid4()),
            1,
            "verification-worker",
        )
        for index in range(60)
    )
    state_writer.write_manifest(
        state.Manifest(
            "demo-report-recovery",
            1,
            (state.Parent("deliverable", "Deliverable", tasks),),
        )
    )
    report = state.Report(
        run_id="demo-report-recovery",
        parent_id="deliverable",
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
        details="Resume after reviewing the long evidence list",
        blockers=("Waiting for approval",),
        summary="Worker outcome",
        handoff=state.Handoff.NEEDS_DECISION,
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 2:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks) + 2
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            navigation = app.query_one("#navigation", widgets.Static)

            for width, height in ((120, 40), (150, 36), (200, 42), (240, 42)):
                await pilot.resize_terminal(width, height)
                await pilot.pause(0.1)
                assert app.run_table.region.y == pane.region.y
                assert (
                    app.run_table.region.bottom + 1 == app.task_table.region.y
                )
                assert app.run_table.region.right + 1 == pane.region.x
                assert app.task_table.region.right + 1 == pane.region.x
                assert app.task_table.region.bottom == pane.region.bottom
                assert pane.region.bottom == navigation.region.y
                assert navigation.region.bottom == height
                assert app.run_table.max_scroll_x == 0
                assert app.task_table.max_scroll_x == 0

            await pilot.press("g", "enter", "ctrl+end", "enter")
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
                assert f"Task: {report.task_id}" in _detail_text(app).replace(
                    "\n" + " " * 16, ""
                )
                if width < ui.WIDE_TERMINAL_WIDTH:
                    assert table.region.y - app.run_table.region.bottom in (
                        0,
                        1,
                    )
                    assert pane.region.y - table.region.bottom in (0, 1)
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
                    assert pane.region.x == app.task_table.region.right + 1
                    assert pane.region.y == app.run_table.region.y

            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Evidence&#160;49" in app.export_screenshot()
            await pilot.press("shift+tab", "up")
            assert app.task_table.cursor_row == len(tasks) - 2
            assert pane.scroll_offset.y == 0

    asyncio.run(inspect())


def _task_labels(app: ui.MonitorApp) -> list[str]:
    return [
        app.task_table.get_row_at(index)[0].plain
        for index in range(app.task_table.row_count)
    ]


def test_task_group_cycle_and_run_specific_collapse(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Keep manifest order within groups and retain collapse choices by run."""
    tasks = (
        state.Assignment(
            "task-a",
            "task-a",
            "8a8bb7cd-343a-42ad-99b7-d762030857a2",
            1,
            "Alice",
        ),
        state.Assignment(
            "task-b", "task-b", "edbab455-72c7-4a5d-9440-b40bcc0500c0", 1, "Bob"
        ),
        state.Assignment(
            "task-c",
            "task-c",
            "a9f7e979-65d6-4f79-9a52-9102a973b8b9",
            1,
            "Alice",
        ),
        state.Assignment(
            "task-d",
            "task-d",
            "9948c645-c094-4477-94f4-c7acdbeb2bb6",
            1,
            "Unknown",
        ),
        state.Assignment(
            "task-e", "task-e", "cd3dc8b6-cffb-41e4-963d-cbd857ca87da", 1, "Eve"
        ),
    )
    for run_id in ("one", "two"):
        state_writer.write_manifest(
            state.Manifest(
                run_id,
                1,
                (
                    state.Parent(
                        "deliverable",
                        "Deliverable",
                        _fresh_attempts(tasks)
                        if run_id in {"run-three", "two"}
                        else tasks,
                    ),
                ),
            )
        )
    for task, progress, event in (
        (tasks[0], state.Progress.DONE, state.Event.HANDOFF),
        (tasks[2], state.Progress.RUNNING, state.Event.START),
        (tasks[3], state.Progress.BLOCKED, state.Event.BLOCK),
    ):
        state_writer.write_report(
            state.Report(
                run_id="one",
                parent_id="deliverable",
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=progress,
                event=event,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                blockers=("Waiting",)
                if progress == state.Progress.BLOCKED
                else (),
                evidence=("Complete",)
                if progress == state.Progress.DONE
                else (),
                summary="Worker outcome",
                handoff=(
                    state.Handoff.COMPLETED
                    if progress == state.Progress.DONE
                    else None
                ),
            )
        )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 8:
                    break
                await pilot.pause(0.1)
            assert "Status" in str(app.task_table.border_title)
            assert _task_labels(app) == [
                "▾ (1) blocked",
                "  task-d",
                "▾ (1) running",
                "  task-c",
                "▾ (2) planned",
                "  task-b",
                "  task-e",
                "▸ (1) done",
            ]
            widths = tuple(
                column.width for column in app.task_table.ordered_columns
            )
            lines = _rendered_lines(app.task_table)
            header_column = next(
                line.index("▾ (1) blocked")
                for line in lines
                if "▾ (1) blocked" in line
            )
            assert (
                next(line.index("task-d") for line in lines if "task-d" in line)
                == header_column + 2
            )
            assert (
                next(
                    line.index("▸ (1) done")
                    for line in lines
                    if "▸ (1) done" in line
                )
                == header_column
            )
            assert app.run_table.get_row("one")[5].plain == "5"
            assert "Task: task-d" in _detail_text(app)
            await pilot.press("enter", "down", "down", "down", "enter")
            assert "▸ (2) planned" in _task_labels(app)
            assert app.task_table.cursor_row == 4
            assert "Status: planned" in _detail_text(app)
            assert "Total: 2" in _detail_text(app)
            assert "Task: " not in _detail_text(app)
            assert app.focused is app.task_table

            # A selected header has no equivalent row in Workflow mode.
            await pilot.press("g")
            assert "Workflow" in str(app.task_table.border_title)
            assert _task_labels(app) == [task.task_id for task in tasks]
            assert (
                tuple(column.width for column in app.task_table.ordered_columns)
                == widths
            )
            assert (
                next(
                    line.index("task-d")
                    for line in _rendered_lines(app.task_table)
                    if "task-d" in line
                )
                == header_column
            )
            assert "Task: task-a" in _detail_text(app)
            await pilot.press("down", "down")
            assert "Task: task-c" in _detail_text(app)
            await pilot.press("g")
            assert "Status" in str(app.task_table.border_title)
            assert _task_labels(app) == [
                "▾ (1) blocked",
                "  task-d",
                "▾ (1) running",
                "  task-c",
                "▸ (2) planned",
                "▸ (1) done",
            ]
            assert "Task: task-c" in _detail_text(app)
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "task-c"
            )
            assert (
                tuple(column.width for column in app.task_table.ordered_columns)
                == widths
            )

            await pilot.press("shift+tab", "down")
            assert _task_labels(app) == [
                "▾ (5) planned",
                *(f"  {task.task_id}" for task in tasks),
            ]
            await pilot.press("up")
            assert "▸ (2) planned" in _task_labels(app)
            assert "Task: task-d" in _detail_text(app)
            await pilot.press("enter", "ctrl+end", "enter")
            assert "▾ (1) done" in _task_labels(app)
            await pilot.press("shift+tab", "down", "up")
            assert "▾ (1) done" in _task_labels(app)
            assert "▸ (2) planned" in _task_labels(app)
            await pilot.press("ctrl+q")

    asyncio.run(inspect())


def test_group_live_updates_reveal_selection_and_update_hidden_counts(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Update collapsed counts and reveal a selected task moved by reports."""
    tasks = (
        state.Assignment(
            "first", "first", "8a8bb7cd-343a-42ad-99b7-d762030857a2", 1, "Alice"
        ),
        state.Assignment(
            "second",
            "second",
            "693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
            1,
            "Alice",
        ),
        state.Assignment(
            "third", "third", "9d607a66-3f3e-4b0a-90c3-c8d4426640dc", 1, "Bob"
        ),
    )
    state_writer.write_manifest(
        state.Manifest(
            "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    running = state.Report(
        run_id="run",
        parent_id="deliverable",
        task_id="third",
        assignment_id="9d607a66-3f3e-4b0a-90c3-c8d4426640dc",
        revision=1,
        sequence=1,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    state_writer.write_report(running)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 5:
                    break
                await pilot.pause(0.1)
            await pilot.press("enter", "up", "enter")
            assert _task_labels(app) == [
                "▸ (1) running",
                "▾ (2) planned",
                "  first",
                "  second",
            ]
            assert "Status: running" in _detail_text(app)
            await pilot.press("down", "down")
            assert "Task: first" in _detail_text(app)
            untouched = app.task_table.get_cell("second", "Task")
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    task_id="first",
                    assignment_id="8a8bb7cd-343a-42ad-99b7-d762030857a2",
                )
            )
            for _ in range(30):
                if app.task_table.get_row("first")[1].plain == "⚙️ running":
                    break
                await pilot.pause(0.1)
            assert _task_labels(app) == [
                "▾ (2) running",
                "  first",
                "  third",
                "▾ (1) planned",
                "  second",
            ]
            assert "Task: first" in _detail_text(app)
            assert app.task_table.cursor_row == 1
            assert app.task_table.get_cell("second", "Task") is untouched

            # A new Done group begins collapsed even if the run was already
            # visible. Restore the task afterward with a fresh assignment.
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    task_id="second",
                    assignment_id="693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
                    progress=state.Progress.DONE,
                    event=state.Event.HANDOFF,
                    summary="Worker outcome",
                    evidence=("checks",),
                    handoff=state.Handoff.COMPLETED,
                )
            )
            for _ in range(30):
                if "▸ (1) done" in _task_labels(app):
                    break
                await pilot.pause(0.1)
            assert _task_labels(app) == [
                "▾ (2) running",
                "  first",
                "  third",
                "▸ (1) done",
            ]
            assert "Task: first" in _detail_text(app)
            retry = dataclasses.replace(
                tasks[1],
                assignment_id="165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7",
                revision=2,
            )
            state_writer.write_manifest(
                state.Manifest(
                    "run",
                    2,
                    (
                        state.Parent(
                            "deliverable",
                            "Deliverable",
                            (tasks[0], retry, tasks[2]),
                        ),
                    ),
                )
            )
            for _ in range(30):
                if "▾ (1) planned" in _task_labels(app):
                    break
                await pilot.pause(0.1)
            assert "▾ (1) planned" in _task_labels(app)
            assert "Task: first" in _detail_text(app)

            await pilot.press("up", "enter")
            assert _task_labels(app)[0] == "▸ (2) running"
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    task_id="second",
                    assignment_id="165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7",
                    revision=2,
                )
            )
            for _ in range(30):
                if _task_labels(app) == ["▸ (3) running"]:
                    break
                await pilot.pause(0.1)
            assert _task_labels(app) == ["▸ (3) running"]
            assert app.run_table.get_row("run")[5].plain == "3"
            assert "Total: 3" in _detail_text(app)
            assert "Task: " not in _detail_text(app)
            await pilot.resize_terminal(118, 40)
            assert app.task_table.cursor_row == 0
            assert "Total: 3" in _detail_text(app)
            await pilot.press("enter", "down", "enter")
            assert "Task: first" in _detail_text(app)
            assert app.focused is app.query_one("#detail-pane")

    asyncio.run(inspect())


def test_vertical_fields_and_run_total(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep aligned literal details, wrapping and totals across retries."""
    task_id = "task-" + "x" * 59
    attempt_id = str(uuid.uuid4())
    owner = "[bold]Alice | Bob界" + "語" * 18
    assignment = state.Assignment(task_id, task_id, attempt_id, 1, owner)
    manifest = state.Manifest(
        "run",
        1,
        (
            state.Parent(
                "deliverable",
                "Deliverable",
                (
                    assignment,
                    state.Assignment(
                        "second",
                        "second",
                        "693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
                        1,
                        "Bob",
                    ),
                ),
            ),
        ),
    )
    state_writer.write_manifest(
        state.Manifest(
            "other",
            1,
            (
                state.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        state.Assignment(
                            "other",
                            "Other",
                            "367960dd-bcd2-47bc-8d2d-3799ec306bd1",
                            1,
                            "Bob",
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_manifest(manifest)
    report = state.Report(
        run_id="run",
        parent_id="deliverable",
        task_id=task_id,
        assignment_id=attempt_id,
        revision=1,
        sequence=1,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        details="Inspect [italic]outputs | logs",
        evidence=("Artifact | [bold] " + "long" * 40, "finalmarker"),
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            assert [cell.plain for cell in app.run_table.get_row("other")] == [
                "other",
                "1",
                "0",
                "0",
                "0",
                "1",
            ]
            assert [cell.plain for cell in app.run_table.get_row("run")] == [
                "run",
                "1",
                "1",
                "0",
                "0",
                "2",
            ]
            await pilot.press("down", "enter")
            assert app.task_table.get_row(task_id)[1].plain == "⚙️ running"
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            pane.focus()
            for width in (160, 118, 117, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause(0.1)
                details = app.query_one("#details", widgets.Static)
                content = details.content
                assert isinstance(content, text.Text)
                # Inspect the actual rendered widget: Rich may wrap a Text's
                # plain lines differently once the terminal width is applied.
                lines = _rendered_lines(details)
                metadata = lines[: lines.index("Blockers  None reported")]
                labels = [
                    "Task",
                    "Progress",
                    "Run",
                    "Attempt",
                    "Owner",
                    "Latest event",
                    "Last update",
                    "Handoff",
                    "Acceptance",
                    "Review",
                    "Human approval",
                ]
                fields = {}
                for line in metadata:
                    if not line:
                        continue
                    if line[:16].endswith(": "):
                        label = line[:14].strip()
                        fields[label] = line[16:]
                    else:
                        assert line.startswith(" " * 16)
                        fields[label] += line[16:]
                    assert cells.cell_len(line) <= details.size.width
                assert list(fields) == labels
                assert fields["Task"] == task_id
                assert fields["Run"] == "run"
                assert fields["Latest event"] == "start"
                assert fields["Progress"] == "⚙️ running"
                assert fields["Attempt"] == attempt_id
                assert fields["Owner"] == owner
                assert fields["Handoff"] == "Unknown"
                assert fields["Acceptance"] == "unknown"
                assert fields["Review"] == "unknown"
                assert fields["Human approval"] == "unknown"
                assert "│" not in content.plain
                assert report.evidence[0] in content.plain
                assert report.details in content.plain
                await pilot.press("end")
                await pilot.pause(0.3)
                assert "finalmarker" in app.export_screenshot()
                assert pane.max_scroll_x == 0

            await pilot.resize_terminal(24, 40)
            await pilot.pause(0.1)
            lines = _rendered_lines(app.query_one("#details", widgets.Static))
            assert lines[0] == "Task:"
            progress_index = lines.index("Progress:")
            assert "".join(lines[1:progress_index]) == task_id
            assert lines[progress_index + 1] == "⚙️ running"
            await pilot.press("end")
            await pilot.pause(0.3)
            assert "finalmarker" in app.export_screenshot()
            assert pane.max_scroll_x == 0
            await pilot.resize_terminal(42, 40)
            await pilot.press("end")
            await pilot.pause(0.3)

            previous_offset = pane.scroll_offset.y
            state_writer.write_report(
                dataclasses.replace(
                    report,
                    sequence=2,
                    evidence=(
                        *report.evidence,
                        "another-marker",
                    ),
                )
            )
            for _ in range(30):
                if "another-marker" in _detail_text(app):
                    break
                await pilot.pause(0.1)
            assert "another-marker" in _detail_text(app)
            assert pane.scroll_offset.y == previous_offset

            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(
                            manifest.parents[0],
                            tasks=(
                                dataclasses.replace(
                                    assignment,
                                    assignment_id="165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7",
                                    revision=2,
                                ),
                                manifest.parents[0].tasks[1],
                            ),
                        ),
                    ),
                )
            )
            for _ in range(30):
                if app.run_table.get_row("run")[2].plain == "0":
                    break
                await pilot.pause(0.1)
            assert [cell.plain for cell in app.run_table.get_row("run")] == [
                "run",
                "2",
                "0",
                "0",
                "0",
                "2",
            ]
            assert app.task_table.get_row(task_id)[1].plain == "planned"
            content = app.query_one("#details", widgets.Static).content
            assert isinstance(content, text.Text)
            assert "Attempt:" in content.plain
            assert "165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7" in "".join(
                content.plain.split()
            )
            assert "Last update: Unknown" in content.plain
            assert "Evidence  None reported" in content.plain
            await pilot.pause(0.3)
            assert pane.scroll_offset.y == 0

    asyncio.run(inspect())


def test_owner_retry_and_removal_recover_selection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Keep a retried task selected after its owner changes, then lose it."""
    owner = "Bob-" + "long-owner-" * 8
    tasks = (
        state.Assignment(
            "first", "first", "8a8bb7cd-343a-42ad-99b7-d762030857a2", 1, "Alice"
        ),
        state.Assignment(
            "second", "second", "693a9fdd-4c2f-4070-8968-fba0d07ff3c0", 1, owner
        ),
    )
    manifest = state.Manifest(
        "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
    )
    state_writer.write_manifest(manifest)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            await pilot.press("enter")
            assert "Task: first" in _detail_text(app)
            retry = dataclasses.replace(
                tasks[0],
                assignment_id="165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7",
                revision=2,
                owner=owner,
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(
                            manifest.parents[0], tasks=(retry, tasks[1])
                        ),
                    ),
                )
            )
            for _ in range(30):
                if (
                    "Attempt: 165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7"
                    in _detail_text(app)
                ):
                    break
                await pilot.pause(0.1)
            assert _task_labels(app) == [
                "▾ (2) planned",
                "  first",
                "  second",
            ]
            assert "Task: first" in _detail_text(app)
            assert (
                "Attempt: 165e6d21-e0a2-4c9e-bb32-ca05f90e0fa7"
                in _detail_text(app)
            )
            assert app.task_table.get_row("first")[2].plain == owner

            # Valid manifest writes retain prior tasks. Exercise the UI's
            # removal handling separately through its snapshot interface.
            remaining = monitor.TaskSnapshot.from_assignment(tasks[1], None)
            run = monitor.RunSnapshot(
                "run", 3, monitor.Counts(planned=1), (remaining,)
            )
            app.post_message(
                ui.MonitorUpdate(
                    monitor.Delta(
                        monitor.Snapshot((run,)),
                        ("run",),
                        (("run", "first"),),
                        (),
                    )
                )
            )
            await pilot.pause(0.1)
            assert _task_labels(app) == ["▾ (1) planned", "  second"]
            assert app.task_table.cursor_row == 1
            assert "Task: second" in _detail_text(app)
            assert (
                "Attempt: 693a9fdd-4c2f-4070-8968-fba0d07ff3c0"
                in _detail_text(app)
            )

    asyncio.run(inspect())


def test_all_done_run_and_literal_owners(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Start an all-done run on its header and preserve owner values."""
    tasks = (
        state.Assignment(
            "missing",
            "missing",
            "8a8bb7cd-343a-42ad-99b7-d762030857a2",
            1,
            "Unknown",
        ),
        state.Assignment(
            "assigned",
            "assigned",
            "693a9fdd-4c2f-4070-8968-fba0d07ff3c0",
            1,
            "(no owner)",
        ),
    )
    state_writer.write_manifest(
        state.Manifest(
            "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    for task in tasks:
        state_writer.write_report(
            state.Report(
                run_id="run",
                parent_id="deliverable",
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=state.Progress.DONE,
                event=state.Event.HANDOFF,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                summary="Worker outcome",
                evidence=("checks",),
                handoff=state.Handoff.COMPLETED,
            )
        )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(118, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 1:
                    break
                await pilot.pause(0.1)
            # Static's auto height is assigned during the screen refresh,
            # which can follow completion of the table row update.
            await pilot.pause()
            assert _task_labels(app) == ["▸ (2) done"]
            header_lines = _rendered_lines(app.task_table)
            assert any("▸ (2) done" in line for line in header_lines)
            details = app.query_one("#details", widgets.Static)
            lines = _rendered_lines(details)
            assert "Status: done" in lines
            assert " Total: 2" in lines
            assert "Collapsed" in lines
            assert app.task_table.cursor_row == 0
            await pilot.press("enter", "g")
            assert _task_labels(app) == ["missing", "assigned"]
            assert "Task: missing" in _detail_text(app)
            assert "Owner: Unknown" in _detail_text(app)
            await pilot.press("down", "g")
            assert _task_labels(app) == [
                "▾ (2) done",
                "  missing",
                "  assigned",
            ]
            assert "Owner: (no owner)" in _detail_text(app)
            assert app.task_table.get_row("assigned")[2].plain == "(no owner)"
            await pilot.press("ctrl+home", "enter")
            assert _task_labels(app) == ["▸ (2) done"]
            assert app.run_table.get_row("run")[5].plain == "2"
            await pilot.press("enter", "down")
            assert "Task: missing" in _detail_text(app)

    asyncio.run(inspect())


def test_large_collapse_preserves_surviving_cells(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Bulk removal retains unaffected cell contents and header selection."""
    tasks = tuple(
        state.Assignment(
            f"task-{index}", f"task-{index}", str(uuid.uuid4()), 1, "Alice"
        )
        for index in range(40)
    ) + (
        state.Assignment(
            "other", "other", "ae18461d-0e9a-43d0-913b-e1cef03afc01", 1, "Bob"
        ),
    )
    state_writer.write_manifest(
        state.Manifest(
            "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    state_writer.write_report(
        state.Report(
            run_id="run",
            parent_id="deliverable",
            task_id="other",
            assignment_id="ae18461d-0e9a-43d0-913b-e1cef03afc01",
            revision=1,
            sequence=1,
            progress=state.Progress.RUNNING,
            event=state.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(42, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 2:
                    break
                await pilot.pause(0.1)
            untouched = app.task_table.get_cell("other", "Task")
            await pilot.press("enter", "down", "right")
            await pilot.pause(0.3)
            pan_x = app.task_table.scroll_offset.x
            assert pan_x > 0
            await pilot.press("enter")
            await pilot.pause(0.3)
            assert app.task_table.scroll_offset.x == pan_x
            assert _task_labels(app) == [
                "▾ (1) running",
                "  other",
                "▸ (40) planned",
            ]
            assert app.task_table.get_cell("other", "Task") is untouched
            assert app.task_table.cursor_row == 2
            assert "Status: planned" in _detail_text(app)
            await pilot.press("enter")
            assert app.task_table.row_count == len(tasks) + 2
            assert app.task_table.get_cell("other", "Task") is untouched

    asyncio.run(inspect())


def test_drag_panes_across_layouts(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Drag outside handles, clamp pane sizes and retain data during updates."""
    tasks = tuple(
        state.Assignment(
            f"task-{i}", f"task-{i}", str(uuid.uuid4()), 1, "worker"
        )
        for i in range(30)
    )
    state_writer.write_manifest(
        state.Manifest(
            "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    report = state.Report(
        run_id="run",
        parent_id="deliverable",
        task_id=tasks[-1].task_id,
        assignment_id=tasks[-1].assignment_id,
        revision=1,
        sequence=1,
        progress=state.Progress.RUNNING,
        event=state.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=tuple(f"Evidence line {i}" for i in range(60)),
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 2:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks) + 2
            await pilot.press("g", "enter", "ctrl+end", "enter", "pagedown")
            await pilot.pause(0.3)
            table = app.task_table
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            run_divider = app.query_one("#run-divider")
            detail_divider = app.query_one("#detail-divider")
            assert app.focused is pane
            assert pane.scroll_offset.y > 0
            first = table.get_row(tasks[0].task_id)[0]
            assert run_divider.region.y == 7
            await pilot.mouse_down(run_divider, offset=(3, 0))
            assert app.mouse_captured is run_divider
            await pilot.hover(offset=(3, 12))
            assert app.run_table.region.height == 12
            await pilot.mouse_up(offset=(119, 12))
            assert app.mouse_captured is None
            assert app.run_table.region.height == 12
            # Width changes must update columns without replacing rows.
            await pilot.mouse_down(detail_divider, offset=(0, 5))
            assert app.mouse_captured is detail_divider
            await pilot.hover(offset=(42, 5))
            assert table.region.width == 42
            assert table.get_row(tasks[0].task_id)[0] is first
            for seq in range(2, 8):
                state_writer.write_report(
                    dataclasses.replace(
                        report,
                        sequence=seq,
                        event=state.Event.PROGRESS,
                        evidence=(*report.evidence, f"Latest evidence {seq}"),
                    )
                )
            for _ in range(30):
                if "Latest evidence 7" in _detail_text(app):
                    break
                await pilot.pause(0.1)
            assert "Latest evidence 7" in _detail_text(app)
            assert app.mouse_captured is detail_divider
            await pilot.mouse_up(offset=(0, 5))
            assert app.mouse_captured is None
            assert table.region.width == ui.MIN_RESIZABLE_TABLE_WIDTH
            assert app.focused is pane
            assert table.cursor_row == len(tasks) - 1
            assert pane.scroll_offset.y > 0
            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Latest&#160;evidence&#160;7" in app.export_screenshot()
            # Releasing outside the other extreme leaves usable details.
            await pilot.mouse_down(detail_divider, offset=(0, 5))
            await pilot.mouse_up(offset=(119, 5))
            assert pane.region.width == ui.MIN_DETAIL_WIDTH
            assert app.mouse_captured is None
            wide_width = table.region.width
            # Escape restores the pre-drag width and stops stale motion.
            await pilot.mouse_down(detail_divider, offset=(0, 5))
            await pilot.hover(offset=(50, 5))
            assert table.region.width == 50
            await pilot.press("escape")
            assert app.mouse_captured is None
            await pilot.hover(offset=(70, 5))
            assert table.region.width == wide_width
            # Changing from wide to stacked mid-drag releases capture.
            await pilot.mouse_down(detail_divider, offset=(0, 5))
            await pilot.resize_terminal(117, 40)
            assert app.mouse_captured is None
            assert table.region.width == 117
            default_extent = detail_divider.region.y
            await pilot.hover(offset=(50, default_extent + 3))
            assert detail_divider.region.y == default_extent
            await pilot.mouse_down(detail_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 0))
            assert app.mouse_captured is None
            assert app.run_table.region.height >= ui.TABLE_MIN_HEIGHT
            assert table.region.height >= ui.TABLE_MIN_HEIGHT
            await pilot.mouse_down(detail_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 39))
            assert pane.region.height == ui.DETAIL_MIN_HEIGHT
            stacked_extent = detail_divider.region.y
            await pilot.mouse_down(run_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 39))
            assert table.region.height >= ui.TABLE_MIN_HEIGHT
            stacked_run = app.run_table.region.height
            assert app.focused is pane
            assert table.cursor_row == len(tasks) - 1
            await pilot.resize_terminal(118, 40)
            assert table.region.width == wide_width - 2
            assert app.run_table.region.height == 12
            await pilot.resize_terminal(120, 40)
            assert table.region.width == wide_width
            await pilot.resize_terminal(117, 40)
            assert detail_divider.region.y == stacked_extent
            assert app.run_table.region.height == stacked_run
            assert app.focused is pane

    asyncio.run(inspect())


def test_keyboard_resize_and_reset(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Resize both dividers without moving selection or keyboard focus."""
    tasks = tuple(
        state.Assignment(
            f"task-{i}", f"task-{i}", str(uuid.uuid4()), 1, "worker"
        )
        for i in range(8)
    )
    state_writer.write_manifest(
        state.Manifest(
            "run", 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 1:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks) + 1
            await pilot.press("enter", "down")
            table = app.task_table
            navigation = app.query_one("#navigation", widgets.Static)
            pane = app.query_one("#detail-pane")
            cursor = table.cursor_row
            default_width = table.region.width
            default_run = app.run_table.region.height
            await pilot.press("r", "down", "down", "tab", "left", "left")
            assert app.run_table.region.height == default_run + 2
            assert table.region.width == default_width - 2
            assert "Resize Details ←→" in str(navigation.content)
            assert table.cursor_row == cursor
            assert app.focused is table
            await pilot.press("escape", "right")
            await pilot.pause(0.3)
            assert table.scroll_offset.x > 0
            await pilot.press("r", "down", "escape")
            assert table.scroll_offset.x > 0
            await pilot.press("r", "0", "escape")
            assert app.run_table.region.height == default_run
            assert table.region.width == default_width
            await pilot.press("down")
            assert table.cursor_row == cursor + 1
            await pilot.resize_terminal(80, 40)
            default_run = app.run_table.region.height
            default_detail = pane.region.height
            await pilot.press("r", "down", "tab", "up", "up", "escape")
            assert app.run_table.region.height == default_run + 1
            assert pane.region.height == default_detail + 2
            await pilot.press("r", "0", "escape")
            assert app.run_table.region.height == default_run
            assert pane.region.height == default_detail
            assert app.focused is table
            assert table.cursor_row == cursor + 1

    asyncio.run(inspect())

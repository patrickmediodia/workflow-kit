"""Exercise the read-only terminal's navigation and live data rendering."""

import asyncio
import dataclasses
import datetime
import hashlib
import pathlib
from typing import cast
import uuid

import pytest
from rich import cells
from rich import console
from rich import style
from rich import text
from textual import containers
from textual import geometry
from textual import widget
from textual import widgets
from textual.widgets import data_table

from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import content
from workflow_kit.monitoring.tui import narrative
from workflow_kit.monitoring.tui import panes
from workflow_kit.monitoring.tui import tree
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def _attempt(label: str) -> str:
    """Build repeatable UUID4 fixtures for named attempts.

    Returns:
        A deterministic UUID4 string derived from the label.
    """
    return str(
        uuid.UUID(bytes=hashlib.sha256(label.encode()).digest()[:16], version=4)
    )


def _fresh_tasks(
    tasks: tuple[models.Assignment, ...],
) -> tuple[models.Assignment, ...]:
    """Assign independent attempts when another run has the same tasks.

    Returns:
        Copies of the tasks with newly generated assignment IDs.
    """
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


def _assert_screen_cell_width(app: ui.MonitorApp) -> None:
    # Some terminals measure emoji presentation selectors independently of
    # their preceding glyph. Ensure the frame fits under either width policy.
    for strip in app.screen._compositor.render_strips():
        width = sum(cells.get_character_cell_size(char) for char in strip.text)
        assert width == strip.cell_length == app.size.width, strip.text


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
        models.Assignment("first", "first", _attempt("a1"), 1, "Alice"),
        models.Assignment("second", "second", _attempt("a2"), 1, "Bob"),
    )
    with store.writer() as owner:
        owner.write_manifest(
            models.Manifest(
                "initial",
                1,
                (models.Parent("deliverable", "Deliverable", tasks),),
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

            # Delayed events may refer to missing or previously highlighted
            # rows; they must not change selection or steal focus.
            table = app.task_table
            for key in (
                cast(data_table.RowKey, None),
                data_table.RowKey("missing"),
                data_table.RowKey("first"),
            ):
                app.post_message(
                    widgets.DataTable.RowHighlighted(table, 1, key)
                )
                app.post_message(widgets.DataTable.RowSelected(table, 1, key))
            await pilot.pause()
            assert app.focused is table
            assert "Task: second" in _detail_text(app)

            (tmp_path / "initial" / models.STATE_NAME).unlink()
            (tmp_path / "initial").rmdir()
            for _ in range(30):
                if app.run_table.row_count == 0:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 0
            assert app.task_table.row_count == 0
            assert "initial" not in app._tree.run_indexes
            assert "initial" not in app._tree.collapse_recovery
            assert _detail_text(app).startswith("No tasks available\n")
            await pilot.press("up", "down", "enter")
            assert app.focused is app.task_table
            await pilot.press("shift+tab", "up", "down", "enter")
            assert app.focused is app.run_table

            with store.writer() as owner:
                owner.write_manifest(
                    models.Manifest(
                        "restored",
                        1,
                        (
                            models.Parent(
                                "deliverable",
                                "Deliverable",
                                _fresh_tasks(tasks),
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
            assert "Run ID: restored" in _detail_text(app)
            assert "Task: second" in _detail_text(app)

    asyncio.run(navigate())


def test_navigation_and_live_updates(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Use the keyboard to inspect assignments, unknowns and worker handoff."""
    store = storage.StateStore(tmp_path)
    state_writer.write_manifest(
        models.Manifest(
            "one",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "first", "first", _attempt("a1"), 1, "Alice"
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_manifest(
        models.Manifest(
            "two",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "second", "second", _attempt("b1"), 1, "Bob"
                        ),
                        models.Assignment(
                            "third",
                            "third",
                            _attempt("c1"),
                            1,
                            "[red]Carol\x1b]0;",
                        ),
                    ),
                ),
            ),
        )
    )
    report = models.Report(
        run_id="two",
        parent_id="deliverable",
        task_id="third",
        assignment_id=_attempt("c1"),
        revision=1,
        sequence=4,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=("checks passed [bold]",),
        details="Review independently",
        blockers=("Waiting for approval",),
        summary="Work reported",
        handoff=models.Handoff.COMPLETED,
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
            assert "Evidence: None reported" in _detail_text(app)
            assert (
                app.task_table.get_cell("third", "Handoff").plain == "Unknown"
            )
            start = dataclasses.replace(
                report,
                sequence=1,
                progress=models.Progress.RUNNING,
                event=models.Event.START,
                handoff=None,
                evidence=(),
                blockers=(),
            )
            reports_and_labels = (
                (start, "In progress"),
                (
                    dataclasses.replace(
                        start,
                        sequence=2,
                        progress=models.Progress.BLOCKED,
                        event=models.Event.BLOCK,
                        blockers=("Waiting for approval",),
                    ),
                    "Unknown",
                ),
                (
                    dataclasses.replace(
                        start,
                        sequence=3,
                        event=models.Event.HANDOFF,
                        handoff=models.Handoff.NEEDS_DECISION,
                    ),
                    "Needs decision",
                ),
            )
            for current, label in reports_and_labels:
                state_writer.write_report(current)
                for _ in range(30):
                    if (
                        app.task_table.get_cell("third", "Handoff").plain
                        == label
                    ):
                        break
                    await pilot.pause(0.1)
                assert (
                    app.task_table.get_cell("third", "Handoff").plain == label
                )
                assert f"Handoff: {label}" in _detail_text(app)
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
            assert "Evidence: 1 reported" in detail
            assert "Evidence\n  • checks passed [bold]" in detail
            assert "Details\nReview independently" in detail
            assert "Blockers\n  • Waiting for approval" in detail
            assert "Acceptance: unknown" in detail
            assert "Review: unknown" in detail
            assert "Human approval: unknown" in detail
            assert "\x1b" not in detail

    asyncio.run(navigate())
    assert store.read_current_report("two", _attempt("c1")) == report


def test_live_cell_updates_keep_layout_and_selection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Update shorter values and retry owners with fixed-width columns."""
    tasks = (
        models.Assignment("first", "first", _attempt("a1"), 1, "Alice"),
        models.Assignment(
            "second", "second", _attempt("a2"), 1, "A-long-worker-name"
        ),
    )
    manifest = models.Manifest(
        "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
    )
    state_writer.write_manifest(manifest)
    report = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id="second",
        assignment_id=_attempt("a2"),
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    state_writer.write_report(report)

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 3
            await pilot.press("enter", "down", "enter")
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "second"
            )
            assert app.task_table.get_row("second")[1].plain == "⚙ running"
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
                    progress=models.Progress.DONE,
                    event=models.Event.HANDOFF,
                    summary="Work reported",
                    evidence=("Checks recorded",),
                    handoff=models.Handoff.COMPLETED,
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
            retry = models.Assignment(
                "second", "second", _attempt("a3"), 2, "Bob"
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
        models.Manifest(
            "run",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "task-one", "task-one", _attempt("a1"), 1, "Alice"
                        ),
                        models.Assignment(
                            "task-two", "task-two", _attempt("a2"), 1, "Bob"
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="deliverable",
            task_id="task-one",
            assignment_id=_attempt("a1"),
            revision=1,
            sequence=1,
            progress=models.Progress.BLOCKED,
            event=models.Event.HANDOFF,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
            evidence=("Evidence entry one", "Evidence entry two [bold]"),
            details="Run checks\nReview results",
            blockers=("Waiting for approval",),
            summary="Work reported",
            handoff=models.Handoff.NEEDS_DECISION,
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 3:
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
                "E",
                "Home",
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


def test_evidence_shortcut_jumps_to_list_and_returns_to_report(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Read populated and empty evidence, preserving the selected task."""
    tasks = (
        models.Assignment(
            "first", "Produce evidence", _attempt("a1"), 1, "Alice"
        ),
        models.Assignment(
            "second", "Waiting for work", _attempt("a2"), 1, "Bob"
        ),
    )
    state_writer.write_manifest(
        models.Manifest("run", 1, (models.Parent("parent", "Work", tasks),))
    )
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="parent",
            task_id="first",
            assignment_id=tasks[0].assignment_id,
            revision=1,
            sequence=1,
            progress=models.Progress.RUNNING,
            event=models.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
            details="## Evidence\n\nNarrative heading",
            evidence=tuple(f"Artifact {i:02d}" for i in range(25)),
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            await pilot.press("enter")
            assert app.focused is app.task_table
            for width in (160, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause()
                assert "Evidence: 25 reported" in _detail_text(app)
                await pilot.press("e")
                await pilot.pause()
                assert app.focused is not None
                assert app.focused.id == pane.id
                assert app.task_table.cursor_row == 1
                assert pane.scroll_offset.y > 0
                assert "Artifact&#160;00" in app.export_screenshot()
                await pilot.press("end")
                await pilot.wait_for_scheduled_animations()
                assert "Artifact&#160;24" in app.export_screenshot()
                await pilot.press("home")
                await pilot.wait_for_scheduled_animations()
                assert pane.scroll_offset.y == 0
                assert "Produce&#160;evidence" in app.export_screenshot()
                await pilot.press("shift+tab")
                assert app.focused is app.task_table

            await pilot.press("down", "e")
            await pilot.pause()
            assert app.focused is not None
            assert app.focused.id == pane.id
            assert app.task_table.cursor_row == 2
            assert "Evidence: None reported" in _detail_text(app)
            screenshot = app.export_screenshot()
            assert ">Evidence</text>" in screenshot
            assert "None&#160;reported" in screenshot
            await pilot.press("home")
            await pilot.wait_for_scheduled_animations()
            assert pane.scroll_offset.y == 0
            assert "Waiting&#160;for&#160;work" in app.export_screenshot()
            await pilot.press("shift+tab", "ctrl+home", "e")
            assert app.focused is app.task_table
            assert app.task_table.cursor_row == 0

    asyncio.run(inspect())


def test_selection_survives_live_row_rebuilds(tmp_path: pathlib.Path) -> None:
    """Keep the highlighted run and task while other manifest rows change."""
    store = storage.StateStore(tmp_path)
    tasks = (
        models.Assignment(
            "task-one", "task-one", _attempt("attempt-one"), 1, "Alice"
        ),
        models.Assignment(
            "task-two", "task-two", _attempt("attempt-two"), 1, "Bob"
        ),
    )
    with store.writer() as owner:
        for run_id in ("run-three", "run-two"):
            owner.write_manifest(
                models.Manifest(
                    run_id,
                    1,
                    (
                        models.Parent(
                            "deliverable",
                            "Deliverable",
                            tasks
                            if run_id == "run-two"
                            else _fresh_tasks(tasks),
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
            # These unselected names can appear only in table cells.
            # Inspect rendered content, since table model values may be whole
            # even when the terminal clips them to their header widths.
            screenshot = app.export_screenshot()
            assert "Deliverable" in screenshot
            assert "task-two" in screenshot
            await pilot.press("down", "enter", "down", "enter")
            assert "Run ID: run-two" in _detail_text(app)
            assert "Task: task-two" in _detail_text(app)

            with store.writer() as owner:
                owner.write_manifest(
                    models.Manifest(
                        "run-one",
                        1,
                        (
                            models.Parent(
                                "deliverable",
                                "Deliverable",
                                _fresh_tasks(tasks),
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

            (tmp_path / "run-three" / models.STATE_NAME).unlink()
            (tmp_path / "run-three").rmdir()
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            await pilot.pause(0.1)
            assert app.run_table.cursor_row == 1
            assert app.task_table.cursor_row == 2
            assert "Run ID: run-two" in _detail_text(app)
            assert "Task: task-two" in _detail_text(app)

            added_task = models.Assignment(
                "task-new", "task-new", _attempt("attempt-new"), 1, "Cara"
            )
            with store.writer() as owner:
                owner.write_manifest(
                    models.Manifest(
                        "run-two",
                        2,
                        (
                            models.Parent(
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


def test_duplicate_and_long_titles_keep_identity_on_manifest_update(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Navigate identical title cells and refresh names after parents expand."""
    title = "Duplicate [bold] title" + " with longer description" * 6
    tasks = (
        models.Assignment("first", title, _attempt("a1"), 1, "Alice"),
        models.Assignment(
            "second",
            title.replace(" title", "\u2028title"),
            _attempt("a2"),
            1,
            "Bob",
        ),
    )
    parent = models.Parent("primary", "Prepare [green] work", tasks)
    manifest = models.Manifest("run-one", 1, (parent,))
    state_writer.write_manifest(manifest)
    state_writer.write_manifest(
        models.Manifest(
            "run-two",
            1,
            (dataclasses.replace(parent, tasks=_fresh_tasks(tasks)),),
        )
    )
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
            await pilot.pause()
            assert [
                app.run_table.get_row(run_id)[0].plain
                for run_id in ("run-one", "run-two")
            ] == [parent.title, parent.title]
            assert _task_labels(app) == [
                "▾ 0/2 Prepare [green] work",
                f"  {title}",
                f"  {title}",
            ]
            assert "Task ID: first" in _detail_text(app)
            await pilot.press("down", "enter", "down")
            assert "Run ID: run-two" in _detail_text(app)
            assert "Task ID: second" in _detail_text(app)
            assert "Owner: Bob" in _detail_text(app)
            await pilot.press("g")
            assert _task_labels(app) == [title, title]
            assert "Task ID: second" in _detail_text(app)
            await pilot.press("shift+tab", "up", "enter", "down")
            assert "Run ID: run-one" in _detail_text(app)
            assert "Task ID: second" in _detail_text(app)

            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        parent,
                        models.Parent(
                            "verify",
                            "Verify work",
                            (
                                models.Assignment(
                                    "third", "Verify", _attempt("a3"), 1, "Cara"
                                ),
                            ),
                        ),
                    ),
                )
            )
            app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
            await pilot.pause()
            name = "Prepare [green] work + 1 more"
            assert app.run_table.get_row("run-one")[0].plain == name
            assert f"Run: {name}" in _detail_text(app)
            assert "Task ID: second" in _detail_text(app)
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "second"
            )

            for width in (118, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause()
                _assert_screen_cell_width(app)
                detail = _detail_text(app).replace("\n" + " " * 16, "")
                assert f"Task: {title}" in detail
                assert "Task ID: second" in detail
                assert "Run ID: run-one" in detail

    asyncio.run(inspect())


def test_age_clock_repaints_visible_details(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refresh age buckets at both equal and different display widths."""
    state_writer.write_manifest(
        models.Manifest(
            "run",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "task", "task", _attempt("a1"), 1, "Bob"
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="deliverable",
            task_id="task",
            assignment_id=_attempt("a1"),
            revision=1,
            sequence=1,
            progress=models.Progress.RUNNING,
            event=models.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )
    age = "<5s ago"
    monkeypatch.setattr(content, "age", lambda _timestamp: age)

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
        assert content.age(timestamp) == expected


def test_responsive_layout_and_resize(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Reflow the workspace at runtime with the same selection and focus."""
    tasks = tuple(
        models.Assignment(
            f"verify-results-{index:02}",
            f"verify-results-{index:02}",
            _attempt(f"attempt-{index:02}"),
            1,
            "verification-worker",
        )
        for index in range(60)
    )
    state_writer.write_manifest(
        models.Manifest(
            "demo-report-recovery",
            1,
            (models.Parent("deliverable", "Deliverable", tasks),),
        )
    )
    report = models.Report(
        run_id="demo-report-recovery",
        parent_id="deliverable",
        task_id=tasks[-1].task_id,
        assignment_id=tasks[-1].assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.BLOCKED,
        event=models.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        evidence=tuple(
            f"Evidence {index:02} from independent verification"
            for index in range(50)
        ),
        details="Resume after reviewing the long evidence list",
        blockers=("Waiting for approval",),
        summary="Work reported",
        handoff=models.Handoff.NEEDS_DECISION,
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 1:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks) + 1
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
                if width < panes.WIDE_TERMINAL_WIDTH:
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


def test_work_cycle_and_run_specific_collapse(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Show declared hierarchy, full parent details and per-run choices."""
    tasks = (
        models.Assignment("task-a", "First", _attempt("a1"), 1, "Alice"),
        models.Assignment("task-b", "Second", _attempt("b1"), 1, "Bob"),
        models.Assignment("task-c", "Verify", _attempt("c1"), 1, "Cara"),
        models.Assignment("task-d", "Publish", _attempt("d1"), 1, "Dan"),
    )
    parents = (
        models.Parent("complete", "Completed work", tasks[:1]),
        models.Parent("delivery", "Prepare [bold] delivery", tasks[1:3]),
        models.Parent("publish", "Publication", tasks[3:]),
    )
    for run_id in ("one", "two"):
        run_parents = (
            parents
            if run_id == "one"
            else tuple(
                dataclasses.replace(parent, tasks=_fresh_tasks(parent.tasks))
                for parent in parents
            )
        )
        state_writer.write_manifest(models.Manifest(run_id, 1, run_parents))
    for parent_id, task, progress, event in (
        ("complete", tasks[0], models.Progress.DONE, models.Event.HANDOFF),
        ("delivery", tasks[2], models.Progress.BLOCKED, models.Event.BLOCK),
    ):
        state_writer.write_report(
            models.Report(
                run_id="one",
                parent_id=parent_id,
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=progress,
                event=event,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED
                if progress == models.Progress.DONE
                else None,
            )
        )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(180, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 6:
                    break
                await pilot.pause(0.1)
            labels = [
                "▸ 1/1 Completed work",
                "▾ 0/2 Prepare [bold] delivery",
                "  Second",
                "  Verify",
                "▾ 0/1 Publication",
                "  Publish",
            ]
            assert "Work" in str(app.task_table.border_title)
            assert _task_labels(app) == labels
            assert "Task: Second" in _detail_text(app)
            assert "Task ID: task-b" in _detail_text(app)
            assert "Parent: Prepare [bold] delivery" in _detail_text(app)
            assert "Parent ID: delivery" in _detail_text(app)
            assert "Run: Completed work + 2 more" in _detail_text(app)
            assert "Run ID: one" in _detail_text(app)
            details = app.query_one("#details", widgets.Static)
            child = details.content
            assert isinstance(child, text.Text)
            child_column = child.plain.splitlines()[0].index("Second")
            assert (
                app.task_table.get_row("parent:delivery")[1].plain
                == "1 blocked"
            )
            lines = _rendered_lines(app.task_table)
            header_column = next(
                line.index("▸ 1/1") for line in lines if "▸ 1/1" in line
            )
            assert (
                next(line.index("Second") for line in lines if "Second" in line)
                == header_column + 2
            )
            await pilot.press("enter", "up", "enter")
            assert _task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            detail = _detail_text(app)
            assert "Parent: Prepare [bold] delivery" in detail
            assert "Done/total: 0/2" in detail
            assert "Planned: 1" in detail
            assert "Running: 0" in detail
            assert "Blocked: 1" in detail
            assert (
                "\n\nBlocked tasks\n  • Verify (task-c)\n\nCollapsed" in detail
            )
            assert "Attempt:" not in detail
            parent = details.content
            assert isinstance(parent, text.Text)
            assert parent.plain.splitlines()[0].index("Prepare") == child_column
            assert parent.plain.startswith(
                "        Parent: Prepare [bold] delivery\n"
            )
            output = console.Console()
            assert parent.get_style_at_offset(
                output, child_column
            ) == child.get_style_at_offset(output, child_column)
            assert parent.get_style_at_offset(output, child_column).bold
            assert parent.get_style_at_offset(output, 8).dim
            for progress in models.Progress:
                label = progress.value.capitalize()
                value_offset = detail.index(f"{label}: ") + len(label) + 2
                assert parent.get_style_at_offset(
                    output, value_offset
                ) == style.Style.parse(content.PROGRESS_STYLES[progress])
            assert parent.get_style_at_offset(
                output, detail.index("Blocked tasks")
            ) == style.Style.parse(content.DETAIL_HEADING_STYLE)
            assert parent.get_style_at_offset(
                output, detail.index("Enter on the parent")
            ).dim
            assert app.focused is app.task_table

            await pilot.resize_terminal(118, 40)
            await pilot.pause()
            lines = _rendered_lines(details)
            title_line = next(
                i for i, line in enumerate(lines) if "Parent:" in line
            )
            assert lines[title_line + 1].startswith(" " * child_column)
            assert (
                lines[title_line][child_column:]
                + lines[title_line + 1][child_column:]
                == parents[1].title
            )
            divider = app.query_one("#detail-divider")
            await pilot.mouse_down(divider, offset=(0, 5))
            await pilot.mouse_up(offset=(117, 5))
            await pilot.pause()
            lines = _rendered_lines(details)
            assert lines[:2] == ["Parent:", parents[1].title]
            assert "Parent ID:" in lines
            assert "delivery" in lines
            assert all(
                cells.cell_len(line) <= details.size.width for line in lines
            )
            await pilot.press("r", "0", "escape")
            await pilot.resize_terminal(180, 40)
            assert app.focused is app.task_table
            await pilot.press("g", "ctrl+home")
            assert "Workflow" in str(app.task_table.border_title)
            assert _task_labels(app) == [task.title for task in tasks]
            assert "Task: First" in _detail_text(app)
            await pilot.press("down", "down")
            assert "Task: Verify" in _detail_text(app)
            await pilot.press("g")
            assert _task_labels(app) == labels
            assert "Task: Verify" in _detail_text(app)
            await pilot.press("ctrl+end")
            assert _task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            assert "Task: Publish" in _detail_text(app)
            # Explicit collapse remains remembered after selecting another run.
            await pilot.press("shift+tab", "down")
            assert app.task_table.row_count == 7
            await pilot.press("up")
            assert _task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            await pilot.press("enter", "ctrl+home", "enter")
            assert _task_labels(app)[0] == "▾ 1/1 Completed work"
            await pilot.press("shift+tab", "down", "up")
            assert _task_labels(app)[0] == "▾ 1/1 Completed work"
            assert _task_labels(app)[2] == "▸ 0/2 Prepare [bold] delivery"

            # A new blocker must reveal a collapsed parent even when its run
            # is inactive and the operator is using the other view.
            await pilot.press("down", "g")
            state_writer.write_report(
                models.Report(
                    run_id="one",
                    parent_id="delivery",
                    task_id="task-b",
                    assignment_id=_attempt("b1"),
                    revision=1,
                    sequence=1,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                    updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                )
            )
            for _ in range(30):
                if app.run_table.get_row("one")[3].plain == "2":
                    break
                await pilot.pause(0.1)
            assert app.run_table.get_row("one")[3].plain == "2"
            await pilot.press("up", "g")
            assert _task_labels(app)[2] == "▾ 0/2 Prepare [bold] delivery"
            assert (
                app.task_table.get_row("parent:delivery")[1].plain
                == "2 blocked"
            )

    asyncio.run(inspect())


def test_work_live_updates_reveal_blockers_and_renewed_work(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Auto-collapse completed parents, reopen on retry and new blockers."""
    tasks = (
        models.Assignment("first", "First task", _attempt("a1"), 1, "Alice"),
        models.Assignment("second", "Second task", _attempt("a2"), 1, "Bob"),
        models.Assignment("third", "Third task", _attempt("a3"), 1, "Cara"),
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:2]),
        models.Parent("secondary", "Secondary", tasks[2:]),
    )
    state_writer.write_manifest(models.Manifest("run", 1, parents))
    first = models.Report(
        run_id="run",
        parent_id="primary",
        task_id="first",
        assignment_id=_attempt("a1"),
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    state_writer.write_report(first)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(100, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 5:
                    break
                await pilot.pause(0.1)
            untouched = app.task_table.get_cell("third", "Task")
            await pilot.press("enter", "up", "enter")
            assert _task_labels(app) == [
                "▸ 0/2 Primary",
                "▾ 0/1 Secondary",
                "  Third task",
            ]
            blocked = dataclasses.replace(
                first,
                sequence=2,
                progress=models.Progress.BLOCKED,
                event=models.Event.BLOCK,
                blockers=("Review pending",),
            )
            state_writer.write_report(blocked)
            for _ in range(30):
                if app.task_table.row_count == 5:
                    break
                await pilot.pause(0.1)
            assert "Blocked tasks\n  • First task (first)" in _detail_text(app)
            assert app.task_table.cursor_row == 0
            assert "Attempt:" not in _detail_text(app)
            assert app.task_table.get_cell("third", "Task") is untouched

            await pilot.press("ctrl+end")
            assert "Task: Third task" in _detail_text(app)
            done = dataclasses.replace(
                first,
                sequence=3,
                progress=models.Progress.DONE,
                event=models.Event.HANDOFF,
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED,
            )
            state_writer.write_report(done)
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    task_id="second",
                    assignment_id=_attempt("a2"),
                    sequence=1,
                )
            )
            for _ in range(30):
                if _task_labels(app)[0] == "▸ 2/2 Primary":
                    break
                await pilot.pause(0.1)
            assert _task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Task: Third task" in _detail_text(app)
            assert app.task_table.cursor_row == 2
            retry = dataclasses.replace(
                tasks[0],
                assignment_id=_attempt("retry"),
                revision=2,
                owner="New owner",
            )
            state_writer.write_manifest(
                models.Manifest(
                    "run",
                    2,
                    (
                        dataclasses.replace(
                            parents[0], tasks=(retry, tasks[1])
                        ),
                        parents[1],
                    ),
                )
            )
            for _ in range(30):
                if _task_labels(app)[0] == "▾ 1/2 Primary":
                    break
                await pilot.pause(0.1)
            assert _task_labels(app)[0] == "▾ 1/2 Primary"
            assert app.task_table.get_row("first")[2].plain == "New owner"
            assert app.task_table.get_cell("third", "Task") is untouched
            assert app.task_table.cursor_row == 4
            assert "Task: Third task" in _detail_text(app)
            await pilot.press("ctrl+home", "down")
            assert f"Attempt: {_attempt('retry')}" in _detail_text(app).replace(
                "\n" + " " * 16, ""
            )
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    assignment_id=_attempt("retry"),
                    revision=2,
                    sequence=1,
                )
            )
            for _ in range(30):
                if app.run_table.get_row("run")[4].plain == "2":
                    break
                await pilot.pause(0.1)
            assert _task_labels(app)[0] == "▾ 2/2 Primary"
            assert f"Attempt: {_attempt('retry')}" in _detail_text(app).replace(
                "\n" + " " * 16, ""
            )
            # Leaving a selected completed leaf restores automatic collapse
            # immediately, without waiting for another monitor delta.
            await pilot.press("ctrl+end")
            assert _task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Task: Third task" in _detail_text(app)
            assert app.focused is app.task_table
            await pilot.press("ctrl+home", "enter", "ctrl+end")
            assert _task_labels(app)[0] == "▾ 2/2 Primary"
            assert "Task: Third task" in _detail_text(app)
            await pilot.press("ctrl+home", "enter")
            assert _task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Attempt:" not in _detail_text(app)

    asyncio.run(inspect())


def test_parent_deltas_isolate_busy_runs_and_reveal_partial_retries(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process only changed groups; preserve cells and reopen renewed work."""
    tasks = tuple(
        models.Assignment(name, name, _attempt(name), 1, "Alice")
        for name in ("first", "second", "third")
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:2]),
        models.Parent("secondary", "Secondary", tasks[2:]),
    )
    second_parents = tuple(
        dataclasses.replace(parent, tasks=_fresh_tasks(parent.tasks))
        for parent in parents
    )
    manifest = models.Manifest("one", 1, parents)
    state_writer.write_manifest(manifest)
    state_writer.write_manifest(models.Manifest("two", 1, second_parents))
    done = models.Report(
        run_id="one",
        parent_id="primary",
        task_id="first",
        assignment_id=tasks[0].assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        summary="Completed",
        evidence=("Checks recorded",),
        handoff=models.Handoff.COMPLETED,
    )
    state_writer.write_report(done)
    running = dataclasses.replace(
        done,
        parent_id="secondary",
        task_id="third",
        assignment_id=tasks[2].assignment_id,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        handoff=None,
    )
    state_writer.write_report(running)

    projected: list[str] = []
    checked_runs: list[str] = []
    group_row = tree.Tree.group_row
    reveal = tree.Tree.reveal_renewed_work

    def track_group(
        viewer: tree.Tree, parent: backend.ParentSnapshot
    ) -> content.ParentRow:
        projected.append(parent.parent_id)
        return group_row(viewer, parent)

    def track_reveal(
        viewer: tree.Tree,
        old: tree.RunIndex | tree.CollapseRecovery,
        current: tree.RunIndex,
        task_ids: set[str],
    ) -> set[str]:
        checked_runs.append(current.run.run_id)
        return reveal(viewer, old, current, task_ids)

    monkeypatch.setattr(tree.Tree, "group_row", track_group)
    monkeypatch.setattr(tree.Tree, "reveal_renewed_work", track_reveal)
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "ctrl+home", "enter")
            assert _task_labels(app)[0] == "▸ 1/2 Primary"
            await pilot.press("shift+tab", "down", "enter", "up", "enter")
            assert _task_labels(app)[0] == "▸ 0/2 Primary"
            await pilot.press("shift+tab", "up", "enter", "ctrl+end")
            assert "Task: third" in _detail_text(app)
            groups = app._tree.groups.copy()
            task_index = app._tasks
            parent_index = app._parents
            rows = app._visible_rows
            third_cell = app.task_table.get_cell("third", "Task")
            secondary_cell = app.task_table.get_cell("parent:secondary", "Task")
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(running, sequence=2, details="New note")
            )
            await refresh()
            assert "New note" in _detail_text(app)
            assert projected == []
            assert checked_runs == ["one"]
            assert app._tasks is task_index
            assert app._parents is parent_index
            assert app._visible_rows is rows
            assert (
                app._tree.groups["parent:primary"] is groups["parent:primary"]
            )
            assert (
                app._tree.groups["parent:secondary"]
                is groups["parent:secondary"]
            )
            assert app.task_table.get_cell("third", "Task") is third_cell

            # An inactive, previously visited run changes while the selected
            # run's indexes, groups and table cells retain their identities.
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    run_id="two",
                    parent_id="primary",
                    task_id="first",
                    assignment_id=second_parents[0].tasks[0].assignment_id,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                )
            )
            await refresh()
            assert projected == []
            assert checked_runs == ["two"]
            assert app._visible_rows is rows
            assert app.task_table.get_cell("third", "Task") is third_cell

            # Ordinary progress in a manually collapsed parent leaves the
            # choice intact, updating only that parent header.
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    parent_id="primary",
                    task_id="second",
                    assignment_id=tasks[1].assignment_id,
                )
            )
            await refresh()
            assert _task_labels(app)[0] == "▸ 1/2 Primary"
            assert projected == ["primary"]
            assert checked_runs == ["one"]

            # The primary parent is only partly done. Retrying its done leaf
            # must reopen it, without reprojecting the secondary parent.
            projected.clear()
            checked_runs.clear()
            retry = dataclasses.replace(
                tasks[0], assignment_id=_attempt("retry"), revision=2
            )
            revised = dataclasses.replace(
                manifest,
                revision=2,
                parents=(
                    dataclasses.replace(parents[0], tasks=(retry, tasks[1])),
                    parents[1],
                ),
            )
            state_writer.write_manifest(revised)
            await refresh()
            assert _task_labels(app)[0] == "▾ 0/2 Primary"
            assert projected == ["primary"]
            assert checked_runs == ["one"]
            assert (
                app._tree.groups["parent:secondary"]
                is groups["parent:secondary"]
            )
            assert app.task_table.get_cell("third", "Task") is third_cell
            assert (
                app.task_table.get_cell("parent:secondary", "Task")
                is secondary_cell
            )
            assert "Task: third" in _detail_text(app)
            assert app.focused is app.task_table

            # Newly added, unfinished children also renew a collapsed parent.
            await pilot.press("ctrl+home", "enter")
            new_task = models.Assignment(
                "added", "Added", _attempt("added"), 1, "Alice"
            )
            enlarged = dataclasses.replace(
                revised,
                revision=3,
                parents=(
                    dataclasses.replace(
                        revised.parents[0],
                        tasks=(*revised.parents[0].tasks, new_task),
                    ),
                    parents[1],
                ),
            )
            state_writer.write_manifest(enlarged)
            await refresh()
            assert _task_labels(app)[:4] == [
                "▾ 0/3 Primary",
                "  first",
                "  second",
                "  Added",
            ]
            assert app.task_table.get_cell("third", "Task") is third_cell

            # Simultaneous retry and completion can leave all parent counts
            # identical. Lost leaf credit still reopens the collapsed group.
            state_writer.write_report(
                dataclasses.replace(
                    done, assignment_id=retry.assignment_id, revision=2
                )
            )
            await refresh()
            await pilot.press("enter")
            assert _task_labels(app)[0] == "▸ 1/3 Primary"
            retry_again = dataclasses.replace(
                retry, assignment_id=_attempt("retry-again"), revision=3
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    enlarged,
                    revision=4,
                    parents=(
                        dataclasses.replace(
                            enlarged.parents[0],
                            tasks=(retry_again, tasks[1], new_task),
                        ),
                        parents[1],
                    ),
                )
            )
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    parent_id="primary",
                    task_id="first",
                    assignment_id=retry_again.assignment_id,
                    revision=3,
                )
            )
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    task_id="second",
                    assignment_id=tasks[1].assignment_id,
                    sequence=2,
                )
            )
            delta = reader.scan(force=True)
            assert delta.changed_parents == ()
            projected.clear()
            app.post_message(ui.MonitorUpdate(delta))
            await pilot.pause()
            assert _task_labels(app)[0] == "▾ 1/3 Primary"
            assert projected == ["primary"]
            await pilot.press("shift+tab", "down")
            assert _task_labels(app)[0] == "▾ 0/2 Primary"
            assert (
                app.task_table.get_cell("parent:primary", "Progress").plain
                == "1 blocked"
            )

    asyncio.run(inspect())


@pytest.mark.parametrize(
    ("progress", "retry_progress", "inactive", "unavailable"),
    (
        (models.Progress.PLANNED, models.Progress.PLANNED, False, False),
        (models.Progress.RUNNING, models.Progress.PLANNED, False, False),
        (models.Progress.BLOCKED, models.Progress.PLANNED, False, False),
        (models.Progress.BLOCKED, models.Progress.BLOCKED, True, False),
        (models.Progress.BLOCKED, models.Progress.BLOCKED, True, True),
    ),
)
def test_unfinished_retry_reopens_collapsed_parent(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
    progress: models.Progress,
    retry_progress: models.Progress,
    inactive: bool,
    unavailable: bool,
) -> None:
    """Reveal new attempts even when unfinished progress is unchanged."""
    task = models.Assignment("first", "First", _attempt("first"), 1, "Alice")
    other = models.Assignment("other", "Other", _attempt("other"), 1, "Bob")
    parent = models.Parent("primary", "Primary", (task,))
    secondary = models.Parent("secondary", "Secondary", (other,))
    manifest = models.Manifest("one", 1, (parent, secondary))
    state_writer.write_manifest(manifest)
    state_writer.write_manifest(
        models.Manifest(
            "two",
            1,
            (dataclasses.replace(parent, tasks=_fresh_tasks((task,))),),
        )
    )
    report = models.Report(
        run_id="one",
        parent_id="primary",
        task_id=task.task_id,
        assignment_id=task.assignment_id,
        revision=1,
        sequence=1,
        progress=progress,
        event=(
            models.Event.BLOCK
            if progress == models.Progress.BLOCKED
            else models.Event.START
        ),
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        details="Original attempt details",
    )
    if progress != models.Progress.PLANNED:
        state_writer.write_report(report)
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "ctrl+home", "enter")
            assert _task_labels(app)[0] == "▸ 0/1 Primary"
            if inactive:
                await pilot.press("shift+tab", "down")
                assert app._selected_run == "two"
            retry = dataclasses.replace(
                task, assignment_id=_attempt("retry"), revision=2
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(parent, tasks=(retry,)),
                        secondary,
                    ),
                )
            )
            if retry_progress == models.Progress.BLOCKED:
                state_writer.write_report(
                    dataclasses.replace(
                        report,
                        assignment_id=retry.assignment_id,
                        revision=2,
                        details="New attempt details",
                    )
                )
            if unavailable:
                path = tmp_path / "one" / models.STATE_NAME
                valid = path.read_bytes()
                path.write_bytes(b"invalid")
                await refresh()
                assert "one" not in app._tree.run_indexes
                assert app._tree.collapse_recovery["one"].tasks == {
                    task.task_id: tree.AttemptState(
                        parent.parent_id,
                        task.assignment_id,
                        task.revision,
                        progress,
                    )
                }
                path.write_bytes(valid)
            delta = reader.scan(force=True)
            if progress == retry_progress and not unavailable:
                assert delta.changed_parents == ()
            app.post_message(ui.MonitorUpdate(delta))
            await pilot.pause()
            assert "one" not in app._tree.collapse_recovery
            if inactive:
                await pilot.press("up")
            assert _task_labels(app) == [
                "▾ 0/1 Primary",
                "  First",
                "▾ 0/1 Secondary",
                "  Other",
            ]
            assert app._tasks[task.task_id].assignment_id == retry.assignment_id
            assert app._tasks[task.task_id].progress == retry_progress

    asyncio.run(inspect())


def test_recovered_run_reveals_new_blockers_and_preserves_other_choices(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Compare a recovered image to the last valid state of an inactive run."""
    tasks = tuple(
        models.Assignment(name, name, _attempt(name), 1, "Alice")
        for name in ("first", "second")
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:1]),
        models.Parent("secondary", "Secondary", tasks[1:]),
    )
    state_writer.write_manifest(models.Manifest("one", 1, parents))
    state_writer.write_manifest(
        models.Manifest(
            "two",
            1,
            (dataclasses.replace(parents[0], tasks=_fresh_tasks(tasks[:1])),),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="one",
            parent_id="secondary",
            task_id="second",
            assignment_id=tasks[1].assignment_id,
            revision=1,
            sequence=1,
            progress=models.Progress.BLOCKED,
            event=models.Event.BLOCK,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "up", "enter", "down", "enter")
            assert _task_labels(app) == ["▸ 0/1 Primary", "▸ 0/1 Secondary"]
            await pilot.press("shift+tab", "down")
            state_writer.write_report(
                models.Report(
                    run_id="one",
                    parent_id="primary",
                    task_id="first",
                    assignment_id=tasks[0].assignment_id,
                    revision=1,
                    sequence=1,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                    updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                )
            )
            # Deliver invalidation before the valid blocked report is observed.
            path = tmp_path / "one" / models.STATE_NAME
            valid = path.read_bytes()
            path.write_bytes(b"invalid")
            await refresh()
            assert [run.run_id for run in app.visible_snapshot.runs] == ["two"]
            path.write_bytes(valid)
            await refresh()
            assert [run.run_id for run in app.visible_snapshot.runs] == [
                "one",
                "two",
            ]
            await pilot.press("up")
            assert _task_labels(app) == [
                "▾ 0/1 Primary",
                "  first",
                "▸ 0/1 Secondary",
            ]
            assert (
                app.task_table.get_cell("parent:primary", "Progress").plain
                == "1 blocked"
            )

    asyncio.run(inspect())


def test_vertical_fields_and_run_total(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep aligned literal metadata, wrapping and totals across retries."""
    task_id = "task-" + "x" * 59
    attempt_id = _attempt("long attempt")
    owner = "[bold]Alice | Bob界" + "語" * 18
    assignment = models.Assignment(task_id, task_id, attempt_id, 1, owner)
    manifest = models.Manifest(
        "run",
        1,
        (
            models.Parent(
                "deliverable",
                "Deliverable",
                (
                    assignment,
                    models.Assignment(
                        "second", "second", _attempt("a2"), 1, "Bob"
                    ),
                ),
            ),
        ),
    )
    state_writer.write_manifest(
        models.Manifest(
            "other",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "other", "Other", _attempt("other-v1"), 1, "Bob"
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_manifest(manifest)
    report = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id=task_id,
        assignment_id=attempt_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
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
                "Deliverable",
                "1",
                "0",
                "0",
                "0",
                "1",
            ]
            assert [cell.plain for cell in app.run_table.get_row("run")] == [
                "Deliverable",
                "1",
                "1",
                "0",
                "0",
                "2",
            ]
            await pilot.press("down", "enter")
            assert app.task_table.get_row(task_id)[1].plain == "⚙ running"
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            pane.focus()
            for width in (160, 118, 117, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause(0.1)
                _assert_screen_cell_width(app)
                details = app.query_one("#details", widgets.Static)
                content = details.content
                assert isinstance(content, text.Text)
                # Inspect the actual rendered widget: Rich may wrap a Text's
                # plain lines differently once the terminal width is applied.
                lines = _rendered_lines(details)
                metadata = lines[: lines.index("Summary  None reported")]
                labels = [
                    "Task",
                    "Progress",
                    "Handoff",
                    "Evidence",
                    "Run",
                    "Parent",
                    "Owner",
                    "Latest event",
                    "Last update",
                    "Task ID",
                    "Run ID",
                    "Parent ID",
                    "Attempt",
                    "Revision",
                    "Sequence",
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
                assert fields["Run"] == "Deliverable"
                assert fields["Parent"] == "Deliverable"
                assert fields["Task ID"] == task_id
                assert fields["Run ID"] == "run"
                assert fields["Parent ID"] == "deliverable"
                assert fields["Latest event"] == "start"
                assert fields["Progress"] == "⚙ running"
                assert fields["Attempt"] == attempt_id
                assert fields["Revision"] == "1"
                assert fields["Sequence"] == "1"
                assert fields["Owner"] == owner
                assert fields["Handoff"] == "In progress"
                assert fields["Evidence"] == "2 reported"
                assert fields["Acceptance"] == "unknown"
                assert fields["Review"] == "unknown"
                assert fields["Human approval"] == "unknown"
                assert "│" not in content.plain
                assert report.evidence[0] in content.plain
                narrative_lines = content.plain.split("\nDetails\n", 1)[1]
                narrative_lines = narrative_lines.split("\n\nEvidence", 1)[0]
                assert report.details == " ".join(
                    line.strip() for line in narrative_lines.splitlines()
                )
                await pilot.press("end")
                await pilot.wait_for_scheduled_animations()
                assert "finalmarker" in app.export_screenshot()
                assert pane.max_scroll_x == 0

            await pilot.resize_terminal(24, 40)
            await pilot.pause(0.1)
            lines = _rendered_lines(app.query_one("#details", widgets.Static))
            assert lines[0] == "Task:"
            progress_index = lines.index("Progress:")
            assert "".join(lines[1:progress_index]) == task_id
            assert lines[progress_index + 1] == "⚙ running"
            await pilot.press("end")
            await pilot.wait_for_scheduled_animations()
            assert "finalmarker" in app.export_screenshot()
            assert pane.max_scroll_x == 0
            await pilot.resize_terminal(42, 40)
            await pilot.press("end")
            await pilot.wait_for_scheduled_animations()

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
                                    assignment_id=_attempt("retry"),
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
                "Deliverable",
                "2",
                "0",
                "0",
                "0",
                "2",
            ]
            assert app.task_table.get_row(task_id)[1].plain == "planned"
            content = app.query_one("#details", widgets.Static).content
            assert isinstance(content, text.Text)
            assert f"Attempt: {_attempt('retry')}" in content.plain.replace(
                "\n" + " " * 16, ""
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
        models.Assignment("first", "first", _attempt("a1"), 1, "Alice"),
        models.Assignment("second", "second", _attempt("a2"), 1, owner),
    )
    manifest = models.Manifest(
        "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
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
                assignment_id=_attempt("retry"),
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
                if f"Attempt: {_attempt('retry')}" in _detail_text(app).replace(
                    "\n" + " " * 16, ""
                ):
                    break
                await pilot.pause(0.1)
            assert _task_labels(app) == [
                "▾ 0/2 Deliverable",
                "  first",
                "  second",
            ]
            assert "Task: first" in _detail_text(app)
            assert f"Attempt: {_attempt('retry')}" in _detail_text(app).replace(
                "\n" + " " * 16, ""
            )
            assert app.task_table.get_row("first")[2].plain == owner

            # Valid manifest writes retain prior tasks. Exercise the UI's
            # removal handling separately through its snapshot interface.
            parent = models.Parent("deliverable", "Deliverable", (tasks[1],))
            remaining = backend.TaskSnapshot.from_assignment(
                parent, tasks[1], None
            )
            counts = backend.Counts(planned=1)
            run = backend.RunSnapshot(
                run_id="run",
                revision=3,
                counts=counts,
                tasks=(remaining,),
                parents=(
                    backend.ParentSnapshot(
                        parent_id=parent.parent_id,
                        title=parent.title,
                        task_ids=(remaining.task_id,),
                        counts=counts,
                        total=1,
                        blocked_task_ids=(),
                    ),
                ),
            )
            app.post_message(
                ui.MonitorUpdate(
                    backend.Delta(
                        backend.Snapshot((run,)),
                        ("run",),
                        (("run", "first"),),
                        (),
                        (("run", "deliverable"),),
                    )
                )
            )
            await pilot.pause(0.1)
            assert _task_labels(app) == ["▾ 0/1 Deliverable", "  second"]
            assert app.task_table.cursor_row == 1
            assert "Task: second" in _detail_text(app)
            assert f"Attempt: {_attempt('a2')}" in _detail_text(app).replace(
                "\n" + " " * 16, ""
            )

    asyncio.run(inspect())


def test_all_done_run_and_literal_owners(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Start an all-done run on its header and preserve owner values."""
    tasks = (
        models.Assignment("missing", "missing", _attempt("a1"), 1, "Unknown"),
        models.Assignment(
            "assigned", "assigned", _attempt("a2"), 1, "(no owner)"
        ),
    )
    state_writer.write_manifest(
        models.Manifest(
            "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    for task in tasks:
        state_writer.write_report(
            models.Report(
                run_id="run",
                parent_id="deliverable",
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=models.Progress.DONE,
                event=models.Event.HANDOFF,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED,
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
            assert _task_labels(app) == ["▸ 2/2 Deliverable"]
            header_lines = _rendered_lines(app.task_table)
            assert any("▸ 2/2" in line for line in header_lines)
            details = app.query_one("#details", widgets.Static)
            lines = _rendered_lines(details)
            assert any("Parent ID: deliverable" in line for line in lines)
            assert any("Done/total: 2/2" in line for line in lines)
            assert "Collapsed" in lines
            assert app.task_table.cursor_row == 0
            await pilot.press("enter", "g")
            assert _task_labels(app) == ["missing", "assigned"]
            assert "Task: missing" in _detail_text(app)
            assert "Owner: Unknown" in _detail_text(app)
            await pilot.press("down", "g")
            assert _task_labels(app) == [
                "▾ 2/2 Deliverable",
                "  missing",
                "  assigned",
            ]
            assert "Owner: (no owner)" in _detail_text(app)
            assert app.task_table.get_row("assigned")[2].plain == "(no owner)"
            await pilot.press("ctrl+home")
            assert _task_labels(app) == ["▸ 2/2 Deliverable"]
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
        models.Assignment(
            f"task-{index}", f"task-{index}", _attempt(f"a{index}"), 1, "Alice"
        )
        for index in range(40)
    ) + (models.Assignment("other", "other", _attempt("other"), 1, "Bob"),)
    state_writer.write_manifest(
        models.Manifest(
            "run",
            1,
            (
                models.Parent("other-parent", "Other", (tasks[-1],)),
                models.Parent("deliverable", "Deliverable", tasks[:-1]),
            ),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="other-parent",
            task_id="other",
            assignment_id=_attempt("other"),
            revision=1,
            sequence=1,
            progress=models.Progress.RUNNING,
            event=models.Event.START,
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
                "▾ 0/1 Other",
                "  other",
                "▸ 0/40 Deliverable",
            ]
            assert app.task_table.get_cell("other", "Task") is untouched
            assert app.task_table.cursor_row == 2
            assert "Parent ID: deliverable" in _detail_text(app)
            await pilot.press("enter")
            assert app.task_table.row_count == len(tasks) + 2
            assert app.task_table.get_cell("other", "Task") is untouched

    asyncio.run(inspect())


def test_drag_panes_across_layouts(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Drag outside handles, clamp pane sizes and retain data during updates."""
    tasks = tuple(
        models.Assignment(
            f"task-{i}", f"task-{i}", _attempt(f"attempt-{i}"), 1, "worker"
        )
        for i in range(30)
    )
    state_writer.write_manifest(
        models.Manifest(
            "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    report = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id=tasks[-1].task_id,
        assignment_id=tasks[-1].assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        details=(
            "Review the example. 界\n\n```python\nvalue = '"
            + "long" * 30
            + "'\n```"
        ),
        evidence=tuple(f"Evidence line {i}" for i in range(60)),
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 1:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == len(tasks) + 1
            await pilot.press("g", "enter", "ctrl+end", "enter", "pagedown")
            await pilot.pause(0.3)
            table = app.task_table
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            run_divider = app.query_one("#run-divider")
            detail_divider = app.query_one("#detail-divider")
            assert app.focused is pane
            assert pane.scroll_offset.y > 0
            _assert_screen_cell_width(app)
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
            _assert_screen_cell_width(app)
            assert table.get_row(tasks[0].task_id)[0] is first
            for seq in range(2, 8):
                state_writer.write_report(
                    dataclasses.replace(
                        report,
                        sequence=seq,
                        event=models.Event.PROGRESS,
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
            assert table.region.width == panes.MIN_RESIZABLE_TABLE_WIDTH
            assert app.focused is pane
            assert table.cursor_row == len(tasks) - 1
            assert pane.scroll_offset.y > 0
            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Latest&#160;evidence&#160;7" in app.export_screenshot()
            # Releasing outside the other extreme leaves usable details.
            await pilot.mouse_down(detail_divider, offset=(0, 5))
            await pilot.mouse_up(offset=(119, 5))
            assert pane.region.width == panes.MIN_DETAIL_WIDTH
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
            _assert_screen_cell_width(app)
            default_extent = detail_divider.region.y
            await pilot.hover(offset=(50, default_extent + 3))
            assert detail_divider.region.y == default_extent
            await pilot.mouse_down(detail_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 0))
            assert app.mouse_captured is None
            assert app.run_table.region.height >= panes.TABLE_MIN_HEIGHT
            assert table.region.height >= panes.TABLE_MIN_HEIGHT
            await pilot.mouse_down(detail_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 39))
            assert pane.region.height == panes.DETAIL_MIN_HEIGHT
            stacked_extent = detail_divider.region.y
            await pilot.mouse_down(run_divider, offset=(5, 0))
            await pilot.mouse_up(offset=(5, 39))
            assert table.region.height >= panes.TABLE_MIN_HEIGHT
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
            _assert_screen_cell_width(app)
            assert app.run_table.region.height == stacked_run
            assert app.focused is pane

    asyncio.run(inspect())


def test_keyboard_resize_and_reset(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Resize both dividers without moving selection or keyboard focus."""
    tasks = tuple(
        models.Assignment(
            f"task-{i}", f"task-{i}", _attempt(f"a{i}"), 1, "worker"
        )
        for i in range(8)
    )
    state_writer.write_manifest(
        models.Manifest(
            "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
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


def test_formatted_handoff_details_and_observer_restart(
    tmp_path: pathlib.Path,
) -> None:
    """Keep detail-only updates local and allow writes with no viewer."""
    store = storage.StateStore(tmp_path)
    assignment = models.Assignment(
        "task", "Task", str(uuid.uuid4()), 1, "Alice"
    )
    manifest = models.Manifest(
        "run", 1, (models.Parent("deliverable", "Deliverable", (assignment,)),)
    )
    first = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id="task",
        assignment_id=assignment.assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        summary="Starting work",
    )
    progress = dataclasses.replace(
        first,
        sequence=2,
        event=models.Event.PROGRESS,
        summary="Discovery [bold]",
        details=(
            "## Findings\n\n- **Result**\n- [Link](https://example.test)"
            '\n\n\x1b[2J\n\n```json\n{"ok":true}\n```'
        ),
    )
    completed = dataclasses.replace(
        progress,
        sequence=3,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Implemented and verified",
        evidence=("pytest passed",),
        details="## Details\n\n**Completed**\n\n## Findings\n\n- Review passed",
    )

    async def inspect() -> None:
        with store.writer() as writer:
            writer.write_manifest(manifest)
            writer.write_report(first)
            app = ui.MonitorApp(tmp_path)
            async with app.run_test(size=(160, 40)) as pilot:
                for _ in range(30):
                    if app.task_table.row_count == 2:
                        break
                    await pilot.pause(0.1)
                assert "Starting work" in _detail_text(app)
                task_cell = app.task_table.get_cell("task", "Task")
                parent_cell = app.task_table.get_cell(
                    "parent:deliverable", "Task"
                )
                run_cell = app.run_table.get_cell("run", "Running")
                writer.write_report(progress)
                for _ in range(30):
                    if "Discovery [bold]" in _detail_text(app):
                        break
                    await pilot.pause(0.1)
                detail = _detail_text(app)
                assert "Summary\nDiscovery [bold]" in detail
                assert "Discovery [bold]\n\nBlockers" in detail
                assert "None reported\n\nDetails\nFindings" in detail
                assert "• Result" in detail
                assert "• Link (https://example.test)" in detail
                assert '   "ok": true' in detail
                assert "�[2J" in detail
                assert "\n\nEvidence" in detail
                detail_widget = app.query_one("#details", widgets.Static)
                formatted = detail_widget.content
                assert isinstance(formatted, text.Text)
                styles = {
                    formatted.plain[span.start : span.end]: str(span.style)
                    for span in formatted.spans
                }
                assert styles["Result"] == "bold"
                assert styles["Findings"] == "bold underline"
                for label in ("Summary", "Blockers", "Details", "Evidence"):
                    assert styles[label] == "bold reverse"
                prose_style = formatted.get_style_at_offset(
                    console.Console(), formatted.plain.index("Discovery [bold]")
                )
                assert not prose_style.bold and not prose_style.reverse
                rendered_lines = detail_widget.render_lines(
                    geometry.Region(
                        0,
                        0,
                        detail_widget.size.width,
                        detail_widget.size.height,
                    )
                )
                summary_line = next(
                    line
                    for line in rendered_lines
                    if line.text.rstrip() == "Summary"
                )
                label_part, *padding = summary_line
                assert label_part.style is not None
                assert label_part.style.bold and label_part.style.reverse
                assert all(
                    not part.style or not part.style.reverse for part in padding
                )
                assert all(
                    not isinstance(span.style, style.Style)
                    or (span.style.link is None and not span.style.meta)
                    for span in formatted.spans
                )
                assert "\x1b" not in detail
                assert "Sequence: 2" in detail
                assert app.task_table.get_cell("task", "Task") is task_cell
                assert (
                    app.task_table.get_cell("parent:deliverable", "Task")
                    is parent_cell
                )
                assert app.run_table.get_cell("run", "Running") is run_cell
                assert (
                    app.visible_snapshot
                    == backend.Monitor(tmp_path).scan().snapshot
                )
            writer.write_report(completed)
        reopened = ui.MonitorApp(tmp_path)
        async with reopened.run_test(size=(160, 40)) as pilot:
            for _ in range(30):
                if reopened.task_table.row_count == 1:
                    break
                await pilot.pause(0.1)
            await pilot.press("g")
            assert "Implemented and verified" in _detail_text(reopened)
            assert "\nDetails\nCompleted\n\nFindings" in _detail_text(reopened)
            assert "• Review passed" in _detail_text(reopened)
            assert "pytest passed" in _detail_text(reopened)
            assert "Acceptance: unknown" in _detail_text(reopened)
            assert (
                reopened.visible_snapshot
                == backend.Monitor(tmp_path).scan().snapshot
            )

    asyncio.run(inspect())


def test_narrative_structured_snippets() -> None:
    """Highlight fenced and complete JSON and YAML while preserving data."""
    json_source = '{"x":[1,{},1e999],"x":"\\u001b"}'
    yaml_source = "name: example\nsteps:\n  # keep this note\n  - task: check"
    for source in (json_source, f"```json\n{json_source}\n```"):
        rendered = narrative.render(source, width=36)
        assert [line.rstrip() for line in rendered.plain.splitlines()] == [
            "",
            " {",
            '   "x": [',
            "     1,",
            "     {},",
            "     1e999",
            "   ],",
            '   "x": "\\u001b"',
            " }",
            "",
        ]
        assert any(
            isinstance(span.style, style.Style) and span.style.bgcolor
            for span in rendered.spans
        )
    for source in (yaml_source, f"```yaml\n{yaml_source}\n```"):
        rendered = narrative.render(source, width=36)
        assert [line.rstrip() for line in rendered.plain.splitlines()] == [
            "",
            " name: example",
            " steps:",
            "   # keep this note",
            "   - task: check",
            "",
        ]
        assert any(
            isinstance(span.style, style.Style) and span.style.bgcolor
            for span in rendered.spans
        )
    arr = narrative.render('[{"x":1},2]', width=32)
    assert [line.rstrip() for line in arr.plain.splitlines()] == [
        "",
        " [",
        "   {",
        '     "x": 1',
        "   },",
        "   2",
        " ]",
        "",
    ]


def test_narrative_untrusted_and_large_input() -> None:
    """Keep rendered links inert, controls absent and fallbacks readable."""
    value = (
        "**Title** and &#x1b;[2J and &#x202e;abc\n\n"
        "- [site](https://example.test)\n"
        "- ![image](https://example.test/image.png)\n\n"
        "<kbd>key</kbd> </kbd>\n\n"
        "```unknown-language\n  " + "a" * 200 + "\n```"
    )
    rendered = narrative.render(value, width=25)
    assert "Title" in rendered.plain
    assert "• site" in rendered.plain
    assert "• image" in rendered.plain
    assert "\x1b" not in rendered.plain
    assert "\u202e" not in rendered.plain
    assert "</kbd>" in rendered.plain
    assert rendered.plain.count("a") >= 200
    assert all(
        cells.cell_len(line) <= 25 for line in rendered.plain.splitlines()
    )
    assert all(
        not isinstance(span.style, style.Style)
        or (span.style.link is None and not span.style.meta)
        for span in rendered.spans
    )
    malformed = narrative.render("```json\n{broken\n```", width=25)
    assert "{broken" in malformed.plain
    fragment = narrative.render('{\n  "key": "**verbatim**"', width=25)
    assert '   "key": "**verbatim**"' in fragment.plain
    array_fragment = narrative.render('[1,"**verbatim**"', width=25)
    assert '[1,"**verbatim**"' in array_fragment.plain
    heading = narrative.render(
        "## Findings\n\nTests: passed\nBuild: success", width=32
    )
    assert heading.plain.startswith("Findings\n")
    assert "##" not in heading.plain
    large = "# Title\n" + "x" * narrative.MAX_FORMAT_INPUT + "\x1bEND"
    fallback = narrative.render(large, width=25)
    assert fallback.plain == large.replace("\x1b", "�")
    assert not fallback.spans

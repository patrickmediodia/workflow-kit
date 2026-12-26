"""Keyboard navigation: where the reader is and what stays selected."""

import asyncio
import dataclasses
import datetime
import pathlib
from typing import cast

from rich import text
from textual import containers
from textual import widgets
from textual.widgets import data_table

from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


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
            assert support.detail_text(app).startswith("No tasks available\n")

    asyncio.run(navigate())


def test_navigation_recovers_after_runs_removed(
    tmp_path: pathlib.Path,
) -> None:
    """Navigate after losing selected rows and again when runs reappear."""
    store = storage.StateStore(tmp_path)
    tasks = (
        models.Assignment("first", "first", support.attempt("a1"), 1, "Alice"),
        models.Assignment("second", "second", support.attempt("a2"), 1, "Bob"),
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
            assert "Task: second" in support.detail_text(app)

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
            assert "Task: second" in support.detail_text(app)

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
            assert support.detail_text(app).startswith("No tasks available\n")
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
                                support.fresh_tasks(tasks),
                            ),
                        ),
                    )
                )
            for _ in range(30):
                if app.task_table.row_count == 3:
                    break
                await pilot.pause(0.1)
            assert app.task_table.row_count == 3
            assert "Task: first" in support.detail_text(app)
            await pilot.press("enter", "down", "enter")
            assert "Run ID: restored" in support.detail_text(app)
            assert "Task: second" in support.detail_text(app)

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
                            "task-one",
                            "task-one",
                            support.attempt("a1"),
                            1,
                            "Alice",
                        ),
                        models.Assignment(
                            "task-two",
                            "task-two",
                            support.attempt("a2"),
                            1,
                            "Bob",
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
            assignment_id=support.attempt("a1"),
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
            assert "Task: task-two" in support.detail_text(app)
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
            "first", "Produce evidence", support.attempt("a1"), 1, "Alice"
        ),
        models.Assignment(
            "second", "Waiting for work", support.attempt("a2"), 1, "Bob"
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
                assert "Evidence: 25 reported" in support.detail_text(app)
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
            assert "Evidence: None reported" in support.detail_text(app)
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
            "task-one", "task-one", support.attempt("attempt-one"), 1, "Alice"
        ),
        models.Assignment(
            "task-two", "task-two", support.attempt("attempt-two"), 1, "Bob"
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
                            else support.fresh_tasks(tasks),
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
            assert "Run ID: run-two" in support.detail_text(app)
            assert "Task: task-two" in support.detail_text(app)

            with store.writer() as owner:
                owner.write_manifest(
                    models.Manifest(
                        "run-one",
                        1,
                        (
                            models.Parent(
                                "deliverable",
                                "Deliverable",
                                support.fresh_tasks(tasks),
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
            assert "Task: task-two" in support.detail_text(app)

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
            assert "Run ID: run-two" in support.detail_text(app)
            assert "Task: task-two" in support.detail_text(app)

            added_task = models.Assignment(
                "task-new",
                "task-new",
                support.attempt("attempt-new"),
                1,
                "Cara",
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
            assert "Task: task-two" in support.detail_text(app)

            # Leave queued highlight events as the Pilot tears down the DOM.
            app.run_table.move_cursor(row=0)

    asyncio.run(navigate())


def test_owner_retry_and_removal_recover_selection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Keep a retried task selected after its owner changes, then lose it."""
    owner = "Bob-" + "long-owner-" * 8
    tasks = (
        models.Assignment("first", "first", support.attempt("a1"), 1, "Alice"),
        models.Assignment("second", "second", support.attempt("a2"), 1, owner),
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
            assert "Task: first" in support.detail_text(app)
            retry = dataclasses.replace(
                tasks[0],
                assignment_id=support.attempt("retry"),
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
                    f"Attempt: {support.attempt('retry')}"
                    in support.detail_text(app).replace("\n" + " " * 16, "")
                ):
                    break
                await pilot.pause(0.1)
            assert support.task_labels(app) == [
                "▾ 0/2 Deliverable",
                "  first",
                "  second",
            ]
            assert "Task: first" in support.detail_text(app)
            assert (
                f"Attempt: {support.attempt('retry')}"
                in support.detail_text(app).replace("\n" + " " * 16, "")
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
            assert support.task_labels(app) == ["▾ 0/1 Deliverable", "  second"]
            assert app.task_table.cursor_row == 1
            assert "Task: second" in support.detail_text(app)
            assert f"Attempt: {support.attempt('a2')}" in support.detail_text(
                app
            ).replace("\n" + " " * 16, "")

    asyncio.run(inspect())

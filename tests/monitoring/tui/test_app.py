"""Where the reader is: focus, selection and detail scrolling."""

import asyncio
import dataclasses
import datetime
import pathlib
from typing import cast

from rich import text
from textual import containers
from textual import pilot as pilot_module
from textual import widgets
from textual.widgets import data_table

from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_TWO_TASKS = (
    models.Assignment("first", "first", support.attempt("a1"), 1, "Alice"),
    models.Assignment("second", "second", support.attempt("a2"), 1, "Bob"),
)
_NAMED_TASKS = (
    models.Assignment(
        "task-one", "task-one", support.attempt("attempt-one"), 1, "Alice"
    ),
    models.Assignment(
        "task-two", "task-two", support.attempt("attempt-two"), 1, "Bob"
    ),
)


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


async def _assert_late_row_events_are_ignored(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> None:
    """Post row events that no longer match the highlighted row."""
    # Delayed events may refer to missing or previously highlighted
    # rows; they must not change selection or steal focus.
    table = app.task_table
    for key in (
        cast(data_table.RowKey, None),
        data_table.RowKey("missing"),
        data_table.RowKey("first"),
    ):
        app.post_message(widgets.DataTable.RowHighlighted(table, 1, key))
        app.post_message(widgets.DataTable.RowSelected(table, 1, key))
    await pilot.pause()
    assert app.focused is table
    assert "Task: second" in support.detail_text(app)


async def _remove_the_only_run(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], root: pathlib.Path
) -> None:
    """Delete the run and check that nothing of it remains."""
    (root / "initial" / models.STATE_NAME).unlink()
    (root / "initial").rmdir()
    await support.wait_until(pilot, lambda: app.run_table.row_count == 0)
    assert app.run_table.row_count == 0
    assert app.task_table.row_count == 0
    assert "initial" not in app._tree._run_indexes
    assert "initial" not in app._tree._collapse_recovery
    assert support.detail_text(app).startswith("No tasks available\n")


async def _assert_empty_tables_keep_focus(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> None:
    """Press the movement keys in both empty tables."""
    await pilot.press("up", "down", "enter")
    assert app.focused is app.task_table
    await pilot.press("shift+tab", "up", "down", "enter")
    assert app.focused is app.run_table


async def _report_a_run_again(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    store: storage.StateStore,
) -> None:
    """Publish a new run and navigate its rows."""
    with store.writer() as owner:
        owner.write_manifest(
            support.deliverable_manifest(
                "restored", support.fresh_tasks(_TWO_TASKS)
            )
        )
    await support.wait_until(pilot, lambda: app.task_table.row_count == 3)
    assert app.task_table.row_count == 3
    assert "Task: first" in support.detail_text(app)
    await pilot.press("enter", "down", "enter")
    assert "Run ID: restored" in support.detail_text(app)
    assert "Task: second" in support.detail_text(app)


def test_navigation_recovers_after_runs_removed(
    tmp_path: pathlib.Path,
) -> None:
    """Navigate after losing selected rows and again when runs reappear."""
    store = storage.StateStore(tmp_path)
    with store.writer() as owner:
        owner.write_manifest(
            support.deliverable_manifest("initial", _TWO_TASKS)
        )

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == 3
            )
            assert app.task_table.row_count == 3
            await pilot.press("enter", "down")
            assert "Task: second" in support.detail_text(app)

            await _assert_late_row_events_are_ignored(app, pilot)
            await _remove_the_only_run(app, pilot, tmp_path)
            await _assert_empty_tables_keep_focus(app, pilot)
            await _report_a_run_again(app, pilot, store)

    asyncio.run(navigate())


def _write_blocked_handoff(state_writer: storage.StateWriter) -> None:
    """Write two tasks, the first blocked and handed off with evidence."""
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


def _assert_help_is_at_the_bottom(
    app: ui.MonitorApp, navigation: widgets.Static
) -> None:
    """Check the place, height and keys of the keyboard help."""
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


def _assert_details_are_styled(app: ui.MonitorApp) -> None:
    """Check the styles and the evidence list of the selected task."""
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


async def _assert_details_scroll_to_the_end(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    pane: containers.VerticalScroll,
    navigation: widgets.Static,
) -> None:
    """Open the details and page to their last line."""
    await pilot.press("enter", "enter", "pagedown")
    await pilot.pause(0.3)
    assert app.focused is not None
    assert app.focused.id == pane.id
    assert pane.scroll_offset.y > 0
    await pilot.press("end")
    await pilot.pause(0.3)
    assert "Evidence&#160;entry&#160;two" in app.export_screenshot()
    assert navigation.region.bottom == app.size.height


async def _assert_next_task_starts_at_the_top(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    pane: containers.VerticalScroll,
) -> None:
    """Select the next task and return to the details."""
    await pilot.press("shift+tab", "down")
    await pilot.pause(0.1)
    assert app.focused is not None
    assert app.focused.id == app.task_table.id
    assert pane.scroll_offset.y == 0
    assert "Task: task-two" in support.detail_text(app)
    await pilot.press("tab")
    assert app.focused is not None
    assert app.focused.id == pane.id


def test_navigation_help_and_scroll(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep keyboard help visible and task detail scroll positions useful."""
    _write_blocked_handoff(state_writer)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == 3
            )
            navigation = app.query_one("#navigation", widgets.Static)
            _assert_help_is_at_the_bottom(app, navigation)
            _assert_details_are_styled(app)

            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            await _assert_details_scroll_to_the_end(
                app, pilot, pane, navigation
            )
            await _assert_next_task_starts_at_the_top(app, pilot, pane)
            await pilot.resize_terminal(42, 24)
            assert navigation.region.height > 1
            assert navigation.region.bottom == app.size.height
            assert "Ctrl+Q" in app.export_screenshot()

    asyncio.run(inspect())


async def _assert_evidence_shortcut_round_trip(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    pane: containers.VerticalScroll,
) -> None:
    """Jump to the evidence, read it all and return to the task."""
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


async def _assert_empty_evidence_and_header(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    pane: containers.VerticalScroll,
) -> None:
    """Use the shortcut on a task without evidence, then on the parent."""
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
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == 3
            )
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            await pilot.press("enter")
            assert app.focused is app.task_table
            for width in (160, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause()
                await _assert_evidence_shortcut_round_trip(app, pilot, pane)

            await _assert_empty_evidence_and_header(app, pilot, pane)

    asyncio.run(inspect())


async def _select_second_run_and_task(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> None:
    """Check the unselected cells, then select the second rows."""
    # These unselected names can appear only in table cells.
    # Inspect rendered content, since table model values may be whole
    # even when the terminal clips them to their header widths.
    screenshot = app.export_screenshot()
    assert "Deliverable" in screenshot
    assert "task-two" in screenshot
    await pilot.press("down", "enter", "down", "enter")
    assert "Run ID: run-two" in support.detail_text(app)
    assert "Task: task-two" in support.detail_text(app)


async def _assert_selection_after_a_run_is_added(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    store: storage.StateStore,
) -> None:
    """Add a run above the selected one."""
    with store.writer() as owner:
        owner.write_manifest(
            support.deliverable_manifest(
                "run-one", support.fresh_tasks(_NAMED_TASKS)
            )
        )
    await support.wait_until(pilot, lambda: app.run_table.row_count == 3)
    assert app.run_table.row_count == 3
    await pilot.pause(0.1)
    assert app.run_table.cursor_row == 2
    assert app.task_table.cursor_row == 2
    assert "Task: task-two" in support.detail_text(app)


async def _assert_selection_after_a_run_is_removed(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], root: pathlib.Path
) -> None:
    """Remove a run that is not selected."""
    (root / "run-three" / models.STATE_NAME).unlink()
    (root / "run-three").rmdir()
    await support.wait_until(pilot, lambda: app.run_table.row_count == 2)
    assert app.run_table.row_count == 2
    await pilot.pause(0.1)
    assert app.run_table.cursor_row == 1
    assert app.task_table.cursor_row == 2
    assert "Run ID: run-two" in support.detail_text(app)
    assert "Task: task-two" in support.detail_text(app)


async def _assert_selection_after_a_task_is_added(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    store: storage.StateStore,
) -> None:
    """Add a task above the selected one."""
    added_task = models.Assignment(
        "task-new",
        "task-new",
        support.attempt("attempt-new"),
        1,
        "Cara",
    )
    with store.writer() as owner:
        owner.write_manifest(
            support.deliverable_manifest(
                "run-two", (added_task, *_NAMED_TASKS), revision=2
            )
        )
    await support.wait_until(pilot, lambda: app.task_table.row_count == 4)
    assert app.task_table.row_count == 4
    await pilot.pause(0.1)
    assert app.task_table.cursor_row == app.task_table.get_row_index("task-two")
    assert "Task: task-two" in support.detail_text(app)


def test_selection_survives_live_row_rebuilds(tmp_path: pathlib.Path) -> None:
    """Keep the highlighted run and task while other manifest rows change."""
    store = storage.StateStore(tmp_path)
    with store.writer() as owner:
        for run_id in ("run-three", "run-two"):
            tasks = (
                _NAMED_TASKS
                if run_id == "run-two"
                else support.fresh_tasks(_NAMED_TASKS)
            )
            owner.write_manifest(support.deliverable_manifest(run_id, tasks))

    async def navigate() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await support.wait_until(
                pilot, lambda: app.run_table.row_count == 2
            )
            assert app.run_table.row_count == 2
            await pilot.pause(0.1)
            await _select_second_run_and_task(app, pilot)
            await _assert_selection_after_a_run_is_added(app, pilot, store)
            await _assert_selection_after_a_run_is_removed(app, pilot, tmp_path)
            await _assert_selection_after_a_task_is_added(app, pilot, store)

            # Leave queued highlight events as the Pilot tears down the DOM.
            app.run_table.move_cursor(row=0)

    asyncio.run(navigate())


def _delta_without_the_first_task(
    tasks: tuple[models.Assignment, ...],
) -> backend.Delta:
    """Return an update that leaves only the second task in the run."""
    parent = models.Parent("deliverable", "Deliverable", (tasks[1],))
    remaining = backend.TaskSnapshot(
        parent_id=parent.parent_id,
        task_id=tasks[1].task_id,
        title=tasks[1].title,
        assignment_id=tasks[1].assignment_id,
        revision=tasks[1].revision,
        owner=tasks[1].owner,
        progress=models.Progress.PLANNED,
        report=None,
        kind=tasks[1].kind,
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
    return backend.Delta(
        backend.Snapshot((run,)),
        ("run",),
        (("run", "first"),),
        (),
        (("run", "deliverable"),),
    )


async def _assert_retry_keeps_selection(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    manifest: models.Manifest,
) -> None:
    """Retry the selected task under the other task's owner."""
    tasks = manifest.parents[0].tasks
    owner = tasks[1].owner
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
    await support.wait_until(
        pilot,
        lambda: (
            f"Attempt: {support.attempt('retry')}"
            in support.detail_text(app).replace("\n" + " " * 16, "")
        ),
    )
    assert support.task_labels(app) == [
        "▾ 0/2 Deliverable",
        "  first",
        "  second",
    ]
    assert "Task: first" in support.detail_text(app)
    assert f"Attempt: {support.attempt('retry')}" in support.detail_text(
        app
    ).replace("\n" + " " * 16, "")
    assert app.task_table.get_row("first")[2].plain == owner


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
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == 3
            )
            await pilot.press("enter")
            assert "Task: first" in support.detail_text(app)
            await _assert_retry_keeps_selection(
                app, pilot, state_writer, manifest
            )

            # Valid manifest writes retain prior tasks. Exercise the UI's
            # removal handling separately through its snapshot interface.
            delta = _delta_without_the_first_task(tasks)
            app.post_message(ui.MonitorUpdate(delta))
            await pilot.pause(0.1)
            assert support.task_labels(app) == ["▾ 0/1 Deliverable", "  second"]
            assert app.task_table.cursor_row == 1
            assert "Task: second" in support.detail_text(app)
            assert f"Attempt: {support.attempt('a2')}" in support.detail_text(
                app
            ).replace("\n" + " " * 16, "")

    asyncio.run(inspect())


def _write_a_long_report(
    state_writer: storage.StateWriter, task: models.Assignment
) -> None:
    """Report enough evidence to make the details taller than a window."""
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="deliverable",
            task_id=task.task_id,
            assignment_id=task.assignment_id,
            revision=task.revision,
            sequence=1,
            progress=models.Progress.RUNNING,
            event=models.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
            evidence=tuple(f"Artifact {i:02d}" for i in range(40)),
        )
    )


def _write_two_long_tasks(state_writer: storage.StateWriter) -> None:
    """Write two tasks whose details are taller than any window used here."""
    state_writer.write_manifest(support.deliverable_manifest("run", _TWO_TASKS))
    for task in _TWO_TASKS:
        _write_a_long_report(state_writer, task)


async def _retry_the_first_task(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
) -> None:
    """Start a second attempt at the selected first task, and show it."""
    retry = dataclasses.replace(
        _TWO_TASKS[0], assignment_id=support.attempt("retry"), revision=2
    )
    state_writer.write_manifest(
        support.deliverable_manifest("run", (retry, _TWO_TASKS[1]), revision=2)
    )
    _write_a_long_report(state_writer, retry)

    def shown() -> bool:
        detail = support.detail_text(app).replace("\n" + " " * 16, "")
        return retry.assignment_id in detail and "Artifact 39" in detail

    await support.wait_until(pilot, shown)
    assert shown()


async def _scroll_the_first_task_details(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> containers.VerticalScroll:
    """Focus the tasks and scroll the first one's details down ten lines.

    Returns:
        The scrolled details pane.
    """
    await support.wait_until(pilot, lambda: app.task_table.row_count == 3)
    pane = app.query_one("#detail-pane", containers.VerticalScroll)
    await pilot.press("enter")
    assert "Task: first" in support.detail_text(app)
    pane.scroll_to(y=10, animate=False)
    await pilot.pause()
    assert pane.scroll_offset.y == 10
    return pane


def test_detail_scroll_survives_a_resize(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep the reader's place while the details are laid out again."""
    _write_two_long_tasks(state_writer)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            pane = await _scroll_the_first_task_details(app, pilot)
            for width, height in ((80, 24), (120, 40)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                assert "Task: first" in support.detail_text(app)
                assert pane.scroll_offset.y == 10

    asyncio.run(inspect())


def test_detail_scroll_is_restored_only_to_the_same_task(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """A saved position is not applied to another task or to a retry."""
    _write_two_long_tasks(state_writer)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            pane = await _scroll_the_first_task_details(app, pilot)
            saved = app._detail_scroll_identity()
            app._restore_detail_scroll(saved, 20)
            await pilot.pause()
            assert pane.scroll_offset.y == 20
            await pilot.press("down")
            await pilot.pause()
            assert "Task: second" in support.detail_text(app)
            assert pane.max_scroll_y >= 20
            # A reflow restores after the next refresh. A new selection
            # queues its own jump to the top behind that, which would hide
            # a wrong restore, so call the restore once the jump is done.
            app._restore_detail_scroll(saved, 20)
            await pilot.pause()
            assert pane.scroll_offset.y == 0
            await pilot.press("up")
            await pilot.pause()
            saved = app._detail_scroll_identity()
            await _retry_the_first_task(app, pilot, state_writer)
            pane.scroll_to(y=5, animate=False)
            await pilot.pause()
            assert pane.max_scroll_y >= 20
            app._restore_detail_scroll(saved, 20)
            await pilot.pause()
            assert pane.scroll_offset.y == 5

    asyncio.run(inspect())

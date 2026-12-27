"""Dividers that the reader moves with the mouse and keyboard."""

import asyncio
from collections.abc import Iterator
import contextlib
import dataclasses
import datetime
import pathlib

from rich import text
from textual import containers
from textual import events
from textual import pilot as pilot_module
from textual import widget
from textual import widgets

from tests.monitoring.tui import support
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import panes
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_DRAG_TASKS = tuple(
    models.Assignment(
        f"task-{i}",
        f"task-{i}",
        support.attempt(f"attempt-{i}"),
        1,
        "worker",
    )
    for i in range(30)
)


def _write_a_long_report(state_writer: storage.StateWriter) -> models.Report:
    """Write thirty tasks, the last with code and much evidence.

    Returns:
        The report that was written.
    """
    tasks = _DRAG_TASKS
    state_writer.write_manifest(support.deliverable_manifest("run", tasks))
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
    return report


@dataclasses.dataclass(frozen=True)
class _Parts:
    """Widgets read once, so that a replaced one fails the checks."""

    table: widgets.DataTable[text.Text]
    pane: containers.VerticalScroll
    run_divider: widget.Widget
    detail_divider: widget.Widget


async def _assert_the_run_divider_follows_the_mouse(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    run_divider: widget.Widget,
) -> None:
    """Drag the run divider and release it outside."""
    assert run_divider.region.y == 7
    await pilot.mouse_down(run_divider, offset=(3, 0))
    assert app.mouse_captured is run_divider
    await pilot.hover(offset=(3, 12))
    assert app.run_table.region.height == 12
    await pilot.mouse_up(offset=(119, 12))
    assert app.mouse_captured is None
    assert app.run_table.region.height == 12


async def _assert_a_width_drag_keeps_rows(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    parts: _Parts,
    first: text.Text,
) -> None:
    """Narrow the tables with the detail divider held."""
    table = parts.table
    assert app.mouse_captured is parts.detail_divider
    await pilot.hover(offset=(42, 5))
    assert table.region.width == 42
    support.assert_screen_cell_width(app)
    assert table.get_row(_DRAG_TASKS[0].task_id)[0] is first


async def _assert_updates_arrive_during_the_drag(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    report: models.Report,
    detail_divider: widget.Widget,
) -> None:
    """Report more evidence while the divider is held."""
    for seq in range(2, 8):
        state_writer.write_report(
            dataclasses.replace(
                report,
                sequence=seq,
                event=models.Event.PROGRESS,
                evidence=(*report.evidence, f"Latest evidence {seq}"),
            )
        )
    await support.wait_until(
        pilot, lambda: "Latest evidence 7" in support.detail_text(app)
    )
    assert "Latest evidence 7" in support.detail_text(app)
    assert app.mouse_captured is detail_divider


async def _assert_the_narrowest_table_keeps_the_reader(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parts: _Parts
) -> None:
    """Check the table's limit, the selection and the newest evidence."""
    table, pane = parts.table, parts.pane
    assert app.mouse_captured is None
    assert table.region.width == panes.MIN_RESIZABLE_TABLE_WIDTH
    assert app.focused is pane
    assert table.cursor_row == len(_DRAG_TASKS) - 1
    assert pane.scroll_offset.y > 0
    await pilot.press("end")
    await pilot.pause(0.3)
    assert "Latest&#160;evidence&#160;7" in app.export_screenshot()


async def _assert_the_release_limits_the_details(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parts: _Parts
) -> int:
    """Release past the narrowest details, and return the width.

    Returns:
        The task table's width after the release.
    """
    table, pane = parts.table, parts.pane
    detail_divider = parts.detail_divider
    # Releasing outside the other extreme leaves usable details.
    await pilot.mouse_down(detail_divider, offset=(0, 5))
    await pilot.mouse_up(offset=(119, 5))
    assert pane.region.width == panes.MIN_DETAIL_WIDTH
    assert app.mouse_captured is None
    return table.region.width


async def _assert_escape_cancels_a_drag(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    parts: _Parts,
    wide_width: int,
) -> None:
    """Press Escape while a divider is held."""
    table, detail_divider = parts.table, parts.detail_divider
    # Escape restores the pre-drag width and stops stale motion.
    await pilot.mouse_down(detail_divider, offset=(0, 5))
    await pilot.hover(offset=(50, 5))
    assert table.region.width == 50
    await pilot.press("escape")
    assert app.mouse_captured is None
    await pilot.hover(offset=(70, 5))
    assert table.region.width == wide_width


async def _assert_a_reflow_ends_a_drag(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parts: _Parts
) -> None:
    """Change from wide to stacked while a divider is held."""
    table, detail_divider = parts.table, parts.detail_divider
    # Changing from wide to stacked mid-drag releases capture.
    await pilot.mouse_down(detail_divider, offset=(0, 5))
    await pilot.resize_terminal(117, 40)
    assert app.mouse_captured is None
    assert table.region.width == 117
    support.assert_screen_cell_width(app)


async def _assert_stacked_drags_keep_minimum_heights(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parts: _Parts
) -> tuple[int, int]:
    """Drag both stacked dividers, and return the chosen heights.

    Returns:
        The detail divider's row and the run table's height.
    """
    table, pane = parts.table, parts.pane
    run_divider, detail_divider = parts.run_divider, parts.detail_divider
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
    assert table.cursor_row == len(_DRAG_TASKS) - 1
    return stacked_extent, stacked_run


async def _assert_each_layout_keeps_its_sizes(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    parts: _Parts,
    wide_width: int,
    stacked: tuple[int, int],
) -> None:
    """Return to both layouts and find the sizes chosen there."""
    table, pane = parts.table, parts.pane
    detail_divider = parts.detail_divider
    stacked_extent, stacked_run = stacked
    await pilot.resize_terminal(118, 40)
    assert table.region.width == wide_width - 2
    assert app.run_table.region.height == 12
    await pilot.resize_terminal(120, 40)
    assert table.region.width == wide_width
    await pilot.resize_terminal(117, 40)
    assert detail_divider.region.y == stacked_extent
    support.assert_screen_cell_width(app)
    assert app.run_table.region.height == stacked_run
    assert app.focused is pane


def test_drag_panes_across_layouts(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Drag outside handles, clamp pane sizes and retain data during updates."""
    report = _write_a_long_report(state_writer)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await support.wait_until(
                pilot,
                lambda: app.task_table.row_count == len(_DRAG_TASKS) + 1,
            )
            assert app.task_table.row_count == len(_DRAG_TASKS) + 1
            await pilot.press("g", "enter", "ctrl+end", "enter", "pagedown")
            await pilot.pause(0.3)
            parts = _Parts(
                app.task_table,
                app.query_one("#detail-pane", containers.VerticalScroll),
                app.query_one("#run-divider"),
                app.query_one("#detail-divider"),
            )
            assert app.focused is parts.pane
            assert parts.pane.scroll_offset.y > 0
            support.assert_screen_cell_width(app)
            first = parts.table.get_row(_DRAG_TASKS[0].task_id)[0]
            await _assert_the_run_divider_follows_the_mouse(
                app, pilot, parts.run_divider
            )
            # Width changes must update columns without replacing rows.
            await pilot.mouse_down(parts.detail_divider, offset=(0, 5))
            await _assert_a_width_drag_keeps_rows(app, pilot, parts, first)
            await _assert_updates_arrive_during_the_drag(
                app, pilot, state_writer, report, parts.detail_divider
            )
            await pilot.mouse_up(offset=(0, 5))  # Past the narrowest table.
            await _assert_the_narrowest_table_keeps_the_reader(
                app, pilot, parts
            )
            wide_width = await _assert_the_release_limits_the_details(
                app, pilot, parts
            )
            await _assert_escape_cancels_a_drag(app, pilot, parts, wide_width)
            await _assert_a_reflow_ends_a_drag(app, pilot, parts)
            stacked = await _assert_stacked_drags_keep_minimum_heights(
                app, pilot, parts
            )
            await _assert_each_layout_keeps_its_sizes(
                app, pilot, parts, wide_width, stacked
            )

    asyncio.run(inspect())


async def _assert_keys_move_the_side_by_side_dividers(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    table: widgets.DataTable[text.Text],
    navigation: widgets.Static,
) -> int:
    """Resize, pan and reset, and return the selected row.

    Returns:
        The task table's row that was selected first.
    """
    await pilot.press("enter", "down")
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
    return cursor


async def _assert_keys_move_the_stacked_dividers(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    table: widgets.DataTable[text.Text],
    pane: widget.Widget,
    cursor: int,
) -> None:
    """Resize and reset under a narrower window."""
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


def test_keyboard_resize_and_reset(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Resize both dividers without moving selection or keyboard focus."""
    tasks = tuple(
        models.Assignment(
            f"task-{i}", f"task-{i}", support.attempt(f"a{i}"), 1, "worker"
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
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == len(tasks) + 1
            )
            assert app.task_table.row_count == len(tasks) + 1
            table = app.task_table
            navigation = app.query_one("#navigation", widgets.Static)
            pane = app.query_one("#detail-pane")
            cursor = await _assert_keys_move_the_side_by_side_dividers(
                app, pilot, table, navigation
            )
            await _assert_keys_move_the_stacked_dividers(
                app, pilot, table, pane, cursor
            )

    asyncio.run(inspect())


@contextlib.contextmanager
def _let_go_afterwards(app: ui.MonitorApp) -> Iterator[None]:
    """Stop any drag before the app closes, even after a failed assertion.

    Closing with a divider held raises ScreenStackError, which would hide the
    assertion that failed.
    """
    try:
        yield
    finally:
        app._panes.stop_drag()


async def _hold_the_detail_divider(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> widget.Widget:
    """Drag the detail divider to column 50 and keep the button down.

    Returns:
        The divider being dragged.
    """
    divider = app.query_one("#detail-divider")
    await pilot.mouse_down(divider, offset=(0, 5))
    await pilot.hover(offset=(50, 5))
    assert app.mouse_captured is divider
    assert app.task_table.region.width == 50
    return divider


def test_drag_stops_when_the_terminal_loses_focus(
    tmp_path: pathlib.Path,
) -> None:
    """A divider is let go, so later pointer movement resizes nothing."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            with _let_go_afterwards(app):
                divider = await _hold_the_detail_divider(app, pilot)
                app.post_message(events.AppBlur())
                await pilot.pause()
                assert app.mouse_captured is None
                assert not divider.has_class("resizing")
                await pilot.hover(offset=(70, 5))
                assert app.task_table.region.width == 50

    asyncio.run(inspect())


def test_close_handler_lets_go_of_a_held_divider(
    tmp_path: pathlib.Path,
) -> None:
    """The handler that runs on close releases a divider being dragged."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            divider = await _hold_the_detail_divider(app, pilot)
            # A real close has no screen left to release the mouse on, so
            # the handler's own release raises ScreenStackError. Call the
            # handler while the screen is still there.
            app.on_unmount()
            assert app.mouse_captured is None
            assert not divider.has_class("resizing")
            await pilot.hover(offset=(70, 5))
            assert app.task_table.region.width == 50

    asyncio.run(inspect())


def test_resize_key_ends_a_drag(tmp_path: pathlib.Path) -> None:
    """R during a drag cancels it instead of starting keyboard resizing."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            with _let_go_afterwards(app):
                width = app.task_table.region.width
                assert width != 50
                await _hold_the_detail_divider(app, pilot)
                await pilot.press("r")
                assert app.mouse_captured is None
                assert app.task_table.region.width == width
                navigation = app.query_one("#navigation", widgets.Static)
                assert "Resize Runs" not in str(navigation.content)
                await pilot.hover(offset=(70, 5))
                assert app.task_table.region.width == width

    asyncio.run(inspect())


def test_resize_hint_follows_a_reflow(tmp_path: pathlib.Path) -> None:
    """The keys in the hint match the divider's direction in each layout."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            navigation = app.query_one("#navigation", widgets.Static)
            await pilot.press("r", "tab")
            assert "Resize Details ←→" in str(navigation.content)
            await pilot.resize_terminal(117, 40)
            await pilot.pause()
            assert "Resize Details ↑↓" in str(navigation.content)
            await pilot.resize_terminal(120, 40)
            await pilot.pause()
            assert "Resize Details ←→" in str(navigation.content)

    asyncio.run(inspect())

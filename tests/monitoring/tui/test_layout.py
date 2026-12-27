"""Pane sizes for each window size, and reflow between the layouts."""

import asyncio
import dataclasses
import datetime
import pathlib

import pytest
from rich import text
from textual import containers
from textual import pilot as pilot_module
from textual import widgets

from tests.monitoring.tui import support
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import panes
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

# Terminal size, then run table, task table, table pane and detail pane
# extents, and the classes of the dividers and workspace that are on.
type _Sizes = tuple[int, int, int, int, int]
_WIDE = "run detail wide"
_STACKED = "run detail"


def _sizes(app: ui.MonitorApp) -> tuple[_Sizes, str, str]:
    tables = app.query_one("#tables")
    pane = app.query_one("#detail-pane")
    workspace = app.query_one("#workspace")
    shown = [
        name
        for name, on in (
            ("run", app.query_one("#run-divider").display),
            ("detail", app.query_one("#detail-divider").display),
            ("wide", workspace.has_class("wide")),
            ("compact", workspace.has_class("compact")),
        )
        if on
    ]
    return (
        (
            app.run_table.region.height,
            app.task_table.region.height,
            tables.region.width,
            pane.region.width,
            pane.region.height,
        ),
        " ".join(shown),
        str(app.query_one("#detail-divider", widgets.Static).content),
    )


def _columns(app: ui.MonitorApp) -> tuple[int, int]:
    return (
        next(iter(app.run_table.columns.values())).width,
        next(iter(app.task_table.columns.values())).width,
    )


async def _resize(
    pilot: pilot_module.Pilot[None], width: int, height: int
) -> None:
    await pilot.resize_terminal(width, height)
    await pilot.pause()


_CASES: tuple[tuple[tuple[int, int], _Sizes, str, tuple[int, int]], ...] = (
    ((120, 40), (7, 31, 80, 39, 39), _WIDE, (35, 22)),
    ((150, 30), (7, 21, 90, 59, 29), _WIDE, (45, 27)),
    ((200, 30), (7, 21, 106, 93, 29), _WIDE, (48, 35)),
    ((118, 30), (7, 21, 80, 37, 29), _WIDE, (35, 22)),
    ((120, 12), (5, 5, 80, 39, 11), _WIDE, (35, 22)),
    ((120, 11), (4, 5, 80, 39, 10), _WIDE + " compact", (35, 22)),
    ((120, 10), (4, 4, 80, 39, 9), _WIDE + " compact", (35, 22)),
    ((120, 9), (4, 4, 80, 39, 8), "detail wide compact", (35, 22)),
    ((117, 40), (7, 14, 117, 117, 16), _STACKED, (48, 41)),
    ((100, 19), (5, 5, 100, 100, 6), _STACKED, (48, 32)),
    ((100, 18), (4, 4, 100, 100, 7), _STACKED + " compact", (48, 32)),
    ((100, 15), (4, 4, 100, 100, 4), _STACKED + " compact", (48, 32)),
    ((100, 14), (4, 4, 100, 100, 5), "compact", (48, 32)),
)


def test_pane_sizes_at_each_layout_boundary(tmp_path: pathlib.Path) -> None:
    """Each window size gives the same panes, dividers and column widths."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            seen = []
            for terminal, *_ in _CASES:
                await _resize(pilot, *terminal)
                sizes, shown, glyph = _sizes(app)
                assert glyph == ("↔" if "wide" in shown else "↕"), terminal
                seen.append((terminal, sizes, shown, _columns(app)))
            assert seen == list(_CASES)

    asyncio.run(inspect())


@pytest.mark.parametrize(
    ("start", "keys", "end", "expected"),
    [
        # A tables height chosen earlier is ignored without its divider.
        ((100, 40), ["tab", *["down"] * 20], (100, 14), (4, 4, 100, 100, 5)),
        # A run height chosen in a compact window grows to the minimum.
        ((120, 11), ["up"], (120, 40), (5, 33, 80, 39, 39)),
    ],
)
def test_chosen_size_after_reflow(
    tmp_path: pathlib.Path,
    start: tuple[int, int],
    keys: list[str],
    end: tuple[int, int],
    expected: _Sizes,
) -> None:
    """Keep a chosen size only as far as the new window allows."""

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=start) as pilot:
            await pilot.press("r", *keys, "escape")
            await _resize(pilot, *end)
            assert _sizes(app)[0] == expected

    asyncio.run(inspect())


def _write_sixty_tasks(
    state_writer: storage.StateWriter,
) -> tuple[tuple[models.Assignment, ...], models.Report]:
    """Write more tasks and evidence than any window shows.

    Returns:
        The tasks and the report of the last one.
    """
    tasks = tuple(
        models.Assignment(
            f"verify-results-{index:02}",
            f"verify-results-{index:02}",
            support.attempt(f"attempt-{index:02}"),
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
    return tasks, report


@dataclasses.dataclass(frozen=True)
class _Parts:
    """Widgets read once, so that a replaced one fails the checks."""

    pane: containers.VerticalScroll
    navigation: widgets.Static


async def _assert_wide_windows_tile_the_panes(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parts: _Parts
) -> None:
    """Check the pane edges at each wide size."""
    pane, navigation = parts.pane, parts.navigation
    for width, height in ((120, 40), (150, 36), (200, 42), (240, 42)):
        await pilot.resize_terminal(width, height)
        await pilot.pause(0.1)
        assert app.run_table.region.y == pane.region.y
        assert app.run_table.region.bottom + 1 == app.task_table.region.y
        assert app.run_table.region.right + 1 == pane.region.x
        assert app.task_table.region.right + 1 == pane.region.x
        assert app.task_table.region.bottom == pane.region.bottom
        assert pane.region.bottom == navigation.region.y
        assert navigation.region.bottom == height
        assert app.run_table.max_scroll_x == 0
        assert app.task_table.max_scroll_x == 0


async def _open_the_last_task_details(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    tasks: tuple[models.Assignment, ...],
    report: models.Report,
    pane: containers.VerticalScroll,
) -> None:
    """Select the last task and scroll its details."""
    await pilot.press("g", "enter", "ctrl+end", "enter")
    assert app.focused is pane
    assert app.task_table.cursor_row == len(tasks) - 1
    assert f"Task: {report.task_id}" in support.detail_text(app)
    await pilot.press("pagedown")
    await pilot.pause(0.3)
    assert pane.scroll_offset.y > 0


def _assert_the_cursor_row_is_in_view(
    table: widgets.DataTable[text.Text], tasks: tuple[models.Assignment, ...]
) -> None:
    """Check that the last task stays selected and visible."""
    assert table.cursor_row == len(tasks) - 1
    first_visible = table.scroll_offset.y
    visible_rows = table.scrollable_content_region.height - table.header_height
    assert first_visible <= table.cursor_row < (first_visible + visible_rows)


def _assert_panes_are_stacked(
    app: ui.MonitorApp,
    width: int,
    table: widgets.DataTable[text.Text],
    parts: _Parts,
) -> None:
    """Check that the details sit under the tables."""
    pane, navigation = parts.pane, parts.navigation
    assert table.region.y - app.run_table.region.bottom in (0, 1)
    assert pane.region.y - table.region.bottom in (0, 1)
    assert pane.region.width == width
    assert pane.region.bottom == navigation.region.y


async def _assert_the_short_table_still_pans(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    table: widgets.DataTable[text.Text],
    pane: containers.VerticalScroll,
) -> None:
    """Pan the shortest table, then return to the details."""
    await pilot.press("shift+tab", "right")
    await pilot.pause(0.3)
    assert table.scroll_offset.x > 0
    await pilot.press("left", "tab")
    await pilot.pause(0.3)
    assert app.focused is pane


async def _assert_each_size_keeps_the_selection(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    tasks: tuple[models.Assignment, ...],
    report: models.Report,
    parts: _Parts,
) -> None:
    """Resize through both layouts with the details focused."""
    pane, navigation = parts.pane, parts.navigation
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
        _assert_the_cursor_row_is_in_view(table, tasks)
        assert report.task_id in app.export_screenshot()
        assert app.focused is pane
        assert pane.scroll_offset.y > 0
        assert f"Task: {report.task_id}" in support.detail_text(app).replace(
            "\n" + " " * 16, ""
        )
        if width < panes.WIDE_TERMINAL_WIDTH:
            _assert_panes_are_stacked(app, width, table, parts)
            if (width, height) == (42, 15):
                await _assert_the_short_table_still_pans(
                    app, pilot, table, pane
                )
        else:
            assert pane.region.x == app.task_table.region.right + 1
            assert pane.region.y == app.run_table.region.y


def test_responsive_layout_and_resize(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Reflow the workspace at runtime with the same selection and focus."""
    tasks, report = _write_sixty_tasks(state_writer)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == len(tasks) + 1
            )
            assert app.task_table.row_count == len(tasks) + 1
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            navigation = app.query_one("#navigation", widgets.Static)
            parts = _Parts(pane, navigation)

            await _assert_wide_windows_tile_the_panes(app, pilot, parts)
            await _open_the_last_task_details(app, pilot, tasks, report, pane)
            await _assert_each_size_keeps_the_selection(
                app, pilot, tasks, report, parts
            )
            await pilot.press("end")
            await pilot.pause(0.3)
            assert "Evidence&#160;49" in app.export_screenshot()
            await pilot.press("shift+tab", "up")
            assert app.task_table.cursor_row == len(tasks) - 2
            assert pane.scroll_offset.y == 0

    asyncio.run(inspect())

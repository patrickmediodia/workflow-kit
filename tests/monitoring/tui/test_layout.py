"""Pane sizes at the boundaries between wide, stacked and compact layouts."""

import asyncio
import pathlib

import pytest
from textual import pilot as pilot_module
from textual import widgets

from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui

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


def test_update_after_closing_is_ignored(tmp_path: pathlib.Path) -> None:
    """A reader update that arrives after shutdown changes nothing."""
    delta = backend.Delta(backend.Snapshot(), (), (), ())
    message = ui.MonitorUpdate(delta)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test():
            pass
        before = app.visible_snapshot
        app.on_monitor_update(message)
        assert app.visible_snapshot is before

    asyncio.run(inspect())

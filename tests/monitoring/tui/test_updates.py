"""Apply reader updates to the tables one delta at a time."""

import asyncio
from collections.abc import Awaitable, Callable
import pathlib
import shutil
from unittest import mock
import uuid

from rich import text
from textual import pilot as pilot_module
from textual import widgets

from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def _parent(parent_id: str, count: int, title: str = "") -> models.Parent:
    return models.Parent(
        parent_id,
        title or parent_id,
        tuple(
            models.Assignment(
                f"{parent_id}-{index}",
                f"{parent_id}-{index}",
                str(uuid.uuid4()),
                1,
                "worker",
            )
            for index in range(count)
        ),
    )


class _Reader:
    """Save runs and hand each resulting delta straight to the app."""

    def __init__(self, root: pathlib.Path) -> None:
        self.store = storage.StateStore(root / "watched")
        self.monitor = backend.Monitor(self.store.root)
        self.app = ui.MonitorApp(root / "quiet")
        self.pilot: pilot_module.Pilot[None] | None = None

    def write(
        self, run_id: str, *parents: models.Parent, revision: int = 1
    ) -> None:
        with self.store.writer() as owner:
            owner.write_manifest(models.Manifest(run_id, revision, parents))

    def remove(self, run_id: str) -> None:
        shutil.rmtree(self.store.root / run_id)

    async def deliver(self) -> None:
        self.app.post_message(ui.MonitorUpdate(self.monitor.scan()))
        assert self.pilot is not None
        await self.pilot.pause()

    def rows(self, table: widgets.DataTable[text.Text]) -> list[list[str]]:
        return [
            [str(cell).strip() for cell in table.get_row_at(index)]
            for index in range(table.row_count)
        ]


def _drive(
    root: pathlib.Path, script: Callable[[_Reader], Awaitable[None]]
) -> None:
    async def run() -> None:
        reader = _Reader(root)
        async with reader.app.run_test(size=(120, 40)) as pilot:
            reader.pilot = pilot
            await script(reader)

    asyncio.run(run())


def test_run_replaced_by_another_in_one_update(
    tmp_path: pathlib.Path,
) -> None:
    """The same number of runs can still be a different set of runs."""

    async def script(reader: _Reader) -> None:
        reader.write("first", _parent("alpha", 1))
        await reader.deliver()
        reader.remove("first")
        reader.write("second", _parent("beta", 2))
        await reader.deliver()
        assert reader.rows(reader.app.run_table) == [
            ["beta", "2", "0", "0", "0", "2"]
        ]
        assert [row[0] for row in reader.rows(reader.app.task_table)] == [
            "▾ 0/2 beta",
            "beta-0",
            "beta-1",
        ]

    _drive(tmp_path, script)


def test_large_removals_rebuild_the_table_once(
    tmp_path: pathlib.Path,
) -> None:
    """Rows leave one by one unless most of a long table is leaving."""

    async def script(reader: _Reader) -> None:
        small, large = _parent("small", 40), _parent("large", 60)
        reader.write("run", small, large)
        reader.write("zz-next", _parent("next", 1))
        await reader.deliver()
        assert reader.pilot is not None
        press = reader.pilot.press
        table = reader.app.task_table
        with (
            mock.patch.object(table, "clear", wraps=table.clear) as clear,
            mock.patch.object(
                table, "remove_row", wraps=table.remove_row
            ) as remove,
        ):
            # Collapsing the first parent leaves more rows than it removes.
            await press("tab", "up", "enter")
            assert (clear.call_count, remove.call_count) == (0, 40)
            await press("down", "enter")
            assert (clear.call_count, remove.call_count) == (1, 40)
            # Another run shares no rows with this one.
            await press("shift+tab", "down")
            assert (clear.call_count, remove.call_count) == (2, 40)

    _drive(tmp_path, script)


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

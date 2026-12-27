"""Reader updates reaching the tables and details."""

import asyncio
from collections.abc import Awaitable, Callable
import dataclasses
import datetime
import pathlib
import shutil
from unittest import mock
import uuid

import pytest
from rich import text
from textual import pilot as pilot_module
from textual import widgets
from textual.widgets import data_table

from tests import monitor_support
from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import content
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


async def _assert_handoff_shown(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], label: str
) -> None:
    """Check that the third task's cell and details show one handoff."""
    await support.wait_until(
        pilot,
        lambda: app.task_table.get_cell("third", "Handoff").plain == label,
    )
    assert app.task_table.get_cell("third", "Handoff").plain == label
    assert f"Handoff: {label}" in support.detail_text(app)


async def _assert_age_shown(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], age: str
) -> None:
    """Check that the details are repainted with an age."""
    await support.wait_until(
        pilot, lambda: age in support.detail_text(app), pause=0.05
    )
    await pilot.pause(0.1)
    assert f"Last update: {age}" in support.detail_text(app)
    assert age.split()[0].replace("<", "&lt;") in app.export_screenshot()


def _write_two_unreported_runs(state_writer: storage.StateWriter) -> None:
    """Write one run with one task and one with two."""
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
                            "first", "first", support.attempt("a1"), 1, "Alice"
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
                            "second", "second", support.attempt("b1"), 1, "Bob"
                        ),
                        models.Assignment(
                            "third",
                            "third",
                            support.attempt("c1"),
                            1,
                            "[red]Carol\x1b]0;",
                        ),
                    ),
                ),
            ),
        )
    )


async def _assert_unreported_tasks_are_unknown(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None]
) -> None:
    """Select the third task, which has no report."""
    assert app.run_table.get_row("one")[1].plain == "1"
    assert app.run_table.get_row("two")[1].plain == "2"
    assert "Owner: Alice" in support.detail_text(app)
    assert "Last update: Unknown" in support.detail_text(app)
    await pilot.press("down", "enter", "down", "enter")
    assert "Task: third" in support.detail_text(app)
    assert "Owner: [red]Carol�]0;" in support.detail_text(app)
    assert "Evidence  None reported" in support.detail_text(app)
    assert "Handoff: Unknown" in support.detail_text(app)
    assert "Evidence: None reported" in support.detail_text(app)
    assert app.task_table.get_cell("third", "Handoff").plain == "Unknown"


async def _assert_each_open_handoff(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    report: models.Report,
) -> None:
    """Report the states before completion, one at a time."""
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
        await _assert_handoff_shown(app, pilot, label)


async def _assert_completed_handoff(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    report: models.Report,
) -> None:
    """Report completion and check everything it shows."""
    state_writer.write_report(report)
    await support.wait_until(
        pilot, lambda: app.run_table.get_row("two")[4].plain == "1"
    )
    assert app.run_table.get_row("two")[1].plain == "1"
    assert app.run_table.get_row("two")[4].plain == "1"
    assert app.task_table.get_row("third")[1].plain == "done"
    assert app.task_table.get_row("third")[3].plain == "Completed"
    detail = support.detail_text(app)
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


def test_navigation_and_live_updates(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Use the keyboard to inspect assignments, unknowns and worker handoff."""
    store = storage.StateStore(tmp_path)
    _write_two_unreported_runs(state_writer)
    report = models.Report(
        run_id="two",
        parent_id="deliverable",
        task_id="third",
        assignment_id=support.attempt("c1"),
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
            await support.wait_until(
                pilot, lambda: app.run_table.row_count == 2, pause=0.05
            )
            assert app.run_table.row_count == 2
            await _assert_unreported_tasks_are_unknown(app, pilot)
            await _assert_each_open_handoff(app, pilot, state_writer, report)
            await _assert_completed_handoff(app, pilot, state_writer, report)

    asyncio.run(navigate())
    assert (
        monitor_support.saved_report(store, "two", support.attempt("c1"))
        == report
    )


def _require_fixed_width_updates(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail on a cell update that asks to remeasure its column."""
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

    monkeypatch.setattr(widgets.DataTable, "update_cell", fixed_width_update)


async def _assert_completion_updates_cells(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    report: models.Report,
) -> None:
    """Complete the selected task."""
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
    await support.wait_until(
        pilot,
        lambda: app.task_table.get_row("second")[1].plain == "done",
    )
    assert app.task_table.get_row("second")[1].plain == "done"
    assert app.task_table.get_row("second")[3].plain == "Completed"
    assert app.run_table.get_row("run")[4].plain == "1"
    assert "Handoff: Completed" in support.detail_text(app)


async def _assert_retry_keeps_the_row_selected(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    manifest: models.Manifest,
) -> None:
    """Retry the selected task with a shorter owner."""
    tasks = manifest.parents[0].tasks
    retry = models.Assignment(
        "second", "second", support.attempt("a3"), 2, "Bob"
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
    await support.wait_until(
        pilot,
        lambda: app.task_table.get_row("second")[2].plain == "Bob",
    )
    assert app.task_table.get_row("second")[1].plain == "planned"
    assert app.task_table.get_row("second")[3].plain == "Unknown"
    assert app.run_table.get_row("run")[1].plain == "2"
    assert app.task_table.cursor_row == app.task_table.get_row_index("second")
    assert "Task: second" in support.detail_text(app)
    assert "Owner: Bob" in support.detail_text(app)


def test_live_cell_updates_keep_layout_and_selection(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Update shorter values and retry owners with fixed-width columns."""
    tasks = (
        models.Assignment("first", "first", support.attempt("a1"), 1, "Alice"),
        models.Assignment(
            "second", "second", support.attempt("a2"), 1, "A-long-worker-name"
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
        assignment_id=support.attempt("a2"),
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
            await support.wait_until(
                pilot, lambda: app.task_table.row_count == 3
            )
            assert app.task_table.row_count == 3
            await pilot.press("enter", "down", "enter")
            assert app.task_table.cursor_row == app.task_table.get_row_index(
                "second"
            )
            assert app.task_table.get_row("second")[1].plain == "⚙ running"
            # The columns belong to the layout. A content update must not
            # request Textual's potentially whole-column remeasurement.
            _require_fixed_width_updates(monkeypatch)
            await _assert_completion_updates_cells(
                app, pilot, state_writer, report
            )

            await pilot.resize_terminal(80, 24)
            await _assert_retry_keeps_the_row_selected(
                app, pilot, state_writer, manifest
            )

    asyncio.run(navigate())


def _write_duplicate_titles(
    state_writer: storage.StateWriter,
) -> models.Manifest:
    """Write two runs whose two tasks look alike.

    Returns:
        The first run's manifest.
    """
    title = "Duplicate [bold] title" + " with longer description" * 6
    tasks = (
        models.Assignment("first", title, support.attempt("a1"), 1, "Alice"),
        models.Assignment(
            "second",
            title.replace(" title", "\u2028title"),
            support.attempt("a2"),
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
            (dataclasses.replace(parent, tasks=support.fresh_tasks(tasks)),),
        )
    )
    return manifest


async def _assert_duplicates_stay_apart(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], parent: models.Parent
) -> None:
    """Select between equal titles in both runs and both views."""
    title = parent.tasks[0].title
    assert [
        app.run_table.get_row(run_id)[0].plain
        for run_id in ("run-one", "run-two")
    ] == [parent.title, parent.title]
    assert support.task_labels(app) == [
        "▾ 0/2 Prepare [green] work",
        f"  {title}",
        f"  {title}",
    ]
    assert "Task ID: first" in support.detail_text(app)
    await pilot.press("down", "enter", "down")
    assert "Run ID: run-two" in support.detail_text(app)
    assert "Task ID: second" in support.detail_text(app)
    assert "Owner: Bob" in support.detail_text(app)
    await pilot.press("g")
    assert support.task_labels(app) == [title, title]
    assert "Task ID: second" in support.detail_text(app)
    await pilot.press("shift+tab", "up", "enter", "down")
    assert "Run ID: run-one" in support.detail_text(app)
    assert "Task ID: second" in support.detail_text(app)


async def _assert_a_new_parent_renames_the_run(
    app: ui.MonitorApp,
    pilot: pilot_module.Pilot[None],
    state_writer: storage.StateWriter,
    reader: backend.Monitor,
    manifest: models.Manifest,
) -> None:
    """Add a parent to the run of the selected task."""
    parent = manifest.parents[0]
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
                            "third",
                            "Verify",
                            support.attempt("a3"),
                            1,
                            "Cara",
                        ),
                    ),
                ),
            ),
        )
    )
    await support.deliver_scan(app, pilot, reader)
    name = "Prepare [green] work + 1 more"
    assert app.run_table.get_row("run-one")[0].plain == name
    assert f"Run: {name}" in support.detail_text(app)
    assert "Task ID: second" in support.detail_text(app)
    assert app.task_table.cursor_row == app.task_table.get_row_index("second")


async def _assert_long_title_survives_resizing(
    app: ui.MonitorApp, pilot: pilot_module.Pilot[None], title: str
) -> None:
    """Read the whole title at a narrower and a wider size."""
    for width in (118, 42):
        await pilot.resize_terminal(width, 40)
        await pilot.pause()
        support.assert_screen_cell_width(app)
        detail = support.detail_text(app).replace("\n" + " " * 16, "")
        assert f"Task: {title}" in detail
        assert "Task ID: second" in detail
        assert "Run ID: run-one" in detail


def test_duplicate_and_long_titles_keep_identity_on_manifest_update(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Navigate identical title cells and refresh names after parents expand."""
    manifest = _write_duplicate_titles(state_writer)
    parent = manifest.parents[0]
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            await support.deliver_scan(app, pilot, reader)
            await _assert_duplicates_stay_apart(app, pilot, parent)
            await _assert_a_new_parent_renames_the_run(
                app, pilot, state_writer, reader, manifest
            )
            await _assert_long_title_survives_resizing(
                app, pilot, parent.tasks[0].title
            )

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
                            "task", "task", support.attempt("a1"), 1, "Bob"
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
            assignment_id=support.attempt("a1"),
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
            await support.wait_until(
                pilot, lambda: app.run_table.row_count == 1, pause=0.05
            )
            assert "<5s ago" in support.detail_text(app)
            for next_age in ("5–9s ago", "10–14s ago", "1m ago"):
                age = next_age
                await _assert_age_shown(app, pilot, age)

    asyncio.run(inspect())

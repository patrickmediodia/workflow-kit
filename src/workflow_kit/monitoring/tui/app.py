"""Replaceable, read-only Textual frontend for the monitor service."""

import dataclasses
import pathlib
import threading
from typing import ClassVar

from rich import text
from textual import app
from textual import binding
from textual import containers
from textual import events
from textual import geometry
from textual import message
from textual import widgets

from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import content
from workflow_kit.monitoring.tui import panes
from workflow_kit.monitoring.tui import tree

AGE_REFRESH_SECONDS = 1.0
BULK_REMOVAL_THRESHOLD = 32


def _navigation_hint() -> text.Text:
    return text.Text.assemble(
        ("↑↓", "bold cyan"),
        " Move ",
        ("←→", "bold cyan"),
        " Pan ",
        ("Enter", "bold cyan"),
        " Select ",
        ("G", "bold cyan"),
        " View ",
        ("E", "bold cyan"),
        " Evidence ",
        ("Home", "bold cyan"),
        " Top ",
        ("R", "bold cyan"),
        " Resize ",
        ("Tab/Shift+Tab", "bold cyan"),
        " ",
        ("PgUp/Dn", "bold cyan"),
        " ",
        ("Ctrl+Q", "bold cyan"),
        " Quit",
    )


def _by_run(identities: tuple[tuple[str, str], ...]) -> dict[str, set[str]]:
    grouped: dict[str, set[str]] = {}
    for run_id, identity in identities:
        grouped.setdefault(run_id, set()).add(identity)
    return grouped


class _SelectionTable(widgets.DataTable[text.Text]):
    """Keep the highlighted row visible when the table viewport changes."""

    _viewport_size: geometry.Size | None = None

    def on_resize(self, event: events.Resize) -> None:
        """Scroll after Textual has updated the table's own dimensions."""
        previous = self._viewport_size
        self._viewport_size = event.size
        if previous is not None and previous != event.size and self.row_count:
            self.call_after_refresh(self._reveal_selection, self.scroll_x)

    def _reveal_selection(self, x: float) -> None:
        self.move_cursor()
        self.scroll_to(x=x, animate=False)

    def size_columns(
        self, labels: tuple[str, ...], widths: tuple[int, ...]
    ) -> None:
        """Resize fixed-width columns while retaining keyed rows."""
        if not self.columns:
            for label, width in zip(labels, widths, strict=True):
                self.add_column(label, key=label, width=width)
            return
        if tuple(column.width for column in self.ordered_columns) == widths:
            return
        offset = self.scroll_offset
        for column, width in zip(self.ordered_columns, widths, strict=True):
            column.width = width
        # Textual 8.2.8 exposes column metadata but no column resize method.
        # All rows in these tables have fixed height. Invalidate its rendering
        # cache and update only the virtual width, avoiding rebuilding rows.
        self._clear_caches()
        self.virtual_size = geometry.Size(
            sum(
                column.get_render_width(self) for column in self.ordered_columns
            ),
            self.virtual_size.height,
        )
        self.refresh(layout=True)
        self.call_after_refresh(self.scroll_to, x=offset.x, animate=False)


class MonitorUpdate(message.Message):
    """Immutable service update posted from the filesystem reader thread."""

    def __init__(self, delta: backend.Delta) -> None:
        """Carry the snapshot and changed task and parent identities."""
        super().__init__()
        self.delta = delta


class MonitorApp(app.App[None]):
    """Display live run counts and details without writing to state storage."""

    TITLE = "Workflow monitor"
    BINDINGS: ClassVar = [
        ("g", "cycle_grouping", "Change view"),
        ("e", "show_evidence", "Show evidence"),
        binding.Binding("r", "resize_mode", "Resize panes", priority=True),
        binding.Binding(
            "up,left", "resize_move(-1)", show=False, priority=True
        ),
        binding.Binding(
            "down,right", "resize_move(1)", show=False, priority=True
        ),
        binding.Binding(
            "tab,shift+tab", "resize_switch", show=False, priority=True
        ),
        binding.Binding("0", "resize_reset", show=False, priority=True),
        binding.Binding("escape", "resize_exit", show=False, priority=True),
    ]
    CSS = """
    Screen { layout: vertical; }
    #workspace { height: 1fr; layout: vertical; }
    #tables { height: 3fr; width: 100%; }
    #workspace.wide { layout: horizontal; }
    #workspace.wide #tables { height: 100%; }
    /* Keep a visible data row in short tables. Arrow keys still pan. */
    #workspace.compact #run-table, #workspace.compact #task-table {
        scrollbar-size-horizontal: 0;
    }
    #workspace.wide #detail-pane { height: 100%; width: 1fr; }
    #run-table { height: 7; border: solid $surface-lighten-2; }
    #task-table { height: 1fr; border: solid $surface-lighten-2; }
    #detail-pane {
        height: 1fr;
        border: solid $surface-lighten-2;
        padding: 0 1;
    }
    .divider {
        height: 1;
        width: 100%;
        background: $surface-lighten-1;
        color: $text-muted;
        content-align: center middle;
    }
    #workspace.wide #detail-divider { width: 1; height: 100%; }
    .divider:hover, .divider.resizing { background: $accent; color: $text; }
    #run-table, #task-table, #detail-pane {
        border-title-color: $text-muted;
        scrollbar-size-vertical: 1;
    }
    #run-table:focus, #task-table:focus, #detail-pane:focus {
        border: solid $accent;
        border-title-color: $accent;
    }
    #details { height: auto; }
    #navigation { height: auto; padding: 0 1; background: $panel; }
    """

    def __init__(
        self, root: pathlib.Path, *, reconcile: threading.Event | None = None
    ) -> None:
        """Configure the state reader and optional explicit recovery signal."""
        super().__init__()
        self._monitor = backend.Monitor(root)
        self._stop = threading.Event()
        self._reader = threading.Thread(target=self._monitor_loop, daemon=True)
        self._reconcile = reconcile
        self.visible_snapshot = backend.Snapshot()
        self._runs: dict[str, backend.RunSnapshot] = {}
        self._tasks: dict[str, backend.TaskSnapshot] = {}
        self._selected_run: str | None = None
        self._selected_row: str | None = None
        self._tree = tree.Tree(lambda: (self._selected_run, self._selected_row))
        self._parents: dict[str, backend.ParentSnapshot] = {}
        self._visible_rows: tuple[str, ...] = ()
        self._visible_row_keys: set[str] = set()
        self._detail_selection: (
            tuple[
                str | None,
                str | None,
                backend.TaskSnapshot | content.ParentRow | None,
                str,
                int,
                str,
            ]
            | None
        ) = None
        self._panes = panes.Panes(
            self,
            size_columns=self._size_columns,
            reflow_details=self._reflow_details,
            navigation_hint=_navigation_hint,
        )

    def compose(self) -> app.ComposeResult:
        """Create the run, task and detail views."""
        with panes.Workspace(self._panes, id="workspace"):
            with containers.Vertical(id="tables"):
                yield _SelectionTable(id="run-table", cursor_type="row")
                yield panes.Divider(
                    self._panes, "↕", id="run-divider", classes="divider"
                )
                yield _SelectionTable(id="task-table", cursor_type="row")
            yield panes.Divider(
                self._panes, "↕", id="detail-divider", classes="divider"
            )
            with containers.VerticalScroll(id="detail-pane"):
                yield widgets.Static(
                    content.empty_details(), id="details", markup=False
                )
        yield widgets.Static(_navigation_hint(), id="navigation", markup=False)

    @property
    def run_table(self) -> _SelectionTable:
        """Table of workflow runs."""
        return self.query_one("#run-table", _SelectionTable)

    @property
    def task_table(self) -> _SelectionTable:
        """Table of tasks within the selected run."""
        return self.query_one("#task-table", _SelectionTable)

    def on_mount(self) -> None:
        """Start the background reader after mounting the read-only view."""
        self._panes.layout_workspace(
            geometry.Size(self.size.width, self.size.height - 1)
        )
        self.run_table.border_title = "Runs"
        self.task_table.border_title = f"Tasks · {self._tree.grouping}"
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        pane.border_title = "Task details"
        self.run_table.focus()
        self.set_interval(AGE_REFRESH_SECONDS, self._refresh_details)
        self._reader.start()

    def _detail_scroll_identity(
        self,
    ) -> tuple[str | None, str | None, str | None, int | None]:
        task = self._tasks.get(self._selected_row or "")
        return (
            self._selected_run,
            self._selected_row,
            task.assignment_id if task is not None else None,
            task.revision if task is not None else None,
        )

    def _restore_detail_scroll(
        self,
        identity: tuple[str | None, str | None, str | None, int | None],
        y: int,
    ) -> None:
        if self._detail_scroll_identity() == identity:
            self.query_one("#detail-pane", containers.VerticalScroll).scroll_to(
                y=y, animate=False
            )

    def on_app_blur(self, _: events.AppBlur) -> None:
        """Stop dragging when the terminal loses focus."""
        self._panes.stop_drag()

    def check_action(
        self, action: str, parameters: tuple[object, ...]
    ) -> bool | None:
        """Make navigation shortcuts available in the appropriate context.

        Returns:
            Whether the evidence or resize action is available, or the
            inherited decision for other actions.
        """
        if action == "show_evidence":
            return (
                self._panes.resize_target is None
                and not self._panes.dragging
                and self._selected_row in self._tasks
            )
        if action == "resize_exit":
            return self._panes.resize_target is not None or self._panes.dragging
        if action.startswith("resize_") and action != "resize_mode":
            return (
                self._panes.resize_target is not None
                and not self._panes.dragging
            )
        return super().check_action(action, parameters)

    def action_resize_mode(self) -> None:
        """Enter keyboard resizing or return to ordinary navigation."""
        self._panes.toggle_mode()

    def action_resize_switch(self) -> None:
        """Switch which divider the keyboard controls."""
        self._panes.switch()

    def action_resize_move(self, direction: int) -> None:
        """Move the selected divider by one terminal cell."""
        self._panes.move(direction)

    def action_resize_reset(self) -> None:
        """Restore automatic pane sizes for the current layout."""
        self._panes.reset()

    def action_resize_exit(self) -> None:
        """Cancel an active drag or leave keyboard resizing mode."""
        self._panes.leave()

    def _size_columns(
        self, run_widths: tuple[int, ...], task_widths: tuple[int, ...]
    ) -> None:
        self.run_table.size_columns(content.RUN_COLUMNS, run_widths)
        self.task_table.size_columns(content.TASK_COLUMNS, task_widths)

    def _reflow_details(self) -> None:
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        scroll_y = pane.scroll_offset.y
        identity = self._detail_scroll_identity()
        self._refresh_details()
        # During reflow the scrollable content can briefly be shorter.
        pane.call_after_refresh(self._restore_detail_scroll, identity, scroll_y)

    def on_unmount(self) -> None:
        """Request shutdown of filesystem watching."""
        self._panes.stop_drag()
        self._stop.set()
        self._reader.join(timeout=1)

    def _monitor_loop(self) -> None:
        for delta in self._monitor.updates(
            stop=self._stop, reconcile=self._reconcile
        ):
            if self._stop.is_set():
                return
            if delta.changed:
                self.post_message(MonitorUpdate(delta))

    def on_monitor_update(self, message: MonitorUpdate) -> None:
        """Apply a reader delta to the tables on the UI thread."""
        if not self.is_running:
            return
        delta = message.delta
        previous = self._runs
        self._runs = {run.run_id: run for run in delta.snapshot.runs}
        task_changes = _by_run(delta.changed_tasks)
        parent_changes = _by_run(delta.changed_parents)
        for run_id in delta.changed_runs:
            self._update_run(
                self._runs[run_id],
                task_changes.get(run_id, set()),
                parent_changes.get(run_id, set()),
            )
        for run_id in delta.removed_runs:
            self._tree.remember_collapsed_attempts(run_id)
        if previous.keys() != self._runs.keys():
            self._replace_run_rows()
        else:
            for run_id in delta.changed_runs:
                run = self._runs[run_id]
                old_run = previous[run_id]
                if (
                    run.counts != old_run.counts
                    or len(run.tasks) != len(old_run.tasks)
                    or content.run_name(run) != content.run_name(old_run)
                ):
                    self._update_run_row(run)
        selected_run = self._selected_run
        if selected_run not in self._runs:
            selected_run = next(iter(self._runs), None)
            self._select_run(selected_run)
        self.visible_snapshot = delta.snapshot
        self._refresh_details()

    def _update_run(
        self,
        run: backend.RunSnapshot,
        changed_tasks: set[str],
        changed_parents: set[str],
    ) -> None:
        old_index = self._tree.run_indexes.get(run.run_id)
        if old_index is None:
            recovered = self._tree.collapse_recovery.pop(run.run_id, None)
            if recovered is not None:
                index = tree.RunIndex.build(run)
                self._tree.reveal_renewed_work(recovered, index, changed_tasks)
                self._tree.run_indexes[run.run_id] = index
            return
        reindex = run.revision != old_index.run.revision
        index = (
            tree.RunIndex.build(run)
            if reindex
            else dataclasses.replace(old_index, run=run)
        )
        structural = reindex and (
            index.tasks != old_index.tasks or index.parents != old_index.parents
        )
        revealed = self._tree.reveal_renewed_work(
            old_index, index, changed_tasks
        )
        self._tree.run_indexes[run.run_id] = index
        if run.run_id == self._selected_run:
            self._update_tasks(
                index,
                changed_tasks,
                changed_parents | revealed,
                structural=structural,
            )

    def _replace_run_rows(self) -> None:
        table = self.run_table
        # Clearing and rebuilding rows emits intermediate highlight events.
        # Keep those events from overriding the preserved selection.
        with table.prevent(widgets.DataTable.RowHighlighted):
            table.clear()
            for run in self._runs.values():
                table.add_row(*content.run_cells(run), key=run.run_id)
            if self._selected_run in self._runs:
                row = table.get_row_index(self._selected_run)
                table.move_cursor(row=row)

    def _update_run_row(self, run: backend.RunSnapshot) -> None:
        # The layout sets fixed widths, so incremental updates need no
        # content width measurement.
        for column, value in zip(
            content.RUN_COLUMNS, content.run_cells(run), strict=True
        ):
            self.run_table.update_cell(run.run_id, column, value)

    def _update_tasks(
        self,
        index: tree.RunIndex,
        task_ids: set[str],
        parent_ids: set[str],
        *,
        structural: bool,
    ) -> None:
        grouped = self._tree.grouped
        changed: set[str] = set()
        for task_id in task_ids:
            old = self._tasks.get(task_id)
            task = index.task(task_id)
            if task is None:
                continue
            # Detail-only changes leave table cells untouched.
            if old is None or content.task_cells(
                old, grouped=grouped
            ) != content.task_cells(task, grouped=grouped):
                changed.add(task_id)
            self._tasks[task_id] = task
        if structural:
            self._load_task_indexes(index.run)
            self._project_tasks(changed=changed)
            return
        for parent_id in parent_ids:
            parent = index.parent(parent_id)
            assert parent is not None
            self._parents[parent_id] = parent
        self._refresh_groups(parent_ids, changed=changed)

    def _project_tasks(self, *, changed: set[str]) -> None:
        self._tree.project(self._parents, changed=changed)
        self._render_tasks(
            self._tree.visible_rows(self._tasks), changed=changed
        )

    def _refresh_groups(
        self, parent_ids: set[str], *, changed: set[str]
    ) -> None:
        if self._tree.refresh(parent_ids, self._parents, changed=changed):
            self._render_tasks(
                self._tree.visible_rows(self._tasks), changed=changed
            )
        else:
            self._update_visible_cells(changed)

    def _update_visible_cells(self, changed: set[str]) -> None:
        self._update_cells(changed & self._visible_row_keys)

    def _update_cells(self, keys: set[str]) -> None:
        for key in keys:
            for column, cell in zip(
                content.TASK_COLUMNS, self._row_cells(key), strict=True
            ):
                self.task_table.update_cell(key, column, cell)

    def _row_cells(self, key: str) -> tuple[text.Text, ...]:
        if key in self._tree.groups:
            return self._tree.groups[key].cells()
        return content.task_cells(self._tasks[key], grouped=self._tree.grouped)

    def _render_tasks(
        self, rows: tuple[str, ...], *, changed: set[str]
    ) -> None:
        table = self.task_table
        current = set(rows)
        pan_x = table.scroll_offset.x
        with table.prevent(widgets.DataTable.RowHighlighted):
            kept, bulk_removal = self._replace_rows(rows, changed=changed)
            self._update_cells(kept & changed)
            if rows != self._visible_rows and kept:
                # Textual's sort receives cell objects, not row keys. The
                # first cell object belongs to exactly one visible row.
                # Reorder existing rows without destroying unchanged cells.
                positions = {
                    id(table.get_cell(key, content.TASK_COLUMNS[0])): index
                    for index, key in enumerate(rows)
                }
                table.sort(
                    content.TASK_COLUMNS[0],
                    key=lambda cell: positions[id(cell)],
                )
            self._visible_rows = rows
            self._visible_row_keys = current
            self._restore_cursor(rows)
            if bulk_removal:
                table.call_after_refresh(
                    table.scroll_to, x=pan_x, animate=False
                )
        self._refresh_details()

    def _replace_rows(
        self, rows: tuple[str, ...], *, changed: set[str]
    ) -> tuple[set[str], bool]:
        """Remove the rows that leave the task table and add the new ones.

        Args:
            rows: Row keys the table is to hold.
            changed: Row keys whose cells are out of date.

        Returns:
            Keys of the rows left in place, and whether a large removal
            rebuilt the table.
        """
        table = self.task_table
        existing = set(self._visible_rows)
        current = set(rows)
        kept = existing & current
        departing = existing - current
        retained: dict[str, list[text.Text]] = {}
        # Removing a row rebuilds Textual's index. Clear once for a large
        # collapse and keep unchanged cells for the surviving rows.
        bulk_removal = bool(kept) and len(departing) > max(
            BULK_REMOVAL_THRESHOLD, len(current)
        )
        if existing and (not kept or bulk_removal):
            retained = {key: table.get_row(key) for key in kept - changed}
            table.clear()
            kept = set()
        else:
            for key in departing:
                table.remove_row(key)
        for key in rows:
            if key not in kept:
                row_cells = (
                    retained[key] if key in retained else self._row_cells(key)
                )
                table.add_row(*row_cells, key=key)
        return kept, bulk_removal

    def _restore_cursor(self, rows: tuple[str, ...]) -> None:
        if self._selected_row not in self._visible_row_keys:
            self._selected_row = next(
                (key for key in rows if key in self._tasks),
                next(iter(rows), None),
            )
        if self._selected_row is not None:
            row = self.task_table.get_row_index(self._selected_row)
            if self.task_table.cursor_row != row:
                self.task_table.move_cursor(row=row)

    def _select_run(self, run_id: str | None) -> None:
        if self._selected_run == run_id:
            return
        self._selected_run = run_id
        self._selected_row = None
        run = self._runs.get(run_id) if run_id is not None else None
        if run is not None and run.run_id not in self._tree.run_indexes:
            self._tree.run_indexes[run.run_id] = tree.RunIndex.build(run)
        self._load_task_indexes(run)
        self._project_tasks(changed=set(self._tasks))

    def _load_task_indexes(self, run: backend.RunSnapshot | None) -> None:
        self._tasks = {task.task_id: task for task in run.tasks} if run else {}
        self._parents = (
            {parent.parent_id: parent for parent in run.parents} if run else {}
        )

    def _select_row(self, key: str) -> None:
        previous = self._tasks.get(self._selected_row or "")
        current = self._tasks.get(key)
        self._selected_row = key
        if previous is not None and (
            current is None or current.parent_id != previous.parent_id
        ):
            self._refresh_groups({previous.parent_id}, changed=set())
        self._refresh_details()

    def action_cycle_grouping(self) -> None:
        """Toggle between parent hierarchy and flat workflow order."""
        self._tree.cycle_grouping()
        self.task_table.border_title = f"Tasks · {self._tree.grouping}"
        self._project_tasks(changed=set(self._tasks))

    def action_show_evidence(self) -> None:
        """Focus the selected task's details and scroll to its evidence."""
        details = self.query_one("#details", widgets.Static)
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        for offset in range(details.size.height):
            line = details.render_line(offset)
            # Match the styled heading, including a partial heading on
            # very narrow screens. Narrative and evidence entries cannot
            # introduce this reversed heading style.
            if any(
                segment.style is not None
                and segment.style.reverse
                and segment.text.strip()
                and "Evidence".startswith(segment.text.strip())
                for segment in line
            ):
                pane.focus()
                pane.scroll_to(y=offset, animate=False)
                return

    def _refresh_details(self) -> None:
        if not self.is_running:
            return
        key = self._selected_row or ""
        task = self._tasks.get(key)
        group = self._tree.groups.get(key)
        age = (
            content.age(task.report.updated_at)
            if task and task.report
            else "Unknown"
        )
        run = (
            self._runs.get(self._selected_run)
            if self._selected_run is not None
            else None
        )
        selection = (
            self._selected_run,
            self._selected_row,
            task or group,
            age,
            self._panes.detail_width,
            content.run_name(run) if run is not None else "",
        )
        previous = self._detail_selection
        if previous == selection:
            return
        self._detail_selection = selection
        detail = content.empty_details()
        if run is not None:
            if task is not None:
                detail = content.details(
                    run,
                    task,
                    parent_title=self._parents[task.parent_id].title,
                    age=age,
                    width=self._panes.detail_width,
                )
            elif group is not None:
                detail = content.parent_details(
                    run,
                    group,
                    blocked_tasks=tuple(
                        f"{content.title_label(self._tasks[task_id].title)}"
                        f" ({task_id})"
                        for task_id in group.summary.blocked_task_ids
                    ),
                    width=self._panes.detail_width,
                )
        self.query_one("#details", widgets.Static).update(detail)
        # Live updates to the same assignment preserve the reader's scroll.
        old_task = previous[2] if previous is not None else None
        if (
            previous is None
            or previous[:2] != selection[:2]
            or (
                task is not None
                and isinstance(old_task, backend.TaskSnapshot)
                and (task.assignment_id, task.revision)
                != (old_task.assignment_id, old_task.revision)
            )
        ):
            self.query_one(
                "#detail-pane", containers.VerticalScroll
            ).scroll_home(animate=False)

    def _current_row(
        self,
        event: widgets.DataTable.RowHighlighted | widgets.DataTable.RowSelected,
    ) -> str | None:
        # Row events can be queued while a live update rebuilds either table.
        # Check the current cursor key before acting on an earlier event.
        table = event.data_table
        if (
            not self.is_running
            or not table.is_mounted
            or event.row_key is None
            or not table.is_valid_coordinate(table.cursor_coordinate)
        ):
            return None
        current = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
        return current.value if current == event.row_key else None

    def on_data_table_row_highlighted(
        self, event: widgets.DataTable.RowHighlighted
    ) -> None:
        """Follow the keyboard cursor across runs and rows."""
        key = self._current_row(event)
        if key is None:
            return
        if event.data_table.id == "run-table" and key in self._runs:
            self._select_run(key)
        elif event.data_table.id == "task-table" and key in self._visible_rows:
            self._select_row(key)

    def on_data_table_row_selected(
        self, event: widgets.DataTable.RowSelected
    ) -> None:
        """Enter opens a run or task, or toggles a parent header."""
        key = self._current_row(event)
        if key is None or event.data_table is not self.focused:
            return
        if event.data_table.id == "run-table" and key in self._runs:
            self.task_table.focus()
        elif event.data_table.id == "task-table" and key in self._tree.groups:
            self._selected_row = key
            parent_id = self._tree.toggle(key)
            self._refresh_groups({parent_id}, changed=set())
            self._refresh_details()
        elif event.data_table.id == "task-table" and key in self._tasks:
            self._select_row(key)
            self.query_one("#detail-pane", containers.VerticalScroll).focus()

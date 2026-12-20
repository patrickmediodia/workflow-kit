"""Replaceable, read-only Textual frontend for the monitor service."""

import datetime
import pathlib
import threading
from typing import cast

from rich import text
from textual import app
from textual import containers
from textual import events
from textual import geometry
from textual import message
from textual import widgets

from workflow_monitor import monitor
from workflow_monitor import state

AGE_REFRESH_SECONDS = 1.0
AGE_BUCKET_SECONDS = 5
WIDE_TERMINAL_WIDTH = 118
COMPACT_TERMINAL_HEIGHT = 20  # Room for 17 pane rows and wrapped help.
MIN_TABLE_WIDTH = 80
MAX_TABLE_WIDTH = 106
MAX_RUN_COLUMN_WIDTH = 48
TABLE_FRAME_WIDTH = 3  # Two border cells and a scrollbar.
DETAIL_FRAME_WIDTH = 5  # Borders, padding and a scrollbar.
CELL_PADDING_WIDTH = 2
HANDOFF_COLUMN_WIDTH = 14
RUN_COLUMNS = ("Run", "Planned", "Running", "Blocked", "Done")
TASK_COLUMNS = ("Task", "Progress", "Owner", "Handoff")
PROGRESS_STYLES = {
    state.Progress.PLANNED: "bold dim",
    state.Progress.RUNNING: "bold cyan",
    state.Progress.BLOCKED: "bold #ff667f",
    state.Progress.DONE: "bold green",
}
HANDOFF_STYLES = {
    state.Handoff.COMPLETED: "bold green",
    state.Handoff.BLOCKED: "bold #ff667f",
    state.Handoff.NEEDS_DECISION: "bold yellow",
}


def _age(timestamp: str) -> str:
    age = (
        datetime.datetime.now(datetime.UTC)
        - datetime.datetime.fromisoformat(timestamp)
    ).total_seconds()
    if age < 0:
        return "Unknown (future timestamp)"
    if age < AGE_BUCKET_SECONDS:
        return f"<{AGE_BUCKET_SECONDS}s ago"
    if age < 60:
        lower = int(age // AGE_BUCKET_SECONDS) * AGE_BUCKET_SECONDS
        upper = lower + AGE_BUCKET_SECONDS - 1
        return f"{lower}–{upper}s ago"
    if age < 3600:
        return f"{int(age // 60)}m ago"
    return f"{int(age // 3600)}h ago"


def _field(label: str, value: str, *, style: str = "") -> text.Text:
    return text.Text.assemble((f"{label}: ", "dim"), (value, style))


def _section(label: str, items: tuple[str, ...], color: str) -> text.Text:
    section = text.Text.assemble((label, f"bold {color}"))
    if not items:
        section.append("  None reported", style="dim")
    for item in items:
        section.append("\n  • ", style=color)
        section.append(item)
    return section


def _empty_details() -> text.Text:
    return text.Text.assemble(
        ("No tasks available\n", "bold"),
        ("Waiting for tasks in a run manifest.", "dim"),
    )


def _metadata_line(width: int, *fields: text.Text) -> text.Text:
    """Keep related fields together when they fit, otherwise wrap by field."""
    separator = text.Text("  │  ", style="dim")
    joined = separator.join(fields)
    if joined.cell_len <= width:
        return joined
    return text.Text("\n").join(fields)


def _details(
    run_id: str, task: monitor.TaskSnapshot, *, age: str, width: int
) -> text.Text:
    report = task.report
    updated = f"{age} ({report.updated_at})" if report else "Unknown"
    event = report.event.value if report else "Unknown"
    handoff = report.handoff if report else None
    identity = _metadata_line(
        width,
        _field("Task", task.task_id, style="bold"),
        _field("Progress", task.progress, style=PROGRESS_STYLES[task.progress]),
    )
    assignment = _metadata_line(
        width, _field("Run", run_id), _field("Attempt", task.assignment_id)
    )
    metadata = _metadata_line(
        width,
        _field("Owner", task.owner or "Unknown"),
        _field("Latest event", event),
    )
    gates = _metadata_line(
        width,
        *(
            _field(label, "unknown", style="dim")
            for label in ("Acceptance", "Review", "Human approval")
        ),
    )
    return text.Text("\n").join(
        (
            identity,
            assignment,
            metadata,
            _field("Last update", updated),
            _field(
                "Handoff",
                handoff or "Unknown",
                style=HANDOFF_STYLES[handoff] if handoff else "dim",
            ),
            gates,
            text.Text(),
            _section("Blockers", report.blockers if report else (), "yellow"),
            _section("Next steps", report.next_steps if report else (), "cyan"),
            _section("Evidence", report.evidence if report else (), "cyan"),
        )
    )


def _navigation_hint() -> text.Text:
    return text.Text.assemble(
        ("↑↓", "bold cyan"),
        " Move  ",
        ("←→", "bold cyan"),
        " Pan  ",
        ("Enter", "bold cyan"),
        " Open  ",
        ("Tab/Shift+Tab", "bold cyan"),
        " Focus  ",
        ("PgUp/Dn", "bold cyan"),
        " Scroll  ",
        ("Ctrl+Q", "bold cyan"),
        " Quit",
    )


def _run_cells(run: monitor.RunSnapshot) -> tuple[text.Text, ...]:
    return tuple(
        text.Text(str(value), overflow="ellipsis")
        for value in (
            run.run_id,
            run.counts.planned,
            run.counts.running,
            run.counts.blocked,
            run.counts.done,
        )
    )


def _task_cells(task: monitor.TaskSnapshot) -> tuple[text.Text, ...]:
    handoff = task.report.handoff if task.report else None
    return tuple(
        text.Text(str(value), overflow="ellipsis")
        for value in (
            task.task_id,
            task.progress,
            task.owner or "Unknown",
            handoff or "Unknown",
        )
    )


class _SelectionTable(widgets.DataTable[text.Text]):
    """Keep the highlighted row visible when the table viewport changes."""

    _viewport_size: geometry.Size | None = None

    def on_resize(self, event: events.Resize) -> None:
        """Scroll after Textual has updated the table's own dimensions."""
        previous = self._viewport_size
        self._viewport_size = event.size
        if previous is not None and previous != event.size and self.row_count:
            self.call_after_refresh(self.move_cursor)


class MonitorUpdate(message.Message):
    """Immutable service update posted from the filesystem reader thread."""

    def __init__(self, delta: monitor.Delta) -> None:
        """Carry the snapshot and changed task identities."""
        super().__init__()
        self.delta = delta


class MonitorApp(app.App[None]):
    """Display live run counts and details without writing to state storage."""

    TITLE = "Workflow monitor"
    CSS = """
    Screen { layout: vertical; }
    #workspace { height: 1fr; layout: vertical; }
    #tables { height: 3fr; width: 100%; min-height: 11; }
    #workspace.wide { layout: horizontal; }
    #workspace.wide #tables { height: 100%; min-height: 0; }
    #workspace.compact #tables { min-height: 8; }
    #workspace.compact #run-table { height: 4; }
    #workspace.compact #detail-pane { min-height: 4; }
    /* Keep a visible data row in short tables. Arrow keys still pan. */
    #workspace.compact #run-table, #workspace.compact #task-table {
        scrollbar-size-horizontal: 0;
    }
    #workspace.wide #detail-pane { height: 100%; width: 1fr; }
    #run-table { height: 7; border: solid $surface-lighten-2; }
    #task-table {
        height: 2fr;
        min-height: 4;
        border: solid $surface-lighten-2;
    }
    #detail-pane {
        height: 2fr;
        min-height: 6;
        border: solid $surface-lighten-2;
        padding: 0 1;
    }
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
        self._monitor = monitor.Monitor(root)
        self._stop = threading.Event()
        self._reader = threading.Thread(target=self._monitor_loop, daemon=True)
        self._reconcile = reconcile
        self.visible_snapshot = monitor.Snapshot()
        self._runs: dict[str, monitor.RunSnapshot] = {}
        self._tasks: dict[str, monitor.TaskSnapshot] = {}
        self._selected_run: str | None = None
        self._selected_task: str | None = None
        self._detail_selection: (
            tuple[str | None, monitor.TaskSnapshot | None, str, int] | None
        ) = None
        self._table_width = 0
        self._detail_width = 0

    def compose(self) -> app.ComposeResult:
        """Create the run, task and detail views."""
        with containers.Container(id="workspace"):
            with containers.Vertical(id="tables"):
                yield _SelectionTable(id="run-table", cursor_type="row")
                yield _SelectionTable(id="task-table", cursor_type="row")
            with containers.VerticalScroll(id="detail-pane"):
                yield widgets.Static(
                    _empty_details(), id="details", markup=False
                )
        yield widgets.Static(_navigation_hint(), id="navigation", markup=False)

    @property
    def run_table(self) -> widgets.DataTable[text.Text]:
        """Table of workflow runs."""
        return cast(
            widgets.DataTable[text.Text],
            self.query_one("#run-table", widgets.DataTable),
        )

    @property
    def task_table(self) -> widgets.DataTable[text.Text]:
        """Table of tasks within the selected run."""
        return cast(
            widgets.DataTable[text.Text],
            self.query_one("#task-table", widgets.DataTable),
        )

    def on_mount(self) -> None:
        """Start the background reader after mounting the read-only view."""
        self._layout(self.size)
        self.run_table.border_title = "Runs"
        self.task_table.border_title = "Tasks"
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        pane.border_title = "Task details"
        self.run_table.focus()
        self.set_interval(AGE_REFRESH_SECONDS, self._refresh_details)
        self._reader.start()

    def on_resize(self, event: events.Resize) -> None:
        """Reflow the workspace without changing keyboard focus or selection."""
        if self._table_width:
            self._layout(event.size)

    def _layout(self, size: geometry.Size) -> None:
        width, height = size
        wide = width >= WIDE_TERMINAL_WIDTH
        table_width = (
            min(MAX_TABLE_WIDTH, max(MIN_TABLE_WIDTH, width * 3 // 5))
            if wide
            else width
        )
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        scroll_y = pane.scroll_offset.y
        workspace = self.query_one("#workspace")
        workspace.set_class(wide, "wide")
        workspace.set_class(
            not wide and height < COMPACT_TERMINAL_HEIGHT, "compact"
        )
        tables = self.query_one("#tables")
        tables.styles.width = table_width if wide else "100%"
        self._detail_width = max(
            1, (width - table_width if wide else width) - DETAIL_FRAME_WIDTH
        )
        if table_width != self._table_width:
            self._table_width = table_width
            self._resize_tables()
        self._refresh_details()
        # During a reflow the scrollable content can briefly be shorter.
        # Restore the reader's offset after the new dimensions settle.
        pane.call_after_refresh(pane.scroll_to, y=scroll_y, animate=False)

    def _resize_tables(self) -> None:
        # Keep enough width for the count/progress labels and handoff outcomes.
        # Split the remaining task width between the identifier and the owner.
        width = max(MIN_TABLE_WIDTH, self._table_width) - TABLE_FRAME_WIDTH
        run_width = width - len(RUN_COLUMNS) * CELL_PADDING_WIDTH
        count_widths = [len(column) for column in RUN_COLUMNS[1:]]
        task_width = width - len(TASK_COLUMNS) * CELL_PADDING_WIDTH
        flexible_width = task_width - len("Progress") - HANDOFF_COLUMN_WIDTH
        task_id_width = flexible_width // 2
        layouts = (
            (
                self.run_table,
                RUN_COLUMNS,
                (
                    min(MAX_RUN_COLUMN_WIDTH, run_width - sum(count_widths)),
                    *count_widths,
                ),
            ),
            (
                self.task_table,
                TASK_COLUMNS,
                (
                    task_id_width,
                    len("Progress"),
                    flexible_width - task_id_width,
                    HANDOFF_COLUMN_WIDTH,
                ),
            ),
        )
        for table, labels, widths in layouts:
            offset = table.scroll_offset
            with table.prevent(widgets.DataTable.RowHighlighted):
                table.clear(columns=True)
                for label, column_width in zip(labels, widths, strict=True):
                    table.add_column(label, key=label, width=column_width)
                if table is self.run_table:
                    self._replace_run_rows()
                else:
                    self._replace_task_rows(tuple(self._tasks.values()))
            table.scroll_to(x=offset.x, y=offset.y, animate=False)

    def on_unmount(self) -> None:
        """Request shutdown of filesystem watching."""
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
        if previous.keys() != self._runs.keys():
            self._replace_run_rows()
        else:
            for run_id in delta.changed_runs:
                self._update_run_row(self._runs[run_id])
        selected_run = self._selected_run
        if selected_run not in self._runs:
            selected_run = next(iter(self._runs), None)
            self._select_run(selected_run)
        elif selected_run in delta.changed_runs:
            self._update_tasks(self._runs[selected_run], delta)
        self.visible_snapshot = delta.snapshot
        self._refresh_details()

    def _replace_run_rows(self) -> None:
        table = self.run_table
        # Clearing and rebuilding rows emits intermediate highlight events.
        # Keep those events from overriding the preserved selection.
        with table.prevent(widgets.DataTable.RowHighlighted):
            table.clear()
            for run in self._runs.values():
                table.add_row(*_run_cells(run), key=run.run_id)
            if self._selected_run in self._runs:
                row = table.get_row_index(self._selected_run)
                table.move_cursor(row=row)

    def _update_run_row(self, run: monitor.RunSnapshot) -> None:
        # The layout sets fixed widths, so incremental updates need no
        # content width measurement.
        for column, value in zip(RUN_COLUMNS, _run_cells(run), strict=True):
            self.run_table.update_cell(run.run_id, column, value)

    def _update_tasks(
        self, run: monitor.RunSnapshot, delta: monitor.Delta
    ) -> None:
        tasks = {task.task_id: task for task in run.tasks}
        if tuple(tasks) != tuple(self._tasks):
            self._replace_task_rows(run.tasks)
            return
        self._tasks = tasks
        for run_id, task_id in delta.changed_tasks:
            if run_id != run.run_id:
                continue
            for column, value in zip(
                TASK_COLUMNS, _task_cells(tasks[task_id]), strict=True
            ):
                self.task_table.update_cell(task_id, column, value)

    def _replace_task_rows(
        self, tasks: tuple[monitor.TaskSnapshot, ...]
    ) -> None:
        self._tasks = {task.task_id: task for task in tasks}
        table = self.task_table
        with table.prevent(widgets.DataTable.RowHighlighted):
            table.clear()
            for task in tasks:
                table.add_row(*_task_cells(task), key=task.task_id)
            if self._selected_task not in self._tasks:
                self._selected_task = next(iter(self._tasks), None)
            if self._selected_task is not None:
                row = table.get_row_index(self._selected_task)
                table.move_cursor(row=row)
        self._refresh_details()

    def _select_run(self, run_id: str | None) -> None:
        if self._selected_run == run_id:
            return
        self._selected_run = run_id
        self._selected_task = None
        self._replace_task_rows(self._runs[run_id].tasks if run_id else ())

    def _refresh_details(self) -> None:
        if not self.is_running:
            return
        task = self._tasks.get(self._selected_task or "")
        age = (
            _age(task.report.updated_at) if task and task.report else "Unknown"
        )
        selection = (self._selected_run, task, age, self._detail_width)
        previous = self._detail_selection
        if previous == selection:
            return
        self._detail_selection = selection
        detail = (
            _details(
                self._selected_run, task, age=age, width=self._detail_width
            )
            if task and self._selected_run is not None
            else _empty_details()
        )
        self.query_one("#details", widgets.Static).update(detail)
        # Return to the identity when switching tasks. Live updates to the
        # same assignment preserve the reader's scroll position.
        if (
            previous is None
            or previous[0] != self._selected_run
            or (previous[1] is None) != (task is None)
            or (
                task is not None
                and previous[1] is not None
                and task.assignment_id != previous[1].assignment_id
            )
        ):
            self.query_one(
                "#detail-pane", containers.VerticalScroll
            ).scroll_home(animate=False)

    def on_data_table_row_highlighted(
        self, event: widgets.DataTable.RowHighlighted
    ) -> None:
        """Follow the keyboard cursor across runs and tasks."""
        # Textual can emit a highlight with no row key for an empty table.
        if not self.is_running or event.row_key is None:
            return
        key = event.row_key.value
        if event.data_table.id == "run-table" and key in self._runs:
            self._select_run(key)
        elif event.data_table.id == "task-table" and key in self._tasks:
            self._selected_task = key
            self._refresh_details()

    def on_data_table_row_selected(
        self, event: widgets.DataTable.RowSelected
    ) -> None:
        """Enter navigates from a run into its tasks, then to task details."""
        if not self.is_running or event.row_key is None:
            return
        key = event.row_key.value
        if event.data_table.id == "run-table" and key in self._runs:
            self.task_table.focus()
        elif event.data_table.id == "task-table" and key in self._tasks:
            self.query_one("#detail-pane", containers.VerticalScroll).focus()

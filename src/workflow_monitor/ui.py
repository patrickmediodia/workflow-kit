"""Replaceable, read-only Textual frontend for the monitor service."""

import dataclasses
import datetime
import enum
import pathlib
import threading
from typing import ClassVar, cast

from rich import cells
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
PROGRESS_COLUMN_WIDTH = 10
MIN_FIELD_VALUE_WIDTH = 10
BULK_REMOVAL_THRESHOLD = 32
RUNNING_LABEL = "⚙️ running"
RUN_COLUMNS = ("Run", "Planned", "Running", "Blocked", "Done", "Total")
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


def _field(
    label: str, value: str, *, label_width: int, width: int, style: str = ""
) -> text.Text:
    indent = label_width + 2
    value_width = width - indent
    if value_width < MIN_FIELD_VALUE_WIDTH:
        return text.Text.assemble((f"{label}:\n", "dim"), (value, style))
    field = text.Text.assemble((f"{label:>{label_width}}: ", "dim"))
    lines = cells.chop_cells(value, width=value_width) or [value]
    field.append(lines[0], style=style)
    for line in lines[1:]:
        field.append("\n" + " " * indent)
        field.append(line, style=style)
    return field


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


def _details(
    run_id: str, task: monitor.TaskSnapshot, *, age: str, width: int
) -> text.Text:
    report = task.report
    updated = f"{age} ({report.updated_at})" if report else "Unknown"
    event = report.event.value if report else "Unknown"
    handoff = report.handoff if report else None
    progress = (
        RUNNING_LABEL
        if task.progress == state.Progress.RUNNING
        else task.progress.value
    )
    fields = (
        ("Task", task.task_id, "bold"),
        ("Progress", progress, PROGRESS_STYLES[task.progress]),
        ("Run", run_id, ""),
        ("Attempt", task.assignment_id, ""),
        ("Owner", task.owner or "Unknown", ""),
        ("Latest event", event, ""),
        ("Last update", updated, ""),
        (
            "Handoff",
            handoff or "Unknown",
            HANDOFF_STYLES[handoff] if handoff else "dim",
        ),
        ("Acceptance", "unknown", "dim"),
        ("Review", "unknown", "dim"),
        ("Human approval", "unknown", "dim"),
    )
    label_width = max(len(label) for label, _, _ in fields)
    return text.Text("\n").join(
        (
            *(
                _field(
                    label,
                    value,
                    style=style,
                    label_width=label_width,
                    width=width,
                )
                for label, value, style in fields
            ),
            text.Text(),
            _section("Blockers", report.blockers if report else (), "yellow"),
            _section("Next steps", report.next_steps if report else (), "cyan"),
            _section("Evidence", report.evidence if report else (), "cyan"),
        )
    )


def _navigation_hint() -> text.Text:
    return text.Text.assemble(
        ("↑↓", "bold cyan"),
        " Move ",
        ("←→", "bold cyan"),
        " Pan ",
        ("Enter", "bold cyan"),
        " Select ",
        ("G", "bold cyan"),
        " Group ",
        ("Tab/Shift+Tab", "bold cyan"),
        " Focus ",
        ("PgUp/Dn", "bold cyan"),
        " ",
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
            len(run.tasks),
        )
    )


def _task_cells(task: monitor.TaskSnapshot) -> tuple[text.Text, ...]:
    handoff = task.report.handoff if task.report else None
    return tuple(
        text.Text(str(value), overflow="ellipsis")
        for value in (
            task.task_id,
            RUNNING_LABEL
            if task.progress == state.Progress.RUNNING
            else task.progress.value,
            task.owner or "Unknown",
            handoff or "Unknown",
        )
    )


class _Grouping(enum.StrEnum):
    OWNER = "Owner"
    WORKFLOW = "Workflow"
    STATUS = "Status"


STATUS_ORDER = (
    state.Progress.BLOCKED,
    state.Progress.RUNNING,
    state.Progress.PLANNED,
    state.Progress.DONE,
)


@dataclasses.dataclass(frozen=True)
class _TaskGroup:
    label: str
    members: tuple[str, ...]
    collapsed: bool

    def cells(self) -> tuple[text.Text, ...]:
        """Render a disclosure row with its full current task count."""
        marker = "▸" if self.collapsed else "▾"
        return (
            text.Text(
                f"{marker} ({len(self.members)}) {self.label}",
                style="bold",
                overflow="ellipsis",
            ),
            text.Text(),
            text.Text(),
            text.Text(),
        )


def _group_tasks(
    tasks: dict[str, monitor.TaskSnapshot],
    grouping: _Grouping,
    collapsed: set[str],
) -> dict[str, _TaskGroup]:
    if grouping == _Grouping.WORKFLOW:
        return {}
    members: dict[str, list[str]] = {}
    for task in tasks.values():
        value = task.owner if grouping == _Grouping.OWNER else task.progress
        members.setdefault(value, []).append(task.task_id)
    values = members if grouping == _Grouping.OWNER else STATUS_ORDER
    groups = {}
    for value in values:
        if value not in members:
            continue
        # Colons cannot occur in validated task IDs.
        key = f"group:{grouping}:{value}"
        label = value
        if grouping == _Grouping.OWNER:
            label = f'"{value}"' if value else "(no owner)"
        groups[key] = _TaskGroup(label, tuple(members[value]), key in collapsed)
    return groups


def _group_details(
    run_id: str, grouping: _Grouping, group: _TaskGroup, *, width: int
) -> text.Text:
    fields = (
        (grouping.value, group.label),
        ("Run", run_id),
        ("Total", str(len(group.members))),
    )
    label_width = max(len(label) for label, _ in fields)
    return text.Text("\n").join(
        (
            text.Text("Group details", style="bold"),
            *(
                _field(label, value, label_width=label_width, width=width)
                for label, value in fields
            ),
            text.Text("Collapsed" if group.collapsed else "Expanded"),
            text.Text("Enter on the group header to toggle.", style="dim"),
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
    BINDINGS: ClassVar = [("g", "cycle_grouping", "Group tasks")]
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
        self._selected_row: str | None = None
        self._grouping = _Grouping.OWNER
        self._collapsed: dict[tuple[str | None, _Grouping], set[str]] = {}
        self._groups: dict[str, _TaskGroup] = {}
        self._visible_rows: tuple[str, ...] = ()
        self._detail_selection: (
            tuple[
                str | None,
                str | None,
                monitor.TaskSnapshot | _TaskGroup | None,
                str,
                int,
            ]
            | None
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
        self.task_table.border_title = f"Tasks · {self._grouping}"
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
        flexible_width = (
            task_width - PROGRESS_COLUMN_WIDTH - HANDOFF_COLUMN_WIDTH
        )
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
                    PROGRESS_COLUMN_WIDTH,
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
                    self._visible_rows = ()
                    self._render_tasks(self._visible_task_rows(), changed=set())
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

    def _collapse_choices(self) -> set[str]:
        return self._collapsed.setdefault(
            (self._selected_run, self._grouping), set()
        )

    def _visible_task_rows(self) -> tuple[str, ...]:
        if self._grouping == _Grouping.WORKFLOW:
            return tuple(self._tasks)
        rows: list[str] = []
        for key, group in self._groups.items():
            rows.append(key)
            if not group.collapsed:
                rows.extend(group.members)
        return tuple(rows)

    def _update_tasks(
        self, run: monitor.RunSnapshot, delta: monitor.Delta
    ) -> None:
        self._tasks = {task.task_id: task for task in run.tasks}
        self._project_tasks(
            changed={
                task_id
                for run_id, task_id in delta.changed_tasks
                if run_id == run.run_id
            },
        )

    def _project_tasks(self, *, changed: set[str]) -> None:
        previous = self._groups
        collapsed = self._collapse_choices()
        groups = _group_tasks(self._tasks, self._grouping, collapsed)
        # Reveal a selected task when a regrouping or live move puts it
        # in a collapsed group. Explicit collapse selects the header first.
        for key, group in groups.items():
            if group.collapsed and self._selected_row in group.members:
                collapsed.discard(key)
                groups[key] = dataclasses.replace(group, collapsed=False)
                break
        self._groups = groups
        changed.update(
            key for key, group in groups.items() if previous.get(key) != group
        )
        self._render_tasks(self._visible_task_rows(), changed=changed)

    def _row_cells(self, key: str) -> tuple[text.Text, ...]:
        if key in self._groups:
            return self._groups[key].cells()
        return _task_cells(self._tasks[key])

    def _render_tasks(
        self, rows: tuple[str, ...], *, changed: set[str]
    ) -> None:
        table = self.task_table
        existing = set(self._visible_rows)
        current = set(rows)
        pan_x = table.scroll_offset.x
        with table.prevent(widgets.DataTable.RowHighlighted):
            departing = existing - current
            retained: dict[str, list[text.Text]] = {}
            # Removing a row rebuilds Textual's index. Clear once for a
            # large collapse and keep unchanged cells for the surviving rows.
            bulk_removal = bool(existing & current) and len(departing) > max(
                BULK_REMOVAL_THRESHOLD, len(current)
            )
            if existing and (existing.isdisjoint(current) or bulk_removal):
                retained = {
                    key: table.get_row(key)
                    for key in (existing & current) - changed
                }
                table.clear()
                existing.clear()
                departing.clear()
            for key in departing:
                table.remove_row(key)
            for key in rows:
                if key not in existing:
                    row_cells = (
                        retained[key]
                        if key in retained
                        else self._row_cells(key)
                    )
                    table.add_row(*row_cells, key=key)
                elif key in changed:
                    for column, cell in zip(
                        TASK_COLUMNS, self._row_cells(key), strict=True
                    ):
                        table.update_cell(key, column, cell)
            if rows != self._visible_rows and existing:
                # Textual's sort receives cell objects, not row keys. The
                # first cell object belongs to exactly one visible row.
                # Reorder existing rows without destroying unchanged cells.
                positions = {
                    id(table.get_cell(key, TASK_COLUMNS[0])): index
                    for index, key in enumerate(rows)
                }
                table.sort(
                    TASK_COLUMNS[0], key=lambda cell: positions[id(cell)]
                )
            self._visible_rows = rows
            if self._selected_row not in current:
                self._selected_row = next(
                    (key for key in rows if key in self._tasks),
                    next(iter(rows), None),
                )
            if self._selected_row is not None:
                row = table.get_row_index(self._selected_row)
                if table.cursor_row != row:
                    table.move_cursor(row=row)
            if bulk_removal:
                table.call_after_refresh(
                    table.scroll_to, x=pan_x, animate=False
                )
        self._refresh_details()

    def _select_run(self, run_id: str | None) -> None:
        if self._selected_run == run_id:
            return
        self._selected_run = run_id
        self._selected_row = None
        self._tasks = (
            {task.task_id: task for task in self._runs[run_id].tasks}
            if run_id
            else {}
        )
        self._project_tasks(changed=set(self._tasks))

    def action_cycle_grouping(self) -> None:
        """Cycle between owner groups, workflow order and status groups."""
        modes = tuple(_Grouping)
        self._grouping = modes[(modes.index(self._grouping) + 1) % len(modes)]
        self.task_table.border_title = f"Tasks · {self._grouping}"
        self._project_tasks(changed=set())

    def _refresh_details(self) -> None:
        if not self.is_running:
            return
        key = self._selected_row or ""
        task = self._tasks.get(key)
        group = self._groups.get(key)
        age = (
            _age(task.report.updated_at) if task and task.report else "Unknown"
        )
        selection = (
            self._selected_run,
            self._selected_row,
            task or group,
            age,
            self._detail_width,
        )
        previous = self._detail_selection
        if previous == selection:
            return
        self._detail_selection = selection
        detail = _empty_details()
        if self._selected_run is not None:
            if task is not None:
                detail = _details(
                    self._selected_run, task, age=age, width=self._detail_width
                )
            elif group is not None:
                detail = _group_details(
                    self._selected_run,
                    self._grouping,
                    group,
                    width=self._detail_width,
                )
        self.query_one("#details", widgets.Static).update(detail)
        # Live updates to the same assignment preserve the reader's scroll.
        old_task = previous[2] if previous is not None else None
        if (
            previous is None
            or previous[:2] != selection[:2]
            or (
                task is not None
                and isinstance(old_task, monitor.TaskSnapshot)
                and (task.assignment_id, task.revision)
                != (old_task.assignment_id, old_task.revision)
            )
        ):
            self.query_one(
                "#detail-pane", containers.VerticalScroll
            ).scroll_home(animate=False)

    def on_data_table_row_highlighted(
        self, event: widgets.DataTable.RowHighlighted
    ) -> None:
        """Follow the keyboard cursor across runs and rows."""
        if not self.is_running or event.row_key is None:
            return
        key = event.row_key.value
        if event.data_table.id == "run-table" and key in self._runs:
            self._select_run(key)
        elif event.data_table.id == "task-table" and key in self._visible_rows:
            self._selected_row = key
            self._refresh_details()

    def on_data_table_row_selected(
        self, event: widgets.DataTable.RowSelected
    ) -> None:
        """Enter opens a run or task, or toggles a group header."""
        if not self.is_running or event.row_key is None:
            return
        key = event.row_key.value
        if event.data_table.id == "run-table" and key in self._runs:
            self.task_table.focus()
        elif event.data_table.id == "task-table" and key in self._groups:
            self._selected_row = key
            collapsed = self._collapse_choices()
            if key in collapsed:
                collapsed.remove(key)
            else:
                collapsed.add(key)
            self._project_tasks(changed=set())
        elif event.data_table.id == "task-table" and key in self._tasks:
            self.query_one("#detail-pane", containers.VerticalScroll).focus()

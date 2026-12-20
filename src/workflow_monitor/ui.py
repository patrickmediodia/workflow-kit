"""Replaceable, read-only Textual frontend for the monitor service."""

import datetime
import pathlib
import threading
from typing import cast

from rich import text
from textual import app
from textual import containers
from textual import message
from textual import widgets

from workflow_monitor import monitor

AGE_REFRESH_SECONDS = 1.0
AGE_BUCKET_SECONDS = 5
ID_COLUMN_WIDTH = 32
OWNER_COLUMN_WIDTH = 32
HANDOFF_COLUMN_WIDTH = 14
RUN_COLUMNS = ("Run", "Planned", "Running", "Blocked", "Done")
TASK_COLUMNS = ("Task", "Progress", "Owner", "Handoff")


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


def _details(run_id: str, task: monitor.TaskSnapshot) -> str:
    report = task.report
    updated = (
        f"{_age(report.updated_at)} ({report.updated_at})"
        if report
        else "Unknown"
    )
    event = report.event.value if report else "Unknown"
    handoff = report.handoff.value if report and report.handoff else "Unknown"
    evidence = ", ".join(report.evidence) if report else ""
    steps = ", ".join(report.next_steps) if report else ""
    blockers = ", ".join(report.blockers) if report else ""
    return "\n".join(
        (
            f"Run: {run_id}",
            f"Task: {task.task_id}  |  Attempt: {task.assignment_id}",
            f"Owner: {task.owner or 'Unknown'}  |  Progress: {task.progress}",
            f"Last update: {updated}  |  Latest event: {event}",
            f"Handoff: {handoff}",
            f"Evidence: {evidence or 'None reported'}",
            f"Next steps: {steps or 'None reported'}",
            f"Blockers: {blockers or 'None reported'}",
            "Acceptance: unknown | Review: unknown | Human approval: unknown",
        )
    )


def _run_cells(run: monitor.RunSnapshot) -> tuple[text.Text, ...]:
    return tuple(
        text.Text(str(value))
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
        text.Text(str(value))
        for value in (
            task.task_id,
            task.progress,
            task.owner or "Unknown",
            handoff or "Unknown",
        )
    )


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
    #run-table { height: 8; border-bottom: solid $primary; }
    #task-table { height: 1fr; border-bottom: solid $primary; }
    #detail-pane { height: 11; padding: 0 1; }
    #details { height: auto; }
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
        self._detail_text = ""

    def compose(self) -> app.ComposeResult:
        """Create the run, task and detail views."""
        yield widgets.DataTable[text.Text](id="run-table", cursor_type="row")
        yield widgets.DataTable[text.Text](id="task-table", cursor_type="row")
        with containers.VerticalScroll(id="detail-pane"):
            yield widgets.Static(
                "No tasks available", id="details", markup=False
            )
        yield widgets.Footer()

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
        for column in RUN_COLUMNS:
            self.run_table.add_column(
                column,
                key=column,
                width=ID_COLUMN_WIDTH if column == "Run" else None,
            )
        widths = {
            "Task": ID_COLUMN_WIDTH,
            "Owner": OWNER_COLUMN_WIDTH,
            "Handoff": HANDOFF_COLUMN_WIDTH,
        }
        for column in TASK_COLUMNS:
            self.task_table.add_column(
                column,
                key=column,
                width=widths.get(column),
            )
        self.run_table.focus()
        self.set_interval(AGE_REFRESH_SECONDS, self._refresh_details)
        self._reader.start()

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
        for column, value in zip(RUN_COLUMNS, _run_cells(run), strict=True):
            self.run_table.update_cell(
                run.run_id, column, value, update_width=True
            )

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
                self.task_table.update_cell(
                    task_id, column, value, update_width=True
                )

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
        detail = (
            _details(self._selected_run, task)
            if task and self._selected_run is not None
            else "No tasks available"
        )
        if self._detail_text != detail:
            self._detail_text = detail
            self.query_one("#details", widgets.Static).update(text.Text(detail))

    def on_data_table_row_highlighted(
        self, event: widgets.DataTable.RowHighlighted
    ) -> None:
        """Follow the keyboard cursor across runs and tasks."""
        if not self.is_running:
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
        if not self.is_running:
            return
        if event.data_table.id == "run-table":
            self.task_table.focus()
        else:
            self.query_one("#detail-pane", containers.VerticalScroll).focus()

"""Replaceable, read-only Textual frontend for the monitor service."""

from collections.abc import Callable
import dataclasses
import enum
import pathlib
import threading
from typing import ClassVar, cast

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
from workflow_kit.tracking.state import models

AGE_REFRESH_SECONDS = 1.0
WIDE_TERMINAL_WIDTH = 118
TABLE_MIN_HEIGHT = 5  # Frame, header, data row and horizontal scrollbar.
DETAIL_MIN_HEIGHT = 6
COMPACT_PANE_HEIGHT = 4
MIN_DETAIL_WIDTH = 30
MIN_RESIZABLE_TABLE_WIDTH = 32
DIVIDER_SIZE = 1
DEFAULT_RUN_HEIGHT = 7
MIN_TABLE_WIDTH = 80
MAX_TABLE_WIDTH = 106
MAX_RUN_COLUMN_WIDTH = 48
TABLE_FRAME_WIDTH = 3  # Two border cells and a scrollbar.
DETAIL_FRAME_WIDTH = 5  # Borders, padding and a scrollbar.
CELL_PADDING_WIDTH = 2
HANDOFF_COLUMN_WIDTH = 14
PROGRESS_COLUMN_WIDTH = 10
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


class _Grouping(enum.StrEnum):
    WORK = "Work"
    WORKFLOW = "Workflow"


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


class _Divider(widgets.Static):
    """A mouse-capturing resize handle that never takes keyboard focus."""

    ALLOW_SELECT = False

    def on_mouse_down(self, event: events.MouseDown) -> None:
        """Start resizing with the primary mouse button."""
        if event.button == 1:
            cast(MonitorApp, self.app).start_drag(self)
            event.stop()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        """Move a captured divider even when the pointer leaves its bounds."""
        cast(MonitorApp, self.app).move_drag(self, event)

    def on_mouse_up(self, event: events.MouseUp) -> None:
        """Apply the final position and release mouse capture."""
        if event.button == 1:
            viewer = cast(MonitorApp, self.app)
            viewer.move_drag(self, event)
            viewer.end_drag(self)
            event.stop()

    def on_mouse_release(self, _: events.MouseRelease) -> None:
        """Discard a drag if Textual transfers capture elsewhere."""
        if self.app.mouse_captured is not self:
            cast(MonitorApp, self.app).end_drag(self)


class _Workspace(containers.Container):
    """Measure available layout space after the navigation bar wraps."""

    def on_resize(self, event: events.Resize) -> None:
        """Reflow when the workspace's actual available dimensions change."""
        cast(MonitorApp, self.app).layout_workspace(event.size)


@dataclasses.dataclass(frozen=True)
class _PaneSizes:
    run_height: int | None = None
    tables_extent: int | None = None


@dataclasses.dataclass(frozen=True)
class _Drag:
    divider: _Divider
    original: _PaneSizes


@dataclasses.dataclass(frozen=True)
class _RunIndex:
    """Locate changed identities without scanning an unchanged manifest."""

    run: backend.RunSnapshot
    tasks: dict[str, int]
    parents: dict[str, int]

    @classmethod
    def build(cls, run: backend.RunSnapshot) -> _RunIndex:
        return cls(
            run,
            {task.task_id: i for i, task in enumerate(run.tasks)},
            {parent.parent_id: i for i, parent in enumerate(run.parents)},
        )

    def task(self, task_id: str) -> backend.TaskSnapshot | None:
        position = self.tasks.get(task_id)
        return self.run.tasks[position] if position is not None else None

    def parent(self, parent_id: str) -> backend.ParentSnapshot | None:
        position = self.parents.get(parent_id)
        return self.run.parents[position] if position is not None else None


@dataclasses.dataclass(frozen=True)
class _AttemptState:
    """Only the fields needed to recognize renewed work after recovery."""

    parent_id: str
    assignment_id: str
    revision: int
    progress: models.Progress


@dataclasses.dataclass(frozen=True)
class _CollapseRecovery:
    """Remember attempts in explicitly collapsed parents of unavailable runs."""

    tasks: dict[str, _AttemptState]

    def task(self, task_id: str) -> _AttemptState | None:
        return self.tasks.get(task_id)


class Tree:
    """Group the selected run's tasks under parents, as the reader chose."""

    def __init__(
        self, selection: Callable[[], tuple[str | None, str | None]]
    ) -> None:
        """Start grouped by work, reading the selected run and row on demand."""
        self._selection = selection
        self.grouping = _Grouping.WORK
        self._collapsed: dict[str | None, dict[str, bool]] = {}
        self.groups: dict[str, content.ParentRow] = {}
        self.run_indexes: dict[str, _RunIndex] = {}
        self.collapse_recovery: dict[str, _CollapseRecovery] = {}

    @property
    def grouped(self) -> bool:
        """Whether tasks are shown under their parents."""
        return self.grouping == _Grouping.WORK

    def cycle_grouping(self) -> None:
        """Switch to the next way of grouping."""
        modes = tuple(_Grouping)
        self.grouping = modes[(modes.index(self.grouping) + 1) % len(modes)]

    def _collapse_choices(self) -> dict[str, bool]:
        selected_run, _ = self._selection()
        return self._collapsed.setdefault(selected_run, {})

    def toggle(self, key: str) -> str:
        """Open or close a parent, remembering the choice.

        Args:
            key: Row key of the parent's header.

        Returns:
            The parent's ID.
        """
        choices = self._collapse_choices()
        group = self.groups[key]
        choices[key] = not group.collapsed
        return group.summary.parent_id

    def visible_rows(
        self, tasks: dict[str, backend.TaskSnapshot]
    ) -> tuple[str, ...]:
        """List the task table's rows.

        Args:
            tasks: The selected run's tasks in workflow order.

        Returns:
            Row keys of parent headers and tasks, top to bottom.
        """
        if not self.grouped:
            return tuple(tasks)
        rows: list[str] = []
        for key, group in self.groups.items():
            rows.append(key)
            if not group.collapsed:
                rows.extend(group.summary.task_ids)
        return tuple(rows)

    def remember_collapsed_attempts(self, run_id: str) -> None:
        """Forget an unavailable run, keeping what recovery needs."""
        # Release the run's full report payloads, even if it never returns.
        # Only explicitly collapsed parents need a recovery comparison.
        index = self.run_indexes.pop(run_id, None)
        choices = self._collapsed.get(run_id, {})
        if index is None or not any(choices.values()):
            return
        self.collapse_recovery[run_id] = _CollapseRecovery(
            {
                task.task_id: _AttemptState(
                    task.parent_id,
                    task.assignment_id,
                    task.revision,
                    task.progress,
                )
                for task in index.run.tasks
                if choices.get(content.parent_key(task.parent_id))
            }
        )

    def reveal_renewed_work(
        self,
        old: _RunIndex | _CollapseRecovery,
        current: _RunIndex,
        task_ids: set[str],
    ) -> set[str]:
        """Forget the choice to close parents whose work started again.

        Args:
            old: The run's attempts as last seen.
            current: The run now.
            task_ids: Tasks that changed.

        Returns:
            IDs of the parents to open again.
        """
        choices = self._collapsed.get(current.run.run_id, {})
        renewed: set[str] = set()
        if not choices:
            return renewed
        # Net counts can stay the same when a retry and another report are
        # coalesced. Inspect changed leaves, including their attempt identity.
        for task_id in task_ids:
            task = current.task(task_id)
            previous_task = old.task(task_id)
            if (
                task is not None
                and choices.get(content.parent_key(task.parent_id))
                and task.progress != models.Progress.DONE
                and (
                    previous_task is None
                    or previous_task.progress == models.Progress.DONE
                    or previous_task.parent_id != task.parent_id
                    or previous_task.assignment_id != task.assignment_id
                    or previous_task.revision != task.revision
                    or (
                        task.progress == models.Progress.BLOCKED
                        and previous_task.progress != models.Progress.BLOCKED
                    )
                )
            ):
                renewed.add(task.parent_id)
        for parent_id in renewed:
            choices.pop(content.parent_key(parent_id))
        return renewed

    def group_row(self, parent: backend.ParentSnapshot) -> content.ParentRow:
        """Make a parent's header row, open or closed.

        Args:
            parent: Current summary of the parent.

        Returns:
            The header row.
        """
        choices = self._collapse_choices()
        key = content.parent_key(parent.parent_id)
        collapsed = choices.get(key, parent.counts.done == parent.total)
        # Retain a selected leaf on completion or when leaving Workflow.
        # A selection-driven expansion does not become a user choice.
        _, selected_row = self._selection()
        if selected_row in parent.task_ids:
            collapsed = False
        return content.ParentRow(parent, collapsed)

    def project(
        self,
        parents: dict[str, backend.ParentSnapshot],
        *,
        changed: set[str],
    ) -> None:
        """Rebuild every header of the selected run.

        Args:
            parents: The selected run's parents in workflow order.
            changed: Row keys to redraw. New and changed headers are added.
        """
        previous = self.groups
        groups: dict[str, content.ParentRow] = {}
        if self.grouped:
            for parent in parents.values():
                key = content.parent_key(parent.parent_id)
                group = self.group_row(parent)
                old = previous.get(key)
                if old is not None and old == group:
                    group = old
                else:
                    changed.add(key)
                groups[key] = group
        self.groups = groups

    def refresh(
        self,
        parent_ids: set[str],
        parents: dict[str, backend.ParentSnapshot],
        *,
        changed: set[str],
    ) -> bool:
        """Rebuild the headers of some parents.

        Args:
            parent_ids: Parents to rebuild.
            parents: The selected run's parents.
            changed: Row keys to redraw. Changed headers are added.

        Returns:
            True if a parent opened or closed.
        """
        structure_changed = False
        if self.grouped:
            for parent_id in parent_ids:
                key = content.parent_key(parent_id)
                old = self.groups[key]
                group = self.group_row(parents[parent_id])
                if old != group:
                    self.groups[key] = group
                    changed.add(key)
                    structure_changed |= old.collapsed != group.collapsed
        return structure_changed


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
        self._tree = Tree(lambda: (self._selected_run, self._selected_row))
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
        self._table_width = 0
        self._detail_width = 0
        self._workspace_size = geometry.Size(0, 0)
        self._divider_positions = (0, 0)
        self._pane_sizes: dict[bool, _PaneSizes] = {
            False: _PaneSizes(),
            True: _PaneSizes(),
        }
        self._drag: _Drag | None = None
        self._resize_target: str | None = None

    def compose(self) -> app.ComposeResult:
        """Create the run, task and detail views."""
        with _Workspace(id="workspace"):
            with containers.Vertical(id="tables"):
                yield _SelectionTable(id="run-table", cursor_type="row")
                yield _Divider("↕", id="run-divider", classes="divider")
                yield _SelectionTable(id="task-table", cursor_type="row")
            yield _Divider("↕", id="detail-divider", classes="divider")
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
        self.layout_workspace(
            geometry.Size(self.size.width, self.size.height - 1)
        )
        self.run_table.border_title = "Runs"
        self.task_table.border_title = f"Tasks · {self._tree.grouping}"
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        pane.border_title = "Task details"
        self.run_table.focus()
        self.set_interval(AGE_REFRESH_SECONDS, self._refresh_details)
        self._reader.start()

    @property
    def _wide(self) -> bool:
        return self._workspace_size.width >= WIDE_TERMINAL_WIDTH

    def layout_workspace(self, size: geometry.Size) -> None:
        """Record the usable workspace and interrupt a drag during reflow."""
        if size == self._workspace_size or not size.width:
            return
        if self._drag is not None:
            self.end_drag(self._drag.divider)
        self._workspace_size = size
        self._layout()
        if self._resize_target is not None:
            self._resize_hint()

    def _layout(self) -> tuple[int, int]:
        width, height = self._workspace_size
        wide = self._wide
        sizes = self._pane_sizes[wide]
        standard_height = 2 * TABLE_MIN_HEIGHT + DIVIDER_SIZE
        if not wide:
            standard_height += DETAIL_MIN_HEIGHT + DIVIDER_SIZE
        compact = height < standard_height
        minimum = COMPACT_PANE_HEIGHT if compact else TABLE_MIN_HEIGHT
        detail_min = COMPACT_PANE_HEIGHT if compact else DETAIL_MIN_HEIGHT
        # Hide dividers in the smallest terminals to preserve data rows.
        required = 2 * minimum + (0 if wide else detail_min + DIVIDER_SIZE)
        show_run = height >= required + DIVIDER_SIZE
        show_detail = wide or show_run
        if not show_run:
            sizes = dataclasses.replace(sizes, run_height=None)
        if not show_detail:
            sizes = dataclasses.replace(sizes, tables_extent=None)
        run_gap = DIVIDER_SIZE if show_run else 0
        detail_gap = DIVIDER_SIZE if show_detail else 0
        run_divider = self.query_one("#run-divider", _Divider)
        detail_divider = self.query_one("#detail-divider", _Divider)
        run_divider.display = show_run
        detail_divider.display = show_detail
        detail_divider.update("↔" if wide else "↕")
        workspace = self.query_one("#workspace")
        workspace.set_class(wide, "wide")
        workspace.set_class(compact, "compact")
        tables = self.query_one("#tables")
        pane = self.query_one("#detail-pane", containers.VerticalScroll)
        if wide:
            default = min(MAX_TABLE_WIDTH, max(MIN_TABLE_WIDTH, width * 3 // 5))
            table_width = min(
                width - detail_gap - MIN_DETAIL_WIDTH,
                max(MIN_RESIZABLE_TABLE_WIDTH, sizes.tables_extent or default),
            )
            tables.styles.width = table_width
            tables.styles.height = height
            pane.styles.width = width - detail_gap - table_width
            pane.styles.height = height
            table_height = height
            detail_width = width - detail_gap - table_width
        else:
            table_width = width
            detail_width = width
            usable = height - detail_gap
            table_height = min(
                max(
                    2 * minimum + run_gap,
                    sizes.tables_extent or usable * 3 // 5,
                ),
                max(0, usable - detail_min),
            )
            tables.styles.width = pane.styles.width = width
            tables.styles.height = table_height
            pane.styles.height = usable - table_height
        default_run = COMPACT_PANE_HEIGHT if compact else DEFAULT_RUN_HEIGHT
        run_height = min(
            max(minimum, sizes.run_height or default_run),
            max(0, table_height - run_gap - minimum),
        )
        self.run_table.styles.height = run_height
        self.task_table.styles.height = max(
            0, table_height - run_gap - run_height
        )
        scroll_y = pane.scroll_offset.y
        identity = self._detail_scroll_identity()
        self._detail_width = max(1, detail_width - DETAIL_FRAME_WIDTH)
        if table_width != self._table_width:
            self._table_width = table_width
            self._resize_tables()
        self._refresh_details()
        # During reflow the scrollable content can briefly be shorter.
        pane.call_after_refresh(self._restore_detail_scroll, identity, scroll_y)
        self._divider_positions = (
            run_height,
            table_width if wide else table_height,
        )
        return self._divider_positions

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

    def _apply_resize(self, divider_id: str, position: int) -> None:
        # Clamp the stored preference to the actual divider position. A drag
        # past the screen edge must not create an unbounded resize preference.
        divider = self.query_one(f"#{divider_id}", _Divider)
        if not divider.display:
            return
        sizes = self._pane_sizes[self._wide]
        position = max(1, position)
        run = divider_id == "run-divider"
        self._pane_sizes[self._wide] = (
            dataclasses.replace(sizes, run_height=position)
            if run
            else dataclasses.replace(sizes, tables_extent=position)
        )
        run_height, tables_extent = self._layout()
        self._pane_sizes[self._wide] = (
            dataclasses.replace(sizes, run_height=run_height)
            if run
            else dataclasses.replace(sizes, tables_extent=tables_extent)
        )

    def start_drag(self, divider: _Divider) -> None:
        """Capture an available divider while remembering its initial sizes."""
        if not divider.display:
            return
        if self._drag is not None:
            self.end_drag(self._drag.divider)
        self._drag = _Drag(divider, self._pane_sizes[self._wide])
        divider.capture_mouse()
        divider.add_class("resizing")

    def move_drag(self, divider: _Divider, event: events.MouseEvent) -> None:
        """Move only the current captured handle along its layout axis."""
        if self._drag is None or self._drag.divider is not divider:
            return
        assert divider.id is not None
        workspace = self.query_one("#workspace").region
        position = (
            event.screen_x - workspace.x
            if divider.id == "detail-divider" and self._wide
            else event.screen_y - workspace.y
        )
        self._apply_resize(divider.id, position)

    def end_drag(self, divider: _Divider) -> None:
        """Release capture and clear drag state, including lost capture."""
        if self._drag is None or self._drag.divider is not divider:
            return
        self._drag = None
        if self.mouse_captured is divider:
            divider.release_mouse()
        divider.set_class(self._resize_target == divider.id, "resizing")

    def on_app_blur(self, _: events.AppBlur) -> None:
        """Stop dragging when the terminal loses focus."""
        if self._drag is not None:
            self.end_drag(self._drag.divider)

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
                self._resize_target is None
                and self._drag is None
                and self._selected_row in self._tasks
            )
        if action == "resize_exit":
            return self._resize_target is not None or self._drag is not None
        if action.startswith("resize_") and action != "resize_mode":
            return self._resize_target is not None and self._drag is None
        return super().check_action(action, parameters)

    def action_resize_mode(self) -> None:
        """Enter keyboard resizing or return to ordinary navigation."""
        if self._resize_target is not None or self._drag is not None:
            self.action_resize_exit()
            return
        self._resize_target = "run-divider"
        self._resize_hint()

    def _resize_hint(self) -> None:
        detail = self._resize_target == "detail-divider"
        for divider in self.query(_Divider):
            divider.set_class(
                divider.id == self._resize_target
                or (self._drag is not None and self._drag.divider is divider),
                "resizing",
            )
        label = "Details" if detail else "Runs"
        keys = "←→" if detail and self._wide else "↑↓"
        self.query_one("#navigation", widgets.Static).update(
            text.Text.assemble(
                (f"Resize {label} {keys}", "bold cyan"),
                "  Tab Switch  0 Auto  Esc Exit  Ctrl+Q Quit",
            )
        )

    def action_resize_switch(self) -> None:
        """Switch which divider the keyboard controls."""
        self._resize_target = (
            "detail-divider"
            if self._resize_target == "run-divider"
            else "run-divider"
        )
        self._resize_hint()

    def action_resize_move(self, direction: int) -> None:
        """Move the selected divider by one terminal cell."""
        target = self._resize_target
        if target is None:
            return
        position = self._divider_positions[0 if target == "run-divider" else 1]
        self._apply_resize(target, position + direction)

    def action_resize_reset(self) -> None:
        """Restore automatic pane sizes for the current layout."""
        self._pane_sizes[self._wide] = _PaneSizes()
        self._layout()

    def action_resize_exit(self) -> None:
        """Cancel an active drag or leave keyboard resizing mode."""
        if self._drag is not None:
            self._pane_sizes[self._wide] = self._drag.original
            self.end_drag(self._drag.divider)
            self._layout()
        self._resize_target = None
        for divider in self.query(_Divider):
            divider.remove_class("resizing")
        self.query_one("#navigation", widgets.Static).update(_navigation_hint())

    def _resize_tables(self) -> None:
        # Keep enough width for the count/progress labels and handoff outcomes.
        # Split the remaining task width between the title and the owner.
        width = max(MIN_TABLE_WIDTH, self._table_width) - TABLE_FRAME_WIDTH
        run_width = width - len(content.RUN_COLUMNS) * CELL_PADDING_WIDTH
        count_widths = [len(column) for column in content.RUN_COLUMNS[1:]]
        task_width = width - len(content.TASK_COLUMNS) * CELL_PADDING_WIDTH
        flexible_width = (
            task_width - PROGRESS_COLUMN_WIDTH - HANDOFF_COLUMN_WIDTH
        )
        task_id_width = flexible_width // 2
        layouts = (
            (
                self.run_table,
                content.RUN_COLUMNS,
                (
                    min(MAX_RUN_COLUMN_WIDTH, run_width - sum(count_widths)),
                    *count_widths,
                ),
            ),
            (
                self.task_table,
                content.TASK_COLUMNS,
                (
                    task_id_width,
                    PROGRESS_COLUMN_WIDTH,
                    flexible_width - task_id_width,
                    HANDOFF_COLUMN_WIDTH,
                ),
            ),
        )
        for table, labels, widths in layouts:
            table.size_columns(labels, widths)

    def on_unmount(self) -> None:
        """Request shutdown of filesystem watching."""
        if self._drag is not None:
            self.end_drag(self._drag.divider)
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
            old_index = self._tree.run_indexes.get(run_id)
            run = self._runs[run_id]
            changed_tasks = task_changes.get(run_id, set())
            if old_index is None:
                recovered = self._tree.collapse_recovery.pop(run_id, None)
                if recovered is not None:
                    index = _RunIndex.build(run)
                    self._tree.reveal_renewed_work(
                        recovered, index, changed_tasks
                    )
                    self._tree.run_indexes[run_id] = index
                continue
            reindex = run.revision != old_index.run.revision
            index = (
                _RunIndex.build(run)
                if reindex
                else dataclasses.replace(old_index, run=run)
            )
            structural = reindex and (
                index.tasks != old_index.tasks
                or index.parents != old_index.parents
            )
            changed_parents = parent_changes.get(run_id, set())
            revealed = self._tree.reveal_renewed_work(
                old_index, index, changed_tasks
            )
            self._tree.run_indexes[run_id] = index
            if run_id == self._selected_run:
                self._update_tasks(
                    index,
                    changed_tasks,
                    changed_parents | revealed,
                    structural=structural,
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
        index: _RunIndex,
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
        for key in changed & self._visible_row_keys:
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
                        content.TASK_COLUMNS, self._row_cells(key), strict=True
                    ):
                        table.update_cell(key, column, cell)
            if rows != self._visible_rows and existing:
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
        run = self._runs.get(run_id) if run_id is not None else None
        if run is not None and run.run_id not in self._tree.run_indexes:
            self._tree.run_indexes[run.run_id] = _RunIndex.build(run)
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
            self._detail_width,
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
                    width=self._detail_width,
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

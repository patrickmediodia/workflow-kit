"""Pane sizes and the dividers that change them."""

from collections.abc import Callable
import dataclasses

from rich import text
from textual import app
from textual import containers
from textual import events
from textual import geometry
from textual import widgets

from workflow_kit.monitoring.tui import content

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


@dataclasses.dataclass(frozen=True)
class _PaneSizes:
    run_height: int | None = None
    tables_extent: int | None = None


@dataclasses.dataclass(frozen=True)
class _Drag:
    divider: Divider
    original: _PaneSizes


class Divider(widgets.Static):
    """A mouse-capturing resize handle that never takes keyboard focus."""

    ALLOW_SELECT = False

    def __init__(
        self, panes: Panes, label: str, *, id: str, classes: str
    ) -> None:
        """Make a handle that resizes through the panes."""
        super().__init__(label, id=id, classes=classes)
        self._panes = panes

    def on_mouse_down(self, event: events.MouseDown) -> None:
        """Start resizing with the primary mouse button."""
        if event.button == 1:
            self._panes.start_drag(self)
            event.stop()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        """Move a captured divider even when the pointer leaves its bounds."""
        self._panes.move_drag(self, event)

    def on_mouse_up(self, event: events.MouseUp) -> None:
        """Apply the final position and release mouse capture."""
        if event.button == 1:
            self._panes.move_drag(self, event)
            self._panes.end_drag(self)
            event.stop()

    def on_mouse_release(self, _: events.MouseRelease) -> None:
        """Discard a drag if Textual transfers capture elsewhere."""
        if self.app.mouse_captured is not self:
            self._panes.end_drag(self)


class Workspace(containers.Container):
    """Measure available layout space after the navigation bar wraps."""

    def __init__(self, panes: Panes, *, id: str) -> None:
        """Make the container whose size the panes follow."""
        super().__init__(id=id)
        self._panes = panes

    def on_resize(self, event: events.Resize) -> None:
        """Reflow when the workspace's actual available dimensions change."""
        self._panes.layout_workspace(event.size)


class Panes:
    """Size the panes and let the reader move the dividers between them."""

    def __init__(
        self,
        screen: app.App[None],
        *,
        size_columns: Callable[[tuple[int, ...], tuple[int, ...]], None],
        reflow_details: Callable[[], None],
        navigation_hint: Callable[[], text.Text],
    ) -> None:
        """Start with automatic sizes.

        Args:
            screen: The app whose widgets are sized.
            size_columns: Sets the run and task column widths.
            reflow_details: Redraws the details at the new detail width.
            navigation_hint: Text to restore after keyboard resizing.
        """
        self._screen = screen
        self._size_columns = size_columns
        self._reflow_details = reflow_details
        self._navigation_hint = navigation_hint
        self.detail_width = 0
        self._table_width = 0
        self._workspace_size = geometry.Size(0, 0)
        self._divider_positions = (0, 0)
        self._pane_sizes: dict[bool, _PaneSizes] = {
            False: _PaneSizes(),
            True: _PaneSizes(),
        }
        self._drag: _Drag | None = None
        self.resize_target: str | None = None

    @property
    def dragging(self) -> bool:
        """Whether the mouse holds a divider."""
        return self._drag is not None

    def stop_drag(self) -> None:
        """Release a divider the mouse holds."""
        if self._drag is not None:
            self.end_drag(self._drag.divider)

    @property
    def wide(self) -> bool:
        """Whether the details sit beside the tables."""
        return self._workspace_size.width >= WIDE_TERMINAL_WIDTH

    def layout_workspace(self, size: geometry.Size) -> None:
        """Record the usable workspace and interrupt a drag during reflow."""
        if size == self._workspace_size or not size.width:
            return
        if self._drag is not None:
            self.end_drag(self._drag.divider)
        self._workspace_size = size
        self._layout()
        if self.resize_target is not None:
            self._resize_hint()

    def _layout(self) -> tuple[int, int]:
        width, height = self._workspace_size
        wide = self.wide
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
        run_divider = self._screen.query_one("#run-divider", Divider)
        detail_divider = self._screen.query_one("#detail-divider", Divider)
        run_divider.display = show_run
        detail_divider.display = show_detail
        detail_divider.update("↔" if wide else "↕")
        workspace = self._screen.query_one("#workspace")
        workspace.set_class(wide, "wide")
        workspace.set_class(compact, "compact")
        tables = self._screen.query_one("#tables")
        pane = self._screen.query_one("#detail-pane", containers.VerticalScroll)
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
        run_table = self._screen.query_one("#run-table")
        run_table.styles.height = run_height
        task_table = self._screen.query_one("#task-table")
        task_table.styles.height = max(0, table_height - run_gap - run_height)
        self.detail_width = max(1, detail_width - DETAIL_FRAME_WIDTH)
        if table_width != self._table_width:
            self._table_width = table_width
            self._resize_tables()
        self._reflow_details()
        self._divider_positions = (
            run_height,
            table_width if wide else table_height,
        )
        return self._divider_positions

    def _apply_resize(self, divider_id: str, position: int) -> None:
        # Clamp the stored preference to the actual divider position. A drag
        # past the screen edge must not create an unbounded resize preference.
        divider = self._screen.query_one(f"#{divider_id}", Divider)
        if not divider.display:
            return
        sizes = self._pane_sizes[self.wide]
        position = max(1, position)
        run = divider_id == "run-divider"
        self._pane_sizes[self.wide] = (
            dataclasses.replace(sizes, run_height=position)
            if run
            else dataclasses.replace(sizes, tables_extent=position)
        )
        run_height, tables_extent = self._layout()
        self._pane_sizes[self.wide] = (
            dataclasses.replace(sizes, run_height=run_height)
            if run
            else dataclasses.replace(sizes, tables_extent=tables_extent)
        )

    def start_drag(self, divider: Divider) -> None:
        """Capture an available divider while remembering its initial sizes."""
        if not divider.display:
            return
        if self._drag is not None:
            self.end_drag(self._drag.divider)
        self._drag = _Drag(divider, self._pane_sizes[self.wide])
        divider.capture_mouse()
        divider.add_class("resizing")

    def move_drag(self, divider: Divider, event: events.MouseEvent) -> None:
        """Move only the current captured handle along its layout axis."""
        if self._drag is None or self._drag.divider is not divider:
            return
        assert divider.id is not None
        workspace = self._screen.query_one("#workspace").region
        position = (
            event.screen_x - workspace.x
            if divider.id == "detail-divider" and self.wide
            else event.screen_y - workspace.y
        )
        self._apply_resize(divider.id, position)

    def end_drag(self, divider: Divider) -> None:
        """Release capture and clear drag state, including lost capture."""
        if self._drag is None or self._drag.divider is not divider:
            return
        self._drag = None
        if self._screen.mouse_captured is divider:
            divider.release_mouse()
        divider.set_class(self.resize_target == divider.id, "resizing")

    def toggle_mode(self) -> None:
        """Enter keyboard resizing or return to ordinary navigation."""
        if self.resize_target is not None or self._drag is not None:
            self.leave()
            return
        self.resize_target = "run-divider"
        self._resize_hint()

    def _resize_hint(self) -> None:
        detail = self.resize_target == "detail-divider"
        for divider in self._screen.query(Divider):
            divider.set_class(
                divider.id == self.resize_target
                or (self._drag is not None and self._drag.divider is divider),
                "resizing",
            )
        label = "Details" if detail else "Runs"
        keys = "←→" if detail and self.wide else "↑↓"
        self._screen.query_one("#navigation", widgets.Static).update(
            text.Text.assemble(
                (f"Resize {label} {keys}", "bold cyan"),
                "  Tab Switch  0 Auto  Esc Exit  Ctrl+Q Quit",
            )
        )

    def switch(self) -> None:
        """Switch which divider the keyboard controls."""
        self.resize_target = (
            "detail-divider"
            if self.resize_target == "run-divider"
            else "run-divider"
        )
        self._resize_hint()

    def move(self, direction: int) -> None:
        """Move the selected divider by one terminal cell."""
        target = self.resize_target
        if target is None:
            return
        position = self._divider_positions[0 if target == "run-divider" else 1]
        self._apply_resize(target, position + direction)

    def reset(self) -> None:
        """Restore automatic pane sizes for the current layout."""
        self._pane_sizes[self.wide] = _PaneSizes()
        self._layout()

    def leave(self) -> None:
        """Cancel an active drag or leave keyboard resizing mode."""
        if self._drag is not None:
            self._pane_sizes[self.wide] = self._drag.original
            self.end_drag(self._drag.divider)
            self._layout()
        self.resize_target = None
        for divider in self._screen.query(Divider):
            divider.remove_class("resizing")
        self._screen.query_one("#navigation", widgets.Static).update(
            self._navigation_hint()
        )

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
        self._size_columns(
            (
                min(MAX_RUN_COLUMN_WIDTH, run_width - sum(count_widths)),
                *count_widths,
            ),
            (
                task_id_width,
                PROGRESS_COLUMN_WIDTH,
                flexible_width - task_id_width,
                HANDOFF_COLUMN_WIDTH,
            ),
        )

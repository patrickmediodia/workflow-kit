"""Build monitor fixtures and read what the running monitor shows."""

import dataclasses
import hashlib
import uuid

from rich import cells
from rich import text
from textual import geometry
from textual import widget
from textual import widgets

from workflow_kit.monitoring.tui import app as ui
from workflow_kit.tracking.state import models


def attempt(label: str) -> str:
    """Build repeatable UUID4 fixtures for named attempts.

    Returns:
        A deterministic UUID4 string derived from the label.
    """
    return str(
        uuid.UUID(bytes=hashlib.sha256(label.encode()).digest()[:16], version=4)
    )


def fresh_tasks(
    tasks: tuple[models.Assignment, ...],
) -> tuple[models.Assignment, ...]:
    """Assign independent attempts when another run has the same tasks.

    Returns:
        Copies of the tasks with newly generated assignment IDs.
    """
    return tuple(
        dataclasses.replace(task, assignment_id=str(uuid.uuid4()))
        for task in tasks
    )


def detail_text(app: ui.MonitorApp) -> str:
    """Return the plain text of the details pane."""
    content = app.query_one("#details", widgets.Static).content
    if isinstance(content, str):
        return content
    assert isinstance(content, text.Text)
    return content.plain


def rendered_lines(target: widget.Widget) -> list[str]:
    """Return a widget's lines as they are drawn."""
    return [
        strip.text.rstrip()
        for strip in target.render_lines(
            geometry.Region(0, 0, target.size.width, target.size.height)
        )
    ]


def assert_screen_cell_width(app: ui.MonitorApp) -> None:
    """Check that every screen line is exactly as wide as the terminal."""
    # Some terminals measure emoji presentation selectors independently of
    # their preceding glyph. Ensure the frame fits under either width policy.
    for strip in app.screen._compositor.render_strips():
        width = sum(cells.get_character_cell_size(char) for char in strip.text)
        assert width == strip.cell_length == app.size.width, strip.text


def task_labels(app: ui.MonitorApp) -> list[str]:
    """Return the first cell of each task table row."""
    return [
        app.task_table.get_row_at(index)[0].plain
        for index in range(app.task_table.row_count)
    ]

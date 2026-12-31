"""Text of the monitor's table rows, details and key hints."""

import dataclasses
import datetime

from rich import cells
from rich import text

from workflow_kit.monitoring import backend
from workflow_kit.monitoring import names
from workflow_kit.monitoring.tui import narrative
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models

AGE_BUCKET_SECONDS = 5
DETAIL_LABEL_WIDTH = 14
MIN_FIELD_VALUE_WIDTH = 10
# Use the text-presentation gear for terminals that count VS16 as zero width.
RUNNING_LABEL = "⚙ running"
DETAIL_HEADING_STYLE = "bold reverse"
STEPS_NOTE = (
    "Done means that the worker finished. Accepted means that the session "
    "says it checked the result. Approvals show what the session recorded, "
    "not proof of who answered."
)
RUN_COLUMNS = ("Run", "Planned", "Running", "Blocked", "Done", "Total")
TASK_COLUMNS = ("Task", "Progress", "Owner", "Handoff")
PROGRESS_STYLES = {
    models.Progress.PLANNED: "bold dim",
    models.Progress.RUNNING: "bold cyan",
    models.Progress.BLOCKED: "bold #ff667f",
    models.Progress.DONE: "bold green",
}
HANDOFF_STYLES = {
    models.Handoff.COMPLETED: "bold green",
    models.Handoff.BLOCKED: "bold #ff667f",
    models.Handoff.NEEDS_DECISION: "bold yellow",
}


def age(timestamp: str) -> str:
    """Describe how long ago a timestamp was.

    Returns:
        A rounded age, or a note that the time is in the future.
    """
    seconds = (
        datetime.datetime.now(datetime.UTC)
        - datetime.datetime.fromisoformat(timestamp)
    ).total_seconds()
    if seconds < 0:
        return "Unknown (future timestamp)"
    if seconds < AGE_BUCKET_SECONDS:
        return f"<{AGE_BUCKET_SECONDS}s ago"
    if seconds < 60:
        lower = int(seconds // AGE_BUCKET_SECONDS) * AGE_BUCKET_SECONDS
        upper = lower + AGE_BUCKET_SECONDS - 1
        return f"{lower}–{upper}s ago"
    if seconds < 3600:
        return f"{int(seconds // 60)}m ago"
    return f"{int(seconds // 3600)}h ago"


def field(label: str, value: str, *, width: int, style: str = "") -> text.Text:
    """Align a label with its value, wrapping within the width.

    Returns:
        The labeled value, over several lines when it is long.
    """
    indent = DETAIL_LABEL_WIDTH + 2
    value_width = width - indent
    if value_width < MIN_FIELD_VALUE_WIDTH:
        return text.Text.assemble((f"{label}:\n", "dim"), (value, style))
    aligned = text.Text.assemble((f"{label:>{DETAIL_LABEL_WIDTH}}: ", "dim"))
    lines = cells.chop_cells(value, width=value_width) or [value]
    aligned.append(lines[0], style=style)
    for line in lines[1:]:
        aligned.append("\n" + " " * indent)
        aligned.append(line, style=style)
    return aligned


def section(label: str, items: tuple[str, ...], color: str) -> text.Text:
    """List items under a heading.

    Returns:
        The heading with its items, or that none were reported.
    """
    listing = text.Text.assemble((label, DETAIL_HEADING_STYLE))
    if not items:
        listing.append("  None reported", style="dim")
    for item in items:
        listing.append("\n  • ", style=color)
        listing.append(item)
    return listing


def prose_section(label: str, value: str, *, width: int) -> text.Text:
    """Render narrative under a heading.

    Returns:
        The heading with its text, or that none was reported.
    """
    prose = text.Text.assemble((label, DETAIL_HEADING_STYLE))
    if not value:
        prose.append("  None reported", style="dim")
        return prose
    prose.append("\n")
    prose.append_text(narrative.render(value, width=width))
    return prose


def empty_details() -> text.Text:
    """Describe the details pane without a task.

    Returns:
        A notice that no tasks are available.
    """
    return text.Text.assemble(
        ("No tasks available\n", "bold"),
        ("Waiting for tasks in a run manifest.", "dim"),
    )


def navigation_hint() -> text.Text:
    """List the keys that move around the monitor.

    Returns:
        Each key with what it does.
    """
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


def handoff_label(task: backend.TaskSnapshot) -> str:
    """Describe a task's handoff.

    Returns:
        The reported handoff, "In progress" or "Unknown".
    """
    if task.report is not None and task.report.handoff is not None:
        return task.report.handoff.value
    if task.progress == models.Progress.RUNNING:
        return "In progress"
    return "Unknown"


def progress_label(task: backend.TaskSnapshot) -> str:
    """Name a task's state, or its progress in a run without states.

    Returns:
        The words of the Progress column.
    """
    word = (
        decisions.words(task.state) if task.state else str(task.progress.value)
    )
    return RUNNING_LABEL if word == models.Progress.RUNNING else word


def _decision(step: models.Decision | None) -> str:
    if step is None:
        return "Not recorded"
    said = [step.result.value.replace("-", " ")]
    if step.verdict:
        said.append(f"verdict {step.verdict}")
    if step.by:
        said.append(f"by {step.by}")
    approvals = (models.Result.APPROVED, models.Result.APPROVED_EARLY)
    mark = " (as recorded)" if step.result in approvals else ""
    return ", ".join(said) + mark


def _step_fields(
    run: backend.RunSnapshot, task: backend.TaskSnapshot
) -> tuple[tuple[str, str, str], ...]:
    step = task.decision
    labels = {other.task_id: progress_label(other) for other in run.tasks}
    needed = ", ".join(f"{name} ({labels[name]})" for name in task.depends_on)
    return (
        ("Decision", _decision(step), "" if step else "dim"),
        ("Covers", (step and step.covers) or "None", ""),
        ("Record", (step and step.record) or "None", ""),
        ("Depends on", needed or "Nothing saved", ""),
    )


def details(
    run: backend.RunSnapshot,
    task: backend.TaskSnapshot,
    *,
    parent_title: str,
    age_label: str,
    width: int,
) -> text.Text:
    """Describe a task for the details pane.

    Returns:
        The task's fields, then its summary, blockers, details and
        evidence.
    """
    report = task.report
    updated = f"{age_label} ({report.updated_at})" if report else "Unknown"
    event = report.event.value if report else "Unknown"
    handoff = report.handoff if report else None
    notes = report.details if report else ""
    evidence = report.evidence if report else ()
    if handoff:
        # The pane already supplies a Details heading. Avoid repeating an
        # optional leading heading while retaining later subsections.
        notes = notes.removeprefix("## Details\n\n")
    counted = task.counted_as
    fields = (
        ("Task", names.title_label(task.title), "bold"),
        (
            "Progress",
            progress_label(task),
            PROGRESS_STYLES[counted] if counted else "dim",
        ),
        (
            "Handoff",
            handoff_label(task),
            HANDOFF_STYLES[handoff] if handoff else "dim",
        ),
        (
            "Evidence",
            f"{len(evidence)} reported" if evidence else "None reported",
            "" if evidence else "dim",
        ),
        ("Run", names.run_name(run), ""),
        ("Parent", names.title_label(parent_title), ""),
        ("Owner", task.owner or "Unknown", ""),
        ("Latest event", event, ""),
        ("Last update", updated, ""),
        ("Task ID", task.task_id, ""),
        ("Run ID", run.run_id, ""),
        ("Parent ID", task.parent_id, ""),
        ("Attempt", task.assignment_id, ""),
        ("Revision", str(task.revision), ""),
        ("Sequence", str(report.sequence) if report else "Unknown", ""),
        *_step_fields(run, task),
    )
    decided = any(other.decision for other in run.tasks)
    note = (text.Text(STEPS_NOTE, style="dim"),) if decided else ()
    return text.Text("\n").join(
        (
            *(
                field(
                    label,
                    value,
                    style=style,
                    width=width,
                )
                for label, value, style in fields
            ),
            *note,
            text.Text(),
            text.Text("\n\n").join(
                (
                    prose_section(
                        "Summary", report.summary if report else "", width=width
                    ),
                    section(
                        "Blockers", report.blockers if report else (), "yellow"
                    ),
                    prose_section("Details", notes, width=width),
                    section("Evidence", evidence, "cyan"),
                )
            ),
        )
    )


def run_cells(run: backend.RunSnapshot) -> tuple[text.Text, ...]:
    """Make a run's table cells.

    Returns:
        The name and the task counts, one cell for each column.
    """
    return tuple(
        text.Text(str(value), overflow="ellipsis")
        for value in (
            names.run_name(run),
            run.counts.planned,
            run.counts.running,
            run.counts.blocked,
            run.counts.done,
            len(run.tasks),
        )
    )


def task_cells(
    task: backend.TaskSnapshot, *, grouped: bool
) -> tuple[text.Text, ...]:
    """Make a task's table cells.

    Returns:
        Title, progress, owner and handoff, one cell for each column.
    """
    title = names.title_label(task.title)
    return tuple(
        text.Text(str(value), overflow="ellipsis")
        for value in (
            f"  {title}" if grouped else title,
            progress_label(task),
            task.owner or "Unknown",
            handoff_label(task),
        )
    )


@dataclasses.dataclass(frozen=True)
class ParentRow:
    """A parent's header row."""

    summary: backend.ParentSnapshot
    collapsed: bool

    def cells(self) -> tuple[text.Text, ...]:
        """Render title and progress count even when children are hidden.

        Returns:
            The title and completion count, the blocked count (blank when
            zero) and two empty cells.
        """
        marker = "▸" if self.collapsed else "▾"
        counts = self.summary.counts
        return (
            text.Text(
                f"{marker} {counts.done}/{self.summary.total} "
                f"{names.title_label(self.summary.title)}",
                style="bold",
                overflow="ellipsis",
            ),
            text.Text(
                f"{counts.blocked} blocked" if counts.blocked else "",
                style=PROGRESS_STYLES[models.Progress.BLOCKED],
                overflow="ellipsis",
            ),
            text.Text(),
            text.Text(),
        )


def parent_details(
    run: backend.RunSnapshot,
    row: ParentRow,
    *,
    blocked_tasks: tuple[str, ...],
    width: int,
) -> text.Text:
    """Describe a parent for the details pane.

    Returns:
        The parent's counts, blocked tasks and whether it is open.
    """
    summary = row.summary
    fields = (
        ("Parent", names.title_label(summary.title), "bold"),
        ("Run", names.run_name(run), ""),
        ("Parent ID", summary.parent_id, ""),
        ("Run ID", run.run_id, ""),
        ("Done/total", f"{summary.counts.done}/{summary.total}", ""),
        (
            "Planned",
            str(summary.counts.planned),
            PROGRESS_STYLES[models.Progress.PLANNED],
        ),
        (
            "Running",
            str(summary.counts.running),
            PROGRESS_STYLES[models.Progress.RUNNING],
        ),
        (
            "Blocked",
            str(summary.counts.blocked),
            PROGRESS_STYLES[models.Progress.BLOCKED],
        ),
        (
            "Done",
            str(summary.counts.done),
            PROGRESS_STYLES[models.Progress.DONE],
        ),
    )
    return text.Text("\n").join(
        (
            *(
                field(label, value, style=style, width=width)
                for label, value, style in fields
            ),
            text.Text(),
            section("Blocked tasks", blocked_tasks, "yellow"),
            text.Text(),
            text.Text("Collapsed" if row.collapsed else "Expanded"),
            text.Text("Enter on the parent header to toggle.", style="dim"),
        )
    )

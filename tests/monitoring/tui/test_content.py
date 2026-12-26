"""Text of the table rows and task details."""

import asyncio
import dataclasses
import datetime
import pathlib
import uuid

from rich import cells
from rich import console
from rich import style
from rich import text
from textual import containers
from textual import geometry
from textual import widgets

from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import content
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def test_age_buckets() -> None:
    """Represent elapsed time truthfully at the displayed granularity."""
    now = datetime.datetime.now(datetime.UTC)
    for seconds, expected in (
        (-5, "Unknown (future timestamp)"),
        (2, "<5s ago"),
        (7, "5–9s ago"),
        (12, "10–14s ago"),
        (57, "55–59s ago"),
        (65, "1m ago"),
        (3650, "1h ago"),
    ):
        timestamp = (now - datetime.timedelta(seconds=seconds)).isoformat()
        assert content.age(timestamp) == expected


def test_vertical_fields_and_run_total(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Keep aligned literal metadata, wrapping and totals across retries."""
    task_id = "task-" + "x" * 59
    attempt_id = support.attempt("long attempt")
    owner = "[bold]Alice | Bob界" + "語" * 18
    assignment = models.Assignment(task_id, task_id, attempt_id, 1, owner)
    manifest = models.Manifest(
        "run",
        1,
        (
            models.Parent(
                "deliverable",
                "Deliverable",
                (
                    assignment,
                    models.Assignment(
                        "second", "second", support.attempt("a2"), 1, "Bob"
                    ),
                ),
            ),
        ),
    )
    state_writer.write_manifest(
        models.Manifest(
            "other",
            1,
            (
                models.Parent(
                    "deliverable",
                    "Deliverable",
                    (
                        models.Assignment(
                            "other",
                            "Other",
                            support.attempt("other-v1"),
                            1,
                            "Bob",
                        ),
                    ),
                ),
            ),
        )
    )
    state_writer.write_manifest(manifest)
    report = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id=task_id,
        assignment_id=attempt_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        details="Inspect [italic]outputs | logs",
        evidence=("Artifact | [bold] " + "long" * 40, "finalmarker"),
    )
    state_writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            for _ in range(30):
                if app.run_table.row_count == 2:
                    break
                await pilot.pause(0.1)
            assert app.run_table.row_count == 2
            assert [cell.plain for cell in app.run_table.get_row("other")] == [
                "Deliverable",
                "1",
                "0",
                "0",
                "0",
                "1",
            ]
            assert [cell.plain for cell in app.run_table.get_row("run")] == [
                "Deliverable",
                "1",
                "1",
                "0",
                "0",
                "2",
            ]
            await pilot.press("down", "enter")
            assert app.task_table.get_row(task_id)[1].plain == "⚙ running"
            pane = app.query_one("#detail-pane", containers.VerticalScroll)
            pane.focus()
            for width in (160, 118, 117, 42):
                await pilot.resize_terminal(width, 40)
                await pilot.pause(0.1)
                support.assert_screen_cell_width(app)
                details = app.query_one("#details", widgets.Static)
                content = details.content
                assert isinstance(content, text.Text)
                # Inspect the actual rendered widget: Rich may wrap a Text's
                # plain lines differently once the terminal width is applied.
                lines = support.rendered_lines(details)
                metadata = lines[: lines.index("Summary  None reported")]
                labels = [
                    "Task",
                    "Progress",
                    "Handoff",
                    "Evidence",
                    "Run",
                    "Parent",
                    "Owner",
                    "Latest event",
                    "Last update",
                    "Task ID",
                    "Run ID",
                    "Parent ID",
                    "Attempt",
                    "Revision",
                    "Sequence",
                    "Acceptance",
                    "Review",
                    "Human approval",
                ]
                fields = {}
                for line in metadata:
                    if not line:
                        continue
                    if line[:16].endswith(": "):
                        label = line[:14].strip()
                        fields[label] = line[16:]
                    else:
                        assert line.startswith(" " * 16)
                        fields[label] += line[16:]
                    assert cells.cell_len(line) <= details.size.width
                assert list(fields) == labels
                assert fields["Task"] == task_id
                assert fields["Run"] == "Deliverable"
                assert fields["Parent"] == "Deliverable"
                assert fields["Task ID"] == task_id
                assert fields["Run ID"] == "run"
                assert fields["Parent ID"] == "deliverable"
                assert fields["Latest event"] == "start"
                assert fields["Progress"] == "⚙ running"
                assert fields["Attempt"] == attempt_id
                assert fields["Revision"] == "1"
                assert fields["Sequence"] == "1"
                assert fields["Owner"] == owner
                assert fields["Handoff"] == "In progress"
                assert fields["Evidence"] == "2 reported"
                assert fields["Acceptance"] == "unknown"
                assert fields["Review"] == "unknown"
                assert fields["Human approval"] == "unknown"
                assert "│" not in content.plain
                assert report.evidence[0] in content.plain
                narrative_lines = content.plain.split("\nDetails\n", 1)[1]
                narrative_lines = narrative_lines.split("\n\nEvidence", 1)[0]
                assert report.details == " ".join(
                    line.strip() for line in narrative_lines.splitlines()
                )
                await pilot.press("end")
                await pilot.wait_for_scheduled_animations()
                assert "finalmarker" in app.export_screenshot()
                assert pane.max_scroll_x == 0

            await pilot.resize_terminal(24, 40)
            await pilot.pause(0.1)
            lines = support.rendered_lines(
                app.query_one("#details", widgets.Static)
            )
            assert lines[0] == "Task:"
            progress_index = lines.index("Progress:")
            assert "".join(lines[1:progress_index]) == task_id
            assert lines[progress_index + 1] == "⚙ running"
            await pilot.press("end")
            await pilot.wait_for_scheduled_animations()
            assert "finalmarker" in app.export_screenshot()
            assert pane.max_scroll_x == 0
            await pilot.resize_terminal(42, 40)
            await pilot.press("end")
            await pilot.wait_for_scheduled_animations()

            previous_offset = pane.scroll_offset.y
            state_writer.write_report(
                dataclasses.replace(
                    report,
                    sequence=2,
                    evidence=(
                        *report.evidence,
                        "another-marker",
                    ),
                )
            )
            for _ in range(30):
                if "another-marker" in support.detail_text(app):
                    break
                await pilot.pause(0.1)
            assert "another-marker" in support.detail_text(app)
            assert pane.scroll_offset.y == previous_offset

            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(
                            manifest.parents[0],
                            tasks=(
                                dataclasses.replace(
                                    assignment,
                                    assignment_id=support.attempt("retry"),
                                    revision=2,
                                ),
                                manifest.parents[0].tasks[1],
                            ),
                        ),
                    ),
                )
            )
            for _ in range(30):
                if app.run_table.get_row("run")[2].plain == "0":
                    break
                await pilot.pause(0.1)
            assert [cell.plain for cell in app.run_table.get_row("run")] == [
                "Deliverable",
                "2",
                "0",
                "0",
                "0",
                "2",
            ]
            assert app.task_table.get_row(task_id)[1].plain == "planned"
            content = app.query_one("#details", widgets.Static).content
            assert isinstance(content, text.Text)
            assert (
                f"Attempt: {support.attempt('retry')}"
                in content.plain.replace("\n" + " " * 16, "")
            )
            assert "Last update: Unknown" in content.plain
            assert "Evidence  None reported" in content.plain
            await pilot.pause(0.3)
            assert pane.scroll_offset.y == 0

    asyncio.run(inspect())


def test_formatted_handoff_details_and_observer_restart(
    tmp_path: pathlib.Path,
) -> None:
    """Keep detail-only updates local and allow writes with no viewer."""
    store = storage.StateStore(tmp_path)
    assignment = models.Assignment(
        "task", "Task", str(uuid.uuid4()), 1, "Alice"
    )
    manifest = models.Manifest(
        "run", 1, (models.Parent("deliverable", "Deliverable", (assignment,)),)
    )
    first = models.Report(
        run_id="run",
        parent_id="deliverable",
        task_id="task",
        assignment_id=assignment.assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        summary="Starting work",
    )
    progress = dataclasses.replace(
        first,
        sequence=2,
        event=models.Event.PROGRESS,
        summary="Discovery [bold]",
        details=(
            "## Findings\n\n- **Result**\n- [Link](https://example.test)"
            '\n\n\x1b[2J\n\n```json\n{"ok":true}\n```'
        ),
    )
    completed = dataclasses.replace(
        progress,
        sequence=3,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Implemented and verified",
        evidence=("pytest passed",),
        details="## Details\n\n**Completed**\n\n## Findings\n\n- Review passed",
    )

    async def inspect() -> None:
        with store.writer() as writer:
            writer.write_manifest(manifest)
            writer.write_report(first)
            app = ui.MonitorApp(tmp_path)
            async with app.run_test(size=(160, 40)) as pilot:
                for _ in range(30):
                    if app.task_table.row_count == 2:
                        break
                    await pilot.pause(0.1)
                assert "Starting work" in support.detail_text(app)
                task_cell = app.task_table.get_cell("task", "Task")
                parent_cell = app.task_table.get_cell(
                    "parent:deliverable", "Task"
                )
                run_cell = app.run_table.get_cell("run", "Running")
                writer.write_report(progress)
                for _ in range(30):
                    if "Discovery [bold]" in support.detail_text(app):
                        break
                    await pilot.pause(0.1)
                detail = support.detail_text(app)
                assert "Summary\nDiscovery [bold]" in detail
                assert "Discovery [bold]\n\nBlockers" in detail
                assert "None reported\n\nDetails\nFindings" in detail
                assert "• Result" in detail
                assert "• Link (https://example.test)" in detail
                assert '   "ok": true' in detail
                assert "�[2J" in detail
                assert "\n\nEvidence" in detail
                detail_widget = app.query_one("#details", widgets.Static)
                formatted = detail_widget.content
                assert isinstance(formatted, text.Text)
                styles = {
                    formatted.plain[span.start : span.end]: str(span.style)
                    for span in formatted.spans
                }
                assert styles["Result"] == "bold"
                assert styles["Findings"] == "bold underline"
                for label in ("Summary", "Blockers", "Details", "Evidence"):
                    assert styles[label] == "bold reverse"
                prose_style = formatted.get_style_at_offset(
                    console.Console(), formatted.plain.index("Discovery [bold]")
                )
                assert not prose_style.bold and not prose_style.reverse
                rendered_lines = detail_widget.render_lines(
                    geometry.Region(
                        0,
                        0,
                        detail_widget.size.width,
                        detail_widget.size.height,
                    )
                )
                summary_line = next(
                    line
                    for line in rendered_lines
                    if line.text.rstrip() == "Summary"
                )
                label_part, *padding = summary_line
                assert label_part.style is not None
                assert label_part.style.bold and label_part.style.reverse
                assert all(
                    not part.style or not part.style.reverse for part in padding
                )
                assert all(
                    not isinstance(span.style, style.Style)
                    or (span.style.link is None and not span.style.meta)
                    for span in formatted.spans
                )
                assert "\x1b" not in detail
                assert "Sequence: 2" in detail
                assert app.task_table.get_cell("task", "Task") is task_cell
                assert (
                    app.task_table.get_cell("parent:deliverable", "Task")
                    is parent_cell
                )
                assert app.run_table.get_cell("run", "Running") is run_cell
                assert (
                    app.visible_snapshot
                    == backend.Monitor(tmp_path).scan().snapshot
                )
            writer.write_report(completed)
        reopened = ui.MonitorApp(tmp_path)
        async with reopened.run_test(size=(160, 40)) as pilot:
            for _ in range(30):
                if reopened.task_table.row_count == 1:
                    break
                await pilot.pause(0.1)
            await pilot.press("g")
            assert "Implemented and verified" in support.detail_text(reopened)
            assert "\nDetails\nCompleted\n\nFindings" in support.detail_text(
                reopened
            )
            assert "• Review passed" in support.detail_text(reopened)
            assert "pytest passed" in support.detail_text(reopened)
            assert "Acceptance: unknown" in support.detail_text(reopened)
            assert (
                reopened.visible_snapshot
                == backend.Monitor(tmp_path).scan().snapshot
            )

    asyncio.run(inspect())

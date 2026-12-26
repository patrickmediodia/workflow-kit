"""Grouping tasks under parents and what stays collapsed."""

import asyncio
import dataclasses
import datetime
import pathlib

import pytest
from rich import cells
from rich import console
from rich import style
from rich import text
from textual import widgets

from tests.monitoring.tui import support
from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import content
from workflow_kit.monitoring.tui import tree
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def test_work_cycle_and_run_specific_collapse(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Show declared hierarchy, full parent details and per-run choices."""
    tasks = (
        models.Assignment("task-a", "First", support.attempt("a1"), 1, "Alice"),
        models.Assignment("task-b", "Second", support.attempt("b1"), 1, "Bob"),
        models.Assignment("task-c", "Verify", support.attempt("c1"), 1, "Cara"),
        models.Assignment("task-d", "Publish", support.attempt("d1"), 1, "Dan"),
    )
    parents = (
        models.Parent("complete", "Completed work", tasks[:1]),
        models.Parent("delivery", "Prepare [bold] delivery", tasks[1:3]),
        models.Parent("publish", "Publication", tasks[3:]),
    )
    for run_id in ("one", "two"):
        run_parents = (
            parents
            if run_id == "one"
            else tuple(
                dataclasses.replace(
                    parent, tasks=support.fresh_tasks(parent.tasks)
                )
                for parent in parents
            )
        )
        state_writer.write_manifest(models.Manifest(run_id, 1, run_parents))
    for parent_id, task, progress, event in (
        ("complete", tasks[0], models.Progress.DONE, models.Event.HANDOFF),
        ("delivery", tasks[2], models.Progress.BLOCKED, models.Event.BLOCK),
    ):
        state_writer.write_report(
            models.Report(
                run_id="one",
                parent_id=parent_id,
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=progress,
                event=event,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED
                if progress == models.Progress.DONE
                else None,
            )
        )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(180, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 6:
                    break
                await pilot.pause(0.1)
            labels = [
                "▸ 1/1 Completed work",
                "▾ 0/2 Prepare [bold] delivery",
                "  Second",
                "  Verify",
                "▾ 0/1 Publication",
                "  Publish",
            ]
            assert "Work" in str(app.task_table.border_title)
            assert support.task_labels(app) == labels
            assert "Task: Second" in support.detail_text(app)
            assert "Task ID: task-b" in support.detail_text(app)
            assert "Parent: Prepare [bold] delivery" in support.detail_text(app)
            assert "Parent ID: delivery" in support.detail_text(app)
            assert "Run: Completed work + 2 more" in support.detail_text(app)
            assert "Run ID: one" in support.detail_text(app)
            details = app.query_one("#details", widgets.Static)
            child = details.content
            assert isinstance(child, text.Text)
            child_column = child.plain.splitlines()[0].index("Second")
            assert (
                app.task_table.get_row("parent:delivery")[1].plain
                == "1 blocked"
            )
            lines = support.rendered_lines(app.task_table)
            header_column = next(
                line.index("▸ 1/1") for line in lines if "▸ 1/1" in line
            )
            assert (
                next(line.index("Second") for line in lines if "Second" in line)
                == header_column + 2
            )
            await pilot.press("enter", "up", "enter")
            assert (
                support.task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            )
            detail = support.detail_text(app)
            assert "Parent: Prepare [bold] delivery" in detail
            assert "Done/total: 0/2" in detail
            assert "Planned: 1" in detail
            assert "Running: 0" in detail
            assert "Blocked: 1" in detail
            assert (
                "\n\nBlocked tasks\n  • Verify (task-c)\n\nCollapsed" in detail
            )
            assert "Attempt:" not in detail
            parent = details.content
            assert isinstance(parent, text.Text)
            assert parent.plain.splitlines()[0].index("Prepare") == child_column
            assert parent.plain.startswith(
                "        Parent: Prepare [bold] delivery\n"
            )
            output = console.Console()
            assert parent.get_style_at_offset(
                output, child_column
            ) == child.get_style_at_offset(output, child_column)
            assert parent.get_style_at_offset(output, child_column).bold
            assert parent.get_style_at_offset(output, 8).dim
            for progress in models.Progress:
                label = progress.value.capitalize()
                value_offset = detail.index(f"{label}: ") + len(label) + 2
                assert parent.get_style_at_offset(
                    output, value_offset
                ) == style.Style.parse(content.PROGRESS_STYLES[progress])
            assert parent.get_style_at_offset(
                output, detail.index("Blocked tasks")
            ) == style.Style.parse(content.DETAIL_HEADING_STYLE)
            assert parent.get_style_at_offset(
                output, detail.index("Enter on the parent")
            ).dim
            assert app.focused is app.task_table

            await pilot.resize_terminal(118, 40)
            await pilot.pause()
            lines = support.rendered_lines(details)
            title_line = next(
                i for i, line in enumerate(lines) if "Parent:" in line
            )
            assert lines[title_line + 1].startswith(" " * child_column)
            assert (
                lines[title_line][child_column:]
                + lines[title_line + 1][child_column:]
                == parents[1].title
            )
            divider = app.query_one("#detail-divider")
            await pilot.mouse_down(divider, offset=(0, 5))
            await pilot.mouse_up(offset=(117, 5))
            await pilot.pause()
            lines = support.rendered_lines(details)
            assert lines[:2] == ["Parent:", parents[1].title]
            assert "Parent ID:" in lines
            assert "delivery" in lines
            assert all(
                cells.cell_len(line) <= details.size.width for line in lines
            )
            await pilot.press("r", "0", "escape")
            await pilot.resize_terminal(180, 40)
            assert app.focused is app.task_table
            await pilot.press("g", "ctrl+home")
            assert "Workflow" in str(app.task_table.border_title)
            assert support.task_labels(app) == [task.title for task in tasks]
            assert "Task: First" in support.detail_text(app)
            await pilot.press("down", "down")
            assert "Task: Verify" in support.detail_text(app)
            await pilot.press("g")
            assert support.task_labels(app) == labels
            assert "Task: Verify" in support.detail_text(app)
            await pilot.press("ctrl+end")
            assert (
                support.task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            )
            assert "Task: Publish" in support.detail_text(app)
            # Explicit collapse remains remembered after selecting another run.
            await pilot.press("shift+tab", "down")
            assert app.task_table.row_count == 7
            await pilot.press("up")
            assert (
                support.task_labels(app)[1] == "▸ 0/2 Prepare [bold] delivery"
            )
            await pilot.press("enter", "ctrl+home", "enter")
            assert support.task_labels(app)[0] == "▾ 1/1 Completed work"
            await pilot.press("shift+tab", "down", "up")
            assert support.task_labels(app)[0] == "▾ 1/1 Completed work"
            assert (
                support.task_labels(app)[2] == "▸ 0/2 Prepare [bold] delivery"
            )

            # A new blocker must reveal a collapsed parent even when its run
            # is inactive and the operator is using the other view.
            await pilot.press("down", "g")
            state_writer.write_report(
                models.Report(
                    run_id="one",
                    parent_id="delivery",
                    task_id="task-b",
                    assignment_id=support.attempt("b1"),
                    revision=1,
                    sequence=1,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                    updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                )
            )
            for _ in range(30):
                if app.run_table.get_row("one")[3].plain == "2":
                    break
                await pilot.pause(0.1)
            assert app.run_table.get_row("one")[3].plain == "2"
            await pilot.press("up", "g")
            assert (
                support.task_labels(app)[2] == "▾ 0/2 Prepare [bold] delivery"
            )
            assert (
                app.task_table.get_row("parent:delivery")[1].plain
                == "2 blocked"
            )

    asyncio.run(inspect())


def test_work_live_updates_reveal_blockers_and_renewed_work(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Auto-collapse completed parents, reopen on retry and new blockers."""
    tasks = (
        models.Assignment(
            "first", "First task", support.attempt("a1"), 1, "Alice"
        ),
        models.Assignment(
            "second", "Second task", support.attempt("a2"), 1, "Bob"
        ),
        models.Assignment(
            "third", "Third task", support.attempt("a3"), 1, "Cara"
        ),
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:2]),
        models.Parent("secondary", "Secondary", tasks[2:]),
    )
    state_writer.write_manifest(models.Manifest("run", 1, parents))
    first = models.Report(
        run_id="run",
        parent_id="primary",
        task_id="first",
        assignment_id=support.attempt("a1"),
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )
    state_writer.write_report(first)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(100, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 5:
                    break
                await pilot.pause(0.1)
            untouched = app.task_table.get_cell("third", "Task")
            await pilot.press("enter", "up", "enter")
            assert support.task_labels(app) == [
                "▸ 0/2 Primary",
                "▾ 0/1 Secondary",
                "  Third task",
            ]
            blocked = dataclasses.replace(
                first,
                sequence=2,
                progress=models.Progress.BLOCKED,
                event=models.Event.BLOCK,
                blockers=("Review pending",),
            )
            state_writer.write_report(blocked)
            for _ in range(30):
                if app.task_table.row_count == 5:
                    break
                await pilot.pause(0.1)
            assert (
                "Blocked tasks\n  • First task (first)"
                in support.detail_text(app)
            )
            assert app.task_table.cursor_row == 0
            assert "Attempt:" not in support.detail_text(app)
            assert app.task_table.get_cell("third", "Task") is untouched

            await pilot.press("ctrl+end")
            assert "Task: Third task" in support.detail_text(app)
            done = dataclasses.replace(
                first,
                sequence=3,
                progress=models.Progress.DONE,
                event=models.Event.HANDOFF,
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED,
            )
            state_writer.write_report(done)
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    task_id="second",
                    assignment_id=support.attempt("a2"),
                    sequence=1,
                )
            )
            for _ in range(30):
                if support.task_labels(app)[0] == "▸ 2/2 Primary":
                    break
                await pilot.pause(0.1)
            assert support.task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Task: Third task" in support.detail_text(app)
            assert app.task_table.cursor_row == 2
            retry = dataclasses.replace(
                tasks[0],
                assignment_id=support.attempt("retry"),
                revision=2,
                owner="New owner",
            )
            state_writer.write_manifest(
                models.Manifest(
                    "run",
                    2,
                    (
                        dataclasses.replace(
                            parents[0], tasks=(retry, tasks[1])
                        ),
                        parents[1],
                    ),
                )
            )
            for _ in range(30):
                if support.task_labels(app)[0] == "▾ 1/2 Primary":
                    break
                await pilot.pause(0.1)
            assert support.task_labels(app)[0] == "▾ 1/2 Primary"
            assert app.task_table.get_row("first")[2].plain == "New owner"
            assert app.task_table.get_cell("third", "Task") is untouched
            assert app.task_table.cursor_row == 4
            assert "Task: Third task" in support.detail_text(app)
            await pilot.press("ctrl+home", "down")
            assert (
                f"Attempt: {support.attempt('retry')}"
                in support.detail_text(app).replace("\n" + " " * 16, "")
            )
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    assignment_id=support.attempt("retry"),
                    revision=2,
                    sequence=1,
                )
            )
            for _ in range(30):
                if app.run_table.get_row("run")[4].plain == "2":
                    break
                await pilot.pause(0.1)
            assert support.task_labels(app)[0] == "▾ 2/2 Primary"
            assert (
                f"Attempt: {support.attempt('retry')}"
                in support.detail_text(app).replace("\n" + " " * 16, "")
            )
            # Leaving a selected completed leaf restores automatic collapse
            # immediately, without waiting for another monitor delta.
            await pilot.press("ctrl+end")
            assert support.task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Task: Third task" in support.detail_text(app)
            assert app.focused is app.task_table
            await pilot.press("ctrl+home", "enter", "ctrl+end")
            assert support.task_labels(app)[0] == "▾ 2/2 Primary"
            assert "Task: Third task" in support.detail_text(app)
            await pilot.press("ctrl+home", "enter")
            assert support.task_labels(app)[0] == "▸ 2/2 Primary"
            assert "Attempt:" not in support.detail_text(app)

    asyncio.run(inspect())


def test_parent_deltas_isolate_busy_runs_and_reveal_partial_retries(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process only changed groups; preserve cells and reopen renewed work."""
    tasks = tuple(
        models.Assignment(name, name, support.attempt(name), 1, "Alice")
        for name in ("first", "second", "third")
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:2]),
        models.Parent("secondary", "Secondary", tasks[2:]),
    )
    second_parents = tuple(
        dataclasses.replace(parent, tasks=support.fresh_tasks(parent.tasks))
        for parent in parents
    )
    manifest = models.Manifest("one", 1, parents)
    state_writer.write_manifest(manifest)
    state_writer.write_manifest(models.Manifest("two", 1, second_parents))
    done = models.Report(
        run_id="one",
        parent_id="primary",
        task_id="first",
        assignment_id=tasks[0].assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        summary="Completed",
        evidence=("Checks recorded",),
        handoff=models.Handoff.COMPLETED,
    )
    state_writer.write_report(done)
    running = dataclasses.replace(
        done,
        parent_id="secondary",
        task_id="third",
        assignment_id=tasks[2].assignment_id,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        handoff=None,
    )
    state_writer.write_report(running)

    projected: list[str] = []
    checked_runs: list[str] = []
    group_row = tree.Tree.group_row
    reveal = tree.Tree.reveal_renewed_work

    def track_group(
        viewer: tree.Tree, parent: backend.ParentSnapshot
    ) -> content.ParentRow:
        projected.append(parent.parent_id)
        return group_row(viewer, parent)

    def track_reveal(
        viewer: tree.Tree,
        old: tree.RunIndex | tree.CollapseRecovery,
        current: tree.RunIndex,
        task_ids: set[str],
    ) -> set[str]:
        checked_runs.append(current.run.run_id)
        return reveal(viewer, old, current, task_ids)

    monkeypatch.setattr(tree.Tree, "group_row", track_group)
    monkeypatch.setattr(tree.Tree, "reveal_renewed_work", track_reveal)
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "ctrl+home", "enter")
            assert support.task_labels(app)[0] == "▸ 1/2 Primary"
            await pilot.press("shift+tab", "down", "enter", "up", "enter")
            assert support.task_labels(app)[0] == "▸ 0/2 Primary"
            await pilot.press("shift+tab", "up", "enter", "ctrl+end")
            assert "Task: third" in support.detail_text(app)
            groups = app._tree.groups.copy()
            task_index = app._tasks
            parent_index = app._parents
            rows = app._visible_rows
            third_cell = app.task_table.get_cell("third", "Task")
            secondary_cell = app.task_table.get_cell("parent:secondary", "Task")
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(running, sequence=2, details="New note")
            )
            await refresh()
            assert "New note" in support.detail_text(app)
            assert projected == []
            assert checked_runs == ["one"]
            assert app._tasks is task_index
            assert app._parents is parent_index
            assert app._visible_rows is rows
            assert (
                app._tree.groups["parent:primary"] is groups["parent:primary"]
            )
            assert (
                app._tree.groups["parent:secondary"]
                is groups["parent:secondary"]
            )
            assert app.task_table.get_cell("third", "Task") is third_cell

            # An inactive, previously visited run changes while the selected
            # run's indexes, groups and table cells retain their identities.
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    run_id="two",
                    parent_id="primary",
                    task_id="first",
                    assignment_id=second_parents[0].tasks[0].assignment_id,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                )
            )
            await refresh()
            assert projected == []
            assert checked_runs == ["two"]
            assert app._visible_rows is rows
            assert app.task_table.get_cell("third", "Task") is third_cell

            # Ordinary progress in a manually collapsed parent leaves the
            # choice intact, updating only that parent header.
            projected.clear()
            checked_runs.clear()
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    parent_id="primary",
                    task_id="second",
                    assignment_id=tasks[1].assignment_id,
                )
            )
            await refresh()
            assert support.task_labels(app)[0] == "▸ 1/2 Primary"
            assert projected == ["primary"]
            assert checked_runs == ["one"]

            # The primary parent is only partly done. Retrying its done leaf
            # must reopen it, without reprojecting the secondary parent.
            projected.clear()
            checked_runs.clear()
            retry = dataclasses.replace(
                tasks[0], assignment_id=support.attempt("retry"), revision=2
            )
            revised = dataclasses.replace(
                manifest,
                revision=2,
                parents=(
                    dataclasses.replace(parents[0], tasks=(retry, tasks[1])),
                    parents[1],
                ),
            )
            state_writer.write_manifest(revised)
            await refresh()
            assert support.task_labels(app)[0] == "▾ 0/2 Primary"
            assert projected == ["primary"]
            assert checked_runs == ["one"]
            assert (
                app._tree.groups["parent:secondary"]
                is groups["parent:secondary"]
            )
            assert app.task_table.get_cell("third", "Task") is third_cell
            assert (
                app.task_table.get_cell("parent:secondary", "Task")
                is secondary_cell
            )
            assert "Task: third" in support.detail_text(app)
            assert app.focused is app.task_table

            # Newly added, unfinished children also renew a collapsed parent.
            await pilot.press("ctrl+home", "enter")
            new_task = models.Assignment(
                "added", "Added", support.attempt("added"), 1, "Alice"
            )
            enlarged = dataclasses.replace(
                revised,
                revision=3,
                parents=(
                    dataclasses.replace(
                        revised.parents[0],
                        tasks=(*revised.parents[0].tasks, new_task),
                    ),
                    parents[1],
                ),
            )
            state_writer.write_manifest(enlarged)
            await refresh()
            assert support.task_labels(app)[:4] == [
                "▾ 0/3 Primary",
                "  first",
                "  second",
                "  Added",
            ]
            assert app.task_table.get_cell("third", "Task") is third_cell

            # Simultaneous retry and completion can leave all parent counts
            # identical. Lost leaf credit still reopens the collapsed group.
            state_writer.write_report(
                dataclasses.replace(
                    done, assignment_id=retry.assignment_id, revision=2
                )
            )
            await refresh()
            await pilot.press("enter")
            assert support.task_labels(app)[0] == "▸ 1/3 Primary"
            retry_again = dataclasses.replace(
                retry, assignment_id=support.attempt("retry-again"), revision=3
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    enlarged,
                    revision=4,
                    parents=(
                        dataclasses.replace(
                            enlarged.parents[0],
                            tasks=(retry_again, tasks[1], new_task),
                        ),
                        parents[1],
                    ),
                )
            )
            state_writer.write_report(
                dataclasses.replace(
                    running,
                    parent_id="primary",
                    task_id="first",
                    assignment_id=retry_again.assignment_id,
                    revision=3,
                )
            )
            state_writer.write_report(
                dataclasses.replace(
                    done,
                    task_id="second",
                    assignment_id=tasks[1].assignment_id,
                    sequence=2,
                )
            )
            delta = reader.scan(force=True)
            assert delta.changed_parents == ()
            projected.clear()
            app.post_message(ui.MonitorUpdate(delta))
            await pilot.pause()
            assert support.task_labels(app)[0] == "▾ 1/3 Primary"
            assert projected == ["primary"]
            await pilot.press("shift+tab", "down")
            assert support.task_labels(app)[0] == "▾ 0/2 Primary"
            assert (
                app.task_table.get_cell("parent:primary", "Progress").plain
                == "1 blocked"
            )

    asyncio.run(inspect())


@pytest.mark.parametrize(
    ("progress", "retry_progress", "inactive", "unavailable"),
    (
        (models.Progress.PLANNED, models.Progress.PLANNED, False, False),
        (models.Progress.RUNNING, models.Progress.PLANNED, False, False),
        (models.Progress.BLOCKED, models.Progress.PLANNED, False, False),
        (models.Progress.BLOCKED, models.Progress.BLOCKED, True, False),
        (models.Progress.BLOCKED, models.Progress.BLOCKED, True, True),
    ),
)
def test_unfinished_retry_reopens_collapsed_parent(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
    progress: models.Progress,
    retry_progress: models.Progress,
    inactive: bool,
    unavailable: bool,
) -> None:
    """Reveal new attempts even when unfinished progress is unchanged."""
    task = models.Assignment(
        "first", "First", support.attempt("first"), 1, "Alice"
    )
    other = models.Assignment(
        "other", "Other", support.attempt("other"), 1, "Bob"
    )
    parent = models.Parent("primary", "Primary", (task,))
    secondary = models.Parent("secondary", "Secondary", (other,))
    manifest = models.Manifest("one", 1, (parent, secondary))
    state_writer.write_manifest(manifest)
    state_writer.write_manifest(
        models.Manifest(
            "two",
            1,
            (dataclasses.replace(parent, tasks=support.fresh_tasks((task,))),),
        )
    )
    report = models.Report(
        run_id="one",
        parent_id="primary",
        task_id=task.task_id,
        assignment_id=task.assignment_id,
        revision=1,
        sequence=1,
        progress=progress,
        event=(
            models.Event.BLOCK
            if progress == models.Progress.BLOCKED
            else models.Event.START
        ),
        updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        details="Original attempt details",
    )
    if progress != models.Progress.PLANNED:
        state_writer.write_report(report)
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "ctrl+home", "enter")
            assert support.task_labels(app)[0] == "▸ 0/1 Primary"
            if inactive:
                await pilot.press("shift+tab", "down")
                assert app._selected_run == "two"
            retry = dataclasses.replace(
                task, assignment_id=support.attempt("retry"), revision=2
            )
            state_writer.write_manifest(
                dataclasses.replace(
                    manifest,
                    revision=2,
                    parents=(
                        dataclasses.replace(parent, tasks=(retry,)),
                        secondary,
                    ),
                )
            )
            if retry_progress == models.Progress.BLOCKED:
                state_writer.write_report(
                    dataclasses.replace(
                        report,
                        assignment_id=retry.assignment_id,
                        revision=2,
                        details="New attempt details",
                    )
                )
            if unavailable:
                path = tmp_path / "one" / models.STATE_NAME
                valid = path.read_bytes()
                path.write_bytes(b"invalid")
                await refresh()
                assert "one" not in app._tree.run_indexes
                assert app._tree.collapse_recovery["one"].tasks == {
                    task.task_id: tree.AttemptState(
                        parent.parent_id,
                        task.assignment_id,
                        task.revision,
                        progress,
                    )
                }
                path.write_bytes(valid)
            delta = reader.scan(force=True)
            if progress == retry_progress and not unavailable:
                assert delta.changed_parents == ()
            app.post_message(ui.MonitorUpdate(delta))
            await pilot.pause()
            assert "one" not in app._tree.collapse_recovery
            if inactive:
                await pilot.press("up")
            assert support.task_labels(app) == [
                "▾ 0/1 Primary",
                "  First",
                "▾ 0/1 Secondary",
                "  Other",
            ]
            assert app._tasks[task.task_id].assignment_id == retry.assignment_id
            assert app._tasks[task.task_id].progress == retry_progress

    asyncio.run(inspect())


def test_recovered_run_reveals_new_blockers_and_preserves_other_choices(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Compare a recovered image to the last valid state of an inactive run."""
    tasks = tuple(
        models.Assignment(name, name, support.attempt(name), 1, "Alice")
        for name in ("first", "second")
    )
    parents = (
        models.Parent("primary", "Primary", tasks[:1]),
        models.Parent("secondary", "Secondary", tasks[1:]),
    )
    state_writer.write_manifest(models.Manifest("one", 1, parents))
    state_writer.write_manifest(
        models.Manifest(
            "two",
            1,
            (
                dataclasses.replace(
                    parents[0], tasks=support.fresh_tasks(tasks[:1])
                ),
            ),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="one",
            parent_id="secondary",
            task_id="second",
            assignment_id=tasks[1].assignment_id,
            revision=1,
            sequence=1,
            progress=models.Progress.BLOCKED,
            event=models.Event.BLOCK,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )
    monkeypatch.setattr(ui.MonitorApp, "_monitor_loop", lambda _: None)
    reader = backend.Monitor(tmp_path)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:

            async def refresh() -> None:
                app.post_message(ui.MonitorUpdate(reader.scan(force=True)))
                await pilot.pause()

            await refresh()
            await pilot.press("enter", "up", "enter", "down", "enter")
            assert support.task_labels(app) == [
                "▸ 0/1 Primary",
                "▸ 0/1 Secondary",
            ]
            await pilot.press("shift+tab", "down")
            state_writer.write_report(
                models.Report(
                    run_id="one",
                    parent_id="primary",
                    task_id="first",
                    assignment_id=tasks[0].assignment_id,
                    revision=1,
                    sequence=1,
                    progress=models.Progress.BLOCKED,
                    event=models.Event.BLOCK,
                    updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                )
            )
            # Deliver invalidation before the valid blocked report is observed.
            path = tmp_path / "one" / models.STATE_NAME
            valid = path.read_bytes()
            path.write_bytes(b"invalid")
            await refresh()
            assert [run.run_id for run in app.visible_snapshot.runs] == ["two"]
            path.write_bytes(valid)
            await refresh()
            assert [run.run_id for run in app.visible_snapshot.runs] == [
                "one",
                "two",
            ]
            await pilot.press("up")
            assert support.task_labels(app) == [
                "▾ 0/1 Primary",
                "  first",
                "▸ 0/1 Secondary",
            ]
            assert (
                app.task_table.get_cell("parent:primary", "Progress").plain
                == "1 blocked"
            )

    asyncio.run(inspect())


def test_all_done_run_and_literal_owners(
    tmp_path: pathlib.Path, state_writer: storage.StateWriter
) -> None:
    """Start an all-done run on its header and preserve owner values."""
    tasks = (
        models.Assignment(
            "missing", "missing", support.attempt("a1"), 1, "Unknown"
        ),
        models.Assignment(
            "assigned", "assigned", support.attempt("a2"), 1, "(no owner)"
        ),
    )
    state_writer.write_manifest(
        models.Manifest(
            "run", 1, (models.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    for task in tasks:
        state_writer.write_report(
            models.Report(
                run_id="run",
                parent_id="deliverable",
                task_id=task.task_id,
                assignment_id=task.assignment_id,
                revision=1,
                sequence=1,
                progress=models.Progress.DONE,
                event=models.Event.HANDOFF,
                updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
                summary="Work reported",
                evidence=("Checks recorded",),
                handoff=models.Handoff.COMPLETED,
            )
        )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(118, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == 1:
                    break
                await pilot.pause(0.1)
            # Static's auto height is assigned during the screen refresh,
            # which can follow completion of the table row update.
            await pilot.pause()
            assert support.task_labels(app) == ["▸ 2/2 Deliverable"]
            header_lines = support.rendered_lines(app.task_table)
            assert any("▸ 2/2" in line for line in header_lines)
            details = app.query_one("#details", widgets.Static)
            lines = support.rendered_lines(details)
            assert any("Parent ID: deliverable" in line for line in lines)
            assert any("Done/total: 2/2" in line for line in lines)
            assert "Collapsed" in lines
            assert app.task_table.cursor_row == 0
            await pilot.press("enter", "g")
            assert support.task_labels(app) == ["missing", "assigned"]
            assert "Task: missing" in support.detail_text(app)
            assert "Owner: Unknown" in support.detail_text(app)
            await pilot.press("down", "g")
            assert support.task_labels(app) == [
                "▾ 2/2 Deliverable",
                "  missing",
                "  assigned",
            ]
            assert "Owner: (no owner)" in support.detail_text(app)
            assert app.task_table.get_row("assigned")[2].plain == "(no owner)"
            await pilot.press("ctrl+home")
            assert support.task_labels(app) == ["▸ 2/2 Deliverable"]
            assert app.run_table.get_row("run")[5].plain == "2"
            await pilot.press("enter", "down")
            assert "Task: missing" in support.detail_text(app)

    asyncio.run(inspect())


def test_large_collapse_preserves_surviving_cells(
    tmp_path: pathlib.Path,
    state_writer: storage.StateWriter,
) -> None:
    """Bulk removal retains unaffected cell contents and header selection."""
    tasks = tuple(
        models.Assignment(
            f"task-{index}",
            f"task-{index}",
            support.attempt(f"a{index}"),
            1,
            "Alice",
        )
        for index in range(40)
    ) + (
        models.Assignment("other", "other", support.attempt("other"), 1, "Bob"),
    )
    state_writer.write_manifest(
        models.Manifest(
            "run",
            1,
            (
                models.Parent("other-parent", "Other", (tasks[-1],)),
                models.Parent("deliverable", "Deliverable", tasks[:-1]),
            ),
        )
    )
    state_writer.write_report(
        models.Report(
            run_id="run",
            parent_id="other-parent",
            task_id="other",
            assignment_id=support.attempt("other"),
            revision=1,
            sequence=1,
            progress=models.Progress.RUNNING,
            event=models.Event.START,
            updated_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(42, 40)) as pilot:
            for _ in range(30):
                if app.task_table.row_count == len(tasks) + 2:
                    break
                await pilot.pause(0.1)
            untouched = app.task_table.get_cell("other", "Task")
            await pilot.press("enter", "down", "right")
            await pilot.pause(0.3)
            pan_x = app.task_table.scroll_offset.x
            assert pan_x > 0
            await pilot.press("enter")
            await pilot.pause(0.3)
            assert app.task_table.scroll_offset.x == pan_x
            assert support.task_labels(app) == [
                "▾ 0/1 Other",
                "  other",
                "▸ 0/40 Deliverable",
            ]
            assert app.task_table.get_cell("other", "Task") is untouched
            assert app.task_table.cursor_row == 2
            assert "Parent ID: deliverable" in support.detail_text(app)
            await pilot.press("enter")
            assert app.task_table.row_count == len(tasks) + 2
            assert app.task_table.get_cell("other", "Task") is untouched

    asyncio.run(inspect())

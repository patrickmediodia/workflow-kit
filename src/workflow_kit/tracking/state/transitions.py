"""Pure workflow state transitions and identity checks."""

import dataclasses

from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models


def match_report(
    manifest: models.Manifest,
    parent: models.Parent,
    assignment: models.Assignment,
    report: models.Report | None,
) -> bool:
    """Check the report belongs to the exact current assignment revision.

    Returns:
        True if a report matches the run, parent, task, assignment and revision.
    """
    return (
        report is not None
        and manifest.run_id == report.run_id
        and parent.parent_id == report.parent_id
        and assignment.task_id == report.task_id
        and assignment.assignment_id == report.assignment_id
        and assignment.revision == report.revision
    )


def check_manifest_update(
    previous: models.Manifest, current: models.Manifest
) -> None:
    """Require increasing revisions and fresh IDs for changed tasks.

    Raises:
        InvalidRecordError: The run changes, an existing parent or task is
            removed, reordered, renamed or moved, or revision or assignment ID
            rules are violated.
    """
    if current.run_id != previous.run_id:
        raise models.InvalidRecordError("Manifest run ID cannot change")
    if current.revision <= previous.revision:
        raise models.InvalidRecordError("Manifest revision must increase")
    _check_parents(previous, current)
    _check_tasks(previous, current)


def _check_parents(previous: models.Manifest, current: models.Manifest) -> None:
    previous_parents = {
        parent.parent_id: parent.title for parent in previous.parents
    }
    current_parents = {
        parent.parent_id: parent.title for parent in current.parents
    }
    for parent_id, title in previous_parents.items():
        if parent_id not in current_parents:
            raise models.InvalidRecordError(
                "Manifest cannot remove existing parents"
            )
        if current_parents[parent_id] != title:
            raise models.InvalidRecordError("Parent title cannot change")
    if tuple(
        parent_id
        for parent_id in current_parents
        if parent_id in previous_parents
    ) != tuple(previous_parents):
        raise models.InvalidRecordError("Existing parent order cannot change")


def _check_tasks(previous: models.Manifest, current: models.Manifest) -> None:
    previous_tasks = {
        task.task_id: (parent.parent_id, task)
        for parent, task in previous.iter_tasks()
    }
    current_tasks = {
        task.task_id: (parent.parent_id, task)
        for parent, task in current.iter_tasks()
    }
    if previous_tasks.keys() - current_tasks.keys():
        raise models.InvalidRecordError("Manifest cannot remove existing tasks")
    if tuple(
        task_id for task_id in current_tasks if task_id in previous_tasks
    ) != tuple(previous_tasks):
        raise models.InvalidRecordError("Existing task order cannot change")
    previous_ids = {task.assignment_id for _, task in previous_tasks.values()}
    for task_id, (parent_id, task) in current_tasks.items():
        old = previous_tasks.get(task_id)
        if old == (parent_id, task):
            continue
        if old is not None:
            _check_changed_task(old, parent_id, task)
        if task.assignment_id in previous_ids:
            raise models.InvalidRecordError(
                "Changed task requires a new assignment ID"
            )


def _check_changed_task(
    old: tuple[str, models.Assignment],
    parent_id: str,
    task: models.Assignment,
) -> None:
    old_parent_id, old_task = old
    if parent_id != old_parent_id:
        raise models.InvalidRecordError("Task parent cannot change")
    if task.title != old_task.title:
        raise models.InvalidRecordError("Task title cannot change")
    if task.revision <= old_task.revision:
        raise models.InvalidRecordError(
            "Changed task requires a higher revision"
        )


def assignments(
    manifest: models.Manifest,
) -> dict[str, tuple[models.Parent, models.Assignment]]:
    """Index current assignments by their globally unique attempt ID.

    Returns:
        A mapping from each attempt ID to its parent and assignment.
    """
    return {
        task.assignment_id: (parent, task)
        for parent, task in manifest.iter_tasks()
    }


def stage_manifest(
    previous: models.RunState | None, value: models.Manifest
) -> models.RunState:
    """Apply a manifest while retaining reports and retired identities.

    Returns:
        The run state with reports for current attempts and all superseded
        attempt IDs retired. An exact retry returns the previous state.

    Raises:
        InvalidRecordError: The manifest violates the update rules, saves a
            step that is not allowed or reuses a retired attempt ID.
    """
    if previous is None:
        staged = models.RunState(value)
        decisions.check_changes(None, staged)
        return staged
    if previous.manifest == value:
        return previous
    check_manifest_update(previous.manifest, value)
    current = assignments(value).keys()
    old = assignments(previous.manifest).keys()
    if current & previous.retired_ids:
        raise models.InvalidRecordError("Assignment ID already retired")
    staged = models.RunState(
        value,
        tuple(
            report
            for report in previous.reports
            if report.assignment_id in current
        ),
        previous.retired_ids | (old - current),
    )
    decisions.check_changes(previous, staged)
    return staged


def stage_report(
    previous: models.RunState, value: models.Report
) -> models.RunState:
    """Stage an exact retry or valid next report for a current attempt.

    Returns:
        The run state with the new report or the previous state on replay.

    Raises:
        InvalidRecordError: The assignment, sequence or progress is invalid.
    """
    assigned = assignments(previous.manifest).get(value.assignment_id)
    if assigned is None or not match_report(
        previous.manifest, *assigned, value
    ):
        raise models.InvalidRecordError(
            "Report does not match current assignment"
        )
    reports = {report.assignment_id: report for report in previous.reports}
    saved = reports.get(value.assignment_id)
    if saved == value:
        return previous
    expected = 1 if saved is None else saved.sequence + 1
    if value.sequence != expected:
        raise models.InvalidRecordError("Report sequence mismatch")
    models.check_report_progress(saved, value)
    reports[value.assignment_id] = value
    return dataclasses.replace(previous, reports=tuple(reports.values()))

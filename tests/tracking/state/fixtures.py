"""Shared deterministic run inputs for record and persistence tests."""

import dataclasses

from workflow_kit.tracking.state import models

ATTEMPT1 = "2034bfc9-0e38-497e-b976-d5d7cf0d0c74"
ATTEMPT2 = "d401b46f-bfcd-41c6-9f6f-8c07202d70fc"
ATTEMPT3 = "f617b3d3-61ef-41a2-a7c9-6ef81fa5b956"
ASSIGNMENT = models.Assignment("task1", "Task one", ATTEMPT1, 1, "worker")
PARENT = models.Parent("parent1", "Parent one", (ASSIGNMENT,))
MANIFEST = models.Manifest("run1", 1, (PARENT,))
START = models.Report(
    run_id="run1",
    parent_id="parent1",
    task_id="task1",
    assignment_id=ATTEMPT1,
    revision=1,
    sequence=1,
    progress=models.Progress.RUNNING,
    event=models.Event.START,
    updated_at="2026-12-20T12:00:00+00:00",
)


def manifest_with_tasks(
    revision: int, tasks: tuple[models.Assignment, ...]
) -> models.Manifest:
    """Replace the seeded manifest revision and tasks.

    Returns:
        A copy of the seed manifest with the requested revision and tasks.
    """
    return dataclasses.replace(
        MANIFEST,
        revision=revision,
        parents=(dataclasses.replace(PARENT, tasks=tasks),),
    )

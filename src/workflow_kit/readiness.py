"""Evaluate explicit prerequisites in workflow declaration order."""

from typing import Literal
from typing import TypedDict

from workflow_kit import validation


class StepStatus(TypedDict):
    """Current state and outstanding direct prerequisites of one step."""

    stage: str
    step: str
    state: Literal["completed", "ready", "blocked"]
    unmet: list[str]


def evaluate(
    workflow: validation.Workflow, ticket: validation.Ticket
) -> list[StepStatus]:
    """Return each validated step's readiness for a matching ticket."""
    statuses: list[StepStatus] = []
    for step in workflow.steps:
        unmet = [
            name for name in step.requires if name not in ticket.completed_steps
        ]
        state: Literal["completed", "ready", "blocked"]
        if step.id in ticket.completed_steps:
            state = "completed"
        elif unmet:
            state = "blocked"
        else:
            state = "ready"
        statuses.append(
            StepStatus(stage=step.stage, step=step.id, state=state, unmet=unmet)
        )
    return statuses

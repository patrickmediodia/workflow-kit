"""Verify the readiness and diagram shown in the four-stage example."""

from pathlib import Path

from workflow_kit import graph
from workflow_kit import readiness
from workflow_kit import validation

_EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
_WORKFLOW = _EXAMPLES / "workflow.yaml"


def test_example_diagram_is_current() -> None:
    """Fail when the checked-in diagram differs from the workflow."""
    graph.run_graph(_WORKFLOW, _EXAMPLES / "README.md", check=True)


def test_example_parallel_work_and_join() -> None:
    """Keep the documented ready steps and technical plan prerequisites."""
    workflow = validation.load_workflow(_WORKFLOW)
    ticket = validation.load_ticket(_EXAMPLES / "ticket.json", workflow)
    steps = readiness.evaluate(workflow, ticket)

    assert [step["step"] for step in steps if step["state"] == "ready"] == [
        "user-stories",
        "technical-exploration",
    ]
    plan = next(step for step in steps if step["step"] == "technical-plan")
    assert plan["unmet"] == ["acceptance-criteria", "risk-assessment"]

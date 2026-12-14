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


def test_example_responsibilities_and_dispatch() -> None:
    """Show the human gates and fan out reviews after dispatch."""
    workflow = validation.load_workflow(_WORKFLOW)
    steps = {step.id: step for step in workflow.steps}
    approvals = {"research-approval", "plan-approval", "merge-approval"}
    assert {s.id for s in workflow.steps if s.actor == "human"} == approvals
    assert steps["dispatch-reviews"].actor == "orchestrator"
    for name in steps.keys() - approvals - {"dispatch-reviews"}:
        assert steps[name].actor == "agent"

    completed = frozenset(
        s.id for s in workflow.steps if s.stage in {"plan", "implement"}
    )
    assert steps["dispatch-reviews"].requires == ("self-review",)
    for name in ("council-review", "security-review"):
        assert steps[name].requires == ("dispatch-reviews",)
    ticket = validation.Ticket("example", completed | {"dispatch-reviews"})
    statuses = readiness.evaluate(workflow, ticket)
    assert [s["step"] for s in statuses if s["state"] == "ready"] == [
        "council-review",
        "security-review",
    ]


def test_example_prepares_review_before_merge_approval() -> None:
    """Require an agent to prepare the human review after synthesis."""
    workflow = validation.load_workflow(_WORKFLOW)
    steps = {step.id: step for step in workflow.steps}
    assert steps["prepare-review"].actor == "agent"
    assert steps["prepare-review"].requires == ("synthesis",)
    assert steps["merge-approval"].requires == ("prepare-review",)
    assert steps["merge"].requires == ("merge-approval",)

"""Verify the shared workflow and ticket input contracts."""

import json
from pathlib import Path

import pytest

from workflow_kit import validation

_WORKFLOW = """name: example
version: 1
stages:
  publish:
    steps:
      deploy:
        requires: [approve, verify]
  plan:
    steps:
      verify: {}
      approve: {}
"""


@pytest.fixture
def workflow(tmp_path: Path) -> validation.Workflow:
    """Load a workflow with forward references across stages."""
    source = tmp_path / "workflow.yaml"
    source.write_text(_WORKFLOW, encoding="utf-8")
    return validation.load_workflow(source)


def test_declaration_order(workflow: validation.Workflow) -> None:
    """Keep stage, step and prerequisite order independent of topology."""
    assert workflow == validation.Workflow(
        "example",
        1,
        (
            validation.Step("deploy", "publish", ("approve", "verify")),
            validation.Step("verify", "plan", ()),
            validation.Step("approve", "plan", ()),
        ),
    )


@pytest.mark.parametrize(
    "value", ["null", "true", "0", "{}", "[]", "''", "Human", "bot", "'agent '"]
)
def test_invalid_actor(tmp_path: Path, value: str) -> None:
    """Only exact actor values are valid when declared."""
    source = tmp_path / "workflow.yaml"
    source.write_text(
        _WORKFLOW.replace("verify: {}", f"verify: {{actor: {value}}}"),
        encoding="utf-8",
    )
    with pytest.raises(validation.ValidationError, match=r"verify\.actor"):
        validation.load_workflow(source)


@pytest.mark.parametrize(
    ("original", "replacement", "diagnostic"),
    [
        ("name: example", "name: example\nname: other", "duplicate key"),
        ("name: example", "name: ' '", "name"),
        ("name: example", "name: !!str test", "tags"),
        ("version: 1", "version: 0", "version"),
        ("version: 1", "version: true", "version"),
        ("version: 1", "version: 1.0", "version"),
        ("version: 1", "version: 1\nextra: 4", "unsupported"),
        ("  plan:", "  plan:\n    skill: plan", "unsupported"),
        ("verify: {}", "verify: {enabled: false}", "unsupported"),
        ("verify: {}", "verify: {}\n      verify: {}", "duplicate key"),
        ("verify: {}", "deploy: {}", "duplicate step"),
        ("verify: {}", "verify: {requires: [deploy]}", "cycle"),
        ("verify: {}", "verify: {requires: [verify]}", "cycle"),
        ("verify: {}", "verify: {<<: {requires: []}}", "merge"),
        ("verify: {}", "verify: &step {}", "anchors"),
        ("[approve, verify]", "[missing]", "unknown prerequisite"),
        ("[approve, verify]", "[verify, verify]", "duplicate"),
        ("[approve, verify]", "approve", "list"),
        ("[approve, verify]", "[123]", "string"),
        ("[approve, verify]", "[", "workflow"),
        ("name:", "%YAML 1.3\n---\nname:", "YAML 1.2"),
    ],
)
def test_invalid_workflow(
    *, tmp_path: Path, original: str, replacement: str, diagnostic: str
) -> None:
    """Identify malformed definitions before evaluating any steps."""
    source = tmp_path / "workflow.yaml"
    source.write_text(
        _WORKFLOW.replace(original, replacement), encoding="utf-8"
    )
    with pytest.raises(validation.ValidationError, match=diagnostic) as error:
        validation.load_workflow(source)
    assert str(source) in str(error.value)


@pytest.mark.parametrize("stages", ["{}", "{plan: {steps: {}}}"])
def test_empty_definitions(tmp_path: Path, stages: str) -> None:
    """Require at least one stage and at least one step per stage."""
    path = tmp_path / "empty.yaml"
    path.write_text(f"name: x\nversion: 1\nstages: {stages}", encoding="utf-8")
    with pytest.raises(validation.ValidationError, match="empty"):
        validation.load_workflow(path)


def test_ticket_metadata(tmp_path: Path, workflow: validation.Workflow) -> None:
    """Accept existing metadata and completions declared in any order."""
    path = tmp_path / "ticket.json"
    path.write_text(
        '{"id":"1","workflow":"example","workflowVersion":1,"history":[],'
        '"completedSteps":["deploy","verify","approve"]}',
        encoding="utf-8",
    )
    assert validation.load_ticket(path, workflow) == validation.Ticket(
        "1", frozenset({"verify", "deploy", "approve"})
    )


@pytest.mark.parametrize(
    ("field", "value", "diagnostic"),
    [
        ("workflow", "other", "workflow"),
        ("workflowVersion", 2, "workflowVersion"),
        ("workflowVersion", True, "workflowVersion"),
        ("workflowVersion", 1.0, "workflowVersion"),
        ("id", " ", "id"),
        ("id", 4, "id"),
        ("id", "\udfff", "id"),
        ("completedSteps", None, "list"),
        ("completedSteps", ["missing"], "unknown"),
        ("completedSteps", ["approve", "approve"], "duplicate"),
        ("completedSteps", ["deploy", "approve"], "requires 'verify'"),
    ],
)
def test_invalid_state(
    *,
    tmp_path: Path,
    workflow: validation.Workflow,
    field: str,
    value: object,
    diagnostic: str,
) -> None:
    """Reject mismatched workflow identity and inconsistent completion."""
    path = tmp_path / "ticket.json"
    ticket: dict[str, object] = {
        "id": "1",
        "workflow": "example",
        "workflowVersion": 1,
        "completedSteps": [],
    }
    ticket[field] = value
    path.write_text(json.dumps(ticket), encoding="utf-8")
    with pytest.raises(validation.ValidationError, match=diagnostic):
        validation.load_ticket(path, workflow)


@pytest.mark.parametrize(
    ("source", "diagnostic"),
    [
        ('{"id":"001","workflowVersion":null}', "completedSteps"),
        ('{"id":"1","id":"2"}', "duplicate JSON key"),
        ('{"history":[{"x":1,"x":1}]}', "duplicate JSON key"),
        ('{"id":NaN}', "invalid JSON number"),
        ('{"id":Infinity}', "invalid JSON number"),
        ("[]", "mapping"),
        ("{", "ticket"),
    ],
)
def test_invalid_ticket_file(
    *,
    tmp_path: Path,
    workflow: validation.Workflow,
    source: str,
    diagnostic: str,
) -> None:
    """Include the input file and a reason for decoding failures."""
    path = tmp_path / "ticket.json"
    path.write_text(source, encoding="utf-8")
    with pytest.raises(validation.ValidationError, match=diagnostic) as error:
        validation.load_ticket(path, workflow)
    assert str(path) in str(error.value)


def test_duplicate_values_stay_private(tmp_path: Path) -> None:
    """Report the source line without echoing arbitrary scalar contents."""
    path = tmp_path / "workflow.yaml"
    path.write_text('name: private\nname: "\\u001b"', encoding="utf-8")
    with pytest.raises(
        validation.ValidationError, match="duplicate key at line 2"
    ) as error:
        validation.load_workflow(path)
    assert "private" not in str(error.value)
    assert "\x1b" not in str(error.value)


def test_unreadable_inputs(
    tmp_path: Path, workflow: validation.Workflow
) -> None:
    """Reject missing files and invalid UTF-8 with a contextual diagnostic."""
    for path in (tmp_path / "missing", tmp_path / "invalid"):
        if path.name == "invalid":
            path.write_bytes(b"\xff")
        with pytest.raises(validation.ValidationError, match=path.name):
            validation.load_workflow(path)
        with pytest.raises(validation.ValidationError, match=path.name):
            validation.load_ticket(path, workflow)


def test_first_invalid_step_and_completion_take_precedence(
    tmp_path: Path, workflow: validation.Workflow
) -> None:
    """Retain declaration order when several steps are invalid."""
    source = tmp_path / "workflow.yaml"
    invalid_workflow = _WORKFLOW.replace(
        "verify: {}", "deploy: {actor: bot}"
    ).replace("approve: {}", "approve: {requires: [unknown]}")
    source.write_text(invalid_workflow, encoding="utf-8")
    with pytest.raises(validation.ValidationError) as workflow_error:
        validation.load_workflow(source)
    assert str(workflow_error.value) == (
        f"{source}: invalid workflow: duplicate step ID 'deploy'"
    )
    assert source.read_text(encoding="utf-8") == invalid_workflow

    ticket = tmp_path / "ticket.json"
    data = json.dumps(
        {
            "id": "1",
            "workflow": "example",
            "workflowVersion": 1,
            "completedSteps": ["deploy", "unknown"],
        }
    )
    ticket.write_text(data, encoding="utf-8")
    with pytest.raises(validation.ValidationError) as ticket_error:
        validation.load_ticket(ticket, workflow)
    assert str(ticket_error.value) == (
        f"{ticket}: invalid ticket: completed step 'deploy' requires 'approve'"
    )
    assert ticket.read_text(encoding="utf-8") == data

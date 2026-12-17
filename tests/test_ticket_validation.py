"""Focused runtime checks for v1 planning, provenance and offline resolution."""

from collections.abc import Mapping
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any

from jsonschema import Draft202012Validator
import pytest
from referencing import Registry
from typer.testing import CliRunner

from workflow_kit import ticket_schemas
from workflow_kit.cli import app
from workflow_kit.ticket_validation import validate_planning
from workflow_kit.ticket_validation import validate_ticket

_FIXTURES = Path(__file__).parent / "fixtures" / "contracts" / "v1"


def _read(path: Path) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(path.read_bytes())
    return document


def _write(path: Path, document: dict[str, Any]) -> None:
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def _files(directory: Path) -> dict[str, bytes]:
    return {
        file.relative_to(directory).as_posix(): file.read_bytes()
        for file in directory.rglob("*")
        if file.is_file()
    }


@pytest.fixture
def draft(tmp_path: Path) -> Path:
    """Copy the approved revision 1 draft."""
    return shutil.copytree(_FIXTURES / "draft", tmp_path / "draft")


def test_planning_precedes_rendering(draft: Path) -> None:
    """Planning can be checked before rendering or a plan approval."""
    ticket_path = draft / "ticket.json"
    ticket = _read(ticket_path)
    ticket["decisions"].pop()
    _write(ticket_path, ticket)
    rendered = draft / "plan.md"
    original = rendered.read_bytes()
    rendered.unlink()
    assert validate_planning(draft) == ()
    assert any(item.path == "plan.md" for item in validate_ticket(draft))

    rendered.write_bytes(original)
    assert validate_ticket(draft) == ()


@pytest.mark.parametrize(
    ("raw", "pointer", "reason"),
    [
        (b"\xff", "", "invalid UTF-8"),
        (b'{"schemaVersion":', "", "invalid JSON"),
        (b'{"a/b": {"~": 1, "~": 2}}', "/a~1b/~0", "duplicate JSON key"),
        (b'{"schemaVersion": NaN}', "/schemaVersion", "nonfinite"),
        (b'{"schemaVersion": Infinity}', "/schemaVersion", "nonfinite"),
        (b'{"schemaVersion": 1.0000000000000001}', "/schemaVersion", "const"),
    ],
)
# TODO(#34): refactor existing positional parameters.
def test_strict_json_at_cli(  # noqa: PLR0917
    draft: Path, raw: bytes, pointer: str, reason: str
) -> None:
    """Use stable JSON Pointer diagnostics, with no changes to the input."""
    (draft / "ticket.json").write_bytes(raw)
    snapshot = _files(draft)
    runner = CliRunner()

    first = runner.invoke(app, ["validate", str(draft)])
    second = runner.invoke(app, ["validate", str(draft)])
    assert first.exit_code == second.exit_code == 1
    assert first.stderr == second.stderr
    assert f"ticket.json#{pointer}: " in first.stderr
    assert reason in first.stderr
    assert runner.invoke(app, ["validate"]).exit_code == 2
    assert _files(draft) == snapshot


def test_schema_resolution_is_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unresolved ref is reported instead of making a network request."""
    registry: Registry[bool | Mapping[str, Any]] = Registry()
    schema = {
        "$ref": "https://example.invalid/unavailable.json",
    }
    validator = Draft202012Validator(schema, registry=registry)
    monkeypatch.setattr(
        ticket_schemas, "_validators", lambda: {"test": validator}
    )

    def denied(*_args: object, **_kwargs: object) -> None:
        pytest.fail("schema validation tried to open a socket")

    monkeypatch.setattr("socket.socket", denied)
    result = ticket_schemas.schema_diagnostics("test", "test.json", {})
    assert len(result) == 1
    assert "unresolved schema reference" in result[0].message


def test_symlink_escape_is_reported(draft: Path, tmp_path: Path) -> None:
    """An exact digest through a symlink outside the ticket still fails."""
    path = draft / "plan" / "research.json"
    target = tmp_path / "research.json"
    path.rename(target)
    path.symlink_to(target)
    result = validate_ticket(draft)
    assert any(
        item.path == "plan/research.json" and "escapes" in item.message
        for item in result
    )


def test_check_commands_never_execute(
    draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Treat planned check text as data."""
    path = draft / "plan" / "technical-plan.json"
    plan = _read(path)
    plan["plannedChecks"][0]["method"] = "touch SHOULD-NOT-EXIST"
    _write(path, plan)

    def denied(*_args: object, **_kwargs: object) -> None:
        pytest.fail("the planning validator tried to start a process")

    monkeypatch.setattr(subprocess, "run", denied)
    assert validate_ticket(draft) == ()


def test_task_checks_can_split_criterion_coverage(draft: Path) -> None:
    """A task's linked checks must cover its criteria collectively."""
    criteria_path = draft / "plan" / "acceptance-criteria.json"
    criteria = _read(criteria_path)
    criteria["criteria"].append({**criteria["criteria"][0], "id": "AC-002"})
    _write(criteria_path, criteria)
    path = draft / "plan" / "technical-plan.json"
    technical = _read(path)
    technical["plannedChecks"].append(
        {
            **technical["plannedChecks"][0],
            "id": "V-003",
            "criteriaIds": ["AC-002"],
        }
    )
    technical["tasks"][0]["criteriaIds"] = ["AC-001", "AC-002"]
    technical["tasks"][0]["checkIds"] = ["V-001", "V-003"]
    _write(path, technical)
    assert validate_ticket(draft) == ()

    technical["tasks"][0]["checkIds"].remove("V-003")
    _write(path, technical)
    assert any(
        item.pointer == "/tasks/0/checkIds" and "AC-002" in item.message
        for item in validate_ticket(draft)
    )


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()


@pytest.mark.parametrize("number", [7, 1000])
def test_issue_binding_uses_historical_ticket_and_repo_roots(
    draft: Path, tmp_path: Path, number: int
) -> None:
    """Plan and policy pins survive a directory move and a title edit."""
    policy = tmp_path / "policy.json"
    policy.write_text("{}", encoding="utf-8")
    _git(tmp_path, "init", "--quiet")
    _git(tmp_path, "add", "draft", policy.name)
    _git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--quiet",
        "-m",
        "Save approved draft",
    )
    commit = _git(tmp_path, "rev-parse", "HEAD")
    policy.unlink()
    basename = f"{number:03d}-structured-handoff"
    published = tmp_path / "tickets" / "engine" / basename
    published.parent.mkdir(parents=True)
    draft.rename(published)
    document = _read(_FIXTURES / "published" / "ticket.json")
    issue = document["issue"]
    issue["number"] = number
    issue["directory"] = basename
    approved = {"scope": "ticket", "path": "plan.md", "commit": commit}
    issue["approvedPlan"] = approved
    document["decisions"][1]["inputs"] = [
        approved,
        {"scope": "repository", "path": policy.name, "commit": commit},
    ]
    document["title"] = "Edited after binding"
    path = published / "ticket.json"
    _write(path, document)
    assert validate_ticket(published) == ()

    document["decisions"][1]["inputs"][1]["commit"] = "a" * len(commit)
    _write(path, document)
    assert any(
        item.pointer == "/decisions/1/inputs/1"
        and "unavailable" in item.message
        for item in validate_ticket(published)
    )


def test_research_withdrawal_replays_by_applicable_inputs(draft: Path) -> None:
    """Only a later applicable research approval restores the handoff."""
    path = draft / "ticket.json"
    ticket = _read(path)
    approved, plan = ticket["decisions"]
    withdrawn = {**approved, "decision": "withdrawn"}
    ticket["decisions"] = [approved, plan, withdrawn]
    _write(path, ticket)
    assert any(
        "lacks effective research approval" in item.message
        for item in validate_ticket(draft)
    )
    ticket["decisions"].extend([approved, plan])
    _write(path, ticket)
    assert validate_ticket(draft) == ()


def test_reuse_checks_research_order_after_rehash(draft: Path) -> None:
    """A digest update cannot authorize changes to research source order."""
    path = draft / "ticket.json"
    ticket = _read(path)
    ticket["decisions"].pop()
    research_path = draft / "plan" / "research.json"
    research = _read(research_path)
    research["sources"].append(
        {
            "name": "Second",
            "url": "https://example.net",
            "finding": "Further findings.",
        }
    )
    _write(research_path, research)
    original_digest = sha256(research_path.read_bytes()).hexdigest()
    ticket["decisions"][0]["inputs"][0]["sha256"] = original_digest
    history = draft / "history" / "1"
    shutil.copytree(draft / "plan", history / "plan")
    shutil.copyfile(draft / "plan.md", history / "plan.md")
    ticket["planRevision"] = 2
    _write(path, ticket)
    for artifact in (draft / "plan").glob("*.json"):
        _write(artifact, {**_read(artifact), "planRevision": 2})
    entry = {
        "ticketId": ticket["id"],
        "path": "plan/research.json",
        "sourceRevision": 1,
        "targetRevision": 2,
        "sourceSha256": original_digest,
        "targetSha256": sha256(research_path.read_bytes()).hexdigest(),
    }
    reuse_path = draft / "history" / "reuse.json"
    _write(reuse_path, {"schemaVersion": 1, "entries": [entry]})
    assert validate_ticket(draft) == ()

    withdrawal = {
        **ticket["decisions"][0],
        "planRevision": 2,
        "decision": "withdrawn",
        "inputs": [
            {
                "scope": "ticket",
                "path": "plan/research.json",
                "sha256": entry["targetSha256"],
            }
        ],
    }
    ticket["decisions"].append(withdrawal)
    _write(path, ticket)
    assert any(
        item.path == "plan/research.json" and "lacks effective" in item.message
        for item in validate_ticket(draft)
    )
    ticket["decisions"].pop()
    _write(path, ticket)

    research = _read(research_path)
    research["sources"].reverse()
    _write(research_path, research)
    entry["targetSha256"] = sha256(research_path.read_bytes()).hexdigest()
    _write(reuse_path, {"schemaVersion": 1, "entries": [entry]})
    assert any(
        item.path == "history/reuse.json" and "differs" in item.message
        for item in validate_ticket(draft)
    )

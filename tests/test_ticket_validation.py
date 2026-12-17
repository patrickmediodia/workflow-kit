"""Focused runtime checks for v1 planning, provenance and offline resolution."""

from collections.abc import Callable
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from workflow_kit.cli import app
from workflow_kit.ticket_approvals import check_planning
from workflow_kit.ticket_context import TicketContext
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
def test_strict_json_at_cli(
    *, draft: Path, raw: bytes, pointer: str, reason: str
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


def test_check_pins_accepts_legacy_revision_and_nested_binding(
    draft: Path,
) -> None:
    """Check retained bytes and binding precedence in accepted call forms."""
    plan = draft / "plan.md"
    active = plan.read_bytes()
    history = draft / "history/2"
    history.mkdir(parents=True)
    retained = b"Retained rendering\n"
    (history / "plan.md").write_bytes(retained)
    active_ref = {
        "scope": "ticket",
        "path": "plan.md",
        "sha256": sha256(active).hexdigest(),
    }
    retained_ref = {**active_ref, "sha256": sha256(retained).hexdigest()}
    ctx = TicketContext(draft)
    ctx.active_revision = 3
    ctx.check_pins("origin.json", "", active_ref)
    ctx.check_pins("origin.json", "", active_ref, None)
    ctx.check_pins("origin.json", pointer="", value=active_ref)
    ctx.check_pins(origin="origin.json", pointer="", value=active_ref)
    ctx.check_pins(
        origin="origin.json", pointer="", value=active_ref, revision=None
    )
    ctx.check_pins("origin.json", "", retained_ref, 2)
    ctx.check_pins("origin.json", "", retained_ref, revision=2)
    ctx.check_pins("origin.json", "", value=retained_ref, revision=2)
    ctx.check_pins(
        "origin.json",
        "",
        [
            {
                "planRevision": 1,
                "binding": {"planRevision": 2},
                "ref": retained_ref,
            }
        ],
        3,
    )
    assert ctx.diagnostics == set()

    snapshot = _files(draft)
    ctx.check_pins(
        "origin.json",
        "",
        [{"planRevision": 3, "binding": {}, "a/b": [active_ref]}],
        2,
    )
    assert sorted(map(str, ctx.diagnostics)) == [
        "origin.json#/0/a~1b/0: pinned file 'plan.md': SHA-256 does not match retained bytes"
    ]
    assert _files(draft) == snapshot


@pytest.mark.parametrize("mode", ["omitted", "positional", "keyword"])
def test_check_pins_preserves_recursion_depth(mode: str) -> None:
    """A valid revision form consumes no extra frame at the recursion limit."""
    script = """
import sys
from workflow_kit.ticket_context import TicketContext

sys.setrecursionlimit(1000)
ctx = object.__new__(TicketContext)
value = 0
for _ in range(998):
    value = [value]
match sys.argv[1]:
    case "omitted":
        ctx.check_pins("origin.json", "", value)
    case "positional":
        ctx.check_pins("origin.json", "", value, 2)
    case "keyword":
        ctx.check_pins("origin.json", "", value, revision=2)
"""
    subprocess.run([sys.executable, "-c", script, mode], check=True)


def test_check_pins_dispatches_revision_positionally(
    draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep list, dict and approval replay compatible with an override."""
    calls: list[tuple[str, tuple[int | None, ...]]] = []

    class LoggingContext(TicketContext):
        def positional_check_pins(
            self,
            origin: str,
            pointer: str,
            value: object,
            /,
            *revisions: int | None,
        ) -> None:
            calls.append((pointer, revisions))
            super().check_pins(origin, pointer, value, *revisions)

    monkeypatch.setattr(
        LoggingContext, "check_pins", LoggingContext.positional_check_pins
    )
    ctx = LoggingContext(draft)
    ctx.check_pins("origin.json", "", [{"binding": {"planRevision": 2}}], 1)
    assert calls == [
        ("", (1,)),
        ("/0", (1,)),
        ("/0/binding", (2,)),
        ("/0/binding/planRevision", (2,)),
    ]

    calls.clear()
    ctx.ticket["decisions"] = [{"gate": "self-review", "planRevision": 1}]
    check_planning(ctx)
    assert calls[:3] == [
        ("/decisions/0", (1,)),
        ("/decisions/0/gate", (1,)),
        ("/decisions/0/planRevision", (1,)),
    ]


_DUPLICATE_REVISION = (
    "TicketContext.check_pins() got multiple values for argument 'revision'"
)
_EXTRA_REVISIONS = (
    "TicketContext.check_pins() takes from 4 to 5 positional arguments "
    "but 6 were given"
)
_UNKNOWN_KEYWORD = (
    "TicketContext.check_pins() got an unexpected keyword argument 'unknown'"
)


@pytest.mark.parametrize(
    ("revisions", "keywords", "expected"),
    [
        ((1,), {"revision": None}, _DUPLICATE_REVISION),
        ((1, 2), {}, _EXTRA_REVISIONS),
        ((1, 2), {"revision": None}, _DUPLICATE_REVISION),
        ((None,), {"revision": None, "unknown": True}, _DUPLICATE_REVISION),
        ((None,), {"unknown": True, "revision": None}, _UNKNOWN_KEYWORD),
        ((), {"unknown": True}, _UNKNOWN_KEYWORD),
        ((1,), {"revision": None, "origin": "other.json"}, None),
        ((), {"revison": None}, None),
    ],
)
def test_check_pins_rejects_malformed_calls_before_reading_pins(
    draft: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    revisions: tuple[int | None, ...],
    keywords: dict[str, object],
    expected: str | None,
) -> None:
    """Preserve binding errors and reject malformed calls before traversal."""
    ctx = TicketContext(draft)
    pin = Mock(wraps=ctx.pin)
    monkeypatch.setattr(ctx, "pin", pin)
    check_pins: Callable[..., None] = ctx.check_pins
    invalid_ref = {"scope": "ticket", "path": "missing", "sha256": ""}
    with pytest.raises(TypeError) as failure:
        check_pins("origin.json", "", invalid_ref, *revisions, **keywords)
    if expected is not None:
        assert str(failure.value) == expected
    pin.assert_not_called()
    assert ctx.diagnostics == set()


def test_check_pins_rejects_missing_value_and_unknown_keyword(
    draft: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject the combined fault before pin traversal."""
    ctx = TicketContext(draft)
    pin = Mock(wraps=ctx.pin)
    monkeypatch.setattr(ctx, "pin", pin)
    check_pins: Callable[..., None] = ctx.check_pins
    with pytest.raises(TypeError):
        check_pins(
            "origin.json",
            "",
            unknown={"scope": "ticket", "path": "missing", "sha256": ""},
        )
    pin.assert_not_called()
    assert ctx.diagnostics == set()


def test_planning_reports_multiple_link_errors_in_order(draft: Path) -> None:
    """Both validators preserve duplicate IDs and exact sorted link errors."""
    stories = draft / "plan/user-stories.json"
    story_record = _read(stories)
    story_record["stories"].append(
        {**story_record["stories"][0], "goal": "check other inputs"}
    )
    _write(stories, story_record)

    criteria = draft / "plan/acceptance-criteria.json"
    criteria_record = _read(criteria)
    criteria_record["criteria"][0]["storyIds"] = ["US-999"]
    _write(criteria, criteria_record)

    tech = draft / "plan/technical-plan.json"
    tech_record = _read(tech)
    tech_record["tasks"][0]["checkIds"] = ["V-999"]
    _write(tech, tech_record)
    snapshot = _files(draft)
    expected = [
        "plan/acceptance-criteria.json#/criteria/0/storyIds/0: AC-001 has unknown ID US-999 in this plan revision",
        "plan/technical-plan.json#/tasks/0/checkIds: TASK-001 linked checks do not cover AC-001",
        "plan/technical-plan.json#/tasks/0/checkIds/0: TASK-001 has unknown ID V-999 in this plan revision",
        "plan/user-stories.json#/stories/0: US-001 has no criterion",
        "plan/user-stories.json#/stories/1: US-001 has no criterion",
        "plan/user-stories.json#/stories/1/id: duplicate ID US-001",
    ]
    assert list(map(str, validate_planning(draft))) == expected
    assert list(map(str, validate_ticket(draft))) == expected
    result = CliRunner().invoke(app, ["validate", str(draft)])
    assert result.exit_code == 1
    assert result.stderr == "\n".join(expected) + "\n"
    assert _files(draft) == snapshot


@pytest.mark.parametrize("candidate", ["valid", "invalid", "unreadable"])
def test_pin_checks_all_historical_ticket_candidates(
    tmp_path: Path, draft: Path, candidate: str
) -> None:
    """Keep ambiguity, schema-invalid and unreadable candidates distinct."""
    _git(tmp_path, "init", "--quiet")
    other = tmp_path / "other"
    other.mkdir()
    record = _read(draft / "ticket.json")
    record["title"] += " alternate"
    if candidate == "invalid":
        record.pop("slug")
    _write(other / "ticket.json", record)
    _git(tmp_path, "add", ".")
    _git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "Snapshot ticket candidates",
    )
    commit = _git(tmp_path, "rev-parse", "HEAD")
    if candidate == "unreadable":
        oid = _git(tmp_path, "rev-parse", "HEAD:other/ticket.json")
        (tmp_path / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
    ctx = TicketContext(draft)
    citation = {"scope": "ticket", "path": "plan.md", "commit": commit}
    result = ctx.pin("origin.json", "/pin", citation)
    if candidate == "invalid":
        assert result == (draft / "plan.md").read_bytes()
        assert not ctx.diagnostics
    else:
        assert result is None
        (diagnostic,) = ctx.diagnostics
        assert (diagnostic.path, diagnostic.pointer) == ("origin.json", "/pin")
        assert (
            "is ambiguous"
            if candidate == "valid"
            else "historical ticket metadata 'other/ticket.json' is unavailable"
        ) in diagnostic.message


@pytest.mark.parametrize("object_type", ["commit", "tree", "blob", "path"])
def test_missing_historical_object_never_uses_checkout(
    tmp_path: Path, draft: Path, object_type: str
) -> None:
    """Fail a repository pin at its citation despite matching live bytes."""
    _git(tmp_path, "init", "--quiet")
    evidence = tmp_path / "evidence"
    evidence.write_bytes(b"matching evidence")
    _git(tmp_path, "add", "evidence" if object_type != "path" else "draft")
    _git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "Snapshot evidence",
    )
    commit = _git(tmp_path, "rev-parse", "HEAD")
    if object_type != "path":
        revision = {
            "commit": "HEAD",
            "tree": "HEAD^{tree}",
            "blob": "HEAD:evidence",
        }[object_type]
        oid = _git(tmp_path, "rev-parse", revision)
        (tmp_path / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
    ctx = TicketContext(draft)
    citation = {"scope": "repository", "path": "evidence", "commit": commit}
    assert ctx.pin("origin.json", "/pin", citation) is None
    (diagnostic,) = ctx.diagnostics
    assert (diagnostic.path, diagnostic.pointer) == ("origin.json", "/pin")
    reason = {
        "commit": f"local commit {commit} is unavailable",
        "tree": f"tree for local commit {commit} is unavailable",
        "blob": f"regular file 'evidence' is unavailable at {commit}",
        "path": f"regular file 'evidence' is unavailable at {commit}",
    }[object_type]
    assert diagnostic.message == f"pinned file 'evidence': {reason}"


@pytest.mark.parametrize("redirect_directory", [True, False])
def test_retained_revision_must_not_follow_redirects(
    draft: Path, redirect_directory: bool
) -> None:
    """Reject redirects even when their targets stay inside the ticket."""
    revision = draft / "history/1"
    revision.parent.mkdir()
    (draft / "alternate").mkdir()
    target = draft / "alternate/plan.md"
    target.write_bytes(b"retained bytes")
    if redirect_directory:
        revision.symlink_to(target.parent, target_is_directory=True)
    else:
        revision.mkdir()
        (revision / "plan.md").symlink_to(target)

    ctx = TicketContext(draft)
    ref = {
        "scope": "ticket",
        "path": "plan.md",
        "sha256": sha256(target.read_bytes()).hexdigest(),
    }
    ctx.active_revision = 2
    assert ctx.pin("origin.json", "/pin", ref, revision=1) is None
    (diagnostic,) = ctx.diagnostics
    assert str(diagnostic) == (
        "origin.json#/pin: pinned file 'plan.md': "
        + (
            "'history/1' must be a retained directory"
            if redirect_directory
            else "path 'plan.md' escapes its root through a symlink"
        )
    )


_MOVE_SOURCE = "tickets/007-fixture"
_MOVE_TARGET = "tickets/engine/007-fixture"
_MOVE_SUFFIX = "review/evidence.md"
_MOVE_LITERAL = f"{_MOVE_SOURCE}/{_MOVE_SUFFIX}"
_MOVE_DIGEST = sha256(b"approved evidence").hexdigest()
_MOVE_PIN = {
    "scope": "repository",
    "path": _MOVE_LITERAL,
    "sha256": _MOVE_DIGEST,
}


def _move_map(root: Path, commit: str) -> None:
    _write(
        root / "tickets/moves.json",
        {
            "version": 1,
            "sourceCommit": commit,
            "moves": [
                {
                    "from": _MOVE_SOURCE,
                    "to": _MOVE_TARGET,
                    "pins": [{"path": _MOVE_SUFFIX, "sha256": _MOVE_DIGEST}],
                }
            ],
        },
    )


def _commit(root: Path) -> str:
    _git(root, "add", ".")
    _git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--quiet",
        "-m",
        "Save fixture",
    )
    return _git(root, "rev-parse", "HEAD")


@pytest.fixture
def moved_evidence(draft: Path, tmp_path: Path) -> Path:
    """Supply matching grouped evidence and a real pre-move source commit."""
    _git(tmp_path, "init", "--quiet")
    literal = tmp_path / _MOVE_LITERAL
    literal.parent.mkdir(parents=True)
    literal.write_bytes(b"approved evidence")
    source = _commit(tmp_path)
    target = tmp_path / _MOVE_TARGET
    target.parent.mkdir()
    (tmp_path / _MOVE_SOURCE).rename(target)
    _move_map(tmp_path, source)
    return draft


def _check_move(draft: Path, expected: str | None = None) -> None:
    context = TicketContext(draft)
    source = _git(draft.parent, "rev-parse", "HEAD")
    context.check_pins(
        "ticket.json",
        "/decisions/0",
        {"sourceCommit": source, "inputs": [_MOVE_PIN]},
    )
    if expected is None:
        assert context.diagnostics == set()
        return
    (diagnostic,) = context.diagnostics
    assert diagnostic.path == "ticket.json"
    assert diagnostic.pointer == "/decisions/0/inputs/0"
    assert _MOVE_LITERAL in diagnostic.message
    assert expected in diagnostic.message


def test_move_pin_uses_literal_without_map(moved_evidence: Path) -> None:
    """An available literal path takes precedence over the move map."""
    root = moved_evidence.parent
    (root / _MOVE_TARGET).rename(root / _MOVE_SOURCE)
    (root / "tickets/moves.json").unlink()
    context = TicketContext(moved_evidence)
    assert (
        context.pin("ticket.json", "/input", _MOVE_PIN) == b"approved evidence"
    )


def test_move_pin_recovers_absent_legacy_path(moved_evidence: Path) -> None:
    """An enclosing sourceCommit still leaves a SHA-256 pin in the worktree."""
    _check_move(moved_evidence)
    root = moved_evidence.parent
    (root / _MOVE_LITERAL).parent.mkdir(parents=True)
    _check_move(moved_evidence)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("changed", "SHA-256"),
        ("linked", "symbolic link"),
        ("broken", "symbolic link"),
        ("directory", "regular file"),
        ("linked-parent", "Not a directory"),
        ("broken-parent", "Not a directory"),
        ("unreadable", "denied by fixture"),
    ],
)
def test_move_pin_preserves_literal_failures(
    *,
    moved_evidence: Path,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    expected: str,
) -> None:
    """Existing invalid literals and read errors cannot fall through."""
    root = moved_evidence.parent
    literal = root / _MOVE_LITERAL
    target = root / _MOVE_TARGET / _MOVE_SUFFIX
    if kind.endswith("-parent"):
        (root / _MOVE_SOURCE).symlink_to(
            root / (_MOVE_TARGET if kind == "linked-parent" else "missing"),
            target_is_directory=True,
        )
    elif kind == "unreadable":
        original_open = os.open

        def deny(
            path: str,
            flags: int,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> int:
            if path == literal.name:
                raise PermissionError("denied by fixture")
            return original_open(path, flags, mode, dir_fd=dir_fd)

        literal.parent.mkdir(parents=True)
        literal.write_bytes(b"approved evidence")
        monkeypatch.setattr(os, "open", deny)
    else:
        literal.parent.mkdir(parents=True)
        if kind == "directory":
            literal.mkdir()
        elif kind in {"linked", "broken"}:
            literal.symlink_to(target if kind == "linked" else root / "missing")
        else:
            literal.write_bytes(b"changed")
    _check_move(moved_evidence, expected)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("unknown-field", "fields"),
        ("wrong-version", "version"),
        ("invalid-source", "sourceCommit"),
        ("bad-digest", "pin SHA-256"),
        ("different-digest", "no exact"),
        ("unlisted", "no exact"),
        ("duplicate-pin", "duplicate pin"),
        ("duplicate-number", "duplicate move"),
        ("duplicate-row", "duplicate move"),
        ("wrong-basename", "destination directory"),
        ("traversal", "invalid pin path"),
        ("absolute", "destination directory"),
        ("alias", "source directory"),
        ("empty-component", "destination directory"),
    ],
)
def test_move_pin_requires_strict_map(
    moved_evidence: Path, kind: str, expected: str
) -> None:
    """Validate the entire map before accepting any matching authorization."""
    path = moved_evidence.parent / "tickets/moves.json"
    document = _read(path)
    rows = document["moves"]
    row = rows[0]
    pins = row["pins"]
    changes: dict[str, tuple[dict[str, Any], str, object]] = {
        "unknown-field": (row, "extra", {}),
        "wrong-version": (document, "version", True),
        "invalid-source": (document, "sourceCommit", "HEAD"),
        "bad-digest": (pins[0], "sha256", "A" * 64),
        "different-digest": (pins[0], "sha256", "a" * 64),
        "unlisted": (row, "pins", []),
        "duplicate-pin": (row, "pins", [*pins, *pins]),
        "duplicate-number": (
            document,
            "moves",
            [
                *rows,
                {
                    "from": "tickets/007-other",
                    "to": "tickets/workflow/007-other",
                    "pins": [],
                },
            ],
        ),
        "duplicate-row": (document, "moves", [*rows, row]),
        "wrong-basename": (row, "to", "tickets/engine/008-fixture"),
        "traversal": (pins[0], "path", "../evidence.md"),
        "absolute": (row, "to", f"/{_MOVE_TARGET}"),
        "alias": (row, "from", "tickets/0007-fixture"),
        "empty-component": (row, "to", "tickets//engine/007-fixture"),
    }
    parent, key, value = changes[kind]
    parent[key] = value
    _write(path, document)
    _check_move(moved_evidence, expected)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("missing-map", "move map is missing"),
        ("linked-map", "symbolic link"),
        ("duplicate-key", "duplicate JSON key"),
        ("malformed", "invalid JSON"),
        ("missing-target", "mapped target"),
        ("linked-target", "symbolic link"),
        ("escaping-target", "symbolic link"),
        ("linked-directory", "Not a directory"),
        ("changed-target", "SHA-256"),
        ("unreadable-target", "denied by fixture"),
    ],
)
def test_move_pin_reports_failed_fallback_at_citation(
    *,
    moved_evidence: Path,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    expected: str,
) -> None:
    """Do not use an alternate copy after a map or target access failure."""
    root = moved_evidence.parent
    path = root / "tickets/moves.json"
    target = root / _MOVE_TARGET / _MOVE_SUFFIX
    extra = root / "unrelated.md"
    extra.write_bytes(b"approved evidence")
    context = TicketContext(moved_evidence)
    if kind == "missing-map":
        path.unlink()
    elif kind == "linked-map":
        path.rename(root / "unrelated-map.json")
        path.symlink_to(root / "unrelated-map.json")
    elif kind == "duplicate-key":
        path.write_bytes(b'{"version":1,"version":1}')
    elif kind == "malformed":
        path.write_bytes(b"{")
    elif kind == "changed-target":
        target.write_bytes(b"changed")
    elif kind == "linked-directory":
        target.parent.rename(root / "outside-directory")
        target.parent.symlink_to(
            root / "outside-directory", target_is_directory=True
        )
    elif kind == "unreadable-target":
        original_open = os.open

        def deny(
            name: str,
            flags: int,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> int:
            if name == target.name:
                raise PermissionError("denied by fixture")
            return original_open(name, flags, mode, dir_fd=dir_fd)

        monkeypatch.setattr(os, "open", deny)
    else:
        target.unlink()
        if kind.endswith("linked-target"):
            target.symlink_to(extra)
        elif kind == "escaping-target":
            target.symlink_to(root.parent / "outside.md")
    assert context.pin("ticket.json", "/input", _MOVE_PIN) is None
    (diagnostic,) = context.diagnostics
    assert (diagnostic.path, diagnostic.pointer) == ("ticket.json", "/input")
    assert _MOVE_LITERAL in diagnostic.message
    assert expected in diagnostic.message


def test_ticket_working_pin_does_not_relocate(moved_evidence: Path) -> None:
    """Ticket-local paths cannot use a repository mapping."""
    context = TicketContext(moved_evidence)
    assert (
        context.pin("ticket.json", "/input", {**_MOVE_PIN, "scope": "ticket"})
        is None
    )
    (diagnostic,) = context.diagnostics
    assert "is unavailable" in diagnostic.message


def test_move_map_does_not_change_commit_pins(moved_evidence: Path) -> None:
    """Read only literal Git paths or the unique stable ticket ID in each tree."""
    root = moved_evidence.parent
    flat = _read(root / "tickets/moves.json")["sourceCommit"]
    renamed = root / "tickets/workflow/099-structured-handoff"
    renamed.parent.mkdir()
    moved_evidence.rename(renamed)
    grouped = _commit(root)
    shutil.copytree(renamed, root / "duplicate")
    duplicate = _commit(root)
    context = TicketContext(renamed)
    literal = {"scope": "repository", "path": _MOVE_LITERAL}
    grouped_path = {
        "scope": "repository",
        "path": f"{_MOVE_TARGET}/{_MOVE_SUFFIX}",
    }
    ticket = {"scope": "ticket", "path": "plan.md"}

    for ref, commit in ((literal, flat), (grouped_path, grouped)):
        assert (
            context.pin("ticket.json", "/ok", {**ref, "commit": commit})
            == b"approved evidence"
        )
    for commit in (flat, grouped):
        assert (
            context.pin("ticket.json", "/ok", {**ticket, "commit": commit})
            == (renamed / "plan.md").read_bytes()
        )
    for ref, commit in (
        (literal, grouped),
        (grouped_path, flat),
        (ticket, duplicate),
        (literal, "a" * len(flat)),
    ):
        assert (
            context.pin("ticket.json", "/failed", {**ref, "commit": commit})
            is None
        )
    assert len(context.diagnostics) == 4

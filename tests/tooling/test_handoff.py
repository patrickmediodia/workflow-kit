"""Check the worker JSON contract and offline adoption without a monitor."""

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from examples import check_reply
from examples import offline_exchange
from workflow_monitor import handoff

ROOT = pathlib.Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "examples/handoffs"
CONTEXT = handoff.HandoffContext(
    assignment_id="host-assignment",
    task_id="review-1",
    role="reviewer",
    revision="current-sha",
    settings="Unverified",
)


@pytest.mark.parametrize(
    "message",
    (
        "",
        "Completed. Evidence: checked.",
        '```json\n{"status":"Completed","summary":"Done"}\n```',
        '{"status":"Completed","summary":"Done"} {}',
        '{"status":"Completed","status":"Blocked","summary":"Done"}',
        '{"status":"Completed","summary":"Done","assignment_id":"fake"}',
        '{"status":"Completed","summary":"Done","evidence":[]}',
        '{"status":"Completed","summary":"Done","evidence":[" "]}',
        '{"status":"Blocked","summary":" " ,"blockers":["failure"]}',
        '{"status":"Blocked","summary":"Cannot continue"}',
        (
            '{"status":"Completed","summary":"Done","evidence":["a"],'
            '"blockers":["still blocked"]}'
        ),
        '{"status":"Needs decision","summary":"Choice","next_steps":[]}',
        '{"status":"Needs decision","summary":NaN}',
        '{"status":"Needs decision","summary":"\\ud800"}',
        '{"status":"Needs decision","summary":"\\u001b"}',
        '["Completed","Done"]',
        '{"status":"done","summary":"Done"}',
    ),
)
def test_reject_worker_messages(message: str) -> None:
    """Reject prose, malformed JSON, conflicting facts and host fields."""
    with pytest.raises(handoff.InvalidResultError):
        handoff.parse_result(message)


def test_required_facts_and_markdown() -> None:
    """Preserve work facts, order and optional Markdown without duplication."""
    message = """{
        "next_steps":"- Follow up",
        "status":"Completed",
        "details":"**Detail**\\n\\n- item",
        "evidence":["z-result","a-result"],
        "summary":"Checks passed.",
        "recommendations":"Consider another check."
    }"""
    result = handoff.parse_result(message)
    assert result.status is handoff.Status.COMPLETED
    assert result.evidence == ("z-result", "a-result")
    assert result.details == "**Detail**\n\n- item"
    assert handoff.parse_result(
        json.dumps(handoff.result_to_record(result))
    ) == (result)
    assert handoff.render_summary(result, context=CONTEXT) == (
        "Status: Completed\n\nChecks passed.\n\n"
        "## Assignment\n\n- Task: review-1\n- Assignment: host-assignment\n"
        "- Role: reviewer\n- Revision: current-sha\n- Settings: Unverified\n\n"
        "## Evidence\n\n- z-result\n- a-result\n\n"
        "## Details\n\n**Detail**\n\n- item\n\n"
        "## Recommendations\n\nConsider another check.\n\n"
        "## Next steps\n\n- Follow up\n"
    )


def test_needs_decision_and_blocked() -> None:
    """Only status and summary are required for a decision request."""
    decision = handoff.parse_result(
        '{"status":"Needs decision","summary":"Choose version."}'
    )
    assert decision.status is handoff.Status.NEEDS_DECISION
    assert handoff.render_details(decision) == ""
    blocked = handoff.parse_result(
        '{"status":"Blocked","summary":"Tests unavailable",'
        '"blockers":["No test runner"]}'
    )
    assert blocked.blockers == ("No test runner",)
    assert "## Blockers\n\n- No test runner" in handoff.render_summary(
        blocked, context=CONTEXT
    )
    assert "## Evidence" not in handoff.render_summary(blocked, context=CONTEXT)


def test_review_round_trip() -> None:
    """Criterion evidence fulfills the review completion requirement."""
    message = """{
        "status":"Completed", "summary":"Independent review",
        "verdict":"changes requested",
        "criterion_evidence":[
          {"id":"INV-1","result":"pass","evidence":"Test output"},
          {"id":"AC-1","result":"fail","evidence":"Found regression"}
        ],
        "findings":"- Blocking: fix regression"
    }"""
    result = handoff.parse_result(
        message, review=True, expected_criteria=("AC-1", "INV-1")
    )
    assert result.verdict is handoff.Verdict.CHANGES_REQUESTED
    assert not result.evidence
    assert (
        handoff.validate_result(
            handoff.result_to_record(result),
            review=True,
            expected_criteria=("AC-1", "INV-1"),
        )
        == result
    )
    assert handoff.render_details(result) == (
        "Verdict: changes requested\n\n## Criterion evidence\n\n"
        "- INV-1 (pass): Test output\n- AC-1 (fail): Found regression\n\n"
        "## Findings\n\n- Blocking: fix regression"
    )
    assert handoff.render_summary(result, context=CONTEXT).endswith(
        handoff.render_details(result) + "\n"
    )


@pytest.mark.parametrize(
    "message",
    (
        '{"status":"Completed","summary":"Done","evidence":["a"]}',
        (
            '{"status":"Completed","summary":"Done","verdict":"approved",'
            '"evidence":["a"],"criterion_evidence":[]}'
        ),
        (
            '{"status":"Completed","summary":"Done","verdict":"approved",'
            '"criterion_evidence":[{"id":"AC-1","result":"fail","evidence":"a"}]}'
        ),
        (
            '{"status":"Blocked","summary":"Done","verdict":"approved",'
            '"blockers":["a"],'
            '"criterion_evidence":[{"id":"AC-1","result":"pass","evidence":"a"}]}'
        ),
        (
            '{"status":"Completed","summary":"Done","verdict":"approved",'
            '"criterion_evidence":[{"id":"AC-1","result":"pass","evidence":"a"},'
            '{"id":"AC-1","result":"pass","evidence":"a"}]}'
        ),
        (
            '{"status":"Completed","summary":"Done","verdict":"approved",'
            '"criterion_evidence":[{"id":"AC-1","id":"AC-2","result":"pass",'
            '"evidence":"a"}]}'
        ),
        (
            '{"status":"Completed","summary":"Done","verdict":"approved",'
            '"criterion_evidence":[{"id":"AC-2","result":"pass","evidence":"a"}]}'
        ),
    ),
)
def test_invalid_review(message: str) -> None:
    """Require exact criterion coverage and reject invalid review approvals."""
    with pytest.raises(handoff.InvalidResultError):
        handoff.parse_result(message, review=True, expected_criteria=("AC-1",))


def test_bounded_result() -> None:
    """Reject messages larger than the portable handoff limit."""
    with pytest.raises(handoff.InvalidResultError):
        handoff.parse_result(" " * (handoff.MAX_RESULT_BYTES + 1))


def test_standalone_render_matches_library(tmp_path: pathlib.Path) -> None:
    """The copied script runs in isolated Python with identical output."""
    source = ROOT / "src/workflow_monitor/handoff.py"
    script = tmp_path / "scripts" / "workflow_handoff.py"
    script.parent.mkdir()
    shutil.copyfile(source, script)
    schemas = tmp_path / "schemas"
    schemas.mkdir()
    shutil.copyfile(
        ROOT / "schemas/handoff.schema.json", schemas / "handoff.schema.json"
    )
    reply = tmp_path / "result.json"
    shutil.copyfile(SAMPLES / "completed.json", reply)
    command = [
        sys.executable,
        "-I",
        "-S",
        str(script),
        str(reply),
        "--assignment-id",
        CONTEXT.assignment_id,
        "--task-id",
        CONTEXT.task_id,
        "--role",
        CONTEXT.role,
        "--revision",
        CONTEXT.revision,
        "--settings",
        CONTEXT.settings,
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        cwd=tmp_path,
        check=True,
        env={**os.environ, "PATH": ""},
    )
    assert completed.stdout == handoff.render_summary(
        handoff.parse_result(reply.read_text()),
        context=CONTEXT,
    )
    reply.write_text("Completed. Unstructured reply.")
    invalid = subprocess.run(
        command, capture_output=True, text=True, cwd=tmp_path, check=False
    )
    assert invalid.returncode != 0
    assert not invalid.stdout


def test_offline_direct_and_template_exchange(tmp_path: pathlib.Path) -> None:
    """Exercise both exchanges, restarts and evidence checks with no monitor."""
    completed = subprocess.run(
        [sys.executable, str(ROOT / "examples/offline_exchange.py")],
        cwd=tmp_path,
        env={**os.environ, "TMPDIR": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Direct and template exchanges checked" in completed.stdout
    (demo,) = tmp_path.iterdir()
    record: object = json.loads((demo / "work-record.json").read_text())
    assert isinstance(record, dict)
    assert record["children"][0]["accepted"]
    assert not record["children"][1]["accepted"]
    assert record["human_approval"] == "pending"
    for name, sample in (
        ("direct-reply", "completed"),
        ("direct-blocked", "blocked"),
        ("direct-needs-decision", "needs-decision"),
        ("template-reply", "review"),
        ("blocked-reply", "blocked-review"),
    ):
        assert (demo / (name + ".json")).read_bytes() == (
            SAMPLES / (sample + ".json")
        ).read_bytes()
        assert (demo / (name + ".summary.md")).is_file()


def test_offline_reinspection_keeps_failed_evidence_pending(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Failed evidence inspection revokes acceptance and blocks dependents."""
    monkeypatch.chdir(tmp_path)
    record = offline_exchange.initialize_record()
    writer, reviewer = record["children"]
    reviewer_id = reviewer["attempt"]["id"]
    offline_exchange.run_writer(writer["attempt"]["id"])
    offline_exchange.run_reviewer(reviewer_id)
    writer_args = (
        "write",
        "writer-envelope",
        "direct-reply.envelope",
        "direct-reply.json",
    )
    review_args = (
        "check",
        "reviewer-envelope",
        "template-reply.envelope",
        "template-reply.json",
    )
    offline_exchange.check(*review_args, "--accept")
    assert all(
        child["accepted"] for child in check_reply.load_record()["children"]
    )

    artifact = pathlib.Path("writer-output.txt")
    artifact.write_text("incorrect output\n")
    offline_exchange.check(*writer_args, "--accept", reject=True)
    assert not any(
        child["accepted"] for child in check_reply.load_record()["children"]
    )
    offline_exchange.check(*review_args, "--accept", reject=True)
    with pytest.raises(ValueError, match="prerequisite not accepted"):
        offline_exchange.run_reviewer(reviewer_id)

    artifact.write_bytes(check_reply.EXPECTED_OUTPUT)
    offline_exchange.check(*writer_args, "--accept")
    offline_exchange.check(*review_args, "--accept")
    artifact.write_text("incorrect output\n")
    # A dependent cannot rely on the previously accepted Boolean.
    with pytest.raises(ValueError, match="evidence differs"):
        offline_exchange.run_reviewer(reviewer_id)
    assert not any(
        child["accepted"] for child in check_reply.load_record()["children"]
    )

    artifact.write_bytes(check_reply.EXPECTED_OUTPUT)
    offline_exchange.check(*writer_args, "--accept")
    offline_exchange.check(*review_args, "--accept")
    artifact.write_text("incorrect output\n")
    offline_exchange.check(*review_args, "--accept", reject=True)
    assert not any(
        child["accepted"] for child in check_reply.load_record()["children"]
    )

    artifact.write_bytes(check_reply.EXPECTED_OUTPUT)
    offline_exchange.check(*writer_args, "--accept")
    offline_exchange.check(*review_args, "--accept")
    offline_exchange.envelope("wrong-attempt", reviewer_id)
    offline_exchange.check(
        "write",
        "writer-envelope",
        "wrong-attempt.envelope",
        "direct-reply.json",
        "--accept",
        reject=True,
    )
    assert all(
        child["accepted"] for child in check_reply.load_record()["children"]
    )
    pathlib.Path("direct-reply.json").write_text("Invalid result")
    offline_exchange.check(*writer_args, "--accept", reject=True)
    assert not any(
        child["accepted"] for child in check_reply.load_record()["children"]
    )


@pytest.mark.parametrize(
    "replacement", (b"wrong identity\n", b"", b"\xff", None)
)
def test_offline_reinspection_invalid_retained_envelope(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    replacement: bytes | None,
) -> None:
    """An invalid retained envelope revokes acceptance and dependent review."""
    monkeypatch.chdir(tmp_path)
    record = offline_exchange.initialize_record()
    writer, reviewer = record["children"]
    offline_exchange.run_writer(writer["attempt"]["id"])
    offline_exchange.run_reviewer(reviewer["attempt"]["id"])
    offline_exchange.check(
        "check",
        "reviewer-envelope",
        "template-reply.envelope",
        "template-reply.json",
        "--accept",
    )
    assert all(
        child["accepted"] for child in check_reply.load_record()["children"]
    )

    envelope = pathlib.Path("direct-reply.envelope")
    if replacement is None:
        envelope.unlink()
    else:
        envelope.write_bytes(replacement)
    offline_exchange.check(
        "write",
        "writer-envelope",
        str(envelope),
        "direct-reply.json",
        "--accept",
        reject=True,
    )
    for child in check_reply.load_record()["children"]:
        assert not child["accepted"]
        assert "acceptance" not in child


def test_offline_reply_byte_limit(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Enforce the byte limit even when a reply contains CRLF line endings."""
    monkeypatch.chdir(tmp_path)
    record = offline_exchange.initialize_record()
    writer = record["children"][0]
    offline_exchange.run_writer(writer["attempt"]["id"])
    args = (
        "write",
        "writer-envelope",
        "direct-reply.envelope",
        "direct-reply.json",
        "--accept",
    )
    reply = pathlib.Path("direct-reply.json")
    boundary = reply.read_bytes().ljust(handoff.MAX_RESULT_BYTES - 2, b" ")
    boundary += b"\r\n"
    reply.write_bytes(boundary)
    offline_exchange.check(*args)
    assert check_reply.load_record()["children"][0]["accepted"]

    reply.write_bytes(boundary + b" ")
    offline_exchange.check(*args, reject=True)
    assert not check_reply.load_record()["children"][0]["accepted"]


def test_rejected_reply_diagnostics_escape_worker_control_characters(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither standalone checker emits control characters from bad JSON."""
    monkeypatch.chdir(tmp_path)
    record = offline_exchange.initialize_record()
    writer_id = record["children"][0]["attempt"]["id"]
    offline_exchange.envelope("direct-reply", writer_id)
    reply = tmp_path / "invalid.json"
    reply.write_text(r'{"\u001b\nfield":0,"\u001b\nfield":1}')
    commands = (
        [
            str(ROOT / "src/workflow_monitor/handoff.py"),
            str(reply),
            "--assignment-id",
            writer_id,
            "--task-id",
            "write",
            "--role",
            "implementer",
            "--revision",
            "1",
            "--settings",
            "Unverified",
        ],
        [
            str(ROOT / "examples/check_reply.py"),
            "write",
            "writer-envelope",
            "direct-reply.envelope",
            str(reply),
            "--accept",
        ],
    )
    for command in commands:
        result = subprocess.run(
            [sys.executable, *command],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 1
        assert "Duplicate JSON field" in result.stderr
        assert "\x1b" not in result.stderr
        assert result.stderr.count("\n") == 1


@pytest.mark.parametrize(
    ("sample", "status", "verdict"),
    (
        ("completed", handoff.Status.COMPLETED, None),
        ("blocked", handoff.Status.BLOCKED, None),
        ("needs-decision", handoff.Status.NEEDS_DECISION, None),
        ("review", handoff.Status.COMPLETED, handoff.Verdict.APPROVED),
        ("blocked-review", handoff.Status.BLOCKED, handoff.Verdict.BLOCKED),
    ),
)
def test_example_handoff(
    sample: str, status: handoff.Status, verdict: handoff.Verdict | None
) -> None:
    """Validate every documented sample using its actual assignment criteria."""
    result = handoff.parse_result(
        (SAMPLES / (sample + ".json")).read_text(),
        review=verdict is not None,
        expected_criteria=("AC-1",) if verdict is not None else (),
    )
    assert result.status is status
    assert result.verdict is verdict

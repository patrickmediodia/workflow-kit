"""Run the direct and template exchanges with scripted workers, offline."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "src"))

from examples import check_reply

SAMPLES = ROOT / "examples/handoffs"


def attempt(owner: str, channel: str, revision: int) -> check_reply.Attempt:
    """Generate the durable identity before dispatch."""
    return {
        "id": str(uuid.uuid4()),
        "revision": revision,
        "owner": owner,
        "channel": channel,
        "settings": "Unverified",
    }


def initialize_record() -> check_reply.WorkRecord:
    """Define the parent outcome and two dependent assignments."""
    record: check_reply.WorkRecord = {
        "run": "offline-demo",
        "parent": {
            "id": "example",
            "title": "Working greeting",
            "outcome": "Readers can reproduce a greeting",
            "criteria": ["AC-1: example prints hello"],
        },
        "children": [
            {
                "id": "write",
                "title": "Write example",
                "objective": "Create a command printing hello",
                "role": "implementer",
                "criteria": [],
                "inputs": ["AC-1"],
                "dependencies": [],
                "constraints": ["Edit greeting.sh only"],
                "expected_evidence": ["greeting.sh and command output"],
                "attempt": attempt("writer", "writer-envelope", 1),
                "accepted": False,
            },
            {
                "id": "check",
                "title": "Verify example",
                "objective": "Independently check AC-1",
                "role": "reviewer",
                "criteria": ["AC-1"],
                "inputs": ["AC-1", "greeting.sh"],
                "dependencies": ["write"],
                "constraints": ["Read-only independent assessment"],
                "expected_evidence": ["Observed output and verdict on AC-1"],
                "attempt": attempt("reviewer", "reviewer-envelope", 1),
                "accepted": False,
            },
        ],
        "retired": [],
        "human_approval": "pending",
    }
    check_reply.save_record(record)
    return record


def envelope(name: str, identity: str) -> None:
    """Write a detached exchange's manually correlated identity."""
    pathlib.Path(f"{name}.envelope").write_text(identity + "\n")


def reply(name: str, sample: str) -> None:
    """Retain the worker's original raw reply unchanged."""
    shutil.copyfile(SAMPLES / f"{sample}.json", f"{name}.json")


def check(*args: str, reject: bool = False) -> None:
    """Run a fresh host process and assert the expected acceptance result."""
    completed = subprocess.run(
        [sys.executable, str(ROOT / "examples/check_reply.py"), *args],
        check=False,
    )
    if reject:
        if completed.returncode != 1:
            raise RuntimeError(f"Expected rejection: {args}")
    else:
        completed.check_returncode()


def remove_field(source: str, output: str, field: str) -> None:
    """Derive an invalid reply from an otherwise valid result."""
    data = json.loads(pathlib.Path(source).read_text())
    del data[field]
    pathlib.Path(output).write_text(json.dumps(data) + "\n")


def run_writer(identity: str) -> None:
    """Dispatch directly, show two alternate results, then complete the work."""
    pathlib.Path("direct-dispatch.md").write_text(
        "Follow docs/workflow/implementation.md and the required reading "
        "in docs/workflow.md. Create greeting.sh so that bash greeting.sh "
        "prints hello followed by a newline. Change only that script and "
        "capture command output in writer-output.txt. Return one raw JSON "
        "result under schemas/handoff.schema.json (see "
        "examples/handoffs/completed.json).\n"
    )
    envelope("direct-dispatch", identity)
    envelope("direct-reply", identity)
    args = ("write", "writer-envelope", "direct-reply.envelope")

    # Illustrate valid alternative final replies without accepting either.
    for sample in ("blocked", "needs-decision"):
        name = f"direct-{sample}"
        reply(name, sample)
        check(*args, f"{name}.json")
        check(*args, f"{name}.json", "--accept", reject=True)

    pathlib.Path("greeting.sh").write_text('printf "hello\\n"\n')
    with pathlib.Path("writer-output.txt").open("wb") as output:
        subprocess.run(["bash", "greeting.sh"], stdout=output, check=True)
    reply("direct-reply", "completed")
    check(*args, "direct-reply.json")
    wrong = (
        pathlib.Path("direct-reply.json")
        .read_text()
        .replace("writer-output.txt", "wrong.txt")
    )
    pathlib.Path("wrong-evidence.json").write_text(wrong)
    check(*args, "wrong-evidence.json", "--accept", reject=True)
    check(*args, "direct-reply.json", "--accept")


def run_reviewer(identity: str) -> None:
    """Dispatch independently after the writer's acceptance is recorded."""
    record = check_reply.load_record()
    check_reply.recheck_dependencies(record, record["children"][1])
    pathlib.Path("template-dispatch.md").write_text(
        "# Dispatch\n\n"
        "## Objective\n\nIndependently review the greeting example. Follow "
        "docs/workflow/review.md and the required reading in "
        "docs/workflow.md.\n\n"
        "## Inputs\n\ngreeting.sh, AC-1 (example prints hello).\n\n"
        "## Scope and constraints\n\nRead-only independent assessment.\n\n"
        "## Criteria and expected evidence\n\n"
        "Run bash greeting.sh, save stdout in reviewer-output.txt and "
        "compare with hello followed by a newline. Return one raw JSON "
        "result under schemas/handoff.schema.json with verdict and "
        "criterion evidence for AC-1 (see examples/handoffs/review.json).\n"
    )
    envelope("template-dispatch", identity)
    with pathlib.Path("reviewer-output.txt").open("wb") as output:
        subprocess.run(["bash", "greeting.sh"], stdout=output, check=True)
    assert pathlib.Path("reviewer-output.txt").read_bytes() == (
        check_reply.EXPECTED_OUTPUT
    )
    reply("template-reply", "review")
    envelope("template-reply", identity)


def reject_invalid_replies(write_id: str) -> None:
    """Reject invalid identity, missing required facts and malformed JSON."""
    envelope("misbound", write_id)
    envelope("unknown", str(uuid.uuid4()))
    envelope("missing", "")
    for name in ("misbound", "unknown", "missing"):
        check(
            "check",
            "reviewer-envelope",
            f"{name}.envelope",
            "template-reply.json",
            reject=True,
        )
    check(
        "check",
        "writer-envelope",
        "template-reply.envelope",
        "template-reply.json",
        reject=True,
    )
    args = ("check", "reviewer-envelope", "template-reply.envelope")
    for field in ("summary", "verdict", "criterion_evidence"):
        name = f"missing-{field}.json"
        remove_field("template-reply.json", name, field)
        check(*args, name, reject=True)

    pathlib.Path("prose.md").write_text("Completed. Claimed evidence.\n")
    pathlib.Path("duplicate.json").write_text(
        '{"status":"Completed","status":"Blocked","summary":"Conflict"}\n'
    )
    remove_field("direct-reply.json", "no-evidence.json", "evidence")
    for name in ("prose.md", "duplicate.json", "no-evidence.json"):
        check(
            "write",
            "writer-envelope",
            "direct-reply.envelope",
            name,
            reject=True,
        )


def retry_review() -> None:
    """Retire the accepted attempt and demonstrate a blocked reassignment."""
    record = check_reply.load_record()
    child = record["children"][1]
    record["retired"].append(child["attempt"]["id"])
    child["attempt"] = attempt("reviewer-2", "retry-envelope", 2)
    check_reply.mark_pending(record, child)
    check(
        "check",
        "reviewer-envelope",
        "template-reply.envelope",
        "template-reply.json",
        reject=True,
    )
    envelope("retry-reply", child["attempt"]["id"])
    workspace = pathlib.Path("retry-workspace")
    workspace.mkdir()
    with (
        pathlib.Path("retry-output.txt").open("wb") as output,
        pathlib.Path("retry-error.txt").open("wb") as errors,
    ):
        completed = subprocess.run(
            ["bash", "greeting.sh"],
            cwd=workspace,
            stdout=output,
            stderr=errors,
            check=False,
        )
    assert completed.returncode != 0
    reply("blocked-reply", "blocked-review")
    args = ("check", "retry-envelope", "retry-reply.envelope")
    check(*args, "blocked-reply.json")
    check(*args, "blocked-reply.json", "--accept", reject=True)
    remove_field("blocked-reply.json", "missing-blocker.json", "blockers")
    check(*args, "missing-blocker.json", reject=True)


def main() -> None:
    """Exercise the exchanges in a retained private temporary directory."""
    os.umask(0o077)
    demo = tempfile.mkdtemp(prefix="workflow-kit-exchange-")
    os.chdir(demo)
    shutil.copyfile(ROOT / "AGENTS.md", "AGENTS.md")
    pathlib.Path("docs").mkdir()
    shutil.copyfile(ROOT / "docs/workflow.md", "docs/workflow.md")
    shutil.copytree(ROOT / "docs/workflow", "docs/workflow")
    schema = pathlib.Path("schemas/handoff.schema.json")
    schema.parent.mkdir()
    shutil.copyfile(ROOT / schema, schema)
    shutil.copytree(SAMPLES, pathlib.Path("examples/handoffs"))
    record = initialize_record()
    writer, reviewer = record["children"]
    run_writer(writer["attempt"]["id"])
    run_reviewer(reviewer["attempt"]["id"])
    reject_invalid_replies(writer["attempt"]["id"])
    args = ("check", "reviewer-envelope", "template-reply.envelope")
    check(*args, "template-reply.json")
    check(*args, "template-reply.json", "--accept")
    retry_review()
    print(
        "\nDirect and template exchanges checked; recheck and approval pending."
    )
    print(f"Inspect retained example artifacts in {demo}")


if __name__ == "__main__":
    main()

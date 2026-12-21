"""Correlate and validate an example reply in a fresh host process."""

import argparse
import json
import pathlib
import subprocess
import sys
from typing import TypedDict, cast

if not __package__:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from workflow_monitor import handoff

RECORD_PATH = pathlib.Path("work-record.json")
EXPECTED_OUTPUT = b"hello\n"


class Attempt(TypedDict):
    """Host-owned binding for the current worker assignment."""

    id: str
    revision: int
    owner: str
    channel: str
    settings: str


class Child(TypedDict):
    """Assignment definition and acceptance state."""

    id: str
    title: str
    objective: str
    role: str
    criteria: list[str]
    inputs: list[str]
    dependencies: list[str]
    constraints: list[str]
    expected_evidence: list[str]
    attempt: Attempt
    accepted: bool


class Parent(TypedDict):
    """Agreed parent outcome."""

    id: str
    title: str
    outcome: str
    criteria: list[str]


class WorkRecord(TypedDict):
    """Durable state for the illustrative serial host."""

    run: str
    parent: Parent
    children: list[Child]
    retired: list[str]
    human_approval: str


def load_record() -> WorkRecord:
    """Reload the work record written by this example's trusted host."""
    return cast(WorkRecord, json.loads(RECORD_PATH.read_text()))


def save_record(record: WorkRecord) -> None:
    """Save the example association before dispatch or after acceptance."""
    RECORD_PATH.write_text(json.dumps(record, indent=2) + "\n")


def inspect_evidence(result: handoff.WorkerResult, task: str) -> None:
    """Independently verify completion evidence before accepting this task."""
    if result.status is not handoff.Status.COMPLETED:
        raise ValueError("Acceptance pending: work is incomplete")
    if task == "write":
        if set(result.evidence) != {"greeting.sh", "writer-output.txt"}:
            raise ValueError("Acceptance pending: mismatched evidence")
        artifact = pathlib.Path("writer-output.txt")
    else:
        if (
            result.verdict is not handoff.Verdict.APPROVED
            or result.criterion_evidence[0].evidence != "reviewer-output.txt"
        ):
            raise ValueError("Acceptance pending: mismatched review evidence")
        artifact = pathlib.Path("reviewer-output.txt")
    observed = subprocess.run(
        ["bash", "greeting.sh"], capture_output=True, check=True
    ).stdout
    pathlib.Path("host-output.txt").write_bytes(observed)
    if observed != EXPECTED_OUTPUT or artifact.read_bytes() != observed:
        raise ValueError("Acceptance pending: evidence differs from output")


def check_reply(
    *,
    task: str,
    sender: str,
    envelope: pathlib.Path,
    message: pathlib.Path,
    accept: bool,
) -> None:
    """Validate correlation and work facts using the durable assignment."""
    record = load_record()
    child = next(item for item in record["children"] if item["id"] == task)
    attempt = child["attempt"]
    identity = envelope.read_text().strip()
    if (
        identity != attempt["id"]
        or identity in record["retired"]
        or sender != attempt["channel"]
    ):
        raise ValueError(
            "Rejected: missing, unknown, misbound or retired attempt"
        )
    result = handoff.parse_result(
        message.read_text(),
        review=child["role"] == "reviewer",
        expected_criteria=tuple(child["criteria"]),
    )
    summary = handoff.render_summary(
        result,
        context=handoff.HandoffContext(
            assignment_id=attempt["id"],
            task_id=task,
            role=child["role"],
            revision=str(attempt["revision"]),
            settings=attempt["settings"],
            parent_id=record["parent"]["id"],
            run_id=record["run"],
            owner=attempt["owner"],
        ),
    )
    message.with_suffix(".summary.md").write_text(summary)
    print(summary, end="")
    if accept:
        inspect_evidence(result, task)
        child["accepted"] = True
        save_record(record)


def main() -> int:
    """Check a single manual envelope, raw reply and optional acceptance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("write", "check"))
    parser.add_argument("sender")
    parser.add_argument("envelope", type=pathlib.Path)
    parser.add_argument("message", type=pathlib.Path)
    parser.add_argument("--accept", action="store_true")
    args = parser.parse_args()
    try:
        check_reply(
            task=args.task,
            sender=args.sender,
            envelope=args.envelope,
            message=args.message,
            accept=args.accept,
        )
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Reply check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

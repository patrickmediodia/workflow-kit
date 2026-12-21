"""Reference host for the disposable two-task minimal reporting pilot.

Run only from the orchestrator. The actual agent host supplies session and
immutable event identities. This script never dispatches workers or accepts
work on their behalf.
"""

import argparse
from collections.abc import Callable, Iterator
import contextlib
import dataclasses
import datetime
import fcntl
import json
import os
import pathlib
import tempfile
from typing import cast
import uuid

from workflow_monitor import handoff
from workflow_monitor import host
from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import writer

RUN_ID = "greeting-pilot"
WORK_RECORD = "work-record.json"
TASKS = {
    "write": ("create", "Create greeting", "Write greeting", "implementer"),
    "review": ("inspect", "Inspect greeting", "Review greeting", "reviewer"),
}
CRITERION_ID = "AC-1"


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError("Expected JSON object")
    return cast(dict[str, object], value)


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonblank text")
    return value


def _references(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise TypeError("Expected an array of reference strings")
    return tuple(_text(item) for item in value)


def _read(path: pathlib.Path) -> dict[str, object]:
    return _object(storage.read_json(path, limit=storage.MAX_STATE_BYTES))


def _durable_save(path: pathlib.Path, value: dict[str, object]) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as output:
        temporary = pathlib.Path(output.name)
        try:
            json.dump(value, output, indent=2)
            output.flush()
            os.fsync(output.fileno())
            temporary.replace(path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            temporary.unlink(missing_ok=True)


@contextlib.contextmanager
def _locked(root: pathlib.Path) -> Iterator[None]:
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        metadata = os.fstat(directory)
        if metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
            raise PermissionError("Pilot directory must be private and owned")
        fcntl.flock(directory, fcntl.LOCK_EX)
        yield
    finally:
        os.close(directory)


def _attempt_data(record: dict[str, object], task: str) -> dict[str, object]:
    return _object(_object(record["tasks"])[task])


def _attempt(record: dict[str, object], task: str) -> host.AttemptRecord:
    return host.parse_record(_attempt_data(record, task)["reporting"])


def _init(root: pathlib.Path, record_path: pathlib.Path) -> None:
    if record_path.exists():
        raise ValueError("Pilot work record already exists")
    (root / "project").mkdir(mode=0o700)
    attempts = {}
    parents = []
    for task_id, (parent_id, parent_title, title, role) in TASKS.items():
        assignment_id = str(uuid.uuid4())
        assignment = state.Assignment(task_id, title, assignment_id, 1, role)
        parents.append(state.Parent(parent_id, parent_title, (assignment,)))
        # An undispatched task has a reserved assignment and no session yet.
        attempts[task_id] = {
            "assignment_id": assignment_id,
            "revision": 1,
            "role": role,
            "objective": title,
            "inputs": ["AC-1: greeting.txt contains hello followed by LF"],
            "dependencies": [] if task_id == "write" else ["write"],
            "constraints": [
                "Edit greeting.txt only"
                if task_id == "write"
                else "Read-only review"
            ],
            "expected_evidence": ["project/greeting.txt", "AC-1 result"],
            "settings": "Unverified",
            "reporting": None,
            "evidence_verified": False,
            "acceptance": "pending",
        }
    manifest = state.Manifest(RUN_ID, 1, tuple(parents))
    record: dict[str, object] = {
        "manifest": state.manifest_data(manifest),
        "criteria": ["AC-1: greeting.txt contains hello followed by LF"],
        "outcome": "Produce and independently inspect a working greeting",
        "tasks": attempts,
        "retired": [],
        "human_approval": "pending",
    }
    _durable_save(record_path, record)


def _publish_manifest(
    record: dict[str, object], store: storage.StateStore
) -> None:
    manifest = state.parse_manifest(record["manifest"])
    if (
        state.parse_manifest(writer.publish(store, manifest)) != manifest
        or store.read_manifest(manifest.run_id) != manifest
    ):
        raise ValueError("Manifest confirmation mismatch")


def _require_manifest(
    record: dict[str, object], store: storage.StateStore
) -> None:
    if store.read_manifest(RUN_ID) != state.parse_manifest(record["manifest"]):
        raise ValueError("Publish and confirm the current manifest first")


def _bind(record: dict[str, object], args: argparse.Namespace) -> None:
    task = _attempt_data(record, args.task)
    if task["reporting"] is not None:
        raise ValueError("Attempt is already bound")
    for task_id in TASKS:
        fields = _attempt_data(record, task_id)
        existing = fields["reporting"]
        if (
            existing is not None
            and host.parse_record(existing).binding.session_id == args.session
        ):
            raise ValueError("Session already bound to an assignment")
    for retired in cast(list[object], record["retired"]):
        existing = _object(retired)["reporting"]
        if (
            existing is not None
            and host.parse_record(existing).binding.session_id == args.session
        ):
            raise ValueError("Session belongs to a retired attempt")
    if (
        args.task == "review"
        and not _attempt_data(record, "write")["evidence_verified"]
    ):
        raise ValueError("Inspect writing evidence before binding the review")
    binding = host.Binding(
        _text(args.session),
        RUN_ID,
        TASKS[args.task][0],
        args.task,
        _text(task["assignment_id"]),
        cast(int, task["revision"]),
        role=_text(task["role"]),
        owner=_text(task["role"]),
        settings=_text(args.settings),
        review=args.task == "review",
        expected_criteria=(CRITERION_ID,) if args.task == "review" else (),
    )
    task["reporting"] = host.record_data(host.AttemptRecord(binding))
    task["settings"] = args.settings


def _save_attempt(
    record: dict[str, object],
    record_path: pathlib.Path,
    task: str,
    *,
    lose_confirmation: bool = False,
) -> Callable[[host.AttemptRecord], None]:
    def save(attempt: host.AttemptRecord) -> None:
        if lose_confirmation and attempt.pending is None:
            raise OSError("Pilot: host confirmation recording interrupted")
        fields = _attempt_data(record, task)
        fields["reporting"] = host.record_data(attempt)
        fields["evidence_verified"] = False
        _durable_save(record_path, record)

    return save


def _observation(
    args: argparse.Namespace,
) -> host.Observation | host.HandoffObservation:
    event = state.Event(args.event)
    observed_at = datetime.datetime.fromisoformat(args.observed_at)
    if event is state.Event.HANDOFF:
        # Read the original JSON reply verbatim. The host validates its
        # schema, derives the report and renders the readable summary.
        with args.message.open("rb") as source:
            raw = source.read(handoff.MAX_RESULT_BYTES + 1).decode("utf-8")
        return host.HandoffObservation(
            _text(args.session),
            _text(args.event_id),
            args.predecessor,
            observed_at,
            raw,
        )
    # Ordinary conversational and lifecycle messages may be normalized by
    # the host. A terminal result must use the result parser above.
    message = _read(args.message)
    allowed = {"summary", "evidence", "blockers", "details"}
    if message.keys() - allowed:
        raise ValueError("Unexpected lifecycle message fields")
    details = message.get("details", "")
    if not isinstance(details, str):
        raise TypeError("Details must be text")
    return host.Observation(
        _text(args.session),
        _text(args.event_id),
        args.predecessor,
        observed_at,
        event,
        _text(message.get("summary")),
        state.Progress.RUNNING if event is state.Event.PROGRESS else None,
        _references(message.get("evidence", [])),
        _references(message.get("blockers", [])),
        details,
    )


def _retry(record: dict[str, object], task_id: str) -> None:
    if (
        task_id == "write"
        and _attempt_data(record, "review")["reporting"] is not None
    ):
        raise ValueError("Reconcile dependent review before retrying writing")
    old_manifest = state.parse_manifest(record["manifest"])
    task = _attempt_data(record, task_id)
    # Resolve uncertain reporting before this operation.
    if (
        task["reporting"] is not None
        and _attempt(record, task_id).pending is not None
    ):
        raise ValueError("Reconcile the pending observation first")
    retired = cast(list[object], record["retired"])
    retired.append(dict(task))
    assignment_id = str(uuid.uuid4())
    revision = cast(int, task["revision"]) + 1
    parents = tuple(
        dataclasses.replace(
            parent,
            tasks=tuple(
                dataclasses.replace(
                    child, assignment_id=assignment_id, revision=revision
                )
                if child.task_id == task_id
                else child
                for child in parent.tasks
            ),
        )
        for parent in old_manifest.parents
    )
    record["manifest"] = state.manifest_data(
        dataclasses.replace(
            old_manifest, revision=old_manifest.revision + 1, parents=parents
        )
    )
    task.update(
        assignment_id=assignment_id,
        revision=revision,
        settings="Unverified",
        reporting=None,
        evidence_verified=False,
    )


def _inspect(
    root: pathlib.Path, report: state.Report, attempt: host.AttemptRecord
) -> bool:
    if (
        report.handoff is not state.Handoff.COMPLETED
        or attempt.saved is None
        or attempt.saved.raw_handoff is None
    ):
        return False
    binding = attempt.binding
    result = handoff.parse_result(
        attempt.saved.raw_handoff,
        review=binding.review,
        expected_criteria=binding.expected_criteria,
    )
    if binding.review:
        if result.verdict is not handoff.Verdict.APPROVED or not any(
            row.id == CRITERION_ID
            and row.result is handoff.CriterionResult.PASS
            for row in result.criterion_evidence
        ):
            return False
    elif "project/greeting.txt" not in result.evidence:
        return False
    path = root / "project" / "greeting.txt"
    return path.is_file() and path.read_bytes() == b"hello\n"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=pathlib.Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("publish-manifest")
    for action in ("bind", "event", "reconcile", "inspect", "retry"):
        command = sub.add_parser(action)
        command.add_argument("task", choices=TASKS)
        if action == "bind":
            command.add_argument("session")
            command.add_argument("--settings", default="Unverified")
        if action == "event":
            command.add_argument("session")
            command.add_argument("event", choices=tuple(state.Event))
            command.add_argument("event_id")
            command.add_argument("observed_at")
            command.add_argument("message", type=pathlib.Path)
            command.add_argument("--predecessor")
            command.add_argument("--lose-confirmation", action="store_true")
    return parser


def main() -> None:
    """Perform one host action, reloading the durable record on every call."""
    args = _parser().parse_args()
    root = args.root.absolute()
    record_path = root / WORK_RECORD
    store = storage.StateStore(root / "state")
    with _locked(root):
        if args.command == "init":
            _init(root, record_path)
            return
        record = _read(record_path)
        if args.command == "publish-manifest":
            _publish_manifest(record, store)
            return
        _require_manifest(record, store)
        if args.command != "reconcile":
            for task_id in TASKS:
                fields = _attempt_data(record, task_id)
                if (
                    fields["reporting"] is not None
                    and _attempt(record, task_id).pending is not None
                ):
                    raise ValueError(
                        "Reconcile the pending run observation first"
                    )
        if args.command == "bind":
            _bind(record, args)
            _durable_save(record_path, record)
        elif args.command == "retry":
            _retry(record, args.task)
            _durable_save(record_path, record)
            _publish_manifest(record, store)
        else:
            attempt = _attempt(record, args.task)
            save = _save_attempt(
                record,
                record_path,
                args.task,
                lose_confirmation=getattr(args, "lose_confirmation", False),
            )
            if args.command == "event":
                attempt = host.report_event(
                    store, attempt, _observation(args), save_record=save
                )
            elif args.command == "reconcile":
                attempt = host.reconcile(store, attempt, save_record=save)
            else:
                fields = _attempt_data(record, args.task)
                # A failed reinspection must invalidate a previous success.
                fields["evidence_verified"] = False
                _durable_save(record_path, record)
                host.verify_saved_handoff(
                    store,
                    attempt,
                    inspect_evidence=lambda report: _inspect(
                        root, report, attempt
                    ),
                )
                fields["evidence_verified"] = True
                _durable_save(record_path, record)
            print(json.dumps(host.record_data(attempt), indent=2))


if __name__ == "__main__":
    main()

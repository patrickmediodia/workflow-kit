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
import sys
import tempfile
import types
from typing import cast
import uuid

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import attempts as attempt_records
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

RUN_ID = "greeting-pilot"
WORK_RECORD = "work-record.json"
TASKS = {
    "write": ("create", "Create greeting", "Write greeting", "implementer"),
    "review": ("inspect", "Inspect greeting", "Review greeting", "reviewer"),
}
CRITERION_ID = "AC-1"
CRITERION = f"{CRITERION_ID}: greeting.txt contains hello followed by LF"
EVIDENCE_PATH = "project/greeting.txt"
EXPECTED_BYTES = b"hello\n"
MAX_REPLY_BYTES = models.MAX_REPORT_BYTES


@dataclasses.dataclass(frozen=True)
class _Pilot:
    """One pilot folder, its work record as read, and its state store."""

    root: pathlib.Path
    record: dict[str, object]
    store: storage.StateStore

    @property
    def record_path(self) -> pathlib.Path:
        return _record_path(self.root)


def _record_path(root: pathlib.Path) -> pathlib.Path:
    return root / WORK_RECORD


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


def _retired_attempts(record: dict[str, object]) -> list[object]:
    retired = record["retired"]
    if not isinstance(retired, list):
        raise TypeError("Expected an array of retired attempts")
    return retired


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
    for task_id, (_, _, title, role) in TASKS.items():
        assignment_id = str(uuid.uuid4())
        # An undispatched task has a reserved assignment and no session yet.
        attempts[task_id] = {
            "assignment_id": assignment_id,
            "revision": 1,
            "role": role,
            "objective": title,
            "inputs": [CRITERION],
            "dependencies": [] if task_id == "write" else ["write"],
            "constraints": [
                "Edit greeting.txt only"
                if task_id == "write"
                else "Read-only review"
            ],
            "expected_evidence": [EVIDENCE_PATH, f"{CRITERION_ID} result"],
            "settings": "Unverified",
            "reporting": None,
            "evidence_verified": False,
            "unresolved_observation": None,
            "acceptance": "pending",
        }
    record: dict[str, object] = {
        "criteria": [CRITERION],
        "outcome": "Produce and independently inspect a working greeting",
        "tasks": attempts,
        "retired": [],
        "human_approval": "pending",
        "confirmed_manifest": None,
        "manifest_pending": True,
    }
    record["manifest"] = records.manifest_data(_project_manifest(record, 1))
    _durable_save(record_path, record)


def _project_manifest(
    record: dict[str, object], revision: int
) -> models.Manifest:
    if _object(record["tasks"]).keys() != TASKS.keys():
        raise ValueError("Pilot task membership mismatch")
    if record["criteria"] != [CRITERION]:
        raise ValueError("Pilot criterion mismatch")
    parents = []
    for task_id, (parent_id, parent_title, title, role) in TASKS.items():
        task = _attempt_data(record, task_id)
        if task["objective"] != title or task["role"] != role:
            raise ValueError("Pilot task title or role mismatch")
        assignment = models.Assignment(
            task_id,
            title,
            _text(task["assignment_id"]),
            cast(int, task["revision"]),
            role,
        )
        parents.append(models.Parent(parent_id, parent_title, (assignment,)))
    return records.parse_manifest(
        records.manifest_data(models.Manifest(RUN_ID, revision, tuple(parents)))
    )


def _check_binding(
    task_id: str, fields: dict[str, object], sessions: set[str]
) -> host.AttemptRecord | None:
    if fields["reporting"] is None:
        return None
    attempt = host.parse_record(fields["reporting"])
    binding = attempt.binding
    parent_id, _, _, role = TASKS[task_id]
    expected = host.Binding(
        binding.session_id,
        RUN_ID,
        parent_id,
        task_id,
        _text(fields["assignment_id"]),
        cast(int, fields["revision"]),
        role=role,
        owner=role,
        settings=_text(fields["settings"]),
        review=task_id == "review",
        expected_criteria=(CRITERION_ID,) if task_id == "review" else (),
    )
    if binding != expected:
        raise ValueError("Binding differs from the work record assignment")
    if binding.session_id in sessions:
        raise ValueError("Session belongs to multiple attempts")
    sessions.add(binding.session_id)
    return attempt


def _check_retired_attempt(
    fields: dict[str, object],
    task: dict[str, object],
    task_id: str,
    sessions: set[str],
) -> None:
    if fields.keys() != task.keys() or any(
        fields[key] != task[key]
        for key in (
            "role",
            "objective",
            "inputs",
            "dependencies",
            "constraints",
            "expected_evidence",
        )
    ):
        raise ValueError("Retired task assignment metadata mismatch")
    attempt = _check_binding(task_id, fields, sessions)
    verified = fields["evidence_verified"]
    unresolved = fields["unresolved_observation"]
    if unresolved is not None:
        _text(unresolved)
    if type(verified) is not bool or fields["acceptance"] != "pending":
        raise ValueError("Invalid retired attempt acceptance state")
    if attempt is None:
        if (
            fields["settings"] != "Unverified"
            or verified
            or unresolved is not None
        ):
            raise ValueError("Invalid unbound retired attempt")
    elif attempt.pending is not None:
        raise ValueError("Retired attempt has a pending request")
    elif verified and (
        unresolved is not None
        or attempt.saved is None
        or attempt.saved.report.handoff is not models.Handoff.COMPLETED
    ):
        raise ValueError("Invalid retired evidence verification")


def _validated_manifest(
    record: dict[str, object],
) -> tuple[models.Manifest, frozenset[str]]:
    manifest = records.parse_manifest(record["manifest"])
    if manifest != _project_manifest(record, manifest.revision):
        raise ValueError("Manifest differs from the current work record")
    sessions: set[str] = set()
    current_ids = set()
    next_revisions = dict.fromkeys(TASKS, 1)
    for _, assignment in manifest.iter_tasks():
        task = _attempt_data(record, assignment.task_id)
        _check_binding(assignment.task_id, task, sessions)
        current_ids.add(assignment.assignment_id)
    retired_ids: set[str] = set()
    for retired in _retired_attempts(record):
        fields = _object(retired)
        identity = _text(fields["assignment_id"])
        if (
            not records.valid_assignment_id(identity)
            or identity in current_ids
            or identity in retired_ids
        ):
            raise ValueError("Invalid or duplicate retired assignment ID")
        task_id = next(
            (
                key
                for key, (_, _, title, role) in TASKS.items()
                if fields["objective"] == title and fields["role"] == role
            ),
            None,
        )
        if task_id is None:
            raise ValueError("Unknown retired task")
        revision = fields["revision"]
        if type(revision) is not int or revision != next_revisions[task_id]:
            raise ValueError("Retired assignment revision mismatch")
        _check_retired_attempt(
            fields, _attempt_data(record, task_id), task_id, sessions
        )
        next_revisions[task_id] += 1
        retired_ids.add(identity)
    if manifest.revision != len(retired_ids) + 1 or any(
        assignment.revision != next_revisions[assignment.task_id]
        for _, assignment in manifest.iter_tasks()
    ):
        raise ValueError("Retirement history differs from current revisions")
    return manifest, frozenset(retired_ids)


def _publish_manifest(
    record: dict[str, object],
    record_path: pathlib.Path,
    store: storage.StateStore,
) -> None:
    _require_no_pending(record)
    manifest, retired = _validated_manifest(record)
    previous = record["confirmed_manifest"]
    confirmed = (
        records.parse_manifest(previous) if previous is not None else None
    )
    run = store.read_run(RUN_ID)
    current = run.manifest if run is not None else None
    if current != manifest and current != confirmed:
        raise ValueError("Manifest differs from prior and intended state")
    intended_ids = {task.assignment_id for _, task in manifest.iter_tasks()}
    expected_retired = (
        run.retired_ids
        | (
            {task.assignment_id for _, task in run.manifest.iter_tasks()}
            - intended_ids
        )
        if run is not None
        else frozenset()
    )
    if retired != expected_retired:
        raise ValueError("Retirement history differs from saved run")
    # Even an exact replay must obtain a durable receipt before dispatch.
    record["manifest_pending"] = True
    _durable_save(record_path, record)
    if records.parse_manifest(writer.publish(store, manifest)) != manifest:
        raise ValueError("Manifest confirmation mismatch")
    _require_current_reports(record, store)
    record["confirmed_manifest"] = records.manifest_data(manifest)
    record["manifest_pending"] = False
    _durable_save(record_path, record)


def _require_manifest(
    record: dict[str, object], store: storage.StateStore
) -> None:
    manifest, retired = _validated_manifest(record)
    run = store.read_run(RUN_ID)
    if (
        record["manifest_pending"] is not False
        or record["confirmed_manifest"] is None
        or records.parse_manifest(record["confirmed_manifest"]) != manifest
        or run is None
        or run.manifest != manifest
    ):
        raise ValueError("Publish and confirm the current manifest first")
    if run.retired_ids != retired:
        raise ValueError("Retirement history differs from saved run")


def _require_no_pending(record: dict[str, object]) -> None:
    for task_id in TASKS:
        fields = _attempt_data(record, task_id)
        if (
            fields["reporting"] is not None
            and _attempt(record, task_id).pending is not None
        ):
            raise ValueError("Reconcile the pending run observation first")


def _require_current_reports(
    record: dict[str, object], store: storage.StateStore
) -> models.RunState:
    _require_no_pending(record)
    manifest, retired = _validated_manifest(record)
    expected = []
    for task_id in TASKS:
        if _attempt_data(record, task_id)["reporting"] is not None:
            attempt = _attempt(record, task_id)
            if attempt.saved is not None:
                expected.append(attempt.saved.report)
    run = store.read_run(RUN_ID)
    if (
        run is None
        or run.manifest != manifest
        or run.retired_ids != retired
        or set(run.reports) != set(expected)
    ):
        raise ValueError("Saved run differs from current work record")
    return run


def _check_snapshot(run: models.RunState, snapshot: object) -> None:
    reports = {report.assignment_id: report for report in run.reports}
    counts = dict.fromkeys(models.Progress, 0)
    tasks = []
    parents = []
    for parent, assignment in run.manifest.iter_tasks():
        report = reports.get(assignment.assignment_id)
        progress = report.progress if report else models.Progress.PLANNED
        counts[progress] += 1
        parent_counts = dict.fromkeys(models.Progress, 0)
        parent_counts[progress] = 1
        tasks.append(
            {
                "parent_id": parent.parent_id,
                "task_id": assignment.task_id,
                "title": assignment.title,
                "assignment_id": assignment.assignment_id,
                "revision": assignment.revision,
                "owner": assignment.owner,
                "progress": progress,
                "report": records.report_data(report) if report else None,
            }
        )
        parents.append(
            {
                "parent_id": parent.parent_id,
                "title": parent.title,
                "task_ids": [assignment.task_id],
                "counts": parent_counts,
                "total": 1,
                "blocked_task_ids": (
                    [assignment.task_id]
                    if progress == models.Progress.BLOCKED
                    else []
                ),
            }
        )
    expected = {
        "runs": [
            {
                "run_id": RUN_ID,
                "revision": run.manifest.revision,
                "counts": counts,
                "tasks": tasks,
                "parents": parents,
            }
        ]
    }
    if json.dumps(snapshot, sort_keys=True) != json.dumps(
        expected, sort_keys=True
    ):
        raise ValueError(
            "Headless snapshot differs from the current work record"
        )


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
    for retired in _retired_attempts(record):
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
        if (
            attempt.pending is None
            and attempt.saved is not None
            and fields["unresolved_observation"] == attempt.saved.event_id
        ):
            fields["unresolved_observation"] = None
        _durable_save(record_path, record)

    return save


def _read_reply(path: pathlib.Path) -> str:
    with path.open("rb") as source:
        raw = source.read(MAX_REPLY_BYTES + 1)
    if len(raw) > MAX_REPLY_BYTES:
        raise ValueError("Reply exceeds the size limit")
    return raw.decode("utf-8")


def _observation(
    args: argparse.Namespace,
    attempt: host.AttemptRecord,
) -> host.Observation | host.HandoffObservation:
    event = models.Event(args.event)
    observed_at = datetime.datetime.fromisoformat(args.observed_at)
    if event is models.Event.HANDOFF:
        # The host retains the exact reply and separately interprets its facts.
        if args.facts is None:
            raise ValueError("Supply host-interpreted facts for the handoff")
        raw = _read_reply(args.message)
        facts = attempt_records.parse_facts(_read(args.facts))
        if facts is None:
            raise ValueError("Supply host-interpreted facts for the handoff")
        return host.HandoffObservation(
            _text(args.session),
            _text(args.event_id),
            args.predecessor,
            observed_at,
            raw,
            facts,
        )
    # Ordinary conversational and lifecycle messages may be normalized by
    # the host.
    message = _read(args.message)
    allowed = {"summary", "evidence", "blockers", "details"}
    if message.keys() - allowed:
        raise ValueError("Unexpected lifecycle message fields")
    details = message.get("details", "")
    if not isinstance(details, str):
        raise TypeError("Details must be text")
    progress = None
    blockers = _references(message.get("blockers", []))
    if event is models.Event.PROGRESS:
        progress = (
            attempt.saved.report.progress
            if attempt.saved is not None
            else models.Progress.RUNNING
        )
        if attempt.saved is not None and progress is models.Progress.BLOCKED:
            blockers = tuple(
                dict.fromkeys((*attempt.saved.report.blockers, *blockers))
            )
    return host.Observation(
        _text(args.session),
        _text(args.event_id),
        args.predecessor,
        observed_at,
        event,
        _text(message.get("summary")),
        progress,
        _references(message.get("evidence", [])),
        blockers,
        details,
    )


def _record_observation_intent(
    record: dict[str, object],
    record_path: pathlib.Path,
    args: argparse.Namespace,
    attempt: host.AttemptRecord,
) -> None:
    predecessor = attempt.saved.event_id if attempt.saved else None
    # Malformed content from the current bound session still establishes a
    # newer observation. Detached, stale and duplicate deliveries do not.
    if (
        args.session == attempt.binding.session_id
        and args.event_id.strip()
        and args.event_id != predecessor
        and args.predecessor == predecessor
    ):
        fields = _attempt_data(record, args.task)
        fields["unresolved_observation"] = args.event_id
        fields["evidence_verified"] = False
        _durable_save(record_path, record)


def _retry(record: dict[str, object], task_id: str) -> None:
    if (
        task_id == "write"
        and _attempt_data(record, "review")["reporting"] is not None
    ):
        raise ValueError("Reconcile dependent review before retrying writing")
    old_manifest = records.parse_manifest(record["manifest"])
    task = _attempt_data(record, task_id)
    # Resolve uncertain reporting before this operation.
    if (
        task["reporting"] is not None
        and _attempt(record, task_id).pending is not None
    ):
        raise ValueError("Reconcile the pending observation first")
    retired = _retired_attempts(record)
    retired.append(dict(task))
    assignment_id = str(uuid.uuid4())
    revision = cast(int, task["revision"]) + 1
    task.update(
        assignment_id=assignment_id,
        revision=revision,
        settings="Unverified",
        reporting=None,
        evidence_verified=False,
        unresolved_observation=None,
        acceptance="pending",
    )
    record["manifest"] = records.manifest_data(
        _project_manifest(record, old_manifest.revision + 1)
    )
    record["manifest_pending"] = True


def _inspect(
    root: pathlib.Path, report: models.Report, attempt: host.AttemptRecord
) -> bool:
    if (
        report.handoff is not models.Handoff.COMPLETED
        or attempt.saved is None
        or attempt.saved.raw_handoff is None
    ):
        return False
    binding = attempt.binding
    result = attempt.saved.facts
    if result is None:
        return False
    if binding.review:
        if result.verdict is not host.Verdict.APPROVED or not any(
            row.id == CRITERION_ID
            and row.result is host.CriterionResult.PASS
            and row.evidence == EVIDENCE_PATH
            for row in result.criterion_evidence
        ):
            return False
    elif EVIDENCE_PATH not in result.evidence:
        return False
    path = root / EVIDENCE_PATH
    if not path.parent.is_dir(follow_symlinks=False) or not path.is_file(
        follow_symlinks=False
    ):
        return False
    with path.open("rb") as source:
        return source.read(len(EXPECTED_BYTES) + 1) == EXPECTED_BYTES


def _verify_evidence(
    pilot: _Pilot, task_id: str, *, reply: pathlib.Path | None = None
) -> None:
    fields = _attempt_data(pilot.record, task_id)
    # A failed reinspection must invalidate a previous success.
    fields["evidence_verified"] = False
    _durable_save(pilot.record_path, pilot.record)
    if fields["unresolved_observation"] is not None:
        raise ValueError(
            "Resolve the newer observation before inspecting evidence"
        )
    attempt = _attempt(pilot.record, task_id)
    if reply is not None:
        raw = _read_reply(reply)
        if attempt.saved is None or raw != attempt.saved.raw_handoff:
            raise ValueError("Original reply differs from the saved handoff")
    host.verify_saved_handoff(
        pilot.store,
        attempt,
        inspect_evidence=lambda report: _inspect(pilot.root, report, attempt),
    )
    fields["evidence_verified"] = True
    _durable_save(pilot.record_path, pilot.record)


def _run_check(pilot: _Pilot, args: argparse.Namespace) -> None:
    run = _require_current_reports(pilot.record, pilot.store)
    if args.snapshot is not None:
        _check_snapshot(run, _read(args.snapshot))
    if args.settled:
        for task_id in TASKS:
            _verify_evidence(pilot, task_id)
        _require_current_reports(pilot.record, pilot.store)
    print(
        json.dumps({"checked": True, "run_id": RUN_ID, "settled": args.settled})
    )


def _run_bind(pilot: _Pilot, args: argparse.Namespace) -> None:
    _require_current_reports(pilot.record, pilot.store)
    if (
        args.task == "review"
        and _attempt_data(pilot.record, "write")["evidence_verified"]
    ):
        _verify_evidence(pilot, "write")
    _bind(pilot.record, args)
    _durable_save(pilot.record_path, pilot.record)


def _run_retry(pilot: _Pilot, args: argparse.Namespace) -> None:
    _require_current_reports(pilot.record, pilot.store)
    _retry(pilot.record, args.task)
    _durable_save(pilot.record_path, pilot.record)
    _publish_manifest(pilot.record, pilot.record_path, pilot.store)


def _print_attempt(attempt: host.AttemptRecord) -> None:
    print(json.dumps(host.record_data(attempt), indent=2))


def _run_event(pilot: _Pilot, args: argparse.Namespace) -> None:
    attempt = _attempt(pilot.record, args.task)
    save = _save_attempt(
        pilot.record,
        pilot.record_path,
        args.task,
        lose_confirmation=args.lose_confirmation,
    )
    _record_observation_intent(pilot.record, pilot.record_path, args, attempt)
    attempt = host.report_event(
        pilot.store,
        attempt,
        _observation(args, attempt),
        save_record=save,
    )
    _print_attempt(attempt)


def _run_reconcile(pilot: _Pilot, args: argparse.Namespace) -> None:
    attempt = _attempt(pilot.record, args.task)
    save = _save_attempt(pilot.record, pilot.record_path, args.task)
    if attempt.pending is not None:
        # A failed directory sync can leave visible pending intent.
        _durable_save(pilot.record_path, pilot.record)
    _print_attempt(host.reconcile(pilot.store, attempt, save_record=save))


def _run_inspect(pilot: _Pilot, args: argparse.Namespace) -> None:
    attempt = _attempt(pilot.record, args.task)
    _verify_evidence(pilot, args.task, reply=args.reply)
    _print_attempt(attempt)


# The commands that need a published manifest.
_COMMANDS: dict[str, Callable[[_Pilot, argparse.Namespace], None]] = {
    "check": _run_check,
    "bind": _run_bind,
    "retry": _run_retry,
    "event": _run_event,
    "reconcile": _run_reconcile,
    "inspect": _run_inspect,
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=pathlib.Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("publish-manifest")
    check = sub.add_parser("check")
    check.add_argument("--snapshot", type=pathlib.Path)
    check.add_argument("--settled", action="store_true")
    for action in ("bind", "event", "reconcile", "inspect", "retry"):
        command = sub.add_parser(action)
        command.add_argument("task", choices=TASKS)
        if action == "bind":
            command.add_argument("session")
            command.add_argument("--settings", default="Unverified")
        if action == "inspect":
            command.add_argument("--reply", type=pathlib.Path)
        if action == "event":
            command.add_argument("session")
            command.add_argument("event", choices=tuple(models.Event))
            command.add_argument("event_id")
            command.add_argument("observed_at")
            command.add_argument("message", type=pathlib.Path)
            command.add_argument("--predecessor")
            command.add_argument("--facts", type=pathlib.Path)
            command.add_argument("--lose-confirmation", action="store_true")
    return parser


def main() -> None:
    """Perform one host action, reloading the durable record on every call."""
    args = _parser().parse_args()
    root = args.root.absolute()
    record_path = _record_path(root)
    store = storage.StateStore(root / "state")
    with _locked(root):
        if args.command == "init":
            _init(root, record_path)
            return
        record = _read(record_path)
        if args.command == "publish-manifest":
            _publish_manifest(record, record_path, store)
            return
        _require_manifest(record, store)
        if args.command != "reconcile":
            _require_no_pending(record)
        _COMMANDS[args.command](_Pilot(root, record, store), args)


def _report_failure(
    error_type: type[BaseException],
    error: BaseException,
    traceback: types.TracebackType | None,
) -> None:
    """Sanitize uncaught CLI errors and leave interrupts to Python."""
    if not isinstance(error, Exception):
        sys.__excepthook__(error_type, error, traceback)
        return
    print(
        f"Pilot action failed: {records.safe_text(str(error))}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    sys.excepthook = _report_failure
    main()

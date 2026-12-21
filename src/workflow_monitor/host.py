"""Attempt-bound adapter reporting with pending requests in the work record.

The host serializes one attempt's delivery, reconciliation and acceptance with
reassignment. It supplies trusted session/event identities, the observation
clock value and an atomic durable update of its existing work record. Retain
that record on failure, reload it after restart and reconcile every pending
request in a run before dispatching another update for that run.
"""

from collections.abc import Callable, Mapping
import dataclasses
import datetime
import enum
import json
from typing import cast

from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import writer


@dataclasses.dataclass(frozen=True)
class Binding:
    """Host-recorded association between a session and its assignment."""

    session_id: str
    run_id: str
    parent_id: str
    task_id: str
    assignment_id: str
    revision: int
    role: str = ""
    settings: str = ""
    owner: str = dataclasses.field(kw_only=True)
    review: bool = False
    expected_criteria: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Observation:
    """An actual event normalized by the host from conversation or lifecycle.

    The adapter attaches the immutable predecessor when capturing the event,
    before delivery. The worker supplies conversational content only.
    """

    session_id: str
    event_id: str
    predecessor: str | None
    observed_at: datetime.datetime
    event: state.Event
    summary: str
    progress: state.Progress | None = None
    evidence: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    details: str = ""


class Verdict(enum.StrEnum):
    """Review verdict recorded by the host, separate from handoff status."""

    APPROVED = "approved"
    CHANGES_REQUESTED = "changes requested"
    BLOCKED = "blocked"
    PENDING = "pending"


class CriterionResult(enum.StrEnum):
    """Outcome of an assigned review criterion or invariant."""

    PASS = "pass"
    FAIL = "fail"
    UNVERIFIED = "unverified"


@dataclasses.dataclass(frozen=True)
class CriterionEvidence:
    """Host-interpreted review result for an assigned criterion."""

    id: str
    result: CriterionResult
    evidence: str


@dataclasses.dataclass(frozen=True)
class HandoffFacts:
    """Facts interpreted by the host against the trusted assignment."""

    status: state.Handoff
    summary: str
    evidence: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    details: str = ""
    verdict: Verdict | None = None
    criterion_evidence: tuple[CriterionEvidence, ...] = ()


@dataclasses.dataclass(frozen=True)
class HandoffObservation:
    """Bound original handoff prose and the host’s interpreted facts."""

    session_id: str
    event_id: str
    predecessor: str | None
    observed_at: datetime.datetime
    raw_handoff: str
    facts: HandoffFacts
    progress: state.Progress | None = None


@dataclasses.dataclass(frozen=True)
class Prepared:
    """Exact normalized request and stable delivery identity."""

    event_id: str
    predecessor: str | None
    report: state.Report
    raw_handoff: str | None = None
    facts: HandoffFacts | None = None


@dataclasses.dataclass(frozen=True)
class AttemptRecord:
    """Host work-record fields retained across delivery and restart."""

    binding: Binding
    saved: Prepared | None = None
    pending: Prepared | None = None


@dataclasses.dataclass(frozen=True)
class ManifestRecord:
    """Host work-record state for one run's manifest publication."""

    run_id: str
    saved: state.Manifest | None = None
    pending: state.Manifest | None = None


def manifest_record_data(record: ManifestRecord) -> dict[str, object]:
    """Encode acknowledged and pending manifest intents for the host."""
    return {
        "run_id": record.run_id,
        "saved": state.manifest_data(record.saved) if record.saved else None,
        "pending": state.manifest_data(record.pending)
        if record.pending
        else None,
    }


def parse_manifest_record(value: object) -> ManifestRecord:
    """Restore the host's exact manifest intent for restart reconciliation."""
    fields = _record_object(value, {"run_id", "saved", "pending"})
    saved = fields["saved"]
    pending = fields["pending"]
    record = ManifestRecord(
        _record_text(fields["run_id"]),
        None if saved is None else state.parse_manifest(saved),
        None if pending is None else state.parse_manifest(pending),
    )
    _check_manifest_record(record)
    return record


def _check_manifest_record(record: ManifestRecord) -> None:
    if not state.valid_id(record.run_id):
        raise state.InvalidRecordError("Invalid manifest record run ID")
    for manifest in (record.saved, record.pending):
        if manifest is not None and manifest.run_id != record.run_id:
            raise state.InvalidRecordError("Manifest record run mismatch")
    if record.saved is not None and record.pending is not None:
        state.check_manifest_update(record.saved, record.pending)


def record_data(record: AttemptRecord) -> dict[str, object]:
    """Encode the attempt fields for inclusion in the host work record."""
    return dataclasses.asdict(record)


def _record_object(value: object, keys: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise state.InvalidRecordError("Invalid work record fields")
    return cast(dict[str, object], value)


def _record_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise state.InvalidRecordError("Missing work record identity")
    return value


def _optional_text(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise state.InvalidRecordError("Invalid work record text")


def _text_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise state.InvalidRecordError("Expected array of handoff facts")
    return tuple(_record_text(item) for item in value)


def _parse_criterion(value: object) -> CriterionEvidence:
    row = _record_object(value, {"id", "result", "evidence"})
    return CriterionEvidence(
        _record_text(row["id"]),
        CriterionResult(_record_text(row["result"])),
        _record_text(row["evidence"]),
    )


def _parse_facts(value: object) -> HandoffFacts | None:
    if value is None:
        return None
    fields = _record_object(
        value,
        {
            "status",
            "summary",
            "evidence",
            "blockers",
            "details",
            "verdict",
            "criterion_evidence",
        },
    )
    rows = fields["criterion_evidence"]
    details = fields["details"]
    verdict = fields["verdict"]
    if not isinstance(rows, (list, tuple)) or not isinstance(details, str):
        raise state.InvalidRecordError("Invalid handoff facts")
    try:
        return HandoffFacts(
            state.Handoff(_record_text(fields["status"])),
            _record_text(fields["summary"]),
            _text_tuple(fields["evidence"]),
            _text_tuple(fields["blockers"]),
            details,
            None if verdict is None else Verdict(_record_text(verdict)),
            tuple(_parse_criterion(row) for row in rows),
        )
    except ValueError as error:
        raise state.InvalidRecordError("Invalid handoff facts") from error


def _parse_prepared(value: object) -> Prepared | None:
    if value is None:
        return None
    fields = _record_object(
        value,
        {
            "event_id",
            "predecessor",
            "report",
            "raw_handoff",
            "facts",
        },
    )
    predecessor = fields["predecessor"]
    return Prepared(
        _record_text(fields["event_id"]),
        None if predecessor is None else _record_text(predecessor),
        state.parse_report(fields["report"]),
        _optional_text(fields["raw_handoff"]),
        _parse_facts(fields["facts"]),
    )


def parse_record(value: object) -> AttemptRecord:
    """Restore persisted attempt metadata and exact pending request."""
    fields = _record_object(value, {"binding", "saved", "pending"})
    binding = _record_object(
        fields["binding"],
        {
            "session_id",
            "run_id",
            "parent_id",
            "task_id",
            "assignment_id",
            "revision",
            "role",
            "settings",
            "owner",
            "review",
            "expected_criteria",
        },
    )
    revision = binding["revision"]
    if type(revision) is not int or not 1 <= revision <= state.MAX_NUMBER:
        raise state.InvalidRecordError("Invalid work record revision")
    role = _optional_text(binding["role"])
    settings = _optional_text(binding["settings"])
    owner = _record_text(binding["owner"])
    review = binding["review"]
    criteria = binding["expected_criteria"]
    if (
        role is None
        or settings is None
        or type(review) is not bool
        or not isinstance(criteria, (list, tuple))
    ):
        raise state.InvalidRecordError("Invalid work record review context")
    record = AttemptRecord(
        Binding(
            _record_text(binding["session_id"]),
            _record_text(binding["run_id"]),
            _record_text(binding["parent_id"]),
            _record_text(binding["task_id"]),
            _record_text(binding["assignment_id"]),
            revision,
            role,
            settings,
            review,
            tuple(_record_text(criterion) for criterion in criteria),
            owner=owner,
        ),
        _parse_prepared(fields["saved"]),
        _parse_prepared(fields["pending"]),
    )
    _check_record(record)
    return record


def _check_record(record: AttemptRecord) -> None:
    binding = record.binding
    _record_text(binding.owner)
    _record_text(binding.session_id)
    for prepared in (record.saved, record.pending):
        if prepared is None:
            continue
        report = prepared.report
        if (
            report.run_id,
            report.parent_id,
            report.task_id,
            report.assignment_id,
            report.revision,
        ) != (
            binding.run_id,
            binding.parent_id,
            binding.task_id,
            binding.assignment_id,
            binding.revision,
        ):
            raise state.InvalidRecordError(
                "Work record report binding mismatch"
            )
        if prepared.raw_handoff is None:
            if report.handoff is not None or prepared.facts is not None:
                raise state.InvalidRecordError("Unvalidated saved handoff")
            continue
        if prepared.facts is None:
            raise state.InvalidRecordError("Unvalidated saved handoff")
        observation = HandoffObservation(
            binding.session_id,
            prepared.event_id,
            prepared.predecessor,
            datetime.datetime.fromisoformat(report.updated_at),
            prepared.raw_handoff,
            prepared.facts,
            report.progress,
        )
        if prepared != _prepare(binding, observation, report.sequence):
            raise state.InvalidRecordError("Saved handoff facts mismatch")
    if record.pending is not None:
        predecessor = record.saved.event_id if record.saved else None
        next_sequence = record.saved.report.sequence + 1 if record.saved else 1
        if (
            record.pending.predecessor != predecessor
            or record.pending.event_id == predecessor
            or record.pending.report.sequence != next_sequence
        ):
            raise state.InvalidRecordError("Work record pending order mismatch")
        state.check_report_progress(
            record.saved.report if record.saved else None, record.pending.report
        )


def _current(
    store: storage.StateStore, binding: Binding
) -> state.Report | None:
    run = store.read_run(binding.run_id)
    if run is None or not any(
        parent.parent_id == binding.parent_id
        and task.task_id == binding.task_id
        and task.assignment_id == binding.assignment_id
        and task.revision == binding.revision
        and task.owner == binding.owner
        for parent, task in run.manifest.iter_tasks()
    ):
        raise state.InvalidRecordError("Assignment is no longer current")
    return next(
        (
            report
            for report in run.reports
            if report.assignment_id == binding.assignment_id
        ),
        None,
    )


def _prepare(
    binding: Binding,
    observation: Observation | HandoffObservation,
    sequence: int,
) -> Prepared:
    if (
        observation.session_id != binding.session_id
        or not observation.event_id.strip()
    ):
        raise state.InvalidRecordError(
            "Observation has no matching bound session/event"
        )
    if observation.observed_at.utcoffset() is None:
        raise state.InvalidRecordError(
            "Host observation time requires UTC offset"
        )
    if isinstance(observation, HandoffObservation):
        return _prepare_handoff(binding, observation, sequence)
    if observation.event == state.Event.HANDOFF:
        raise state.InvalidRecordError(
            "Handoff requires original prose and interpreted facts"
        )
    implied_progress = {
        state.Event.START: state.Progress.RUNNING,
        state.Event.RESUME: state.Progress.RUNNING,
        state.Event.BLOCK: state.Progress.BLOCKED,
        state.Event.EARLY_EXIT: state.Progress.BLOCKED,
    }
    progress = observation.progress or implied_progress.get(observation.event)
    if progress is None:
        raise state.InvalidRecordError("Observation requires explicit progress")
    snapshot = state.Report(
        run_id=binding.run_id,
        parent_id=binding.parent_id,
        task_id=binding.task_id,
        assignment_id=binding.assignment_id,
        revision=binding.revision,
        sequence=sequence,
        progress=progress,
        event=observation.event,
        updated_at=observation.observed_at.isoformat(),
        summary=observation.summary,
        evidence=observation.evidence,
        blockers=observation.blockers,
        details=observation.details,
    )
    return Prepared(
        observation.event_id,
        observation.predecessor,
        state.parse_report(state.report_data(snapshot)),
    )


def _validate_review(binding: Binding, facts: HandoffFacts) -> None:
    ids = [row.id for row in facts.criterion_evidence]
    if len(ids) != len(set(ids)):
        raise state.InvalidRecordError("Duplicate criterion evidence")
    if binding.review or binding.expected_criteria:
        if facts.verdict is None or set(ids) != set(binding.expected_criteria):
            raise state.InvalidRecordError(
                "Review requires assigned criterion evidence and verdict"
            )
    elif facts.verdict is not None or ids:
        raise state.InvalidRecordError("Unexpected review facts")
    if facts.verdict is Verdict.APPROVED and any(
        row.result is not CriterionResult.PASS
        for row in facts.criterion_evidence
    ):
        raise state.InvalidRecordError(
            "Approval requires passing criterion evidence"
        )


def _prepare_handoff(
    binding: Binding, observation: HandoffObservation, sequence: int
) -> Prepared:
    _record_text(observation.raw_handoff)
    facts = _parse_facts(dataclasses.asdict(observation.facts))
    assert facts is not None  # A HandoffObservation always carries facts.
    _validate_review(binding, facts)
    progress = observation.progress or (
        state.Progress.DONE
        if facts.status is state.Handoff.COMPLETED
        else state.Progress.BLOCKED
    )
    # Preserve the exact references used for independent evidence inspection.
    evidence = (
        *facts.evidence,
        *(row.evidence for row in facts.criterion_evidence),
    )
    if any(state.safe_text(reference) != reference for reference in evidence):
        raise state.InvalidRecordError(
            "Evidence reference must be safe and exact"
        )
    snapshot = state.Report(
        run_id=binding.run_id,
        parent_id=binding.parent_id,
        task_id=binding.task_id,
        assignment_id=binding.assignment_id,
        revision=binding.revision,
        sequence=sequence,
        progress=progress,
        event=state.Event.HANDOFF,
        updated_at=observation.observed_at.isoformat(),
        summary=facts.summary,
        evidence=evidence,
        blockers=facts.blockers,
        handoff=facts.status,
        details=facts.details,
    )
    return Prepared(
        observation.event_id,
        observation.predecessor,
        state.parse_report(state.report_data(snapshot)),
        observation.raw_handoff,
        facts,
    )


def reconcile(
    store: storage.StateStore,
    record: AttemptRecord,
    *,
    save_record: Callable[[AttemptRecord], None],
) -> AttemptRecord:
    """Resolve exactly one pending update, retaining uncertain saves.

    Re-send even if the pending report is already visible. The writer's exact
    replay path reconfirms directory durability after an uncertain commit.
    An explicit aggregate capacity rejection restores the acknowledged record
    when its predecessor is still current.
    """
    _check_record(record)
    current = _current(store, record.binding)
    previous = record.saved.report if record.saved else None
    if record.pending is None:
        if current != previous:
            raise state.InvalidRecordError(
                "Saved report no longer matches state"
            )
        return record
    pending = record.pending
    if current != previous and current != pending.report:
        raise state.InvalidRecordError("Pending report has been superseded")
    # Commit checks exact identity and predecessor sequence again after the
    # read, under the exclusive writer. The host serializes reassignment.
    try:
        confirmation = state.parse_report(writer.publish(store, pending.report))
    except storage.AggregateSizeRejectedError:
        # Only an explicit pre-write rejection permits discarding intent,
        # and only if the acknowledged predecessor is still current.
        if current == previous and _current(store, record.binding) == previous:
            save_record(dataclasses.replace(record, pending=None))
        raise
    if (
        confirmation != pending.report
        or _current(store, record.binding) != confirmation
    ):
        raise state.InvalidRecordError("Pending report is not current")
    confirmed = dataclasses.replace(record, saved=pending, pending=None)
    save_record(confirmed)
    return confirmed


def _reconcile_run_attempts(
    store: storage.StateStore,
    manifest: state.Manifest | None,
    attempts: Mapping[str, AttemptRecord | None],
    *,
    save_record: Callable[[AttemptRecord], None],
) -> None:
    expected = (
        {task.assignment_id for _, task in manifest.iter_tasks()}
        if manifest
        else set()
    )
    if set(attempts) != expected:
        raise state.InvalidRecordError("Supply every current assignment record")
    if manifest is None:
        return
    for assignment_id, record in attempts.items():
        if record is None:
            if (
                store.read_current_report(manifest.run_id, assignment_id)
                is not None
            ):
                raise state.InvalidRecordError("Missing bound attempt record")
        else:
            if (record.binding.run_id, record.binding.assignment_id) != (
                manifest.run_id,
                assignment_id,
            ):
                raise state.InvalidRecordError(
                    "Attempt record binding mismatch"
                )
            reconcile(store, record, save_record=save_record)


def publish_manifest(
    store: storage.StateStore,
    record: ManifestRecord,
    manifest: state.Manifest,
    *,
    attempts: Mapping[str, AttemptRecord | None],
    save_record: Callable[[AttemptRecord], None],
    save_manifest: Callable[[ManifestRecord], None],
) -> ManifestRecord:
    """Publish or reconcile a manifest under the host's serialized run gate.

    Supply every prior assignment's durable record, or None for an explicitly
    undispatched assignment. Reload all records after restart and never dispatch
    or submit other run updates while manifest publication is pending. A retry
    must carry the exact pending manifest and finish before supersession.
    Both save callbacks atomically persist their respective host work records.
    """
    _check_manifest_record(record)
    manifest = state.parse_manifest(state.manifest_data(manifest))
    raw = json.dumps(state.manifest_data(manifest), ensure_ascii=True).encode(
        "ascii"
    )
    if len(raw) > state.MAX_MANIFEST_BYTES:
        raise state.InvalidRecordError("Manifest exceeds the size limit")
    if manifest.run_id != record.run_id:
        raise state.InvalidRecordError("Manifest record run mismatch")
    current = store.read_manifest(record.run_id)
    if record.pending is not None:
        if manifest != record.pending:
            raise state.InvalidRecordError(
                "Reconcile the pending manifest first"
            )
        if current not in (record.saved, record.pending):
            raise state.InvalidRecordError(
                "Pending manifest has been superseded"
            )
    else:
        if current != record.saved:
            raise state.InvalidRecordError(
                "Saved manifest no longer matches state"
            )
        if manifest == record.saved:
            return record
        if record.saved is not None:
            state.check_manifest_update(record.saved, manifest)
        _reconcile_run_attempts(
            store, record.saved, attempts, save_record=save_record
        )
        record = dataclasses.replace(record, pending=manifest)
        save_manifest(record)
    try:
        confirmation = state.parse_manifest(writer.publish(store, manifest))
    except storage.ManifestRejectedError:
        if (
            current == record.saved
            and store.read_manifest_checked(record.run_id) == record.saved
        ):
            save_manifest(dataclasses.replace(record, pending=None))
        raise
    if (
        confirmation != manifest
        or store.read_manifest(record.run_id) != manifest
    ):
        raise state.InvalidRecordError("Pending manifest is not current")
    confirmed = dataclasses.replace(record, saved=manifest, pending=None)
    save_manifest(confirmed)
    return confirmed


def report_event(
    store: storage.StateStore,
    record: AttemptRecord,
    observation: Observation | HandoffObservation,
    *,
    save_record: Callable[[AttemptRecord], None],
) -> AttemptRecord:
    """Persist a prepared actual observation before submitting it to the writer.

    HandoffObservation carries original prose and host facts; Observation
    carries conversational/lifecycle updates. Repeated delivery of an unchanged
    current observation is idempotent.
    Subsequent delivery must name the previous acknowledged event, and an
    unresolved pending event must be reconciled before processing new intent.
    """
    _check_record(record)
    if record.pending is not None:
        if (
            _prepare(
                record.binding, observation, record.pending.report.sequence
            )
            != record.pending
        ):
            raise state.InvalidRecordError(
                "Reconcile the pending observation first"
            )
        return reconcile(store, record, save_record=save_record)
    saved = record.saved
    if saved is not None and saved.event_id == observation.event_id:
        if (
            _prepare(record.binding, observation, saved.report.sequence)
            != saved
        ):
            raise state.InvalidRecordError("Conflicting duplicate observation")
        return reconcile(store, record, save_record=save_record)
    if observation.predecessor != (saved.event_id if saved else None):
        raise state.InvalidRecordError(
            "Observation predecessor is no longer current"
        )
    reconcile(store, record, save_record=save_record)
    sequence = saved.report.sequence + 1 if saved else 1
    prepared = _prepare(record.binding, observation, sequence)
    state.check_report_progress(
        saved.report if saved else None, prepared.report
    )
    pending = dataclasses.replace(record, pending=prepared)
    save_record(pending)
    return reconcile(store, pending, save_record=save_record)


def verify_saved_handoff(
    store: storage.StateStore,
    record: AttemptRecord,
    *,
    inspect_evidence: Callable[[state.Report], bool],
) -> state.Report:
    """Inspect exact saved handoff evidence and recheck current identity.

    The host still applies acceptance and approval rules. Its serialized
    acceptance/reassignment boundary must encompass this check and decision.
    """
    _check_record(record)
    if record.pending is not None or record.saved is None:
        raise state.InvalidRecordError("No confirmed current handoff")
    report = record.saved.report
    if (
        report.event is not state.Event.HANDOFF
        or report.handoff is None
        or record.saved.raw_handoff is None
        or _current(store, record.binding) != report
    ):
        raise state.InvalidRecordError("Saved handoff is no longer current")
    if not inspect_evidence(report):
        raise state.InvalidRecordError("Independent evidence inspection failed")
    if _current(store, record.binding) != report:
        raise state.InvalidRecordError("Handoff superseded during inspection")
    return report

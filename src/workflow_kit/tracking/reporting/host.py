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

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions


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
    event: models.Event
    summary: str
    progress: models.Progress | None = None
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

    status: models.Handoff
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
    progress: models.Progress | None = None


@dataclasses.dataclass(frozen=True)
class Prepared:
    """Exact normalized request and stable delivery identity."""

    event_id: str
    predecessor: str | None
    report: models.Report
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
    saved: models.Manifest | None = None
    pending: models.Manifest | None = None


def manifest_record_data(record: ManifestRecord) -> dict[str, object]:
    """Encode acknowledged and pending manifest intents for the host.

    Returns:
        The run ID and both manifest representations, with None for absent
        intents.
    """
    return {
        "run_id": record.run_id,
        "saved": records.manifest_data(record.saved) if record.saved else None,
        "pending": records.manifest_data(record.pending)
        if record.pending
        else None,
    }


def parse_manifest_record(value: object) -> ManifestRecord:
    """Restore the host's exact manifest intent for restart reconciliation.

    Returns:
        The validated run record with its saved and pending manifests.

    Raises:
        InvalidRecordError: The record is malformed or inconsistent.
    """
    fields = _record_object(value, {"run_id", "saved", "pending"})
    saved = fields["saved"]
    pending = fields["pending"]
    record = ManifestRecord(
        _record_text(fields["run_id"]),
        None if saved is None else records.parse_manifest(saved),
        None if pending is None else records.parse_manifest(pending),
    )
    _check_manifest_record(record)
    return record


def _check_manifest_record(record: ManifestRecord) -> None:
    if not records.valid_id(record.run_id):
        raise models.InvalidRecordError("Invalid manifest record run ID")
    for manifest in (record.saved, record.pending):
        if manifest is not None and manifest.run_id != record.run_id:
            raise models.InvalidRecordError("Manifest record run mismatch")
    if record.saved is not None and record.pending is not None:
        transitions.check_manifest_update(record.saved, record.pending)


def record_data(record: AttemptRecord) -> dict[str, object]:
    """Encode the attempt fields for inclusion in the host work record.

    Returns:
        A dictionary containing the binding and any saved or pending updates.
    """
    return dataclasses.asdict(record)


def _record_object(value: object, keys: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise models.InvalidRecordError("Invalid work record fields")
    return cast(dict[str, object], value)


def _record_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise models.InvalidRecordError("Missing work record identity")
    return value


def _optional_text(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise models.InvalidRecordError("Invalid work record text")


def _text_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise models.InvalidRecordError("Expected array of handoff facts")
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
        raise models.InvalidRecordError("Invalid handoff facts")
    try:
        return HandoffFacts(
            models.Handoff(_record_text(fields["status"])),
            _record_text(fields["summary"]),
            _text_tuple(fields["evidence"]),
            _text_tuple(fields["blockers"]),
            details,
            None if verdict is None else Verdict(_record_text(verdict)),
            tuple(_parse_criterion(row) for row in rows),
        )
    except ValueError as error:
        raise models.InvalidRecordError("Invalid handoff facts") from error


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
        records.parse_report(fields["report"]),
        _optional_text(fields["raw_handoff"]),
        _parse_facts(fields["facts"]),
    )


def parse_record(value: object) -> AttemptRecord:
    """Restore persisted attempt metadata and exact pending request.

    Returns:
        The validated attempt binding and its saved and pending updates.

    Raises:
        InvalidRecordError: The binding, review context or updates are invalid
            or inconsistent.
    """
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
    if type(revision) is not int or not 1 <= revision <= models.MAX_NUMBER:
        raise models.InvalidRecordError("Invalid work record revision")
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
        raise models.InvalidRecordError("Invalid work record review context")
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
            raise models.InvalidRecordError(
                "Work record report binding mismatch"
            )
        if prepared.raw_handoff is None:
            if report.handoff is not None or prepared.facts is not None:
                raise models.InvalidRecordError("Unvalidated saved handoff")
            continue
        if prepared.facts is None:
            raise models.InvalidRecordError("Unvalidated saved handoff")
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
            raise models.InvalidRecordError("Saved handoff facts mismatch")
    if record.pending is not None:
        predecessor = record.saved.event_id if record.saved else None
        next_sequence = record.saved.report.sequence + 1 if record.saved else 1
        if (
            record.pending.predecessor != predecessor
            or record.pending.event_id == predecessor
            or record.pending.report.sequence != next_sequence
        ):
            raise models.InvalidRecordError(
                "Work record pending order mismatch"
            )
        models.check_report_progress(
            record.saved.report if record.saved else None, record.pending.report
        )


def _current(
    store: storage.StateStore, binding: Binding
) -> models.Report | None:
    run = store.read_run(binding.run_id)
    if run is None or not any(
        parent.parent_id == binding.parent_id
        and task.task_id == binding.task_id
        and task.assignment_id == binding.assignment_id
        and task.revision == binding.revision
        and task.owner == binding.owner
        for parent, task in run.manifest.iter_tasks()
    ):
        raise models.InvalidRecordError("Assignment is no longer current")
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
        raise models.InvalidRecordError(
            "Observation has no matching bound session/event"
        )
    if observation.observed_at.utcoffset() is None:
        raise models.InvalidRecordError(
            "Host observation time requires UTC offset"
        )
    if isinstance(observation, HandoffObservation):
        return _prepare_handoff(binding, observation, sequence)
    if observation.event == models.Event.HANDOFF:
        raise models.InvalidRecordError(
            "Handoff requires original prose and interpreted facts"
        )
    implied_progress = {
        models.Event.START: models.Progress.RUNNING,
        models.Event.RESUME: models.Progress.RUNNING,
        models.Event.BLOCK: models.Progress.BLOCKED,
        models.Event.EARLY_EXIT: models.Progress.BLOCKED,
    }
    progress = observation.progress or implied_progress.get(observation.event)
    if progress is None:
        raise models.InvalidRecordError(
            "Observation requires explicit progress"
        )
    snapshot = models.Report(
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
        records.parse_report(records.report_data(snapshot)),
    )


def _validate_review(binding: Binding, facts: HandoffFacts) -> None:
    ids = [row.id for row in facts.criterion_evidence]
    if len(ids) != len(set(ids)):
        raise models.InvalidRecordError("Duplicate criterion evidence")
    if binding.review or binding.expected_criteria:
        if facts.verdict is None or set(ids) != set(binding.expected_criteria):
            raise models.InvalidRecordError(
                "Review requires assigned criterion evidence and verdict"
            )
    elif facts.verdict is not None or ids:
        raise models.InvalidRecordError("Unexpected review facts")
    if facts.verdict is Verdict.APPROVED and any(
        row.result is not CriterionResult.PASS
        for row in facts.criterion_evidence
    ):
        raise models.InvalidRecordError(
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
        models.Progress.DONE
        if facts.status is models.Handoff.COMPLETED
        else models.Progress.BLOCKED
    )
    # Preserve the exact references used for independent evidence inspection.
    evidence = (
        *facts.evidence,
        *(row.evidence for row in facts.criterion_evidence),
    )
    if any(records.safe_text(reference) != reference for reference in evidence):
        raise models.InvalidRecordError(
            "Evidence reference must be safe and exact"
        )
    snapshot = models.Report(
        run_id=binding.run_id,
        parent_id=binding.parent_id,
        task_id=binding.task_id,
        assignment_id=binding.assignment_id,
        revision=binding.revision,
        sequence=sequence,
        progress=progress,
        event=models.Event.HANDOFF,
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
        records.parse_report(records.report_data(snapshot)),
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

    Returns:
        The current attempt record with no pending update.

    Raises:
        AggregateSizeRejectedError: The writer rejected the report before
            publication because the run would exceed its size limit.
        InvalidRecordError: The record is invalid, stale or inconsistent with
            the writer's confirmation.
        OSError: Communication or persistence failed.
    """
    _check_record(record)
    current = _current(store, record.binding)
    previous = record.saved.report if record.saved else None
    if record.pending is None:
        if current != previous:
            raise models.InvalidRecordError(
                "Saved report no longer matches state"
            )
        return record
    pending = record.pending
    if current != previous and current != pending.report:
        raise models.InvalidRecordError("Pending report has been superseded")
    # Commit checks exact identity and predecessor sequence again after the
    # read, under the exclusive writer. The host serializes reassignment.
    try:
        confirmation = records.parse_report(
            writer.publish(store, pending.report)
        )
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
        raise models.InvalidRecordError("Pending report is not current")
    confirmed = dataclasses.replace(record, saved=pending, pending=None)
    save_record(confirmed)
    return confirmed


def _reconcile_run_attempts(
    store: storage.StateStore,
    manifest: models.Manifest | None,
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
        raise models.InvalidRecordError(
            "Supply every current assignment record"
        )
    if manifest is None:
        return
    for assignment_id, record in attempts.items():
        if record is None:
            if (
                store.read_current_report(manifest.run_id, assignment_id)
                is not None
            ):
                raise models.InvalidRecordError("Missing bound attempt record")
        else:
            if (record.binding.run_id, record.binding.assignment_id) != (
                manifest.run_id,
                assignment_id,
            ):
                raise models.InvalidRecordError(
                    "Attempt record binding mismatch"
                )
            reconcile(store, record, save_record=save_record)


def publish_manifest(
    store: storage.StateStore,
    record: ManifestRecord,
    manifest: models.Manifest,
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

    Returns:
        The confirmed manifest record with no pending intent.

    Raises:
        ManifestRejectedError: The writer refused the manifest before
            publication for capacity or assignment ID reasons.
        InvalidRecordError: The manifest, prior attempts or confirmation are
            invalid or inconsistent with current state.
        OSError: Communication or persistence failed.
    """
    _check_manifest_record(record)
    manifest = records.parse_manifest(records.manifest_data(manifest))
    raw = json.dumps(records.manifest_data(manifest), ensure_ascii=True).encode(
        "ascii"
    )
    if len(raw) > models.MAX_MANIFEST_BYTES:
        raise models.InvalidRecordError("Manifest exceeds the size limit")
    if manifest.run_id != record.run_id:
        raise models.InvalidRecordError("Manifest record run mismatch")
    current = store.read_manifest(record.run_id)
    if record.pending is not None:
        if manifest != record.pending:
            raise models.InvalidRecordError(
                "Reconcile the pending manifest first"
            )
        if current not in (record.saved, record.pending):
            raise models.InvalidRecordError(
                "Pending manifest has been superseded"
            )
    else:
        if current != record.saved:
            raise models.InvalidRecordError(
                "Saved manifest no longer matches state"
            )
        if manifest == record.saved:
            return record
        if record.saved is not None:
            transitions.check_manifest_update(record.saved, manifest)
        _reconcile_run_attempts(
            store, record.saved, attempts, save_record=save_record
        )
        record = dataclasses.replace(record, pending=manifest)
        save_manifest(record)
    try:
        confirmation = records.parse_manifest(writer.publish(store, manifest))
    except models.ManifestRejectedError:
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
        raise models.InvalidRecordError("Pending manifest is not current")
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

    Returns:
        The reconciled attempt record acknowledging this observation.

    Raises:
        AggregateSizeRejectedError: The report would exceed the run size
            limit. If the acknowledged predecessor is still current, the
            host clears the pending event so a corrected report can be retried.
        InvalidRecordError: The record or observation is invalid, conflicts with
            a pending or saved event, or cannot be confirmed.
        OSError: Communication or persistence failed.
    """
    _check_record(record)
    if record.pending is not None:
        if (
            _prepare(
                record.binding, observation, record.pending.report.sequence
            )
            != record.pending
        ):
            raise models.InvalidRecordError(
                "Reconcile the pending observation first"
            )
        return reconcile(store, record, save_record=save_record)
    saved = record.saved
    if saved is not None and saved.event_id == observation.event_id:
        if (
            _prepare(record.binding, observation, saved.report.sequence)
            != saved
        ):
            raise models.InvalidRecordError("Conflicting duplicate observation")
        return reconcile(store, record, save_record=save_record)
    if observation.predecessor != (saved.event_id if saved else None):
        raise models.InvalidRecordError(
            "Observation predecessor is no longer current"
        )
    reconcile(store, record, save_record=save_record)
    sequence = saved.report.sequence + 1 if saved else 1
    prepared = _prepare(record.binding, observation, sequence)
    models.check_report_progress(
        saved.report if saved else None, prepared.report
    )
    pending = dataclasses.replace(record, pending=prepared)
    save_record(pending)
    return reconcile(store, pending, save_record=save_record)


def verify_saved_handoff(
    store: storage.StateStore,
    record: AttemptRecord,
    *,
    inspect_evidence: Callable[[models.Report], bool],
) -> models.Report:
    """Inspect exact saved handoff evidence and recheck current identity.

    The host still applies acceptance and approval rules. Its serialized
    acceptance/reassignment boundary must encompass this check and decision.

    Returns:
        The saved handoff report that remained current through inspection.

    Raises:
        InvalidRecordError: The handoff is invalid, missing, pending or stale,
            or its evidence failed inspection.
    """
    _check_record(record)
    if record.pending is not None or record.saved is None:
        raise models.InvalidRecordError("No confirmed current handoff")
    report = record.saved.report
    if (
        report.event is not models.Event.HANDOFF
        or report.handoff is None
        or record.saved.raw_handoff is None
        or _current(store, record.binding) != report
    ):
        raise models.InvalidRecordError("Saved handoff is no longer current")
    if not inspect_evidence(report):
        raise models.InvalidRecordError(
            "Independent evidence inspection failed"
        )
    if _current(store, record.binding) != report:
        raise models.InvalidRecordError("Handoff superseded during inspection")
    return report

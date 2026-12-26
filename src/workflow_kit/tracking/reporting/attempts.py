"""Records a host keeps for reporting: their types, preparation and reading."""

import dataclasses
import datetime
import enum
from typing import cast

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
    check_manifest_record(record)
    return record


def check_manifest_record(record: ManifestRecord) -> None:
    """Check a manifest record against itself.

    Raises:
        InvalidRecordError: The record is malformed or inconsistent.
    """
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


def parse_facts(value: object) -> HandoffFacts | None:
    """Validate and restore host-interpreted handoff facts.

    Returns:
        The validated handoff facts, or None if there are none.

    Raises:
        InvalidRecordError: The fields or their values are invalid.
    """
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
        parse_facts(fields["facts"]),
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
    check_record(record)
    return record


def check_record(record: AttemptRecord) -> None:
    """Check an attempt record's binding, updates and pending order.

    Raises:
        InvalidRecordError: The record is malformed or inconsistent.
    """
    binding = record.binding
    _record_text(binding.owner)
    _record_text(binding.session_id)
    for prepared in (record.saved, record.pending):
        if prepared is not None:
            _check_prepared(binding, prepared)
    if record.pending is not None:
        _check_pending_order(record.saved, record.pending)


def _check_prepared(binding: Binding, prepared: Prepared) -> None:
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
        raise models.InvalidRecordError("Work record report binding mismatch")
    if prepared.raw_handoff is None:
        if report.handoff is not None or prepared.facts is not None:
            raise models.InvalidRecordError("Unvalidated saved handoff")
        return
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
    if prepared != prepare(binding, observation, report.sequence):
        raise models.InvalidRecordError("Saved handoff facts mismatch")


def _check_pending_order(saved: Prepared | None, pending: Prepared) -> None:
    predecessor = saved.event_id if saved else None
    next_sequence = saved.report.sequence + 1 if saved else 1
    if (
        pending.predecessor != predecessor
        or pending.event_id == predecessor
        or pending.report.sequence != next_sequence
    ):
        raise models.InvalidRecordError("Work record pending order mismatch")
    models.check_report_progress(
        saved.report if saved else None, pending.report
    )


def prepare(
    binding: Binding,
    observation: Observation | HandoffObservation,
    sequence: int,
) -> Prepared:
    """Turn an observation of the bound session into an exact request.

    Returns:
        The validated report with its delivery identity.

    Raises:
        InvalidRecordError: The observation does not fit the binding or cannot
            form a valid report.
    """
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
    facts = parse_facts(dataclasses.asdict(observation.facts))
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

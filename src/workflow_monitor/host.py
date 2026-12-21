"""Attempt-bound adapter reporting with pending requests in the work record.

The host serializes one attempt's delivery, reconciliation and acceptance with
reassignment. It supplies trusted session/event identities, the observation
clock value and an atomic durable update of its existing work record. Retain
that record on failure, reload it after restart and reconcile every pending
request in a run before dispatching another update for that run.
"""

from collections.abc import Callable
import dataclasses
import datetime
from typing import cast

from workflow_monitor import handoff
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
    owner: str = ""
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


@dataclasses.dataclass(frozen=True)
class HandoffObservation:
    """A bound event carrying exactly one raw worker handoff message."""

    session_id: str
    event_id: str
    predecessor: str | None
    observed_at: datetime.datetime
    raw_handoff: str
    progress: state.Progress | None = None


@dataclasses.dataclass(frozen=True)
class Prepared:
    """Exact normalized request and stable delivery identity."""

    event_id: str
    predecessor: str | None
    report: state.Report
    raw_handoff: str | None = None
    readable_summary: str | None = None


@dataclasses.dataclass(frozen=True)
class AttemptRecord:
    """Host work-record fields retained across delivery and restart."""

    binding: Binding
    saved: Prepared | None = None
    pending: Prepared | None = None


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
            "readable_summary",
        },
    )
    predecessor = fields["predecessor"]
    return Prepared(
        _record_text(fields["event_id"]),
        None if predecessor is None else _record_text(predecessor),
        state.parse_report(fields["report"]),
        _optional_text(fields["raw_handoff"]),
        _optional_text(fields["readable_summary"]),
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
    owner = _optional_text(binding["owner"])
    review = binding["review"]
    criteria = binding["expected_criteria"]
    if (
        role is None
        or settings is None
        or owner is None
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
            owner,
            review,
            tuple(_record_text(criterion) for criterion in criteria),
        ),
        _parse_prepared(fields["saved"]),
        _parse_prepared(fields["pending"]),
    )
    _check_record(record)
    return record


def _check_record(record: AttemptRecord) -> None:
    binding = record.binding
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
            if (
                report.handoff is not None
                or prepared.readable_summary is not None
            ):
                raise state.InvalidRecordError("Unvalidated saved handoff")
            continue
        observation = HandoffObservation(
            binding.session_id,
            prepared.event_id,
            prepared.predecessor,
            datetime.datetime.fromisoformat(report.updated_at),
            prepared.raw_handoff,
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
        and (not binding.owner or task.owner == binding.owner)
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
        raise state.InvalidRecordError("Handoff requires a raw worker result")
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


def _prepare_handoff(
    binding: Binding, observation: HandoffObservation, sequence: int
) -> Prepared:
    if not isinstance(observation.raw_handoff, str):
        raise state.InvalidRecordError("Handoff message must be raw JSON text")
    try:
        result = handoff.parse_result(
            observation.raw_handoff,
            review=binding.review,
            expected_criteria=binding.expected_criteria,
        )
    except handoff.InvalidResultError as error:
        raise state.InvalidRecordError(str(error)) from error
    context = handoff.HandoffContext(
        assignment_id=binding.assignment_id,
        task_id=binding.task_id,
        role=binding.role,
        revision=str(binding.revision),
        settings=binding.settings,
        parent_id=binding.parent_id,
        run_id=binding.run_id,
        owner=binding.owner,
    )
    progress = observation.progress or (
        state.Progress.DONE
        if result.status is handoff.Status.COMPLETED
        else state.Progress.BLOCKED
    )
    evidence = tuple(
        dict.fromkeys(
            (
                *result.evidence,
                *(row.evidence for row in result.criterion_evidence),
            )
        )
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
        summary=result.summary,
        evidence=evidence,
        blockers=result.blockers,
        handoff=result.status,
        details=handoff.render_details(result),
    )
    return Prepared(
        observation.event_id,
        observation.predecessor,
        state.parse_report(state.report_data(snapshot)),
        observation.raw_handoff,
        handoff.render_summary(result, context=context),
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
        if _current(store, record.binding) == previous:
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


def report_event(
    store: storage.StateStore,
    record: AttemptRecord,
    observation: Observation | HandoffObservation,
    *,
    save_record: Callable[[AttemptRecord], None],
) -> AttemptRecord:
    """Persist a prepared actual observation before submitting it to the writer.

    HandoffObservation carries the raw worker result; Observation carries
    conversational/lifecycle updates. Repeated delivery of an unchanged
    current observation is idempotent.
    Subsequent delivery must name the previous acknowledged event, and an
    unresolved pending event must be reconciled before processing new intent.
    """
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

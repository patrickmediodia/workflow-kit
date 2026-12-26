"""Attempt-bound adapter reporting with pending requests in the work record.

The host serializes one attempt's delivery, reconciliation and acceptance with
reassignment. It supplies trusted session/event identities, the observation
clock value and an atomic durable update of its existing work record. Retain
that record on failure, reload it after restart and reconcile every pending
request in a run before dispatching another update for that run.
"""

from collections.abc import Callable, Mapping
import dataclasses
import json

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import attempts as attempt_records
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

__all__ = [
    "AttemptRecord",
    "Binding",
    "CriterionEvidence",
    "CriterionResult",
    "HandoffFacts",
    "HandoffObservation",
    "ManifestRecord",
    "Observation",
    "Prepared",
    "SaveCallbacks",
    "Verdict",
    "manifest_record_data",
    "parse_manifest_record",
    "parse_record",
    "publish_manifest",
    "reconcile",
    "record_data",
    "report_event",
    "verify_saved_handoff",
]

Binding = attempt_records.Binding
Observation = attempt_records.Observation
Verdict = attempt_records.Verdict
CriterionResult = attempt_records.CriterionResult
CriterionEvidence = attempt_records.CriterionEvidence
HandoffFacts = attempt_records.HandoffFacts
HandoffObservation = attempt_records.HandoffObservation
Prepared = attempt_records.Prepared
AttemptRecord = attempt_records.AttemptRecord
ManifestRecord = attempt_records.ManifestRecord
manifest_record_data = attempt_records.manifest_record_data
parse_manifest_record = attempt_records.parse_manifest_record
record_data = attempt_records.record_data
parse_record = attempt_records.parse_record


@dataclasses.dataclass(frozen=True, kw_only=True)
class SaveCallbacks:
    """The host's atomic durable saves for manifest publication.

    Attributes:
        save_record: Persists one assignment's attempt record.
        save_manifest: Persists the run's manifest record.
    """

    save_record: Callable[[AttemptRecord], None]
    save_manifest: Callable[[ManifestRecord], None]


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
    attempt_records.check_record(record)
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


def _check_current_manifest(
    record: ManifestRecord,
    manifest: models.Manifest,
    current: models.Manifest | None,
) -> None:
    if record.pending is not None:
        if manifest != record.pending:
            raise models.InvalidRecordError(
                "Reconcile the pending manifest first"
            )
        if current not in (record.saved, record.pending):
            raise models.InvalidRecordError(
                "Pending manifest has been superseded"
            )
    elif current != record.saved:
        raise models.InvalidRecordError(
            "Saved manifest no longer matches state"
        )


def _deliver_manifest(
    store: storage.StateStore,
    record: ManifestRecord,
    manifest: models.Manifest,
    current: models.Manifest | None,
    save_manifest: Callable[[ManifestRecord], None],
) -> ManifestRecord:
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


def publish_manifest(
    store: storage.StateStore,
    record: ManifestRecord,
    manifest: models.Manifest,
    *,
    attempts: Mapping[str, AttemptRecord | None],
    callbacks: SaveCallbacks,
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
    attempt_records.check_manifest_record(record)
    manifest = records.parse_manifest(records.manifest_data(manifest))
    raw = json.dumps(records.manifest_data(manifest), ensure_ascii=True).encode(
        "ascii"
    )
    if len(raw) > models.MAX_MANIFEST_BYTES:
        raise models.InvalidRecordError("Manifest exceeds the size limit")
    if manifest.run_id != record.run_id:
        raise models.InvalidRecordError("Manifest record run mismatch")
    current = store.read_manifest(record.run_id)
    _check_current_manifest(record, manifest, current)
    if record.pending is None:
        if manifest == record.saved:
            return record
        if record.saved is not None:
            transitions.check_manifest_update(record.saved, manifest)
        _reconcile_run_attempts(
            store, record.saved, attempts, save_record=callbacks.save_record
        )
        record = dataclasses.replace(record, pending=manifest)
        callbacks.save_manifest(record)
    return _deliver_manifest(
        store, record, manifest, current, callbacks.save_manifest
    )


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
    attempt_records.check_record(record)
    if record.pending is not None:
        if (
            attempt_records.prepare(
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
            attempt_records.prepare(
                record.binding, observation, saved.report.sequence
            )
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
    prepared = attempt_records.prepare(record.binding, observation, sequence)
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
    attempt_records.check_record(record)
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

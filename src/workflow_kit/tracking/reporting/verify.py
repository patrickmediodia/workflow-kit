"""Read-only verification of a saved handoff receipt."""

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


def verify_handoff(
    store: storage.StateStore,
    *,
    run_id: str,
    parent_id: str,
    task_id: str,
    assignment_id: str,
    revision: int,
    sequence: int,
) -> models.Report:
    """Require the exact handoff and evidence references for host inspection.

    This verifies snapshot identity and evidence presence. The orchestrator
    still checks the evidence itself and applies the existing acceptance gates.

    Returns:
        The current handoff report matching the requested assignment and
        sequence.

    Raises:
        InvalidRecordError: The handoff is missing, stale or lacks required
            evidence references.
    """
    report = store.read_current_report(run_id, assignment_id)
    if report is None:
        raise models.InvalidRecordError("Manifest or report unavailable")
    if (
        report.parent_id != parent_id
        or report.task_id != task_id
        or report.revision != revision
        or report.sequence != sequence
    ):
        raise models.InvalidRecordError("Report does not match current handoff")
    if report.event is not models.Event.HANDOFF or report.handoff is None:
        raise models.InvalidRecordError("Handoff outcome unavailable")
    if report.handoff is models.Handoff.COMPLETED and not any(
        reference.strip() for reference in report.evidence
    ):
        raise models.InvalidRecordError("Handoff evidence unavailable")
    return report

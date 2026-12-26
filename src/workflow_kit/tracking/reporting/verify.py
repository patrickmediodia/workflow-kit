"""Read-only verification of a saved handoff receipt."""

import dataclasses

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


@dataclasses.dataclass(frozen=True, kw_only=True)
class HandoffIdentity:
    """The full identity of the handoff report that the host expects.

    Attributes:
        run_id: The run that holds the assignment.
        parent_id: The assignment's parent.
        task_id: The assigned task.
        assignment_id: The attempt that reported the handoff.
        revision: The assignment revision.
        sequence: The report sequence of the handoff.
    """

    run_id: str
    parent_id: str
    task_id: str
    assignment_id: str
    revision: int
    sequence: int


def verify_handoff(
    store: storage.StateStore, identity: HandoffIdentity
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
    report = store.read_current_report(identity.run_id, identity.assignment_id)
    if report is None:
        raise models.InvalidRecordError("Manifest or report unavailable")
    if (
        report.parent_id != identity.parent_id
        or report.task_id != identity.task_id
        or report.revision != identity.revision
        or report.sequence != identity.sequence
    ):
        raise models.InvalidRecordError("Report does not match current handoff")
    if report.event is not models.Event.HANDOFF or report.handoff is None:
        raise models.InvalidRecordError("Handoff outcome unavailable")
    if report.handoff is models.Handoff.COMPLETED and not any(
        reference.strip() for reference in report.evidence
    ):
        raise models.InvalidRecordError("Handoff evidence unavailable")
    return report

"""Read-only validation entry points for v1 structured tickets."""

from pathlib import Path

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.ticket_approvals import check_planning
from workflow_kit.ticket_context import TicketContext
from workflow_kit.ticket_schemas import v1_registry


def validate_planning(directory: Path) -> tuple[Diagnostic, ...]:
    """Validate a v1 planning handoff before rendering plan.md."""
    installation_errors = v1_registry().diagnostics
    if installation_errors:
        return tuple(sorted(set(installation_errors)))

    ctx = TicketContext(directory, require_rendered=False)
    if ctx.ticket:
        check_planning(ctx)
    return tuple(sorted(ctx.diagnostics))


def validate_ticket(directory: Path) -> tuple[Diagnostic, ...]:
    """Validate one explicit v1 ticket and return sorted diagnostics."""
    from workflow_kit.attempts import validate_attempts

    installation_errors = v1_registry().diagnostics
    if installation_errors:
        return tuple(sorted(set(installation_errors)))

    ctx = TicketContext(directory)
    if ctx.ticket:
        check_planning(ctx)
        validate_attempts(ctx)
    return tuple(sorted(ctx.diagnostics))

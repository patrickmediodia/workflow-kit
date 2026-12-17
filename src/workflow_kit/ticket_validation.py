"""Read-only validation entry points for v1 structured tickets."""

from pathlib import Path

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.ticket_schemas import v1_registry

_POLICY_PACKAGE = "workflow_kit_software_development"
_POLICY_MODULES = frozenset(
    f"{_POLICY_PACKAGE}.{module}"
    for module in (
        "attempts",
        "ticket_approvals",
        "ticket_context",
        "ticket_git",
        "ticket_planning",
    )
)


def _validate(
    directory: Path, *, require_rendered: bool
) -> tuple[Diagnostic, ...]:
    installation_errors = v1_registry().diagnostics
    if installation_errors:
        return tuple(sorted(set(installation_errors)))

    try:
        from workflow_kit_software_development.attempts import validate_attempts
        from workflow_kit_software_development.ticket_approvals import (
            check_planning,
        )
        from workflow_kit_software_development.ticket_context import (
            TicketContext,
        )
    except ModuleNotFoundError as error:
        if error.name is None or error.name not in _POLICY_MODULES:
            raise
        return (
            Diagnostic(
                error.name.replace(".", "/") + ".py",
                "",
                "installed workflow policy module is missing",
            ),
        )

    ctx = TicketContext(directory, require_rendered=require_rendered)
    if ctx.ticket:
        check_planning(ctx)
        if require_rendered:
            validate_attempts(ctx)
    return tuple(sorted(ctx.diagnostics))


def validate_planning(directory: Path) -> tuple[Diagnostic, ...]:
    """Validate a v1 planning handoff before rendering plan.md."""
    return _validate(directory, require_rendered=False)


def validate_ticket(directory: Path) -> tuple[Diagnostic, ...]:
    """Validate one explicit v1 ticket and return sorted diagnostics."""
    return _validate(directory, require_rendered=True)

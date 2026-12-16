"""Bind v1 ticket checks to the installed software development contracts."""

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import SchemaRegistry


def v1_registry() -> SchemaRegistry:
    """Load the workflow's full schema set on first validation."""
    from workflow_kit_software_development import contracts

    return contracts.v1_registry()


def schema_diagnostics(
    name: str, path: str, record: object
) -> tuple[Diagnostic, ...]:
    """Check live or historical ticket data against the workflow's schema."""
    return v1_registry().check(name, path, record)

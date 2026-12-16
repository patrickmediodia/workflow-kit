"""Bind v1 ticket checks to the installed software development contracts."""

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import SchemaRegistry

_WORKFLOW_PACKAGE = "workflow_kit_software_development"


def v1_registry() -> SchemaRegistry:
    """Load the workflow's full schema set on first validation."""
    try:
        from workflow_kit_software_development.contracts import (
            v1_registry as load_registry,
        )
    except ModuleNotFoundError as error:
        if error.name == _WORKFLOW_PACKAGE:
            path = _WORKFLOW_PACKAGE
            reason = "installed workflow package is missing"
        elif error.name == f"{_WORKFLOW_PACKAGE}.contracts":
            path = f"{_WORKFLOW_PACKAGE}/contracts.py"
            reason = "installed workflow contract module is missing"
        else:
            raise
        return SchemaRegistry.unavailable((Diagnostic(path, "", reason),))

    return load_registry()


def schema_diagnostics(
    name: str, path: str, record: object
) -> tuple[Diagnostic, ...]:
    """Check live or historical ticket data against the workflow's schema."""
    return v1_registry().check(name, path, record)

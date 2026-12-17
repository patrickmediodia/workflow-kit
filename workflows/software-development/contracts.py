"""Installed v1 contract inventory for the software development workflow."""

from importlib.resources import files
from threading import Lock
from zipfile import BadZipFile

from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import SchemaRegistry

_SCHEMA_NAMES = (
    "acceptance-criteria",
    "checks",
    "ci",
    "classification",
    "common",
    "implementation-summary",
    "problem-statement",
    "publication",
    "research",
    "review-brief",
    "review-report",
    "risk-assessment",
    "self-review",
    "synthesis",
    "technical-plan",
    "ticket",
    "user-stories",
)
_SCHEMA_ID_ROOT = (
    "https://github.com/patrickmediodia/workflow-kit/"
    "schemas/software-development/v1"
)
_REQUIRED_FORMATS = ("date-time", "uri")

_registry: SchemaRegistry | None = None
_registry_lock = Lock()


def v1_registry() -> SchemaRegistry:
    """Load the complete v1 registry and cache it only after a clean check."""
    global _registry
    with _registry_lock:
        if _registry is not None:
            return _registry

        package = "workflow_kit_software_development"
        try:
            directory = files(package).joinpath("schemas", "v1")
        except OSError, BadZipFile:
            return SchemaRegistry.unavailable(
                (
                    Diagnostic(
                        f"{package}/schemas/v1",
                        "",
                        "cannot access schema directory",
                    ),
                )
            )
        expected = {
            name: (
                f"{name}.schema.json",
                f"{_SCHEMA_ID_ROOT}/{name}.schema.json",
            )
            for name in _SCHEMA_NAMES
        }
        registry = SchemaRegistry.load(directory, expected, _REQUIRED_FORMATS)
        if not registry.diagnostics:
            _registry = registry
        return registry


def schema_diagnostics(
    name: str, path: str, record: object
) -> tuple[Diagnostic, ...]:
    """Check live or historical ticket data against the workflow's schema."""
    return v1_registry().check(name, path, record)

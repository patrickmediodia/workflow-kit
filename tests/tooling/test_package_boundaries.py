"""Enforce the dependency direction of the installed workflow packages."""

import ast
from collections.abc import Iterator
import pathlib
import sys

import pytest

_PACKAGE_ROOT = pathlib.Path(__file__).resolve().parents[2] / "src/workflow_kit"
# Prefixes cover child modules and symbols imported from a module.
_INTERNAL = {
    "manager.catalog": ("manager.releases",),
    "manager.checkout": (
        "manager.folders",
        "manager.manifest",
        "manager.permissions",
        "manager.project",
        "manager.roles",
        "manager.transaction",
    ),
    "manager.cli": (
        "manager.catalog",
        "manager.checkout",
        "manager.gitignore",
        "manager.manifest",
        "manager.permissions",
        "manager.project",
        "manager.releases",
        "manager.roles",
        "manager.transaction",
    ),
    "manager.conflicts": (
        "manager.folders",
        "manager.manifest",
        "manager.roles",
        "manager.transaction",
    ),
    "manager.contents": (
        "manager.manifest",
        "manager.permissions",
        "manager.releases",
        "manager.roles",
        "manager.skills",
    ),
    "manager.folders": (
        "manager.ignores",
        "manager.manifest",
    ),
    "manager.gitignore": (),
    "manager.ignores": (),
    "manager.manifest": (
        "manager.gitignore",
        "manager.skills",
        "manager.permissions",
        "manager.releases",
        "manager.roles",
    ),
    "manager.permissions": (),
    "manager.project": (
        "manager.conflicts",
        "manager.contents",
        "manager.folders",
        "manager.gitignore",
        "manager.ignores",
        "manager.skills",
        "manager.manifest",
        "manager.permissions",
        "manager.roles",
        "manager.transaction",
    ),
    "manager.releases": (
        "manager.permissions",
        "manager.roles",
        "manager.skills",
    ),
    "manager.roles": ("manager.ignores",),
    "manager.skills": ("manager.ignores",),
    "manager.transaction": ("manager.manifest",),
    "tracking.state.models": (),
    "tracking.state.records": ("tracking.state.models",),
    "tracking.state.decisions": (
        "tracking.state.models",
        "tracking.state.records",
    ),
    "tracking.state.transitions": (
        "tracking.state.decisions",
        "tracking.state.models",
        "tracking.state.records",
    ),
    "tracking.persistence": ("tracking.state", "tracking.persistence"),
    "tracking.reporting": (
        "tracking.state",
        "tracking.persistence",
        "tracking.reporting",
    ),
    "monitoring.backend": ("tracking.state", "tracking.persistence"),
    "monitoring.cli": (
        "tracking.state",
        "tracking.persistence",
        "monitoring.backend",
        "monitoring.export",
        "monitoring.export_folder",
    ),
    "monitoring.export": (
        "tracking.state",
        "monitoring.backend",
        "monitoring.export_folder",
        "monitoring.names",
    ),
    "monitoring.export_folder": ("tracking.state", "tracking.persistence"),
    "monitoring.names": ("monitoring.backend",),
    "monitoring.tui": (
        "tracking.state",
        "monitoring.backend",
        "monitoring.names",
        "monitoring.tui",
    ),
}
_EXTERNAL = {
    "monitoring.backend": {"watchfiles"},
    "monitoring.tui": {"rich", "textual"},
}
_STATE_INFRASTRUCTURE = {
    "fcntl",
    "os",
    "pathlib",
    "socket",
    "time",
    "watchfiles",
}


def _within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(f"{prefix}.")


def _imports(tree: ast.AST) -> Iterator[tuple[str, ast.AST]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "Use absolute package imports"
            assert node.module is not None
            for alias in node.names:
                yield f"{node.module}.{alias.name}", node


@pytest.mark.parametrize(
    "source",
    sorted(_PACKAGE_ROOT.rglob("*.py")),
    ids=lambda path: str(path.relative_to(_PACKAGE_ROOT)),
)
def test_dependency_direction(source: pathlib.Path) -> None:
    """Each layer may import only its declared dependencies."""
    name = ".".join(source.relative_to(_PACKAGE_ROOT).with_suffix("").parts)
    tree = ast.parse(source.read_text())
    allowed = next(
        (
            dependencies
            for layer, dependencies in _INTERNAL.items()
            if _within(name, layer)
        ),
        (),
    )
    external = next(
        (
            dependencies
            for layer, dependencies in _EXTERNAL.items()
            if _within(name, layer)
        ),
        set(),
    )
    deferred = {
        descendant
        for statement in tree.body
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef))
        for descendant in ast.walk(statement)
    }
    for imported, node in _imports(tree):
        root = imported.split(".")[0]
        if root == "workflow_kit":
            target = imported.removeprefix("workflow_kit.")
            lazy_ui = (
                name == "monitoring.cli"
                and _within(target, "monitoring.tui")
                and node in deferred
            )
            assert lazy_ui or any(
                _within(target, layer) for layer in allowed
            ), f"{name} must not import {imported}"
        else:
            assert root in sys.stdlib_module_names or root in external, (
                f"{name} must not import {imported}"
            )
            if _within(name, "tracking.state"):
                assert root not in _STATE_INFRASTRUCTURE, (
                    f"State must avoid infrastructure import {imported}"
                )


@pytest.mark.parametrize(
    "source", sorted((_PACKAGE_ROOT / "tracking/state").glob("*.py"))
)
def test_state_has_no_disk_or_clock_access(source: pathlib.Path) -> None:
    """State parses supplied values without consulting a clock or disk."""
    for node in ast.walk(ast.parse(source.read_text())):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != "open"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"now", "utcnow", "today", "open"}

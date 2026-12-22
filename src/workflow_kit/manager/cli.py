"""Manage a project's versioned Workflow Kit installation."""

import argparse
from collections.abc import Sequence
import importlib.metadata
import pathlib
import sys

from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import transaction


def _project_argument(parser: argparse.ArgumentParser) -> None:
    """Add the common project location option."""
    parser.add_argument(
        "--project",
        type=pathlib.Path,
        default=pathlib.Path("."),
        help="Project directory (default: current directory).",
    )


def _apply_argument(parser: argparse.ArgumentParser) -> None:
    """Add the explicit application option for project changes."""
    parser.add_argument(
        "--apply", action="store_true", help="Apply the previewed changes."
    )


def _selection_arguments(parser: argparse.ArgumentParser) -> None:
    """Add release approval and optional component selection arguments."""
    parser.add_argument(
        "--approved-commit", help="Full maintainer-approved commit SHA."
    )
    for component in manifest.COMPONENTS:
        parser.add_argument(
            f"--{component}",
            action=argparse.BooleanOptionalAction,
            default=None,
            help=f"Enable or disable {component}; preserve existing selection.",
        )


def _parser() -> argparse.ArgumentParser:
    """Configure the manager command line.

    Returns:
        The argument parser.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {importlib.metadata.version('workflow-kit')}",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("versions", help="List published stable versions.")
    init = commands.add_parser(
        "init", help="Preview or install a published release."
    )
    _project_argument(init)
    _apply_argument(init)
    init.add_argument(
        "--version",
        dest="release_version",
        help="Select a published release tag.",
    )
    _selection_arguments(init)
    upgrade = commands.add_parser(
        "upgrade", help="Switch to the latest newer published release."
    )
    use = commands.add_parser("use", help="Switch to a published release.")
    use.add_argument("release_version", help="Published release tag.")
    for switch in (upgrade, use):
        _project_argument(switch)
        _apply_argument(switch)
        _selection_arguments(switch)
    for command, help_text in (
        ("rollback", "Restore the preceding verified release selection."),
        ("uninstall", "Remove unchanged managed files."),
        ("eject", "Keep the guidance as editable project documentation."),
    ):
        operation = commands.add_parser(command, help=help_text)
        _project_argument(operation)
        _apply_argument(operation)
    status = commands.add_parser(
        "status", help="Inspect the local installation."
    )
    _project_argument(status)
    status.add_argument(
        "--check",
        action="store_true",
        help="Also check for available releases.",
    )
    recovery = commands.add_parser(
        "recover",
        help="Recover an interrupted transaction after its process exits.",
    )
    _project_argument(recovery)
    _apply_argument(recovery)
    return parser


def _versions() -> None:
    """Print the published release catalog."""
    available = releases.list_releases()
    for release in available:
        print(release.version)
    if not available:
        print("No published stable releases.")


def _present(plan: transaction.Plan, *, apply: bool) -> None:
    """Print the change preview and apply it only if requested."""
    lines = plan.describe()
    for line in lines:
        print(line)
    if not lines:
        print("No changes.")
    if apply:
        warning = plan.execute()
        if warning:
            print(f"Warning: {warning}", file=sys.stderr)
        print("Complete.")
    else:
        print("Preview only. Use --apply to apply changes.")


def _components(
    args: argparse.Namespace, current: tuple[str, ...]
) -> tuple[str, ...]:
    """Resolve explicit component choices against the current selection.

    Returns:
        The selected components in manifest order.
    """
    return tuple(
        component
        for component in manifest.COMPONENTS
        if getattr(args, component) is True
        or (getattr(args, component) is None and component in current)
    )


def _pin(
    release: releases.Release,
    approved: str | None,
    installed: manifest.Manifest | None,
) -> releases.ReleasePin:
    """Honor recorded pins when selecting a previously known version.

    Returns:
        The verified-approval candidate pin.

    Raises:
        manifest.ProjectError: The requested SHA conflicts with recorded state.
    """
    if installed is not None:
        for known in (installed.selection, installed.previous):
            if known is None or release.version != known.pin.version:
                continue
            if approved is not None and approved != known.pin.commit:
                raise manifest.ProjectError(
                    "Recorded release pin cannot change."
                )
            approved = known.pin.commit
    return releases.approved_pin(release, approved)


def _contents(selection: manifest.Selection) -> dict[str, bytes]:
    """Acquire the exact selected files from a verified release.

    Returns:
        Selected files at their original release paths.
    """
    return releases.load_release(
        selection.pin,
        templates="templates" in selection.components,
        github="github" in selection.components,
        codex="codex" in selection.components,
    )


def _init(target: project.Project, args: argparse.Namespace) -> None:
    """Prepare and optionally install a verified published release."""
    installed = target.installed_manifest()
    requested = args.release_version
    current: tuple[str, ...] = ()
    if installed is not None:
        requested = requested or installed.selection.pin.version
        current = installed.selection.components
    release = releases.select_release(releases.list_releases(), requested)
    pin = _pin(release, args.approved_commit, installed)
    selection = manifest.Selection(pin, _components(args, current))
    contents = _contents(selection)
    print(f"Release: {pin.version} ({pin.commit})")
    _present(target.plan_init(selection, contents), apply=args.apply)


def _installed(target: project.Project) -> manifest.Manifest:
    """Require a current managed installation.

    Returns:
        The current installation.

    Raises:
        manifest.ProjectError: There is no managed installation.
    """
    installed = target.installed_manifest()
    if installed is None:
        raise manifest.ProjectError("Workflow Kit is not installed. Run init.")
    return installed


def _switch(target: project.Project, args: argparse.Namespace) -> None:
    """Prepare a verified upgrade or explicit version/component switch.

    Raises:
        manifest.ProjectError: A component change requires an explicit switch.
    """
    installed = _installed(target)
    catalog = releases.list_releases()
    requested = args.release_version if args.command == "use" else None
    release = releases.select_release(catalog, requested)
    if args.command == "upgrade" and releases.version_key(
        release.version
    ) <= releases.version_key(installed.selection.pin.version):
        release = releases.select_release(
            catalog, installed.selection.pin.version
        )
        if _components(args, installed.selection.components) != (
            installed.selection.components
        ):
            raise manifest.ProjectError(
                "No newer release. Use the installed version to change "
                "components."
            )
        print("No newer published release.")
    pin = _pin(release, args.approved_commit, installed)
    selection = manifest.Selection(
        pin, _components(args, installed.selection.components)
    )
    print(f"Release: {pin.version} ({pin.commit})")
    _present(
        target.plan_switch(installed, selection, _contents(selection)),
        apply=args.apply,
    )


def _rollback(target: project.Project, *, apply: bool) -> None:
    """Restore the preceding selection after re-verifying its release.

    Raises:
        manifest.ProjectError: No preceding selection exists.
    """
    installed = _installed(target)
    previous = installed.previous
    if previous is None:
        raise manifest.ProjectError("No preceding successful selection.")
    release = releases.select_release(
        releases.list_releases(), previous.pin.version
    )
    pin = _pin(release, previous.pin.commit, installed)
    selection = manifest.Selection(pin, previous.components)
    print(f"Release: {pin.version} ({pin.commit})")
    _present(
        target.plan_switch(installed, selection, _contents(selection)),
        apply=apply,
    )


def _exit(target: project.Project, *, eject: bool, apply: bool) -> None:
    """Preview or apply an offline exit from manager ownership."""
    installed = _installed(target)
    plan = target.plan_exit(installed, eject=eject)
    if not eject:
        for change in plan.changes:
            if change.before is not None and change.before == change.after:
                print(f"Preserve modified: {change.path}")
    _present(plan, apply=apply)


def _status(target: project.Project, *, check: bool) -> None:
    """Report local installation details and optional update availability."""
    installed = target.installed_manifest()
    if installed is None:
        print("Workflow Kit is not installed.")
        legacy = target.legacy_paths()
        if legacy:
            print("Possible copy-based adoption: " + ", ".join(legacy))
    else:
        print(
            f"Installed: {installed.selection.pin.version} "
            f"({installed.selection.pin.commit})"
        )
        print(
            "Components: "
            + (", ".join(installed.selection.components) or "default")
        )
        drift = target.drift(installed)
        for line in drift:
            print(line)
        if not drift:
            print("Managed files and marker match the manifest.")
    if check:
        catalog = releases.list_releases()
        if catalog:
            latest = releases.select_release(catalog)
            print(f"Latest published release: {latest.version}")
            if installed is not None and releases.version_key(
                latest.version
            ) > releases.version_key(installed.selection.pin.version):
                print("Update available.")
        else:
            print("No published stable releases.")


def _recover(target: project.Project, *, apply: bool) -> None:
    """Preview or restore the pre-operation file snapshots."""
    changes, _ = transaction.recovery_plan(target.root)
    for change in changes:
        print(f"Restore prior state: {change.path}")
    if not changes:
        print("Finish transaction cleanup.")
    if apply:
        transaction.recover(target.root)
        print("Recovery complete.")
    else:
        print(
            "Preview only. Use --apply after confirming the interrupted "
            "process has stopped."
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Workflow Kit manager command line.

    Returns:
        Zero on success or one for a release or project operation error.
    """
    args = _parser().parse_args(argv)
    try:
        if args.command == "versions":
            _versions()
        else:
            target = project.Project(args.project)
            if args.command == "init":
                _init(target, args)
            elif args.command in ("upgrade", "use"):
                _switch(target, args)
            elif args.command == "rollback":
                _rollback(target, apply=args.apply)
            elif args.command in ("uninstall", "eject"):
                _exit(target, eject=args.command == "eject", apply=args.apply)
            elif args.command == "status":
                _status(target, check=args.check)
            elif args.command == "recover":
                _recover(target, apply=args.apply)
    except (ValueError, OSError, KeyboardInterrupt) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0

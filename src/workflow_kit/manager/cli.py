"""Manage a project's versioned Workflow Kit installation."""

import argparse
from collections.abc import Callable, Mapping, Sequence
import importlib.metadata
import pathlib
import sys

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import checkout
from workflow_kit.manager import gitignore
from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import transaction

_NO_HOSTS = "none"
_SETUP_GUIDE = (
    f"https://github.com/{releases.REPOSITORY}/blob/main/docs/setup/README.md"
)
_SWITCHES = tuple(
    name for name in manifest.COMPONENTS if name not in roles.HOSTS
)
_SWITCH_HELP = {
    manifest.LOCAL_ROLES: "Keep worker roles out of Git, so each clone creates "
    "its own with workflow-kit roles",
    manifest.LOCAL: "Keep the .claude, .codex and .agents folders out of Git, "
    "and install the kit's skills, so each clone fetches its own with "
    "workflow-kit roles",
    permissions.COMPONENT: "Let the hosts run listed GitHub reads without "
    "asking",
}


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
    parser.add_argument(
        "--host",
        action="extend",
        nargs="+",
        choices=(*roles.offered(), _NO_HOSTS),
        help="Install worker roles for exactly these hosts, or none "
        "(default: keep the current hosts).",
    )
    for component in _SWITCHES:
        summary = _SWITCH_HELP.get(component, f"Enable or disable {component}")
        parser.add_argument(
            f"--{component}",
            dest=component,
            action=argparse.BooleanOptionalAction,
            default=None,
            help=f"{summary} (default: keep the current choice).",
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
    use = commands.add_parser(
        "use",
        help="Change the release, hosts, templates, local files or GitHub "
        "reads.",
        # The generated usage puts the release last, where --host takes it.
        usage="%(prog)s [release_version] [options]",
    )
    use.add_argument(
        "release_version",
        nargs="?",
        help="Published release tag, given before --host "
        "(default: keep the installed release).",
    )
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
    role_files = commands.add_parser(
        "roles",
        help="Create or refresh the worker roles of an installed project or "
        "a Workflow Kit checkout, and the skills of a --local project.",
    )
    _project_argument(role_files)
    _apply_argument(role_files)
    role_files.add_argument(
        f"--{permissions.COMPONENT}",
        dest=permissions.COMPONENT,
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Add or remove the GitHub read permission files. Only in a "
        "Workflow Kit checkout (default: refresh the ones that exist).",
    )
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
    available = release_catalog.list_releases()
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
        The selected components in manifest order. Without a host, GitHub
        read permissions turn off.

    Raises:
        manifest.ProjectError: GitHub reads were requested without a host.
    """
    chosen = set(current)
    for name in _SWITCHES:
        choice = getattr(args, name)
        if choice is not None:
            (chosen.add if choice else chosen.discard)(name)
    if args.host is not None:
        chosen = chosen.difference(roles.HOSTS).union(args.host)
    if chosen.isdisjoint(roles.HOSTS):
        if getattr(args, permissions.COMPONENT):
            options = " or ".join(f"--host {host}" for host in roles.offered())
            raise manifest.ProjectError(
                f"--{permissions.COMPONENT} needs a host. Add {options}."
            )
        chosen.discard(permissions.COMPONENT)
    if manifest.LOCAL in chosen:
        chosen.discard(manifest.LOCAL_ROLES)
        if permissions.COMPONENT in chosen:
            raise manifest.ProjectError(
                f"--{manifest.LOCAL} cannot be used with GitHub reads, because "
                "each clone would fetch its own permissions without asking. "
                f"Add --no-{permissions.COMPONENT} to keep --{manifest.LOCAL},"
                f" or --no-{manifest.LOCAL} to use GitHub reads."
            )
    return tuple(name for name in manifest.COMPONENTS if name in chosen)


def _note_local_roles(
    args: argparse.Namespace, selection: manifest.Selection
) -> None:
    """Say why a local roles option changes nothing under the local setting."""
    choice = getattr(args, manifest.LOCAL_ROLES)
    if choice is None or not selection.local:
        return
    option, goal, instead = (
        (
            manifest.LOCAL_ROLES,
            "keep only the roles out of Git",
            f"--no-{manifest.LOCAL} --{manifest.LOCAL_ROLES}",
        )
        if choice
        else (
            f"no-{manifest.LOCAL_ROLES}",
            "commit the roles",
            f"--no-{manifest.LOCAL}",
        )
    )
    print(
        f"Note: --{option} has no effect, because --{manifest.LOCAL} keeps "
        f"the roles out of Git. To {goal}, use {instead}."
    )


def _pin(
    release: release_catalog.Release,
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
    return release_catalog.approved_pin(release, approved)


def _contents(selection: manifest.Selection) -> dict[str, bytes]:
    """Name the release, then acquire the files the selection needs.

    Returns:
        Selected files at their original release paths.
    """
    print(f"Release: {selection.pin.version} ({selection.pin.commit})")
    return releases.load_release(selection.pin, selection.components)


def _selection_contents(selection: manifest.Selection) -> dict[str, bytes]:
    """Acquire a release that init or a change is about to select.

    Returns:
        Selected files at their original release paths.

    Raises:
        releases.ReleaseError: The release does not support the selection.
    """
    contents = _contents(selection)
    if selection.local:
        releases.require_session_start(selection.pin, contents)
    return contents


def _host_list(hosts: Sequence[str]) -> str:
    """Format hosts for display.

    Returns:
        The host names, or none.
    """
    return ", ".join(hosts) or _NO_HOSTS


def _print_commands(label: str, commands: Mapping[str, Sequence[str]]) -> None:
    """List commands by host, combining hosts that have the same ones."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for host, listed in commands.items():
        if listed:
            groups.setdefault(tuple(listed), []).append(roles.HOSTS[host].label)
    for listed, hosts in groups.items():
        print(f"{label} in {' and '.join(hosts)}:")
        for command in listed:
            print(f"  {command}")


def _print_reads(
    target: project.Project,
    selection: manifest.Selection,
    installed: manifest.Manifest | None,
    contents: Mapping[str, bytes],
) -> None:
    """Show the GitHub reads choice, and every command it adds or removes.

    Projects that never turn it on see nothing.
    """
    was_on = installed is not None and installed.selection.github_reads
    if not selection.github_reads:
        if was_on:
            print("GitHub reads: no (was: yes)")
        return
    note = "" if installed is None or was_on else " (was: no)"
    print(f"GitHub reads: yes{note}")
    listed = permissions.commands(contents[permissions.SOURCE])
    before: dict[str, tuple[str, ...]] = dict.fromkeys(selection.hosts, ())
    if installed is not None:
        current = target.installed_reads(installed)
        before.update((host, current) for host in installed.selection.hosts)
    _print_commands(
        "Newly allowed without asking",
        {
            host: [name for name in listed if name not in before[host]]
            for host in selection.hosts
        },
    )
    _print_commands(
        "No longer allowed without asking",
        {
            host: [name for name in before[host] if name not in listed]
            for host in selection.hosts
        },
    )


def _print_choices(
    target: project.Project,
    selection: manifest.Selection,
    installed: manifest.Manifest | None,
    contents: Mapping[str, bytes],
) -> None:
    """Show the resulting choices, with any Claude Code note.

    Projects that commit their roles see nothing about local roles.
    """
    note = ""
    if installed is None:
        if not selection.hosts:
            options = " or ".join(f"--host {host}" for host in roles.offered())
            note = f" (add worker roles with {options})"
    elif selection.hosts != installed.selection.hosts:
        note = f" (was: {_host_list(installed.selection.hosts)})"
    print(f"Hosts: {_host_list(selection.hosts)}{note}")
    _print_local(selection, installed)
    _print_reads(target, selection, installed, contents)
    has_rule = not roles.rules(("claude",)).keys().isdisjoint(contents)
    _print_import_note(target, selection, has_rule)


def _print_local(
    selection: manifest.Selection, installed: manifest.Manifest | None
) -> None:
    """Show what Git stops or starts tracking.

    Projects that commit their roles see nothing.
    """
    was = None if installed is None else installed.selection
    was_local = was is not None and was.local
    if selection.local:
        note = "" if was is None or was_local else " (was: no)"
        print(f"Local: yes{note}")
        if not was_local:
            print(
                f"Note: {gitignore.PATH} will ignore "
                f"{', '.join(gitignore.FOLDERS)}. To add your own new file "
                "there, use git add -f."
            )
    else:
        if was_local:
            print("Local: no (was: yes)")
        if selection.local_roles:
            added = was is not None and not was.local_roles
            print(f"Local roles: yes{' (was: no)' if added else ''}")
        elif was is not None and was.local_roles and not was_local:
            print("Local roles: no (was: yes)")
    if (
        selection.local_roles
        and was is not None
        and not was.local_roles
        and was.hosts
        and selection.hosts
    ):
        section = (
            "keep-host-files-out-of-git"
            if selection.local
            else "keep-roles-out-of-git"
        )
        print(
            "Note: Git still tracks any roles that were committed. For the "
            f"commands to stop tracking them, see {_SETUP_GUIDE}#{section}"
        )


def _print_import_note(
    target: project.Project, selection: manifest.Selection, has_rule: bool
) -> None:
    """Say how to make Claude Code load AGENTS.md, if it may not."""
    if "claude" not in selection.hosts:
        return
    name = target.claude_file_without_import()
    if name is None:
        return
    subject = "your own instructions in " if has_rule else ""
    print(
        f"Note: Claude Code may not load {subject}AGENTS.md because "
        f"this project has {name}. Add this line to CLAUDE.md in the "
        "project root (create it if needed): @AGENTS.md"
    )


def _init(target: project.Project, args: argparse.Namespace) -> None:
    """Prepare and optionally install a verified published release."""
    installed = target.installed_manifest()
    requested = args.release_version
    current: tuple[str, ...] = ()
    if installed is not None:
        requested = requested or installed.selection.pin.version
        current = installed.selection.components
    release = release_catalog.select_release(
        release_catalog.list_releases(), requested
    )
    pin = _pin(release, args.approved_commit, installed)
    selection = manifest.Selection(pin, _components(args, current))
    _note_local_roles(args, selection)
    contents = _selection_contents(selection)
    plan = target.plan_init(selection, contents)
    _print_choices(target, selection, installed, contents)
    _present(plan, apply=args.apply)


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


def _change(
    target: project.Project,
    installed: manifest.Manifest,
    selection: manifest.Selection,
    *,
    apply: bool,
) -> None:
    """Preview or apply a different selection for an installation."""
    contents = _selection_contents(selection)
    plan = target.plan_switch(installed, selection, contents)
    _print_choices(target, selection, installed, contents)
    _present(plan, apply=apply)


def _switch(target: project.Project, args: argparse.Namespace) -> None:
    """Prepare a verified upgrade or explicit version/component switch.

    Raises:
        manifest.ProjectError: A component change requires an explicit switch.
    """
    installed = _installed(target)
    catalog = release_catalog.list_releases()
    requested = None
    if args.command == "use":
        requested = args.release_version or installed.selection.pin.version
    release = release_catalog.select_release(catalog, requested)
    if args.command == "upgrade" and releases.version_key(
        release.version
    ) <= releases.version_key(installed.selection.pin.version):
        release = release_catalog.select_release(
            catalog, installed.selection.pin.version
        )
        if _components(args, installed.selection.components) != (
            installed.selection.components
        ):
            raise manifest.ProjectError(
                "No newer release. To change hosts, templates, local roles or "
                "GitHub reads, run workflow-kit use with the same options."
            )
        print("No newer published release.")
    pin = _pin(release, args.approved_commit, installed)
    selection = manifest.Selection(
        pin, _components(args, installed.selection.components)
    )
    _note_local_roles(args, selection)
    _change(target, installed, selection, apply=args.apply)


def _rollback(target: project.Project, *, apply: bool) -> None:
    """Restore the preceding selection after re-verifying its release.

    Raises:
        manifest.ProjectError: No preceding selection exists.
    """
    installed = _installed(target)
    previous = installed.previous
    if previous is None:
        raise manifest.ProjectError("No preceding successful selection.")
    release = release_catalog.select_release(
        release_catalog.list_releases(), previous.pin.version
    )
    pin = _pin(release, previous.pin.commit, installed)
    selection = manifest.Selection(pin, previous.components)
    _change(target, installed, selection, apply=apply)


def _exit(target: project.Project, *, eject: bool, apply: bool) -> None:
    """Preview or apply an offline exit from manager ownership."""
    installed = _installed(target)
    plan = target.plan_exit(installed, eject=eject)
    grants = installed.selection.permission_files
    kept = [
        change.path
        for change in plan.changes
        if change.before is not None and change.before == change.after
    ]
    if not eject:
        for path in kept:
            print(f"Preserve modified: {path}")
            if path in grants:
                print(
                    f"Note: {path} may still allow commands without asking. "
                    "Review it, and delete it if you do not need it."
                )
    elif grants:
        print(
            "Note: GitHub read permissions stay active. To turn them off, "
            f"delete {', '.join(grants)}."
        )
    _present(plan, apply=apply)


def _role_contents(selection: manifest.Selection) -> dict[str, bytes]:
    """Acquire the recorded release when local roles need its content.

    Returns:
        Selected files at their original release paths.

    Raises:
        manifest.ProjectError: The release could not be read.
    """
    try:
        return _contents(selection)
    except releases.ReleaseError as error:
        raise manifest.ProjectError(
            f"Could not get the {project.fetched_kinds(selection)} from "
            f"GitHub: {error}"
        ) from error


def _roles(
    target: project.Project, *, github_reads: bool | None, apply: bool
) -> None:
    """Create or refresh the roles of an installation or a kit checkout.

    Raises:
        manifest.ProjectError: An installation was asked to change its GitHub
            read permissions.
    """
    installed = target.installed_manifest()
    if installed is None:
        plan = checkout.plan_checkout_roles(target, github_reads=github_reads)
        _print_checkout_reads(target, plan)
    elif github_reads is None:
        plan = target.plan_roles(installed, _role_contents)
    else:
        option = "" if github_reads else "no-"
        raise manifest.ProjectError(
            "This project has a managed installation. Run workflow-kit use "
            f"--{option}{permissions.COMPONENT} instead."
        )
    _present(plan, apply=apply)


def _print_checkout_reads(
    target: project.Project, plan: transaction.Plan
) -> None:
    """List every command if a checkout's permission files are written."""
    written = {
        change.path
        for change in plan.changes
        if change.after is not None and change.before != change.after
    }
    hosts = [
        host
        for host in roles.offered()
        if not written.isdisjoint(permissions.destinations((host,)))
    ]
    if hosts:
        sources = checkout.checkout_sources(target, (permissions.SOURCE,))
        listed = permissions.commands(sources[permissions.SOURCE])
        _print_commands("Allowed without asking", dict.fromkeys(hosts, listed))


def _print_selection(selection: manifest.Selection) -> None:
    """Show the release and choices that an installation records."""
    print(f"Installed: {selection.pin.version} ({selection.pin.commit})")
    print(f"Hosts: {_host_list(selection.hosts)}")
    if selection.local:
        print("Local: yes")
    elif selection.local_roles:
        print("Local roles: yes")
    if selection.github_reads:
        print("GitHub reads: yes")
    components = [
        name
        for name in selection.components
        if name
        not in (
            *roles.HOSTS,
            manifest.LOCAL_ROLES,
            manifest.LOCAL,
            permissions.COMPONENT,
        )
    ]
    print(f"Components: {', '.join(components) or 'default'}")


def _print_files(target: project.Project, installed: manifest.Manifest) -> None:
    """Show how the project's files differ from what is installed."""
    drift = target.drift(installed)
    for line in drift:
        print(line)
    outdated = target.outdated_roles(installed)
    for line in outdated:
        print(line)
    if outdated:
        kinds = project.fetched_kinds(installed.selection)
        print(f"To create or refresh {kinds}, run: workflow-kit roles --apply")
    if not drift and not outdated:
        print("Managed files and marker match the manifest.")
    if installed.selection.local:
        _print_import_note(target, installed.selection, False)


def _print_update(installed: manifest.Manifest | None) -> None:
    """Show the latest published release, and whether it is newer."""
    catalog = release_catalog.list_releases()
    if not catalog:
        print("No published stable releases.")
        return
    latest = release_catalog.select_release(catalog)
    print(f"Latest published release: {latest.version}")
    if installed is not None and releases.version_key(
        latest.version
    ) > releases.version_key(installed.selection.pin.version):
        print("Update available.")


def _status(target: project.Project, *, check: bool) -> None:
    """Report local installation details and optional update availability."""
    installed = target.installed_manifest()
    if installed is None:
        print("Workflow Kit is not installed.")
        legacy = target.legacy_paths()
        if legacy:
            print("Possible copy-based adoption: " + ", ".join(legacy))
    else:
        _print_selection(installed.selection)
        _print_files(target, installed)
    if check:
        _print_update(installed)


def _recover(target: project.Project, *, apply: bool) -> None:
    """Preview or restore the pre-operation file snapshots."""
    lines = transaction.recovery_plan(target.root).describe()
    for line in lines:
        print(line)
    if not lines:
        print("Finish transaction cleanup.")
    if apply:
        transaction.recover(target.root)
        print("Recovery complete.")
    else:
        print(
            "Preview only. Use --apply after confirming the interrupted "
            "process has stopped."
        )


_PROJECT_COMMANDS: Mapping[
    str, Callable[[project.Project, argparse.Namespace], None]
] = {
    "init": _init,
    "upgrade": _switch,
    "use": _switch,
    "rollback": lambda target, args: _rollback(target, apply=args.apply),
    "uninstall": lambda target, args: _exit(
        target, eject=False, apply=args.apply
    ),
    "eject": lambda target, args: _exit(target, eject=True, apply=args.apply),
    "roles": lambda target, args: _roles(
        target,
        github_reads=getattr(args, permissions.COMPONENT),
        apply=args.apply,
    ),
    "status": lambda target, args: _status(target, check=args.check),
    "recover": lambda target, args: _recover(target, apply=args.apply),
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Workflow Kit manager command line.

    Returns:
        Zero on success or one for a release or project operation error.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    hosts = getattr(args, "host", None) or ()
    if _NO_HOSTS in hosts and set(hosts) != {_NO_HOSTS}:
        parser.error("argument --host: none cannot be combined with a host")
    try:
        if args.command == "versions":
            _versions()
        else:
            _PROJECT_COMMANDS[args.command](project.Project(args.project), args)
    except (ValueError, OSError, KeyboardInterrupt) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0

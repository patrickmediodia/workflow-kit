"""Inspect managed projects and construct installation previews."""

from collections.abc import Collection, Iterator
import pathlib
import re
import tomllib

from workflow_kit.manager import manifest
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import transaction

# Claude Code resolves an import relative to the file that contains it.
_ROOT_IMPORT = re.compile(rb"(?<!\S)@(?:\./)?AGENTS\.md(?!\S)")
_CLAUDE_IMPORTS = {
    "CLAUDE.md": _ROOT_IMPORT,
    ".claude/CLAUDE.md": re.compile(rb"(?<!\S)@\.\./AGENTS\.md(?!\S)"),
    "CLAUDE.local.md": _ROOT_IMPORT,
}


class Project:
    """A project with a validated root and fixed manager destinations."""

    def __init__(self, root: pathlib.Path) -> None:
        """Validate the requested project path."""
        self.root = transaction.project_root(root)

    def read(self, path: str) -> transaction.FileState | None:
        """Inspect a manager-owned path.

        Returns:
            The current regular file state or None.

        Raises:
            manifest.ProjectError: An unsupported path was requested.
        """
        if not manifest.is_destination(path):
            raise manifest.ProjectError(f"Unsupported destination: {path}")
        return transaction.read(self.root, path)

    def installed_manifest(self) -> manifest.Manifest | None:
        """Read the current installation, checking for unfinished transactions.

        Returns:
            The validated current installation or None.
        """
        transaction.require_idle(self.root)
        state = self.read(manifest.MANIFEST)
        return None if state is None else manifest.parse(state.data)

    def legacy_paths(self) -> tuple[str, ...]:
        """Identify signs of a prior copy-based adoption.

        Returns:
            Candidate legacy paths for human review, without claiming ownership.
        """
        candidates = []
        if transaction.read(self.root, "LICENSE.workflow-kit") is not None:
            candidates.append("LICENSE.workflow-kit")
        index = transaction.read(self.root, "docs/workflow.md")
        if (
            index is not None
            and b"# Workflow documentation" in index.data
            and b"workflow/delegation.md" in index.data
        ):
            candidates.append("docs/workflow.md")
        return tuple(candidates)

    def claude_file_without_import(self) -> str | None:
        """Find a root Claude Code file that may keep AGENTS.md from loading.

        Returns:
            The first such file, or None if there is none or one of them
            imports or links to AGENTS.md.
        """
        found = None
        for name, agents_import in _CLAUDE_IMPORTS.items():
            path = self.root / name
            if path.resolve() == self.root / manifest.ENTRY:
                return None
            if not path.is_file():
                continue
            found = found or name
            try:
                data = path.read_bytes()
            except OSError:
                continue  # No import can be confirmed.
            if agents_import.search(data):
                return None
        return found

    def drift(self, installed: manifest.Manifest) -> tuple[str, ...]:
        """Inspect the installed checksums and root integration block.

        Returns:
            Descriptions of missing, edited, or ambiguous managed files.
        """
        drifted = []
        for path, expected in installed.checksums.items():
            current = self.read(path)
            if current is None:
                drifted.append(f"Missing: {path}")
            elif manifest.digest(current.data) != expected:
                drifted.append(f"Modified: {path}")
        root = self.read(manifest.ENTRY)
        if root is None:
            drifted.append("Missing: AGENTS.md")
        else:
            try:
                installed.marker.remove(root.data)
            except manifest.ProjectError as error:
                drifted.append(str(error))
        return tuple(drifted)

    def plan_init(
        self, selection: manifest.Selection, content: dict[str, bytes]
    ) -> transaction.Plan:
        """Preview an initial installation or an identical repeated install.

        Returns:
            A complete plan with no mutations performed.

        Raises:
            manifest.ProjectError: Existing files or guidance conflict.
        """
        installed = self.installed_manifest()
        files = destination_files(selection, content)
        if installed is not None:
            return self._plan_repeat(installed, selection, files)
        legacy = self.legacy_paths()
        if legacy:
            raise manifest.ProjectError(
                "Possible previous copy-based adoption: "
                + ", ".join(legacy)
                + ". Review the migration instructions before installing."
            )
        if transaction.directory_exists(self.root, manifest.KIT):
            raise manifest.ProjectError(
                "Existing unmanaged .workflow-kit directory."
            )
        self._check_role_conflicts(selection, files, ())
        changes = self._new_files(files)
        entry = self.read(manifest.ENTRY)
        marker, updated = manifest.add_marker(
            None if entry is None else entry.data
        )
        new_manifest = manifest.build_manifest(selection, files, marker)
        changes.extend(
            (
                transaction.Change(
                    manifest.ENTRY, entry, with_contents(entry, updated)
                ),
                transaction.Change(
                    manifest.MANIFEST,
                    None,
                    transaction.FileState(new_manifest.encode()),
                ),
            )
        )
        return transaction.Plan(self.root, tuple(changes))

    def _new_files(self, files: dict[str, bytes]) -> list[transaction.Change]:
        """Plan only additions, preserving all pre-existing destinations.

        Returns:
            The file additions.

        Raises:
            manifest.ProjectError: A selected destination already exists.
        """
        changes = []
        for path, data in files.items():
            if self.read(path) is not None:
                raise manifest.ProjectError(
                    f"Existing unmanaged file: {path}. "
                    "Move or remove it, then retry."
                )
            changes.append(
                transaction.Change(path, None, transaction.FileState(data))
            )
        return changes

    def _plan_repeat(
        self,
        installed: manifest.Manifest,
        selection: manifest.Selection,
        files: dict[str, bytes],
    ) -> transaction.Plan:
        """Verify that reapplying an installation is byte-for-byte a no-op.

        Returns:
            A plan guarding all current managed files without replacing them.

        Raises:
            manifest.ProjectError: The request differs from the installation.
        """
        if selection != installed.selection:
            raise manifest.ProjectError(
                "Already installed. Run workflow-kit use to change the "
                "version, hosts or templates."
            )
        new_manifest = manifest.build_manifest(
            selection, files, installed.marker, installed.previous
        )
        if new_manifest != installed:
            raise manifest.ProjectError(
                "Installed manifest differs from verified release content."
            )
        states = self._installed_states(installed)
        _require_clean(installed, states)
        return transaction.Plan(
            self.root,
            tuple(
                transaction.Change(path, state, state)
                for path, state in states.items()
            ),
        )

    def _installed_states(
        self, installed: manifest.Manifest
    ) -> dict[str, transaction.FileState | None]:
        """Read the snapshots used for both validation and preview.

        Returns:
            Current managed files, metadata and root entry.

        Raises:
            manifest.ProjectError: Metadata changed or the marker is invalid.
        """
        transaction.require_idle(self.root)
        paths = (*installed.checksums, manifest.ENTRY, manifest.MANIFEST)
        states = {path: self.read(path) for path in paths}
        metadata = states[manifest.MANIFEST]
        if metadata is None or manifest.parse(metadata.data) != installed:
            raise manifest.ProjectError(
                "Installation changed since inspection."
            )
        entry = states[manifest.ENTRY]
        if entry is None:
            raise manifest.ProjectError("Missing: AGENTS.md")
        installed.marker.remove(entry.data)
        return states

    def plan_switch(
        self,
        installed: manifest.Manifest,
        selection: manifest.Selection,
        content: dict[str, bytes],
    ) -> transaction.Plan:
        """Preview a verified release or component change.

        Returns:
            A plan preserving unchanged files and project-owned content.

        Raises:
            manifest.ProjectError: Existing state or new destinations conflict.
        """
        files = destination_files(selection, content)
        if selection == installed.selection:
            return self._plan_repeat(installed, selection, files)
        states = self._installed_states(installed)
        _require_clean(installed, states)
        self._check_role_conflicts(selection, files, installed.checksums)
        additions = {
            path: data for path, data in files.items() if path not in states
        }
        changes = self._new_files(additions)
        for path in installed.checksums:
            current = states[path]
            desired = (
                with_contents(current, files[path]) if path in files else None
            )
            changes.append(transaction.Change(path, current, desired))
        entry = states[manifest.ENTRY]
        changes.append(transaction.Change(manifest.ENTRY, entry, entry))
        updated = manifest.build_manifest(
            selection, files, installed.marker, installed.selection
        )
        metadata = states[manifest.MANIFEST]
        changes.append(
            transaction.Change(
                manifest.MANIFEST,
                metadata,
                with_contents(metadata, updated.encode()),
            )
        )
        return transaction.Plan(self.root, tuple(changes))

    def plan_exit(
        self, installed: manifest.Manifest, *, eject: bool
    ) -> transaction.Plan:
        """Preview an offline uninstall or transfer to project ownership.

        Modified managed files are retained during uninstall. Eject retains
        every file, and requires the managed content to still be present.

        Returns:
            A plan removing ownership metadata and adjusting the root entry.

        Raises:
            manifest.ProjectError: The marker or installation is invalid.
        """
        states = self._installed_states(installed)
        changes = []
        for path, expected in installed.checksums.items():
            current = states[path]
            if eject and current is None:
                raise manifest.ProjectError(
                    f"Cannot eject missing file: {path}"
                )
            edited = current is not None and (
                manifest.digest(current.data) != expected
            )
            desired = current if eject or edited else None
            changes.append(transaction.Change(path, current, desired))
        entry = states[manifest.ENTRY]
        if entry is None:
            raise manifest.ProjectError("Missing: AGENTS.md")
        updated = installed.marker.remove(entry.data, eject=eject)
        changes.extend(
            (
                transaction.Change(
                    manifest.ENTRY,
                    entry,
                    None if updated is None else with_contents(entry, updated),
                ),
                transaction.Change(
                    manifest.MANIFEST, states[manifest.MANIFEST], None
                ),
            )
        )
        return transaction.Plan(self.root, tuple(changes))

    def _check_role_conflicts(
        self,
        selection: manifest.Selection,
        files: Collection[str],
        owned: Collection[str],
    ) -> None:
        """Reject unmanaged declarations of the roles among the new files.

        Raises:
            manifest.ProjectError: A role conflicts or cannot be inspected.
        """
        names = roles.names(selection.hosts, files)
        if "codex" in selection.hosts:
            _check_registered_roles(self.root, names)
        for host in selection.hosts:
            for path in _role_files(self.root, host):
                if path in owned:
                    continue
                state = transaction.read(self.root, path)
                if state is None:
                    continue
                try:
                    name = roles.HOSTS[host].declared_name(state.data)
                except ValueError as error:
                    raise manifest.ProjectError(
                        f"Could not read the role name in {path}: {error}. "
                        f"Fix or remove it, or choose hosts without {host}."
                    ) from error
                if name in names:
                    raise manifest.ProjectError(
                        _role_conflict(path, name, host)
                    )

    def plan_checkout_roles(self) -> transaction.Plan:
        """Preview each offered host's roles from this Workflow Kit checkout.

        Returns:
            A plan that adds or replaces only the kit role files.

        Raises:
            manifest.ProjectError: This is not a Workflow Kit checkout, or an
                agents directory is a link.
        """
        transaction.require_idle(self.root)
        hosts = roles.offered()
        contents = {}
        for path in roles.sources(hosts):
            source = transaction.read(self.root, path)
            if source is None:
                raise manifest.ProjectError(
                    f"No {path} here. Run this from a Workflow Kit checkout. "
                    "In your own project, use workflow-kit init --host."
                )
            contents[path] = source.data
        for host in hosts:
            _require_unlinked_roles(self.root, host)
        changes = []
        for path, data in roles.render(hosts, contents).items():
            current = self.read(path)
            changes.append(
                transaction.Change(path, current, with_contents(current, data))
            )
        return transaction.Plan(self.root, tuple(changes))


def _role_files(root: pathlib.Path, host: str) -> Iterator[str]:
    """Find a host's role files, including those in subfolders.

    Yields:
        Project-relative paths.

    Raises:
        manifest.ProjectError: A link could hide roles from this check.
    """
    _require_unlinked_roles(root, host)
    settings = roles.HOSTS[host]
    if not transaction.directory_exists(root, settings.directory):
        return
    for path in sorted((root / settings.directory).rglob("*")):
        relative = path.relative_to(root).as_posix()
        is_role = path.suffix == settings.suffix
        if path.is_symlink() and (is_role or path.is_dir()):
            raise manifest.ProjectError(_role_link(relative))
        if is_role and not path.is_dir():
            yield relative


def _require_unlinked_roles(root: pathlib.Path, host: str) -> None:
    """Explain a linked agents directory, which no command writes through.

    Raises:
        manifest.ProjectError: The host's agents directory is a link.
    """
    directory = roles.HOSTS[host].directory
    if (root / directory).is_symlink():
        raise manifest.ProjectError(_role_link(directory))


def _role_link(path: str) -> str:
    """Describe a link that keeps roles from being checked or managed.

    Returns:
        The error message.
    """
    return (
        f"{path} is a symbolic link, so the roles behind it cannot be "
        "checked or managed. Remove the link, not its target, then retry."
    )


def _role_conflict(path: str, name: str, host: str) -> str:
    """Describe an unmanaged role that would compete with a kit role.

    Returns:
        The error message.
    """
    return (
        f'{path} already defines the role "{name}". '
        f"Rename or remove it, or choose hosts without {host}."
    )


def _require_clean(
    installed: manifest.Manifest,
    states: dict[str, transaction.FileState | None],
) -> None:
    """Validate the exact snapshots used in a lifecycle plan.

    Raises:
        manifest.ProjectError: Managed content is missing or modified.
    """
    for path, expected in installed.checksums.items():
        state = states[path]
        if state is None:
            raise manifest.ProjectError(
                f"Missing: {path}. Restore it, then retry. "
                "Run workflow-kit status to list every edit."
            )
        if manifest.digest(state.data) != expected:
            raise manifest.ProjectError(
                f"Modified: {path}. Restore it or move your changes, then "
                "retry. Run workflow-kit status to list every edit."
            )


def _check_registered_roles(root: pathlib.Path, names: Collection[str]) -> None:
    """Check role declarations in the project's Codex configuration.

    Raises:
        manifest.ProjectError: A kit role is registered or the file is invalid.
    """
    path = ".codex/config.toml"
    state = transaction.read(root, path)
    if state is None:
        return
    try:
        agents = tomllib.loads(state.data.decode("utf-8")).get("agents")
    except ValueError as error:
        raise manifest.ProjectError(
            f"Could not read {path}: {error}. "
            "Fix it, or choose hosts without codex."
        ) from error
    if isinstance(agents, dict):
        for name in agents:
            if name in names:
                raise manifest.ProjectError(_role_conflict(path, name, "codex"))


def with_contents(
    state: transaction.FileState | None, data: bytes
) -> transaction.FileState:
    """Create file state with existing permissions when replacing a file.

    Returns:
        The file state containing the new bytes.
    """
    return (
        transaction.FileState(data)
        if state is None
        else transaction.FileState(data, state.mode)
    )


def destination_files(
    selection: manifest.Selection, content: dict[str, bytes]
) -> dict[str, bytes]:
    """Map exactly the selected release files to their installed locations.

    Returns:
        All desired file contents, at their selected destinations.

    Raises:
        manifest.ProjectError: The release content does not match the selection.
        roles.RoleError: The release's role source or a template is invalid.
    """
    layout = releases.match_layout(content)
    if layout is None:
        raise manifest.ProjectError(
            "Release files do not match a supported layout."
        )
    paths = manifest.selected_paths(selection, layout)
    paths.update(
        (source, target)
        for source, target in roles.rules(selection.hosts).items()
        if source in content
    )
    if set(content) != {*paths, *roles.sources(selection.hosts)}:
        raise manifest.ProjectError(
            "Release files do not match the selected components."
        )
    files = {
        target: _adapt_references(source, content[source], selection)
        for source, target in paths.items()
    }
    for target, data in roles.render(selection.hosts, content).items():
        files[target] = _adapt_workflow_routes(data)
    return files


def _adapt_workflow_routes(data: bytes) -> bytes:
    """Route project-root workflow references to the kit.

    Returns:
        The adapted bytes.
    """
    return re.sub(
        rb"(?<![\w./-])docs/workflow(?=\.md|/)",
        b".workflow-kit/docs/workflow",
        data,
    )


def _adapt_references(
    source: str, data: bytes, selection: manifest.Selection
) -> bytes:
    """Adapt a copied file's project-root references for the managed layout.

    Returns:
        Installed bytes with project-root references routed to the kit.
    """
    if source in (*releases.WORKER_TEMPLATES, *releases.GITHUB_TEMPLATES):
        data = _adapt_workflow_routes(data)
    if source in releases.WORKER_TEMPLATES or (
        source == "docs/workflow/delegation.md"
        and "templates" in selection.components
    ):
        data = re.sub(
            rb"(?<![\w./-])templates/(?=(dispatch|handoff|review)\.md)",
            b".workflow-kit/templates/",
            data,
        )
    return data

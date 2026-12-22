"""Inspect managed projects and construct installation previews."""

from collections.abc import Collection
import pathlib
import re
import tomllib

from workflow_kit.manager import manifest
from workflow_kit.manager import releases
from workflow_kit.manager import transaction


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
        if path not in manifest.allowed_paths():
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
        self._check_role_conflicts(selection, ())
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
                raise manifest.ProjectError(f"Existing unmanaged file: {path}")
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
                "Already installed. Use version management commands "
                "to change selections."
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
        self._check_role_conflicts(selection, installed.checksums)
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
        owned: Collection[str],
    ) -> None:
        """Reject competing project-local Codex declarations.

        Raises:
            manifest.ProjectError: A project role conflicts with the selection.
        """
        if "codex" not in selection.components:
            return
        names = {
            pathlib.PurePosixPath(path).stem for path in releases.CODEX_ROLES
        }
        _check_registered_roles(self.root, names)
        directory = ".codex/agents"
        if not transaction.directory_exists(self.root, directory):
            return
        for path in (self.root / directory).glob("*.toml"):
            relative = path.relative_to(self.root).as_posix()
            if relative in owned:
                continue
            role = _read_toml(self.root, relative)
            name = role.get("name")
            if path.stem in names or (isinstance(name, str) and name in names):
                raise manifest.ProjectError(f"Existing Codex role: {relative}")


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
            raise manifest.ProjectError(f"Missing: {path}")
        if manifest.digest(state.data) != expected:
            raise manifest.ProjectError(f"Modified: {path}")


def _read_toml(root: pathlib.Path, relative: str) -> dict[str, object]:
    """Inspect project-local role registration or definition metadata.

    Returns:
        The existing TOML document, or an empty mapping if absent.

    Raises:
        manifest.ProjectError: Existing TOML could not be inspected.
    """
    state = transaction.read(root, relative)
    if state is None:
        return {}
    try:
        return tomllib.loads(state.data.decode("utf-8"))
    except ValueError as error:
        raise manifest.ProjectError(
            f"Invalid Codex TOML: {relative}"
        ) from error


def _check_registered_roles(root: pathlib.Path, names: set[str]) -> None:
    """Check project-local config role declarations without changing config.

    Raises:
        manifest.ProjectError: A registration conflicts with a selected role.
    """
    config = _read_toml(root, ".codex/config.toml")
    agents = config.get("agents")
    if isinstance(agents, dict) and names.intersection(agents):
        raise manifest.ProjectError(
            "Existing role declaration in .codex/config.toml."
        )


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
    """
    paths = manifest.selected_paths(
        selection, lenses=any(path in content for path in releases.LENS_FILES)
    )
    if set(paths) != set(content):
        raise manifest.ProjectError(
            "Release files do not match the selected components."
        )
    return {
        target: _adapt_references(source, content[source], selection)
        for source, target in paths.items()
    }


def _adapt_references(
    source: str, data: bytes, selection: manifest.Selection
) -> bytes:
    """Adapt project-root references for the managed layout.

    Returns:
        Installed bytes with project-root references routed to the kit.

    Raises:
        manifest.ProjectError: A release role has an unexpected format or name.
    """
    if source in releases.CODEX_ROLES:
        try:
            role = tomllib.loads(data.decode("utf-8"))
        except ValueError as error:
            raise manifest.ProjectError(
                f"Invalid release role: {source}"
            ) from error
        if role.get("name") != pathlib.PurePosixPath(source).stem or not (
            isinstance(role.get("developer_instructions"), str)
        ):
            raise manifest.ProjectError(
                f"Unexpected release role name: {source}"
            )
    if source in (
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
        *releases.CODEX_ROLES,
    ):
        data = re.sub(
            rb"(?<![\w./-])docs/workflow(?=\.md|/)",
            b".workflow-kit/docs/workflow",
            data,
        )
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

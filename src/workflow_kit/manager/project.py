"""Inspect managed projects and construct installation previews."""

from collections.abc import Callable, Collection, Iterator, Mapping
import dataclasses
import enum
import pathlib
import re
import tomllib

from workflow_kit.manager import gitignore
from workflow_kit.manager import ignores
from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import skills
from workflow_kit.manager import transaction

# Claude Code resolves an import relative to the file that contains it.
_ROOT_IMPORT = re.compile(rb"(?<!\S)@(?:\./)?AGENTS\.md(?!\S)")
_CLAUDE_IMPORTS = {
    "CLAUDE.md": _ROOT_IMPORT,
    ".claude/CLAUDE.md": re.compile(rb"(?<!\S)@\.\./AGENTS\.md(?!\S)"),
    "CLAUDE.local.md": _ROOT_IMPORT,
}
# A guide or template named from the project root. URLs, paths below other
# folders and paths already in the kit's folder do not match.
_KIT_REFERENCE = re.compile(rb"(?<![\w./-])workflow/(?=[\w/-]+\.md\b)")
# These name guides from the project root. Other files use relative links.
_ROOT_REFERENCES = (
    *releases.WORKER_TEMPLATES,
    *releases.GITHUB_TEMPLATES,
    "workflow/delegation.md",
)


class _State(enum.Enum):
    """How a managed file compares with its recorded checksums."""

    CURRENT = enum.auto()
    MISSING = enum.auto()
    OUTDATED = enum.auto()
    EDITED = enum.auto()


@dataclasses.dataclass(frozen=True)
class _IgnoreFile:
    """A folder's ignore file, which may be absent, generated or unusable.

    Attributes:
        folder: The host folder it is in.
        state: The file, or None if it is absent or irrelevant.
        checksums: The files it says were fetched, by path.
        problem: Why no command may change it, or None.
    """

    folder: ignores.Folder
    state: transaction.FileState | None = None
    checksums: Mapping[str, str] = dataclasses.field(default_factory=dict)
    problem: str | None = None

    @property
    def path(self) -> str:
        """The project-relative path."""
        return self.folder.path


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

        The manager never writes to the project's own workflow path, so
        anything there except a regular index file is not a copied index.
        Links are not followed.

        Returns:
            Candidate legacy paths for human review, without claiming ownership.
        """
        candidates = []
        if transaction.read(self.root, "LICENSE.workflow-kit") is not None:
            candidates.append("LICENSE.workflow-kit")
        try:
            index = transaction.read(self.root, "workflow/README.md")
        except manifest.ProjectError:
            index = None
        if (
            index is not None
            and b"# Workflow documentation" in index.data
            and b"(delegation.md)" in index.data
        ):
            candidates.append("workflow/README.md")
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
        """Inspect the installed checksums and the kit's two marked blocks.

        Files that the roles command can create or refresh are left to
        outdated_roles.

        Returns:
            Descriptions of missing, edited, or ambiguous managed files.
        """
        ignores = self._ignore_files(installed.selection)
        generated = _generated(ignores)
        local = _local_files(installed)
        drifted = [item.problem for item in ignores.values() if item.problem]
        for path in {**installed.checksums, **generated}:
            state = _state(
                self.read(path),
                installed.checksums.get(path),
                generated.get(path),
            )
            if state is _State.MISSING and path not in local:
                drifted.append(f"Missing: {path}")
            elif state is _State.EDITED:
                is_local = path in local or path in generated
                label = "Edited" if is_local else "Modified"
                drifted.append(f"{label}: {path}")
        root = self.read(manifest.ENTRY)
        if root is None:
            drifted.append("Missing: AGENTS.md")
        else:
            try:
                installed.marker.remove(root.data)
            except manifest.ProjectError as error:
                drifted.append(str(error))
        if installed.selection.local:
            drifted.extend(self._ignore_block_problems())
        return tuple(drifted)

    def _ignore_block_problems(self) -> tuple[str, ...]:
        """Check the block that keeps the host folders out of Git.

        Returns:
            A description of a missing or edited block, or none.
        """
        state = self.read(gitignore.PATH)
        try:
            if gitignore.present(None if state is None else state.data):
                return ()
        except gitignore.BlockError as error:
            return (str(error),)
        folders = ", ".join(gitignore.FOLDERS)
        missing = (
            f"Missing: the {gitignore.PATH} lines that keep {folders} out of "
            "Git. workflow-kit use --apply adds them."
        )
        return (missing,)

    def outdated_roles(self, installed: manifest.Manifest) -> tuple[str, ...]:
        """Find what the roles command would create, replace or remove.

        Projects that never used local files have none. Their missing files
        are reported as drift.

        Returns:
            Descriptions of role, skill and generated ignore files.
        """
        ignores = self._ignore_files(installed.selection)
        generated = _generated(ignores)
        local = _local_files(installed)
        outdated = []
        for path in {**dict.fromkeys(local), **generated}:
            recorded = installed.checksums.get(path)
            state = _state(self.read(path), recorded, generated.get(path))
            if state is _State.MISSING and path in local:
                outdated.append(f"Not created: {path}")
            elif state is _State.OUTDATED:
                outdated.append(f"Outdated: {path}")
        for ignore in ignores.values():
            desired = _ignore_data(
                installed.selection, ignore.folder, installed.checksums
            )
            current = None if ignore.state is None else ignore.state.data
            if ignore.problem or current == desired:
                continue
            label = "Not created" if current is None else "Outdated"
            outdated.append(f"{label}: {ignore.path}")
        return tuple(outdated)

    def _ignore_files(
        self, *selections: manifest.Selection
    ) -> dict[str, _IgnoreFile]:
        """Read every host folder's ignore file as untrusted input.

        A host may no longer be selected, so all of them are inspected. Where
        no selection has local files, only a generated file matters.

        Returns:
            One entry for each known folder, by the ignore file's path.
        """
        local = {
            folder.path
            for selection in selections
            for folder in _local_folders(selection)
        }
        found = {}
        for host in roles.HOSTS:
            for folder in (roles.folder(host), skills.folder(host)):
                found[folder.path] = self._ignore_file(
                    folder, folder.path in local
                )
        return found

    def _ignore_file(self, folder: ignores.Folder, local: bool) -> _IgnoreFile:
        """Read one folder's ignore file.

        Returns:
            The file, with the reason no command may change it, if any.
        """
        path = folder.path
        state = checksums = problem = None
        try:
            _require_unlinked(self.root, folder)
            state = self.read(path)
            if state is not None:
                checksums = folder.parse(state.data)
            if state is not None and checksums is None:
                if local:
                    problem = _foreign_ignore(path)
                else:
                    state = None
        except ignores.EditedError:
            problem = _foreign_ignore(path)
        except (manifest.ProjectError, OSError) as error:
            problem = str(error) if local else None
        return _IgnoreFile(folder, state, checksums or {}, problem)

    def _plan_ignore_block(
        self, *, keep: bool, was_local: bool
    ) -> list[transaction.Change]:
        """Plan the .gitignore lines that keep the host folders out of Git.

        Projects that never use the local setting keep their file unread.

        Returns:
            The change to .gitignore, if one is needed.

        Raises:
            gitignore.BlockError: The kit's lines were edited.
        """
        if not keep and not was_local:
            return []
        state = self.read(gitignore.PATH)
        data = None if state is None else state.data
        updated = data
        if keep:
            updated = gitignore.add(data)
        elif data is not None:
            updated = gitignore.remove(data)
        if updated == data:
            return []
        desired = None if updated is None else with_contents(state, updated)
        return [transaction.Change(gitignore.PATH, state, desired)]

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
        ignores = self._ignore_files(selection)
        generated = _generated(ignores)
        states = {path: self.read(path) for path in generated}
        _require_unedited({}, states, ignores, files)
        self._check_role_conflicts(selection, files, states)
        changes = self._plan_ignore_block(keep=selection.local, was_local=False)
        changes.extend(self._plan_files(selection, files, states, ignores))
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

    def _plan_files(
        self,
        selection: manifest.Selection,
        files: dict[str, bytes],
        states: Mapping[str, transaction.FileState | None],
        ignores: Mapping[str, _IgnoreFile],
    ) -> list[transaction.Change]:
        """Plan the kit's files and the ignore files for local ones.

        Args:
            selection: The selection being installed.
            files: The desired contents of all the kit's files.
            states: Files that may be replaced or removed.
            ignores: The current ignore files, none with a problem.

        Returns:
            Additions, then replacements and removals, then ignore files.
        """
        changes = self._new_files(
            {path: data for path, data in files.items() if path not in states}
        )
        for path, state in states.items():
            desired = (
                with_contents(state, files[path]) if path in files else None
            )
            changes.append(transaction.Change(path, state, desired))
        checksums = {
            path: manifest.digest(data) for path, data in files.items()
        }
        for ignore in ignores.values():
            data = _ignore_data(selection, ignore.folder, checksums)
            desired = (
                None if data is None else with_contents(ignore.state, data)
            )
            if ignore.state != desired:
                changes.append(
                    transaction.Change(ignore.path, ignore.state, desired)
                )
        return changes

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

        Local files are the exception, because a clone may lack them or have
        those of another release, and so is a missing .gitignore block.

        Returns:
            A plan guarding all current managed files. It changes only local
            files, their ignore files and the .gitignore block.

        Raises:
            manifest.ProjectError: The request differs from the installation.
        """
        if selection != installed.selection:
            raise manifest.ProjectError(
                "Already installed. Run workflow-kit use to change the "
                "version, hosts, templates, local roles or GitHub reads."
            )
        new_manifest = manifest.build_manifest(
            selection, files, installed.marker, installed.previous
        )
        if new_manifest != installed:
            raise manifest.ProjectError(
                "Installed manifest differs from verified release content."
            )
        ignores = self._ignore_files(selection)
        states, entry, metadata = self._installed_states(installed, ignores)
        _require_unedited(
            installed.checksums,
            states,
            ignores,
            files,
            _local_files(installed),
        )
        return transaction.Plan(
            self.root,
            (
                *self._plan_ignore_block(
                    keep=selection.local, was_local=selection.local
                ),
                *self._plan_files(selection, files, states, ignores),
                transaction.Change(manifest.ENTRY, entry, entry),
                transaction.Change(manifest.MANIFEST, metadata, metadata),
            ),
        )

    def _installed_states(
        self,
        installed: manifest.Manifest,
        ignores: Mapping[str, _IgnoreFile],
    ) -> tuple[
        dict[str, transaction.FileState | None],
        transaction.FileState,
        transaction.FileState,
    ]:
        """Read the snapshots used for both validation and preview.

        Returns:
            Current managed files, including roles left from another release,
            then the root entry and the metadata.

        Raises:
            manifest.ProjectError: Metadata changed or the marker is invalid.
        """
        paths = {**installed.checksums, **_generated(ignores)}
        states = {path: self.read(path) for path in paths}
        entry = self.read(manifest.ENTRY)
        metadata = self._metadata(installed)
        if entry is None:
            raise manifest.ProjectError("Missing: AGENTS.md")
        installed.marker.remove(entry.data)
        return states, entry, metadata

    def _metadata(self, installed: manifest.Manifest) -> transaction.FileState:
        """Read the manifest again to guard it during a change.

        Returns:
            The manifest file.

        Raises:
            manifest.ProjectError: It no longer describes this installation.
        """
        transaction.require_idle(self.root)
        metadata = self.read(manifest.MANIFEST)
        if metadata is None or manifest.parse(metadata.data) != installed:
            raise manifest.ProjectError(
                "Installation changed since inspection."
            )
        return metadata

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
        ignores = self._ignore_files(installed.selection, selection)
        states, entry, metadata = self._installed_states(installed, ignores)
        _require_unedited(
            installed.checksums,
            states,
            ignores,
            files,
            _local_files(installed),
        )
        self._check_role_conflicts(selection, files, states)
        changes = self._plan_ignore_block(
            keep=selection.local, was_local=installed.selection.local
        )
        changes.extend(self._plan_files(selection, files, states, ignores))
        changes.append(transaction.Change(manifest.ENTRY, entry, entry))
        updated = manifest.build_manifest(
            selection, files, installed.marker, installed.selection
        )
        changes.append(
            transaction.Change(
                manifest.MANIFEST,
                metadata,
                with_contents(metadata, updated.encode()),
            )
        )
        return transaction.Plan(self.root, tuple(changes))

    def plan_roles(
        self,
        installed: manifest.Manifest,
        load: Callable[[manifest.Selection], dict[str, bytes]],
    ) -> transaction.Plan:
        """Preview creating or refreshing only roles and local skills.

        Args:
            installed: The current installation.
            load: Acquires the recorded release. It is called only if a file
                needs content.

        Returns:
            A plan for the roles, skills and their ignore files.

        Raises:
            manifest.ProjectError: A file was edited, an ignore file is not
                the kit's, or the content does not match the manifest.
        """
        metadata = self._metadata(installed)
        selection = installed.selection
        recorded = {
            path: installed.checksums[path]
            for path in _fetched_files(selection, installed.checksums)
        }
        ignores = self._ignore_files(selection)
        _require_usable(ignores)
        states = {
            path: self.read(path)
            for path in {**recorded, **_generated(ignores)}
        }
        _require_unedited(recorded, states, ignores, recorded, recorded)
        files = {
            path: state.data
            for path, checksum in recorded.items()
            if (state := states[path]) is not None
            and manifest.digest(state.data) == checksum
        }
        if files.keys() != recorded.keys():
            content = destination_files(selection, load(selection))
            files = {
                path: content[path]
                for path in _fetched_files(selection, content)
            }
            if recorded != {
                path: manifest.digest(data) for path, data in files.items()
            }:
                raise manifest.ProjectError(
                    f"The {fetched_kinds(selection)} in "
                    f"{selection.pin.version} do not match the manifest "
                    "checksums. Update workflow-kit, then retry."
                )
            self._check_role_conflicts(selection, files, states)
        changes = self._plan_files(selection, files, states, ignores)
        changes.append(
            transaction.Change(manifest.MANIFEST, metadata, metadata)
        )
        return transaction.Plan(self.root, tuple(changes))

    def plan_exit(
        self, installed: manifest.Manifest, *, eject: bool
    ) -> transaction.Plan:
        """Preview an offline uninstall or transfer to project ownership.

        Modified managed files are retained during uninstall. Eject retains
        every file, and requires the managed content to still be present and
        no file to be outdated. Both remove generated ignore files and the
        .gitignore block.

        Returns:
            A plan removing ownership metadata and adjusting the root entry.

        Raises:
            manifest.ProjectError: The marker or installation is invalid.
        """
        ignores = self._ignore_files(installed.selection)
        generated = _generated(ignores)
        states, entry, metadata = self._installed_states(installed, ignores)
        if eject:
            _require_usable(ignores)
        changes = self._plan_ignore_block(
            keep=False, was_local=installed.selection.local
        )
        for path, current in states.items():
            state = _state(
                current, installed.checksums.get(path), generated.get(path)
            )
            if eject:
                _require_ejectable(path, state, _local_files(installed))
            desired = current if eject or state is _State.EDITED else None
            changes.append(transaction.Change(path, current, desired))
        for ignore in ignores.values():
            if ignore.state is not None:
                desired = ignore.state if ignore.problem else None
                changes.append(
                    transaction.Change(ignore.path, ignore.state, desired)
                )
        updated = installed.marker.remove(entry.data, eject=eject)
        changes.extend(
            (
                transaction.Change(
                    manifest.ENTRY,
                    entry,
                    None if updated is None else with_contents(entry, updated),
                ),
                transaction.Change(manifest.MANIFEST, metadata, None),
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

    def installed_reads(self, installed: manifest.Manifest) -> tuple[str, ...]:
        """Read the installed copy of the list of GitHub reads.

        Returns:
            The commands, or none if the installation has no such permissions.

        Raises:
            manifest.ProjectError: The copy is missing.
            permissions.PermissionSourceError: The copy is invalid.
        """
        if not installed.selection.github_reads:
            return ()
        state = self.read(manifest.GITHUB_READS)
        if state is None:
            raise manifest.ProjectError(f"Missing: {manifest.GITHUB_READS}")
        return permissions.commands(state.data)

    def plan_checkout_roles(
        self, *, github_reads: bool | None = None
    ) -> transaction.Plan:
        """Preview each offered host's roles from this Workflow Kit checkout.

        Args:
            github_reads: Whether to have the GitHub read permission files.
                None keeps to the ones that exist.

        Returns:
            A plan that changes only the kit's role and permission files.

        Raises:
            manifest.ProjectError: This is not a Workflow Kit checkout, or a
                link or special file is in the way.
        """
        transaction.require_idle(self.root)
        hosts = roles.offered()
        files = roles.render(hosts, self.checkout_sources(roles.sources(hosts)))
        for host in hosts:
            _require_unlinked(self.root, roles.folder(host))
        states = {path: self.read(path) for path in files}
        wanted = []
        for path in permissions.destinations(hosts):
            try:
                states[path] = self.read(path)
            except manifest.ProjectError:
                if github_reads is None:
                    continue  # The kit writes no file behind a link.
                raise
            if github_reads or (github_reads is None and states[path]):
                wanted.append(path)
        if wanted:
            sources = self.checkout_sources(permissions.sources(hosts))
            rendered = permissions.render(hosts, sources)
            files.update((path, rendered[path]) for path in wanted)
        return transaction.Plan(
            self.root,
            tuple(
                transaction.Change(
                    path,
                    state,
                    with_contents(state, files[path])
                    if path in files
                    else None,
                )
                for path, state in states.items()
            ),
        )

    def checkout_sources(self, paths: Collection[str]) -> dict[str, bytes]:
        """Read sources from the working copy of a Workflow Kit checkout.

        Returns:
            Contents by path.

        Raises:
            manifest.ProjectError: A source is missing.
        """
        contents = {}
        for path in paths:
            source = transaction.read(self.root, path)
            if source is None:
                raise manifest.ProjectError(
                    f"No {path} here. Run this from a Workflow Kit checkout. "
                    "In your own project, use workflow-kit init --host."
                )
            contents[path] = source.data
        return contents


def _role_files(root: pathlib.Path, host: str) -> Iterator[str]:
    """Find a host's role files, including those in subfolders.

    Yields:
        Project-relative paths.

    Raises:
        manifest.ProjectError: A link could hide roles from this check.
    """
    _require_unlinked(root, roles.folder(host))
    settings = roles.HOSTS[host]
    if not transaction.directory_exists(root, settings.directory):
        return
    for path in sorted((root / settings.directory).rglob("*")):
        relative = path.relative_to(root).as_posix()
        is_role = path.suffix == settings.suffix
        if path.is_symlink() and (is_role or path.is_dir()):
            raise manifest.ProjectError(_link(relative, "roles"))
        if is_role and not path.is_dir():
            yield relative


def _require_unlinked(root: pathlib.Path, folder: ignores.Folder) -> None:
    """Explain a linked host folder, which no command writes through.

    Raises:
        manifest.ProjectError: The folder is a link.
    """
    if (root / folder.directory).is_symlink():
        raise manifest.ProjectError(_link(folder.directory, folder.kind))


def _link(path: str, kind: str) -> str:
    """Describe a link that keeps files from being checked or managed.

    Returns:
        The error message.
    """
    return (
        f"{path} is a symbolic link, so the {kind} behind it cannot be "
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


def _state(
    current: transaction.FileState | None,
    recorded: str | None,
    generated: str | None,
) -> _State:
    """Compare a file with its manifest and ignore file checksums.

    Returns:
        The state. Without a recorded checksum, the installation no longer
        needs the file, so an absent one is current.
    """
    if current is None:
        return _State.CURRENT if recorded is None else _State.MISSING
    checksum = manifest.digest(current.data)
    if checksum == recorded:
        return _State.CURRENT
    return _State.OUTDATED if checksum == generated else _State.EDITED


def _generated(ignores: Mapping[str, _IgnoreFile]) -> dict[str, str]:
    """Combine the files that all ignore files say were fetched.

    Returns:
        Checksums by path.
    """
    return {
        path: checksum
        for ignore in ignores.values()
        for path, checksum in ignore.checksums.items()
    }


def fetched_kinds(selection: manifest.Selection) -> str:
    """Name what the roles command fetches for a selection.

    Returns:
        The plural nouns, for messages.
    """
    return "worker roles and skills" if selection.local else "worker roles"


def _kind(path: str) -> str:
    """Name a fetched file.

    Returns:
        The noun, for messages.
    """
    return "skill" if manifest.is_skill_file(path) else "role"


def _fetched_files(
    selection: manifest.Selection, paths: Collection[str]
) -> tuple[str, ...]:
    """Select the files that the roles command creates and refreshes.

    Returns:
        The role files and, under the local setting, the skill files.
    """
    skill_files: tuple[str, ...] = ()
    if selection.local:
        skill_files = skills.files(selection.hosts, paths)
    return (*roles.files(selection.hosts, paths), *skill_files)


def _local_files(installed: manifest.Manifest) -> tuple[str, ...]:
    """List the files that a clone may lack.

    Returns:
        The installed role and skill paths that Git does not share.
    """
    if not installed.selection.local_roles:
        return ()
    return _fetched_files(installed.selection, installed.checksums)


def _local_folders(
    selection: manifest.Selection,
) -> tuple[ignores.Folder, ...]:
    """List the folders whose kit files each clone fetches for itself.

    Returns:
        The folders that a selection keeps out of Git.
    """
    folders: list[ignores.Folder] = []
    if selection.local_roles:
        folders.extend(roles.folder(host) for host in selection.hosts)
    if selection.local:
        folders.extend(skills.folder(host) for host in selection.hosts)
    return tuple(folders)


def _ignore_data(
    selection: manifest.Selection,
    folder: ignores.Folder,
    checksums: Mapping[str, str],
) -> bytes | None:
    """Determine a folder's ignore file for a selection.

    Returns:
        Its contents, or None if the selection needs no such file.
    """
    if folder.path not in (x.path for x in _local_folders(selection)):
        return None
    if not folder.files(checksums):
        return None
    return folder.render(checksums)


def _foreign_ignore(path: str) -> str:
    """Describe an ignore file that the manager must not change.

    Returns:
        The error message.
    """
    return (
        f"{path} was not created by workflow-kit, or was edited. Move its "
        "rules to another .gitignore, delete this file, then retry."
    )


def _require_usable(ignores: Mapping[str, _IgnoreFile]) -> None:
    """Stop at an ignore file that the manager must not change.

    Raises:
        manifest.ProjectError: An ignore file has a problem.
    """
    for ignore in ignores.values():
        if ignore.problem:
            raise manifest.ProjectError(ignore.problem)


def _require_unedited(
    recorded: Mapping[str, str],
    states: Mapping[str, transaction.FileState | None],
    ignores: Mapping[str, _IgnoreFile],
    wanted: Collection[str],
    creatable: Collection[str] = (),
) -> None:
    """Validate the exact snapshots used in a lifecycle plan.

    Args:
        recorded: Manifest checksums by path.
        states: Current files, including roles left from another release.
        ignores: The current ignore files.
        wanted: Files that the operation installs or keeps.
        creatable: Fetched files that may be missing.

    Raises:
        manifest.ProjectError: Managed content is missing or modified, or an
            ignore file has a problem.
    """
    _require_usable(ignores)
    generated = _generated(ignores)
    for path, current in states.items():
        state = _state(current, recorded.get(path), generated.get(path))
        if state is _State.MISSING and path not in creatable:
            raise manifest.ProjectError(
                f"Missing: {path}. Restore it, then retry. "
                "Run workflow-kit status to list every edit."
            )
        if state is not _State.EDITED:
            continue
        kind = _kind(path)
        if path not in recorded and path not in wanted:
            raise manifest.ProjectError(
                f"Edited: {path}. It is no longer a kit {kind}. To keep it, "
                "move it out of the folder, retry, then move it back."
            )
        if path in creatable or path not in recorded:
            raise manifest.ProjectError(
                f"Edited: {path}. To keep your changes, move them to a "
                f"{kind} with a new name. Then delete this file and retry."
            )
        raise manifest.ProjectError(
            f"Modified: {path}. Restore it or move your changes, then "
            "retry. Run workflow-kit status to list every edit."
        )


def _require_ejectable(
    path: str, state: _State, local: Collection[str]
) -> None:
    """Require a managed file to be present and not outdated.

    Raises:
        manifest.ProjectError: Ejecting would leave an incomplete or old copy.
    """
    hint = ". Run workflow-kit roles --apply, then retry."
    if state is _State.MISSING:
        raise manifest.ProjectError(
            f"Cannot eject missing file: {path}{hint if path in local else ''}"
        )
    if state is _State.OUTDATED:
        raise manifest.ProjectError(
            f"Cannot eject outdated {_kind(path)}: {path}{hint}"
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
        skills.SkillError: The release has a skill that is not allowed.
        permissions.PermissionSourceError: The release's list of GitHub reads
            or the hook script is invalid.
    """
    paths = manifest.selected_paths(selection)
    skill_sources: tuple[str, ...] = ()
    if not selection.local:
        paths.update(
            (source, target)
            for source, target in roles.rules(selection.hosts).items()
            if source in content
        )
    elif selection.hosts:
        skill_sources = skills.sources(content)
    readers = selection.hosts if selection.github_reads else ()
    if set(content) != {
        *paths,
        *roles.sources(selection.hosts),
        *permissions.sources(readers),
        *skill_sources,
    }:
        raise manifest.ProjectError(
            "Release files do not match the selected components."
        )
    files = {
        target: (
            _adapt_references(content[source])
            if source in _ROOT_REFERENCES
            else content[source]
        )
        for source, target in paths.items()
    }
    for target, data in roles.render(selection.hosts, content).items():
        files[target] = _adapt_references(data)
    skills.check({source: content[source] for source in skill_sources})
    web = (
        f"https://github.com/{releases.REPOSITORY}/blob/{selection.pin.commit}"
    )
    for target, source in skills.destinations(
        selection.hosts, skill_sources
    ).items():
        files[target] = skills.link_uninstalled_guides(
            _adapt_references(content[source]), web
        )
    files.update(permissions.render(readers, content))
    return files


def _adapt_references(data: bytes) -> bytes:
    """Route project-root references to guides and templates to the kit.

    Returns:
        The adapted bytes.
    """
    return _KIT_REFERENCE.sub(f"{manifest.KIT}/workflow/".encode(), data)

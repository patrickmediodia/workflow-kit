"""Define and validate the metadata for a managed Workflow Kit installation."""

import dataclasses
import hashlib
import json
import re
from typing import cast

from workflow_kit.manager import gitignore
from workflow_kit.manager import permissions
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import skills

KIT = ".workflow-kit"
MANIFEST = f"{KIT}/manifest.json"
GITHUB_READS = f"{KIT}/{permissions.SOURCE}"
ENTRY = "AGENTS.md"
# A setting that keeps the project's worker roles out of Git, so that each clone
# creates its own. It has no effect while no host is selected. Checksums never
# include the ignore files it generates, because they are not shared.
LOCAL_ROLES = "local-roles"
# A setting that keeps the host folders out of Git, so that each clone fetches
# its own worker roles and skills. It includes what local roles do.
LOCAL = skills.COMPONENT
COMPONENTS = (
    "templates",
    "github",
    LOCAL_ROLES,
    LOCAL,
    permissions.COMPONENT,
    *roles.HOSTS,
)
START = b"<!-- workflow-kit:start -->"
END = b"<!-- workflow-kit:end -->"
LINK = b"Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md)."
# Advice for metadata that names files this command does not support. The cause
# can be another version of the command or an edit, and the check cannot tell.
USE_MATCHING_COMMAND = (
    "Use the version of the workflow-kit command that installed or last "
    "changed this project. If you already do,"
)


class ProjectError(ValueError):
    """The project state does not permit the requested operation."""


@dataclasses.dataclass(frozen=True)
class Selection:
    """A release pin and the selected optional components."""

    pin: releases.ReleasePin
    components: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate that components are known, unique, ordered and usable.

        Raises:
            ProjectError: The component selection is invalid.
        """
        if self.components != tuple(
            name for name in COMPONENTS if name in self.components
        ):
            raise ProjectError("Invalid component selection.")
        if self.github_reads and not self.hosts:
            raise ProjectError("GitHub read permissions need a host.")
        if self.github_reads and self.local:
            raise ProjectError(
                "GitHub read permissions cannot be used with --local."
            )

    @property
    def hosts(self) -> tuple[str, ...]:
        """The components that install worker roles for a host."""
        return tuple(name for name in self.components if name in roles.HOSTS)

    @property
    def local_roles(self) -> bool:
        """Whether worker roles are local to each clone."""
        return LOCAL_ROLES in self.components or self.local

    @property
    def local(self) -> bool:
        """Whether the host folders, with roles and skills, are local."""
        return LOCAL in self.components

    @property
    def github_reads(self) -> bool:
        """Whether the hosts may run listed GitHub reads without asking."""
        return permissions.COMPONENT in self.components

    @property
    def permission_files(self) -> tuple[str, ...]:
        """The project files that grant permissions, if any."""
        return permissions.destinations(self.hosts if self.github_reads else ())


def selected_paths(selection: Selection) -> dict[str, str]:
    """Map a release's guides and optional files to their destinations.

    Returns:
        Source paths and destinations. Rendered roles and permission files are
        not included.
    """
    paths = {source: f"{KIT}/{source}" for source in releases.BASE_FILES}
    if "templates" in selection.components:
        paths.update(
            (source, f"{KIT}/{source}") for source in releases.WORKER_TEMPLATES
        )
    if "github" in selection.components:
        paths.update((source, source) for source in releases.GITHUB_TEMPLATES)
    if selection.github_reads:
        # Later changes compare this copy with the list in the next release.
        paths[permissions.SOURCE] = GITHUB_READS
    return paths


def _owns(selection: Selection, paths: set[str]) -> bool:
    """Check that paths are a complete installation of a selection.

    Returns:
        Whether they are exactly the copied and permission files, plus the
        same roles for each selected host and, under the local setting, the
        same skill files. The hosts' rules are optional, and absent under the
        local setting.
    """
    names = roles.names(selection.hosts, paths)
    rules = set()
    skill_files: tuple[str, ...] = ()
    if selection.local:
        skill_files = tuple(
            skills.destinations(
                selection.hosts,
                skills.installed_sources(selection.hosts, paths),
            )
        )
    else:
        rules = set(roles.rules(selection.hosts).values())
    return bool(names) == bool(selection.hosts) and paths - rules == {
        *selected_paths(selection).values(),
        *selection.permission_files,
        *roles.destinations(selection.hosts, names),
        *skill_files,
    }


def is_destination(path: str) -> bool:
    """Check an untrusted path against everything the manager can write.

    Returns:
        Whether it is a copied file, a role, skill, ignore, rule or permission
        file, the manifest, the entry or .gitignore.
    """
    selection = Selection(
        releases.ReleasePin("v0.0.0", "0" * 40),
        tuple(name for name in COMPONENTS if name != LOCAL),
    )
    return (
        path in (MANIFEST, ENTRY, gitignore.PATH)
        or path in map(roles.ignore_path, roles.HOSTS)
        or path in (skills.folder(host).path for host in roles.HOSTS)
        or is_skill_file(path)
        or path in roles.rules(roles.HOSTS).values()
        or path in selection.permission_files
        or path in selected_paths(selection).values()
        or bool(roles.names(roles.HOSTS, (path,)))
    )


def is_skill_file(path: str) -> bool:
    """Check an untrusted path against the skill layout of every host.

    Returns:
        Whether it is where a skill file can be installed.
    """
    return bool(skills.files(roles.HOSTS, (path,)))


def digest(data: bytes) -> str:
    """Hash bytes using the manifest checksum algorithm.

    Returns:
        The lowercase SHA-256 hexadecimal digest.
    """
    return hashlib.sha256(data).hexdigest()


@dataclasses.dataclass(frozen=True)
class Marker:
    """The manager-owned block and its exact surrounding newline convention."""

    newline: str
    separator: bool
    root_created: bool

    def __post_init__(self) -> None:
        """Validate the marker metadata.

        Raises:
            ProjectError: Marker metadata is inconsistent.
        """
        if self.newline not in ("\n", "\r\n"):
            raise ProjectError("Invalid marker newline.")
        if self.root_created and self.separator:
            raise ProjectError("Invalid marker separator.")

    def block(self) -> bytes:
        """Construct exactly the bytes owned by the manager.

        Returns:
            The full delimited block including an added separator if needed.
        """
        newline = self.newline.encode("ascii")
        prefix = newline if self.separator else b""
        return prefix + newline.join((START, LINK, END, b""))

    def remove(self, root: bytes, *, eject: bool = False) -> bytes | None:
        """Remove the block or retain its ordinary link during ejection.

        Returns:
            Updated entry bytes or None if the manager created an empty entry.

        Raises:
            ProjectError: The expected marker is missing, edited or ambiguous.
        """
        block = self.block()
        if root.count(START) != 1 or root.count(END) != 1 or block not in root:
            raise ProjectError("AGENTS.md has an edited or ambiguous marker.")
        offset = root.index(block)
        if not self.separator and offset and root[offset - 1 : offset] != b"\n":
            raise ProjectError("AGENTS.md marker is not on its own line.")
        replacement = b""
        if eject:
            newline = self.newline.encode("ascii")
            replacement = (newline if self.separator else b"") + LINK + newline
        updated = root.replace(block, replacement, 1)
        if self.root_created and not updated:
            return None
        return updated


def add_marker(root: bytes | None) -> tuple[Marker, bytes]:
    """Append a delimited block without modifying any existing entry bytes.

    Returns:
        Marker ownership metadata and the new entry bytes.

    Raises:
        ProjectError: The entry already contains manager delimiters.
    """
    current = root or b""
    if START in current or END in current:
        raise ProjectError("AGENTS.md already contains a Workflow Kit marker.")
    newline = "\r\n" if b"\r\n" in current else "\n"
    marker = Marker(
        newline, bool(current and not current.endswith(b"\n")), root is None
    )
    return marker, current + marker.block()


@dataclasses.dataclass(frozen=True)
class Manifest:
    """Current installation, file ownership and prior selection."""

    selection: Selection
    checksums: dict[str, str]
    marker: Marker
    previous: Selection | None = None

    def __post_init__(self) -> None:
        """Validate the complete ownership mapping against supported paths.

        Raises:
            ProjectError: The manifest does not describe a valid installation.
        """
        if not _owns(self.selection, set(self.checksums)):
            raise ProjectError(
                "Manifest ownership does not match selected files. "
                f"{USE_MATCHING_COMMAND} check {MANIFEST} for edits."
            )
        if any(
            not re.fullmatch(r"[0-9a-f]{64}", value)
            for value in self.checksums.values()
        ):
            raise ProjectError("Invalid manifest checksum.")

    def encode(self) -> bytes:
        """Serialize the manifest into deterministic UTF-8 JSON.

        Returns:
            The encoded manifest.
        """
        previous = (
            None if self.previous is None else _selection_data(self.previous)
        )
        data = {
            "schema": 1,
            "repository": releases.REPOSITORY,
            **_selection_data(self.selection),
            "checksums": self.checksums,
            "marker": dataclasses.asdict(self.marker),
            "previous": previous,
        }
        return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def build_manifest(
    selection: Selection,
    files: dict[str, bytes],
    marker: Marker,
    previous: Selection | None = None,
) -> Manifest:
    """Construct ownership metadata from exact installed file bytes.

    Returns:
        The manifest for the new installation.
    """
    return Manifest(
        selection,
        {path: digest(data) for path, data in files.items()},
        marker,
        previous,
    )


def _selection_data(selection: Selection) -> dict[str, object]:
    """Represent a selection in the on-disk manifest schema.

    Returns:
        The selection fields.
    """
    return {
        "version": selection.pin.version,
        "commit": selection.pin.commit,
        "components": list(selection.components),
    }


def object_fields(value: object, keys: set[str]) -> dict[str, object]:
    """Require a JSON object with exactly the expected fields.

    Returns:
        The validated top-level mapping.

    Raises:
        ProjectError: The supplied value has an unexpected shape.
    """
    if not isinstance(value, dict) or set(value) != keys:
        raise ProjectError("Unexpected metadata fields.")
    return cast(dict[str, object], value)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON fields before constructing an object.

    Returns:
        The object containing the unique fields.

    Raises:
        ProjectError: A field appears twice.
    """
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ProjectError("Duplicate metadata field.")
    return result


def decode_json(data: bytes) -> object:
    """Decode strict JSON metadata.

    Returns:
        The JSON value before schema validation.

    Raises:
        ProjectError: Metadata cannot be decoded uniquely.
    """
    try:
        return json.loads(data, object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise ProjectError(f"Invalid metadata: {error}") from error


def _parse_selection(data: dict[str, object]) -> Selection:
    """Read a selection from schema-validated fields.

    Returns:
        The validated selection.

    Raises:
        ProjectError: The field types or component selection are invalid.
        releases.ReleaseError: The version or commit is invalid.
    """
    version = data["version"]
    commit = data["commit"]
    components = data["components"]
    if not isinstance(version, str) or not isinstance(commit, str):
        raise ProjectError("Invalid release selection.")
    if not isinstance(components, list) or not all(
        isinstance(item, str) for item in components
    ):
        raise ProjectError("Invalid components.")
    return Selection(
        releases.ReleasePin(version, commit), tuple(cast(list[str], components))
    )


def _parse_marker(value: object) -> Marker:
    """Read validated marker metadata.

    Returns:
        The marker specification.

    Raises:
        ProjectError: The marker fields are invalid.
    """
    data = object_fields(value, {"newline", "separator", "root_created"})
    newline, separator, root_created = (
        data["newline"],
        data["separator"],
        data["root_created"],
    )
    if (
        not isinstance(newline, str)
        or not isinstance(separator, bool)
        or not isinstance(root_created, bool)
    ):
        raise ProjectError("Invalid marker fields.")
    return Marker(newline, separator, root_created)


def _parse_checksums(value: object) -> dict[str, str]:
    """Read the path-to-checksum mapping, before allowlist validation.

    Returns:
        The mapping with string keys and values.

    Raises:
        ProjectError: A path or checksum is not represented by text.
    """
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(item, str)
        for key, item in value.items()
    ):
        raise ProjectError("Invalid checksums.")
    return cast(dict[str, str], value)


def parse(data: bytes) -> Manifest:
    """Read a supported manifest without trusting paths from its contents.

    Returns:
        The validated manifest.

    Raises:
        ProjectError: Metadata is malformed or uses an unsupported schema.
        releases.ReleaseError: A current or previous release pin is invalid.
    """
    selection_fields = {"version", "commit", "components"}
    fields = object_fields(
        decode_json(data),
        selection_fields
        | {"schema", "repository", "checksums", "marker", "previous"},
    )
    if (
        type(fields["schema"]) is not int
        or fields["schema"] != 1
        or fields["repository"] != releases.REPOSITORY
    ):
        raise ProjectError("Unsupported manifest schema or repository.")
    previous = fields["previous"]
    return Manifest(
        _parse_selection(fields),
        _parse_checksums(fields["checksums"]),
        _parse_marker(fields["marker"]),
        None
        if previous is None
        else _parse_selection(object_fields(previous, selection_fields)),
    )

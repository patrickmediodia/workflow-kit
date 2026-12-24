"""Render worker roles for each supported host from one shared source.

Folders and suffixes are fixed here. Releases, manifests and journals supply
only role names, and names() decides which paths are role files. Sources are
handled as data. Callers read and write files.
"""

from collections.abc import Callable, Collection, Iterable, Mapping
import dataclasses
import json
import pathlib
import re
import string
import tomllib

SOURCE = "adapters/roles.toml"
_IGNORE_HEADER = (
    "# Created by workflow-kit. To refresh: workflow-kit roles --apply\n"
)
_IGNORE_ENTRY = re.compile(r"# sha256 ([0-9a-f]{64})\n/([^\n]+)\n")
_NAME = re.compile(r"[a-z]+(-[a-z]+)*")
_ROLE_FIELDS = ("description", "tier", "effort", "instructions")
_TIERS = ("advanced", "general")


class RoleError(ValueError):
    """The role source cannot be rendered."""


@dataclasses.dataclass(frozen=True)
class Host:
    """A supported host and the layout of its project role files.

    Attributes:
        label: The host's display name.
        directory: The project directory the host reads roles from.
        suffix: The filename suffix of a role file. It has one part, such as
            .md.
        declared_name: Reads the role name that a file declares, or None if
            it finds none. Raises ValueError if the file cannot be inspected.
        rule: The project file that points the host to the workflow, or None
            if the host needs none.
        retired: Whether the host is no longer offered. Installations that
            name it can still be read, changed and removed.
    """

    label: str
    directory: str
    suffix: str
    declared_name: Callable[[bytes], str | None]
    rule: str | None = None
    retired: bool = False


def _codex_name(data: bytes) -> str | None:
    """Read the name from a Codex role, without surrounding whitespace.

    Invalid UTF-8 or TOML raises a ValueError.

    Returns:
        The declared name, or None if there is no text name.
    """
    name = tomllib.loads(data.decode("utf-8")).get("name")
    return name.strip() if isinstance(name, str) else None


def _claude_name(data: bytes) -> str | None:
    """Read a plain or quoted top-level name from Claude Code frontmatter.

    This is not a YAML parser. Block scalars, escapes and flow mappings are
    not decoded.

    Returns:
        The declared name, or None if the frontmatter has no name line.
    """
    first, *lines = data.decode("utf-8-sig", errors="replace").split("\n")
    if first.rstrip() != "---":
        return None
    for line in lines:
        if line.rstrip() == "---":
            break
        # Indented keys belong to another field, so keep leading spaces.
        key, _, value = line.partition(":")
        if key.rstrip() not in ("name", '"name"', "'name'"):
            continue
        value = value.strip()
        if value.startswith(('"', "'")):
            return value[1:].partition(value[0])[0]
        return re.split(r"\s#", value, maxsplit=1)[0].rstrip()
    return None


# Manifests store hosts in this order. Add new hosts at the end, and never
# reorder or delete them.
HOSTS: Mapping[str, Host] = {
    "codex": Host("Codex", ".codex/agents", ".toml", _codex_name),
    "claude": Host(
        "Claude Code",
        ".claude/agents",
        ".md",
        _claude_name,
        rule=".claude/rules/workflow-kit.md",
    ),
}


def offered() -> tuple[str, ...]:
    """List the hosts that users can select.

    Returns:
        The HOSTS keys that are not retired.
    """
    return tuple(name for name, host in HOSTS.items() if not host.retired)


def sources(hosts: Collection[str]) -> tuple[str, ...]:
    """List the files needed to render roles for the given HOSTS keys.

    Returns:
        Paths relative to the Workflow Kit root, or none without hosts.
    """
    if not hosts:
        return ()
    return (SOURCE, *(_template_path(host) for host in hosts))


def rules(hosts: Collection[str]) -> dict[str, str]:
    """Map the workflow rules of the given HOSTS keys to their destinations.

    Returns:
        Source paths and project paths.
    """
    return {
        f"adapters/{host}/rule.md": rule
        for host in hosts
        if (rule := HOSTS[host].rule) is not None
    }


def destinations(
    hosts: Collection[str], role_names: Collection[str]
) -> tuple[str, ...]:
    """List the files of the named roles for the given HOSTS keys.

    Returns:
        Paths relative to the project root.
    """
    return tuple(
        f"{HOSTS[host].directory}/{name}{HOSTS[host].suffix}"
        for host in hosts
        for name in role_names
    )


def names(hosts: Collection[str], paths: Iterable[str]) -> set[str]:
    """Find the roles whose files are among untrusted paths.

    A role file has a safe name and is directly inside the agents directory
    of one of the given HOSTS keys.

    Returns:
        The role names. Other paths are ignored.
    """
    return {
        name
        for path in paths
        if _NAME.fullmatch(name := pathlib.PurePosixPath(path).stem)
        and path in destinations(hosts, (name,))
    }


def files(hosts: Collection[str], paths: Iterable[str]) -> tuple[str, ...]:
    """Select the role files of the given HOSTS keys from untrusted paths.

    Returns:
        The role files, in the order given.
    """
    return tuple(path for path in paths if names(hosts, (path,)))


def ignore_path(host: str) -> str:
    """Locate the ignore file that keeps a host's local roles out of Git.

    Returns:
        Its path relative to the project root.
    """
    return f"{HOSTS[host].directory}/.gitignore"


def render_ignore(host: str, checksums: Mapping[str, str]) -> bytes:
    """List a host's role files, and the ignore file itself, for Git.

    Args:
        host: The HOSTS key.
        checksums: Checksums by path. Paths that are not role files of this
            host are left out.

    Returns:
        The complete ignore file.
    """
    entries = (
        f"# sha256 {checksums[path]}\n/{pathlib.PurePosixPath(path).name}\n"
        for path in sorted(files((host,), checksums))
    )
    return "".join((_IGNORE_HEADER, "/.gitignore\n", *entries)).encode()


def parse_ignore(host: str, data: bytes) -> dict[str, str] | None:
    """Read the roles that an untrusted ignore file says were generated.

    Only the exact output of render_ignore is accepted, so a result names
    only role files of this host.

    Returns:
        Checksums by path, or None if the file is not a generated one.

    Raises:
        RoleError: The file starts like a generated one but was changed.
    """
    text = data.decode("utf-8", errors="replace")
    checksums = {
        f"{HOSTS[host].directory}/{name}": checksum
        for checksum, name in _IGNORE_ENTRY.findall(text)
    }
    if render_ignore(host, checksums) == data:
        return checksums
    if text.startswith(_IGNORE_HEADER.rstrip()):
        raise RoleError(f"{ignore_path(host)} was edited")
    return None


def render(
    hosts: Collection[str], contents: Mapping[str, bytes]
) -> dict[str, bytes]:
    """Validate the source and render all roles for the given HOSTS keys.

    Args:
        hosts: The hosts to render.
        contents: The bytes of at least every path in sources(hosts).

    Returns:
        The contents of each role file by its project path.

    Raises:
        RoleError: The source or a template is invalid or unsupported.
    """
    if not hosts:
        return {}
    try:
        document = tomllib.loads(contents[SOURCE].decode("utf-8"))
    except ValueError as error:
        raise RoleError(f"{SOURCE}: {error}") from error
    tables = _fields(document, ("models", "roles"), SOURCE)
    roles = {
        name: _role(value, f"{SOURCE} [roles.{name}]")
        for name, value in _role_tables(tables["roles"])
    }
    rendered = {}
    for host in hosts:
        models = _models(tables["models"], host)
        for name, role in roles.items():
            (path,) = destinations((host,), (name,))
            rendered[path] = _render_role(
                host,
                contents[_template_path(host)],
                {
                    "name": name,
                    "description": role["description"],
                    "model": models[role["tier"]],
                    "effort": role["effort"],
                },
                role["instructions"],
            )
    return rendered


def _template_path(host: str) -> str:
    return f"adapters/{host}/role.tmpl"


def _unsupported(location: str, problem: str) -> str:
    """Describe a source that this version does not understand.

    Returns:
        A message that also covers a source from a later release.
    """
    return (
        f"{location}: {problem}. If the source is correct, "
        "update workflow-kit and retry."
    )


def _role_tables(value: object) -> list[tuple[str, object]]:
    """Require at least one role and only safe role names.

    Returns:
        Role names and unvalidated values, ordered by name.

    Raises:
        RoleError: There are no roles or a name is unsafe.
    """
    location = f"{SOURCE} [roles]"
    if not isinstance(value, dict) or not value:
        raise RoleError(_unsupported(location, "expected at least one role"))
    for name in value:
        if not _NAME.fullmatch(name):
            raise RoleError(
                _unsupported(
                    location,
                    f"role name {name!r} is not lowercase words joined by "
                    "hyphens",
                )
            )
    return sorted(value.items())


def _fields(
    value: object, names: Collection[str], location: str
) -> dict[str, object]:
    """Require a table with exactly the given names.

    Returns:
        The table's values in the order of the names.

    Raises:
        RoleError: The value is not a table or has other names.
    """
    if not isinstance(value, dict):
        raise RoleError(_unsupported(location, "expected a table"))
    if missing := sorted(set(names) - value.keys()):
        raise RoleError(_unsupported(location, f"missing {', '.join(missing)}"))
    if unknown := sorted(value.keys() - set(names)):
        # Unlike the expected names, these may hold control characters.
        listed = ", ".join(map(repr, unknown))
        raise RoleError(_unsupported(location, f"unknown {listed}"))
    return {name: value[name] for name in names}


def _text(value: object, location: str) -> str:
    """Require text that JSON quoting keeps valid in both TOML and YAML.

    Returns:
        The original text.

    Raises:
        RoleError: The value is not text, is blank or is not printable.
    """
    if not isinstance(value, str):
        raise RoleError(_unsupported(location, "expected text"))
    if not value.strip():
        raise RoleError(f"{location}: expected nonempty text")
    if not value.isprintable():
        raise RoleError(f"{location}: contains a nonprintable character")
    return value


def _role(value: object, location: str) -> dict[str, str]:
    """Validate one role.

    Returns:
        The role's text fields.

    Raises:
        RoleError: A field, the tier or the text is invalid.
    """
    role = {}
    for field, text in _fields(value, _ROLE_FIELDS, location).items():
        place = f"{location} {field}"
        if field == "instructions" and isinstance(text, str):
            _text(text.replace("\n", " "), place)
            # Instructions go into a TOML multiline string unquoted.
            if "\\" in text or '"""' in text:
                raise RoleError(
                    f"{place}: contains a backslash or triple quotes"
                )
            role[field] = text
        else:
            role[field] = _text(text, place)
    if role["tier"] not in _TIERS:
        raise RoleError(_unsupported(location, f"unknown tier {role['tier']}"))
    return role


def _models(value: object, host: str) -> dict[str, str]:
    """Validate the models of one host, ignoring other hosts.

    Returns:
        The model for each tier.

    Raises:
        RoleError: The host's table is missing or invalid.
    """
    if not isinstance(value, dict) or host not in value:
        raise RoleError(_unsupported(f"{SOURCE} [models]", f"missing {host}"))
    location = f"{SOURCE} [models.{host}]"
    return {
        tier: _text(model, f"{location} {tier}")
        for tier, model in _fields(value[host], _TIERS, location).items()
    }


def _render_role(
    host: str, template: bytes, settings: dict[str, str], instructions: str
) -> bytes:
    """Fill in a host's template for one role.

    Returns:
        The role file's contents.

    Raises:
        RoleError: The template is invalid, has an undefined variable or
            does not declare the role's name.
    """
    location = _template_path(host)
    # A JSON string of printable text is also a valid double-quoted string in
    # TOML and YAML.
    values = {
        field: json.dumps(text, ensure_ascii=False)
        for field, text in settings.items()
    }
    try:
        data = (
            string.Template(template.decode("utf-8"))
            .substitute(values, instructions=instructions)
            .encode()
        )
        declared = HOSTS[host].declared_name(data)
    except KeyError as error:
        raise RoleError(
            _unsupported(location, f"undefined variable {error}")
        ) from error
    except ValueError as error:
        raise RoleError(_unsupported(location, str(error))) from error
    if declared != settings["name"]:
        raise RoleError(
            _unsupported(location, "does not declare the role name")
        )
    return data

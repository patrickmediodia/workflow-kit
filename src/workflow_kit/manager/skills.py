"""Decide which files are kit skills and whether their content is acceptable.

Releases, manifests and ignore files supply only paths, and the layout here
decides which of them are skill files. Content is handled as data.
"""

from collections.abc import Collection, Iterable, Mapping
import functools
import re

from workflow_kit.manager import ignores

# The one skill that agents may start by themselves.
_SELF_STARTING = "write-docs-and-issues"
# The setting under which the manager installs skills.
COMPONENT = "local"
# The folder that each host reads project skills from.
DIRECTORIES: Mapping[str, str] = {
    "codex": ".agents/skills",
    "claude": ".claude/skills",
}
_PREFIX = "skills/"
_WORDS = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_SKILL = "SKILL.md"
_CODEX_SETTINGS = "agents/openai.yaml"
_FILE = re.compile(
    rf"({_WORDS})/(?:SKILL\.md|agents/openai\.yaml|assets/{_WORDS}\.md)"
)
# A value is one plain YAML scalar, so it cannot quote or continue other lines.
_FIELD = re.compile(
    r"(name|description|disable-model-invocation): "
    r"([^\s\"'|>&*!{}\[\]%@`#?,-].*)"
)
_EXPLICIT_ONLY = (b"policy:", b"  allow_implicit_invocation: false")
_IMPLICIT = (b"policy:", b"  allow_implicit_invocation: true")
_UNINSTALLED_GUIDE = "docs/setup/github-settings.md"
# Claude Code runs the command in an inline !`command` or a fenced ```! block
# while it loads a skill.
_LOAD_COMMANDS = (b"!`", b"```!")


class SkillError(ValueError):
    """A release has a skill file or setting that cannot be installed."""


def sources(paths: Iterable[str]) -> tuple[str, ...]:
    """Select a release's skill files, refusing any unknown one.

    Args:
        paths: Every path in the release.

    Returns:
        The paths below skills/, in order.

    Raises:
        SkillError: A file is outside the skill layout, or a skill lacks its
            instructions or its Codex settings.
    """
    found = tuple(sorted(x for x in paths if x.startswith(_PREFIX)))
    names = set()
    for path in found:
        match = _FILE.fullmatch(path.removeprefix(_PREFIX))
        if match is None:
            raise SkillError(_unsupported(path, "not a known skill file"))
        names.add(match[1])
    for name in sorted(names):
        for required in (_SKILL, _CODEX_SETTINGS):
            path = f"{_PREFIX}{name}/{required}"
            if path not in found:
                raise SkillError(_unsupported(path, "missing"))
    return found


def destinations(
    hosts: Collection[str], release_paths: Iterable[str]
) -> dict[str, str]:
    """Map the installed skill files of the given hosts to their sources.

    Returns:
        Project paths and release paths.
    """
    return {
        f"{DIRECTORIES[host]}/{path.removeprefix(_PREFIX)}": path
        for path in release_paths
        for host in hosts
    }


def files(hosts: Collection[str], paths: Iterable[str]) -> tuple[str, ...]:
    """Select the skill files of the given hosts from untrusted paths.

    Returns:
        The skill files, in the order given.
    """
    prefixes = tuple(f"{DIRECTORIES[host]}/" for host in hosts)
    return tuple(
        path
        for path in paths
        for prefix in prefixes
        if path.startswith(prefix)
        and _FILE.fullmatch(path.removeprefix(prefix))
    )


def installed_sources(hosts: Collection[str], paths: Iterable[str]) -> set[str]:
    """Find the release paths of the skill files among untrusted paths.

    Returns:
        The release paths that any of the hosts has a file for.
    """
    found = tuple(paths)
    return {
        _PREFIX + path.removeprefix(f"{DIRECTORIES[host]}/")
        for host in hosts
        for path in files((host,), found)
    }


def folder(host: str) -> ignores.Folder:
    """Describe the folder that holds a host's skills.

    Returns:
        The folder.
    """
    return ignores.Folder(
        host, DIRECTORIES[host], "skills", functools.partial(files, (host,))
    )


def runs_on_load(data: bytes) -> bool:
    """Look for a shell command that runs while a skill loads.

    Returns:
        Whether the text has one.
    """
    return any(marker in data for marker in _LOAD_COMMANDS)


def check(contents: Mapping[str, bytes]) -> None:
    """Require that no skill can run commands or grant permissions.

    Only the writing skill may let agents start it.

    Args:
        contents: Skill file contents by release path.

    Raises:
        SkillError: A skill runs a command while it loads, has a setting that
            is not allowed, or may start uninvoked without being the writing
            skill.
    """
    for path, data in contents.items():
        name, _, file = path.removeprefix(_PREFIX).partition("/")
        if runs_on_load(data):
            raise SkillError(
                _unsupported(path, "may not run a command while it loads")
            )
        if file == _SKILL:
            _check_settings(path, name, data)
        elif file == _CODEX_SETTINGS:
            _check_codex_settings(path, name, data)


def link_uninstalled_guides(data: bytes, base_url: str) -> bytes:
    """Name guides that projects do not have by their web address.

    Returns:
        The adapted bytes.
    """
    return data.replace(
        _UNINSTALLED_GUIDE.encode(),
        f"{base_url}/{_UNINSTALLED_GUIDE}".encode(),
    )


def _check_settings(path: str, name: str, data: bytes) -> None:
    """Validate the settings block at the top of a skill's instructions.

    Raises:
        SkillError: The block is missing or has other than the known settings.
    """
    lines = data.decode("utf-8", errors="replace").split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise SkillError(_unsupported(path, "has no settings block"))
    settings: dict[str, str] = {}
    for line in lines[1 : lines.index("---", 1)]:
        match = _FIELD.fullmatch(line)
        if (
            match is None
            or not line.isprintable()
            or match[1] in settings
            # Neither form is valid inside a plain YAML scalar.
            or ": " in match[2]
            or match[2].endswith(":")
        ):
            raise SkillError(_unsupported(path, f"unknown setting {line!r}"))
        settings[match[1]] = match[2]
    allowed: tuple[str | None, ...] = ("true",)
    if name == _SELF_STARTING:
        allowed = ("true", None)
    if (
        settings.get("name") != name
        or settings.get("disable-model-invocation") not in allowed
    ):
        raise SkillError(
            _unsupported(
                path,
                f"needs name: {name} and, unless it is {_SELF_STARTING}, "
                "disable-model-invocation: true",
            )
        )


def _check_codex_settings(path: str, name: str, data: bytes) -> None:
    """Validate a skill's Codex settings.

    Raises:
        SkillError: The file has other than the settings allowed for the skill.
    """
    allowed = [_EXPLICIT_ONLY]
    if name == _SELF_STARTING:
        allowed.append(_IMPLICIT)
    if tuple(data.removesuffix(b"\n").split(b"\n")) not in allowed:
        raise SkillError(
            _unsupported(
                path,
                f"may only turn off implicit invocation, unless it is "
                f"{_SELF_STARTING}",
            )
        )


def _unsupported(path: str, problem: str) -> str:
    """Describe a skill that this version does not install.

    Returns:
        A message that also covers a skill from a later release.
    """
    return (
        f"{path!r}: {problem}. Update workflow-kit, or choose a release "
        "that it supports."
    )

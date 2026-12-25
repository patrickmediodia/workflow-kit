"""Render optional GitHub read permissions from one shared list.

The commands a list may contain and every project path are fixed here. Sources
are handled as data. Callers read and write files.
"""

from collections.abc import Collection, Mapping
import json
import tomllib

COMPONENT = "github-reads"
SOURCE = "adapters/github-reads.toml"
_DESTINATIONS = {
    "codex": (".codex/rules/workflow-kit-github-reads.rules",),
    # The plugin registers the script. Claude Code loads it from this folder,
    # so the manager needs no change to the project's settings.
    "claude": (
        ".claude/hooks/workflow-kit-github-reads.py",
        ".claude/skills/workflow-kit-github-reads/.claude-plugin/plugin.json",
    ),
}
_CLAUDE_SCRIPT = "adapters/claude/github_reads.py"
_CLAUDE_PLUGIN = "adapters/claude/github_reads.json"
_CLAUDE_COMMANDS = b"\nCOMMANDS: tuple[str, ...] = ()\n"
_VERBS = ("view", "list", "status", "checks", "diff", "watch")
_ALLOWED = frozenset(
    (
        *(
            f"gh {subject} {verb}"
            for subject in (
                *("issue", "pr", "repo", "run"),
                *("release", "label", "workflow"),
            )
            for verb in _VERBS
        ),
        *(
            f"gh search {subject}"
            for subject in ("issues", "prs", "commits", "code", "repos")
        ),
    )
)
_CODEX_HEADER = (
    "# Created by workflow-kit. Allows GitHub reads without asking.\n"
)


class PermissionSourceError(ValueError):
    """The permission sources cannot be rendered."""


def sources(hosts: Collection[str]) -> tuple[str, ...]:
    """List the files needed to render permissions for the given hosts.

    Returns:
        Paths relative to the Workflow Kit root, or none without hosts.
    """
    if not hosts:
        return ()
    claude = (_CLAUDE_SCRIPT, _CLAUDE_PLUGIN) if "claude" in hosts else ()
    return (SOURCE, *claude)


def destinations(hosts: Collection[str]) -> tuple[str, ...]:
    """List the files that grant permissions in the given hosts.

    Returns:
        Paths relative to the project root.
    """
    return tuple(path for host in hosts for path in _DESTINATIONS[host])


def commands(source: bytes) -> tuple[str, ...]:
    """Read and validate the shared list.

    Args:
        source: The contents of SOURCE.

    Returns:
        The commands in alphabetical order.

    Raises:
        PermissionSourceError: The list is malformed, or has a command that is
            repeated or that this version does not know as a read.
    """
    try:
        document = tomllib.loads(source.decode("utf-8"))
    except ValueError as error:
        raise PermissionSourceError(f"{SOURCE}: {error}") from error
    listed = document.get("commands")
    if document.keys() != {"commands"} or not isinstance(listed, list):
        raise PermissionSourceError(
            _unsupported(SOURCE, "expected only a commands list")
        )
    if not listed:
        raise PermissionSourceError(
            _unsupported(SOURCE, "expected at least one command")
        )
    for command in listed:
        if not isinstance(command, str) or command not in _ALLOWED:
            raise PermissionSourceError(
                _unsupported(SOURCE, f"{command!r} is not a known GitHub read")
            )
    if len(set(listed)) != len(listed):
        raise PermissionSourceError(f"{SOURCE}: a command is repeated")
    return tuple(sorted(listed))


def render(
    hosts: Collection[str], contents: Mapping[str, bytes]
) -> dict[str, bytes]:
    """Validate the shared list and render each host's permission files.

    Args:
        hosts: The hosts to render.
        contents: The bytes of at least every path in sources(hosts).

    Returns:
        The contents of each path in destinations(hosts).
    """
    if not hosts:
        return {}
    listed = commands(contents[SOURCE])
    files = {}
    if "codex" in hosts:
        (rules,) = _DESTINATIONS["codex"]
        files[rules] = _render_codex(listed)
    if "claude" in hosts:
        script, plugin = _DESTINATIONS["claude"]
        files[script] = _render_claude(contents[_CLAUDE_SCRIPT], listed)
        files[plugin] = contents[_CLAUDE_PLUGIN]
    return files


def _render_codex(listed: tuple[str, ...]) -> bytes:
    """Write one Codex prefix rule for each command.

    Returns:
        The rules file.
    """
    rules = (
        "prefix_rule(\n"
        f"    pattern={json.dumps(command.split())},\n"
        '    decision="allow",\n'
        f'    match=["{command}", "{command} --help"],\n'
        f'    not_match=["{command.replace("gh", "gh --repo o/r", 1)}"],\n'
        ")\n"
        for command in listed
    )
    return "".join((_CODEX_HEADER, *rules)).encode()


def _render_claude(script: bytes, listed: tuple[str, ...]) -> bytes:
    """Put the commands into the Claude Code hook script.

    Returns:
        The complete script.

    Raises:
        PermissionSourceError: The script has no single place for them.
    """
    if script.count(_CLAUDE_COMMANDS) != 1:
        raise PermissionSourceError(
            _unsupported(_CLAUDE_SCRIPT, "expected one empty COMMANDS line")
        )
    lines = "".join(f'    "{command}",\n' for command in listed)
    return script.replace(
        _CLAUDE_COMMANDS,
        f"\nCOMMANDS: tuple[str, ...] = (\n{lines})\n".encode(),
    )


def _unsupported(location: str, problem: str) -> str:
    """Describe a source that this version does not understand.

    Returns:
        A message that also covers a source from a later release.
    """
    return (
        f"{location}: {problem}. If the source is correct, "
        "update workflow-kit and retry."
    )

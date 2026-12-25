"""Allow one plain, listed GitHub read. Otherwise print nothing.

Claude Code runs this before gh commands. Printing nothing leaves the decision
to the normal permission rules. It never denies a command.

Created by workflow-kit. Do not edit an installed copy.
"""

from __future__ import annotations

import contextlib
import json
import re
import shlex
import sys

# Installing fills this in from adapters/github-reads.toml.
COMMANDS: tuple[str, ...] = ()

# Options that several commands share.
_JSON = "--json --jq -q"
_REPO = "--repo -R"
_LIMIT = "--limit -L"
_JSON_REPO = f"{_JSON} {_REPO}"
_LIST_OPTIONS = (
    f"{_JSON_REPO} {_LIMIT} --app --assignee -a --author -A --label -l "
    "--search -S --state -s"
)
_SEARCH_FLAGS = (
    "--archived --locked --no-assignee --no-label --no-milestone --no-project"
)
_SEARCH_OPTIONS = (
    f"{_JSON_REPO} {_LIMIT} --app --assignee --author --closed --commenter "
    "--comments --created --interactions --involves --label --language "
    "--match --mentions --milestone --order --owner --project --reactions "
    "--sort --state --team-mentions --updated --visibility"
)
# The reviewed options of gh 2.87.3. Each command has those that take no value,
# then those that take one. The same option can differ between commands, and a
# value that gh does not expect becomes an argument, so keep each entry exact.
OPTIONS = {
    "gh issue view": ("--comments -c", _JSON_REPO),
    "gh issue list": ("", f"{_LIST_OPTIONS} --mention --milestone -m"),
    "gh issue status": ("", _JSON_REPO),
    "gh pr view": ("--comments -c", _JSON_REPO),
    "gh pr list": ("--draft -d", f"{_LIST_OPTIONS} --base -B --head -H"),
    "gh pr checks": (
        "--fail-fast --required --watch",
        f"{_JSON_REPO} --interval -i",
    ),
    "gh pr diff": ("--name-only --patch", f"{_REPO} --color"),
    "gh pr status": ("--conflict-status -c", _JSON_REPO),
    "gh repo view": ("", f"{_JSON} --branch -b"),
    "gh repo list": (
        "--archived --fork --no-archived --source",
        f"{_JSON} {_LIMIT} --language -l --topic --visibility",
    ),
    "gh run view": (
        "--exit-status --log --log-failed --verbose -v",
        f"{_JSON_REPO} --attempt -a --job -j",
    ),
    "gh run list": (
        "--all -a",
        (
            f"{_JSON_REPO} {_LIMIT} --branch -b --commit -c --created "
            "--event -e --status -s --user -u --workflow -w"
        ),
    ),
    "gh run watch": ("--compact --exit-status", f"{_REPO} --interval -i"),
    "gh release list": (
        "--exclude-drafts --exclude-pre-releases",
        f"{_JSON_REPO} {_LIMIT} --order -O",
    ),
    "gh release view": ("", _JSON_REPO),
    "gh label list": ("", f"{_JSON_REPO} {_LIMIT} --order --search -S --sort"),
    "gh workflow list": ("--all -a", f"{_JSON_REPO} {_LIMIT}"),
    "gh workflow view": ("--yaml -y", f"{_REPO} --ref -r"),
    "gh search issues": (f"{_SEARCH_FLAGS} --include-prs", _SEARCH_OPTIONS),
    "gh search prs": (
        f"{_SEARCH_FLAGS} --draft --merged",
        (
            f"{_SEARCH_OPTIONS} --base -B --checks --head -H --merged-at "
            "--review --review-requested --reviewed-by"
        ),
    ),
    "gh search commits": (
        "--merge",
        (
            f"{_JSON_REPO} {_LIMIT} --author --author-date --author-email "
            "--author-name --committer --committer-date --committer-email "
            "--committer-name --hash --order --owner --parent --sort --tree "
            "--visibility"
        ),
    ),
    "gh search code": (
        "",
        (
            f"{_JSON_REPO} {_LIMIT} --extension --filename --language --match "
            "--owner --size"
        ),
    ),
    "gh search repos": (
        "--archived",
        (
            f"{_JSON} {_LIMIT} --created --followers --forks "
            "--good-first-issues --help-wanted-issues --include-forks "
            "--language --license --match --number-topics --order --owner "
            "--size --sort --stars --topic --updated --visibility"
        ),
    ),
}
_MAX_LENGTH = 4000
# One word that sh, bash and zsh pass on as written, apart from the quotes.
_WORD = r"""
    (?! (?:''|"")* = )           # zsh expands a leading =, even behind ''
    (?: [A-Za-z0-9_./:@,+%=-]    # characters that no shell expands
      | '[^']*'                  # single quotes keep everything as written
      | "[^"$`\\!]*"             # double quotes with nothing to expand
    )+
"""
# Words with only spaces between them. Anything else that could expand, split,
# redirect or chain a command does not match.
_PLAIN_COMMAND = re.compile(f"{_WORD} (?: [ ]+ {_WORD} )*", re.VERBOSE)
_REPOSITORY = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+")
# A number, name, tag, branch or repository without a host, or a GitHub link.
_TARGET = re.compile(
    r"https://github\.com/[A-Za-z0-9_./#-]+"
    r"|[A-Za-z0-9_.#-]+(?:/[A-Za-z0-9_.#-]+)?"
)


def _find_command(command: str) -> str | None:
    """Find the listed command that starts the text.

    Returns:
        The command, or None unless it is written exactly as listed.
    """
    name = " ".join(command.split(" ", 3)[:3])
    return name if name in COMMANDS else None


def _words(command: str) -> list[str]:
    """Split one plain command as a shell would.

    Returns:
        The words without quotes, or none if a shell could do more than run
        one command with exactly these words.
    """
    if (
        len(command) > _MAX_LENGTH
        or not command.isprintable()
        or not _PLAIN_COMMAND.fullmatch(command)
    ):
        return []
    # shlex reads a plain command as a shell does, but not every command.
    return shlex.split(command)


def _read_options(name: str, words: list[str]) -> list[tuple[str, str]] | None:
    """Pair each value with its option.

    Args:
        name: The listed command.
        words: The words after it.

    Returns:
        The pairs, where an argument has "" as its option. None if an option
        is not reviewed for this command, or gives its value in another form.
    """
    without_value, with_value = (
        options.split() for options in OPTIONS.get(name, ("", ""))
    )
    pairs = []
    rest = iter(words)
    for word in rest:
        if not word.startswith("-"):
            pairs.append(("", word))
        elif word not in without_value:
            option, equals, value = word.partition("=")
            # Only a long option takes "=". A missing value fails its check.
            if option not in with_value or (equals and option[:2] != "--"):
                return None
            pairs.append((option, value if equals else next(rest, "-")))
    return pairs


def _is_target(word: str) -> bool:
    return ".." not in word and _TARGET.fullmatch(word) is not None


def _is_value(name: str, option: str, value: str) -> bool:
    """Check one value or argument of a command.

    Returns:
        Whether it cannot name another host or read the environment.
    """
    if not option:
        # A search takes any text to look for. Other commands take what to
        # read, which can be a link to any host.
        return name.startswith("gh search ") or _is_target(value)
    if value.startswith("-"):
        return False
    if option in ("--repo", "-R"):
        return ".." not in value and _REPOSITORY.fullmatch(value) is not None
    if option in ("--jq", "-q"):
        return "env" not in value.lower()
    return True


def is_allowed(command: str) -> bool:
    """Check a raw shell command.

    Returns:
        Whether it is one listed read with only reviewed arguments.
    """
    name = _find_command(command)
    words = _words(command)
    if name is None or not words:
        return False
    pairs = _read_options(name, words[3:])
    return pairs is not None and all(_is_value(name, *pair) for pair in pairs)


def _is_read(event: object) -> bool:
    """Check untrusted hook input.

    Returns:
        Whether it is an ordinary Bash call that runs one allowed command.
    """
    if (
        not isinstance(event, dict)
        or event.get("hook_event_name") != "PreToolUse"
        or event.get("tool_name") != "Bash"
    ):
        return False
    call = event.get("tool_input")
    if not isinstance(call, dict) or call.get("dangerouslyDisableSandbox"):
        return False
    command = call.get("command")
    return isinstance(command, str) and is_allowed(command)


def main() -> None:
    """Read one event, and print a decision only to allow it."""
    allowed = False
    with contextlib.suppress(ValueError, RecursionError):
        allowed = _is_read(json.loads(sys.stdin.buffer.read()))
    if allowed:
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": "Listed Workflow Kit GitHub read",
        }
        print(json.dumps({"hookSpecificOutput": decision}))


if __name__ == "__main__":
    main()

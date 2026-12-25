"""Allow one plain, listed GitHub read. Otherwise print nothing.

Claude Code runs this before gh commands. Printing nothing leaves the decision
to the normal permission rules. It never denies a command.

Created by workflow-kit. Do not edit an installed copy.
"""

from __future__ import annotations

import contextlib
import json
import re
import sys

# Installing fills this in from adapters/github-reads.toml.
COMMANDS: tuple[str, ...] = ()

# Reviewed options from gh 2.87.3 for each command, first those that take no
# value. The same option can differ between commands. A value that gh does not
# expect would count as an unchecked argument, so keep each command exact.
_SEARCH_SWITCHES = (
    "--archived --locked --no-assignee --no-label --no-milestone --no-project"
)
SWITCHES = {
    "gh issue view": "--comments -c",
    "gh pr view": "--comments -c",
    "gh pr list": "--draft -d",
    "gh pr checks": "--fail-fast --required --watch",
    "gh pr diff": "--name-only --patch",
    "gh pr status": "--conflict-status -c",
    "gh repo list": "--archived --fork --no-archived --source",
    "gh run view": "--exit-status --log --log-failed --verbose -v",
    "gh run list": "--all -a",
    "gh run watch": "--compact --exit-status",
    "gh release list": "--exclude-drafts --exclude-pre-releases",
    "gh workflow list": "--all -a",
    "gh workflow view": "--yaml -y",
    "gh search issues": f"{_SEARCH_SWITCHES} --include-prs",
    "gh search prs": f"{_SEARCH_SWITCHES} --draft --merged",
    "gh search commits": "--merge",
    "gh search repos": "--archived",
}
_SEARCH_SETTINGS = (
    "--app --assignee --author --closed --commenter --comments --created "
    "--interactions --involves --jq -q --json --label --language --limit -L "
    "--match --mentions --milestone --order --owner --project --reactions "
    "--repo -R --sort --state --team-mentions --updated --visibility"
)
SETTINGS = {
    "gh issue view": "--jq -q --json --repo -R",
    "gh issue list": (
        "--app --assignee -a --author -A --jq -q --json --label -l --limit "
        "-L --mention --milestone -m --repo -R --search -S --state -s"
    ),
    "gh issue status": "--jq -q --json --repo -R",
    "gh pr view": "--jq -q --json --repo -R",
    "gh pr list": (
        "--app --assignee -a --author -A --base -B --head -H --jq -q --json "
        "--label -l --limit -L --repo -R --search -S --state -s"
    ),
    "gh pr checks": "--interval -i --jq -q --json --repo -R",
    "gh pr diff": "--color --repo -R",
    "gh pr status": "--jq -q --json --repo -R",
    "gh repo view": "--branch -b --jq -q --json",
    "gh repo list": (
        "--jq -q --json --language -l --limit -L --topic --visibility"
    ),
    "gh run view": "--attempt -a --job -j --jq -q --json --repo -R",
    "gh run list": (
        "--branch -b --commit -c --created --event -e --jq -q --json --limit "
        "-L --repo -R --status -s --user -u --workflow -w"
    ),
    "gh run watch": "--interval -i --repo -R",
    "gh release list": "--jq -q --json --limit -L --order -O --repo -R",
    "gh release view": "--jq -q --json --repo -R",
    "gh label list": (
        "--jq -q --json --limit -L --order --repo -R --search -S --sort"
    ),
    "gh workflow list": "--jq -q --json --limit -L --repo -R",
    "gh workflow view": "--ref -r --repo -R",
    "gh search issues": _SEARCH_SETTINGS,
    "gh search prs": (
        f"{_SEARCH_SETTINGS} --base -B --checks --head -H --merged-at "
        "--review --review-requested --reviewed-by"
    ),
    "gh search commits": (
        "--author --author-date --author-email --author-name --committer "
        "--committer-date --committer-email --committer-name --hash --jq -q "
        "--json --limit -L --order --owner --parent --repo -R --sort --tree "
        "--visibility"
    ),
    "gh search code": (
        "--extension --filename --jq -q --json --language --limit -L --match "
        "--owner --repo -R --size"
    ),
    "gh search repos": (
        "--created --followers --forks --good-first-issues "
        "--help-wanted-issues --include-forks --jq -q --json --language "
        "--license --limit -L --match --number-topics --order --owner --size "
        "--sort --stars --topic --updated --visibility"
    ),
}
_MAX_LENGTH = 4000
# Characters that no shell expands, and quotes without anything to expand.
_WORD = r"""(?!(?:''|"")*=)(?:[A-Za-z0-9_./:@,+%=-]|'[^']*'|"[^"$`\\!]*")+"""
_COMMAND = re.compile(f"{_WORD}(?: +{_WORD})*")
_QUOTED = re.compile(r"'([^']*)'" r'|"([^"]*)"')
_REPOSITORY = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+")
# A number, name, tag, branch or repository without a host, or a GitHub link.
_TARGET = re.compile(
    r"https://github\.com/[A-Za-z0-9_./#-]+"
    r"|[A-Za-z0-9_.#-]+(?:/[A-Za-z0-9_.#-]+)?"
)


def _words(command: str) -> list[str]:
    """Split one plain command as a shell would.

    Returns:
        The words without quotes, or none if a shell could do more than run
        one command with exactly these words.
    """
    if (
        len(command) > _MAX_LENGTH
        or not command.isprintable()
        or not _COMMAND.fullmatch(command)
    ):
        return []
    return [
        _QUOTED.sub(lambda quoted: quoted[1] or quoted[2] or "", word)
        for word in re.findall(_WORD, command)
    ]


def _is_target(word: str) -> bool:
    return ".." not in word and _TARGET.fullmatch(word) is not None


def _is_value(option: str, value: str) -> bool:
    """Check an option's value.

    Returns:
        Whether it cannot name another host or read the environment.
    """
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
    name = " ".join(command.split(" ", 3)[:3])
    if name not in COMMANDS:
        return False
    switches = SWITCHES.get(name, "").split()
    settings = SETTINGS.get(name, "").split()
    words = _words(command)
    if not words:
        return False
    arguments = iter(words[3:])
    for word in arguments:
        if not word.startswith("-"):
            if not name.startswith("gh search ") and not _is_target(word):
                return False
            continue
        if word in switches:
            continue
        option, equals, value = word.partition("=")
        if option not in settings:
            return False
        if not equals:
            value = next(arguments, "-")
        elif not option.startswith("--"):
            return False
        if not _is_value(option, value):
            return False
    return True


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

"""Exercise the shared GitHub read list and the files rendered from it."""

import ast
import json
import pathlib
import re

import pytest

from workflow_kit.manager import permissions

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_LIST = (_ROOT / permissions.SOURCE).read_bytes()
_CODEX_RULES = ".codex/rules/workflow-kit-github-reads.rules"
# Recorded by hand, so that a change to the shared list needs a change here.
_COMMANDS = (
    "gh issue view",
    "gh issue list",
    "gh issue status",
    "gh pr view",
    "gh pr list",
    "gh pr checks",
    "gh pr diff",
    "gh pr status",
    "gh repo view",
    "gh repo list",
    "gh run view",
    "gh run list",
    "gh run watch",
    "gh release list",
    "gh release view",
    "gh label list",
    "gh workflow list",
    "gh workflow view",
    "gh search issues",
    "gh search prs",
    "gh search commits",
    "gh search code",
    "gh search repos",
)


def _source(*commands: object) -> bytes:
    """Write a list, which may hold invalid entries.

    Returns:
        A complete source.
    """
    return f"commands = {json.dumps(commands)}\n".encode()


def test_codex_rules_allow_only_approved_commands() -> None:
    """The rules are literal prefix_rule calls for the approved commands."""
    files = permissions.render(("codex",), {permissions.SOURCE: _LIST})
    assert files.keys() == {_CODEX_RULES}
    # This Starlark subset is also valid Python. Parse it without running it.
    prefixes = []
    for statement in ast.parse(files[_CODEX_RULES]).body:
        assert isinstance(statement, ast.Expr)
        call = statement.value
        assert isinstance(call, ast.Call)
        assert isinstance(call.func, ast.Name)
        assert call.func.id == "prefix_rule"
        assert not call.args
        settings = {
            keyword.arg: ast.literal_eval(keyword.value)
            for keyword in call.keywords
        }
        assert len(settings) == len(call.keywords)
        assert settings.keys() == {"pattern", "decision", "match", "not_match"}
        assert settings["decision"] == "allow"
        assert settings["match"]
        assert settings["not_match"]
        prefixes.append(" ".join(settings["pattern"]))
    assert sorted(prefixes) == sorted(_COMMANDS)


def test_codex_rules_exact_output() -> None:
    """Rules are sorted and stable, because projects record their checksum."""
    source = _source("gh search prs", "gh pr view")
    files = permissions.render(("codex",), {permissions.SOURCE: source})
    assert files[_CODEX_RULES].decode() == (
        "# Created by workflow-kit. Allows GitHub reads without asking.\n"
        "prefix_rule(\n"
        '    pattern=["gh", "pr", "view"],\n'
        '    decision="allow",\n'
        '    match=["gh pr view", "gh pr view --help"],\n'
        '    not_match=["gh --repo o/r pr view"],\n'
        ")\n"
        "prefix_rule(\n"
        '    pattern=["gh", "search", "prs"],\n'
        '    decision="allow",\n'
        '    match=["gh search prs", "gh search prs --help"],\n'
        '    not_match=["gh --repo o/r search prs"],\n'
        ")\n"
    )


def test_guide_lists_the_shared_commands() -> None:
    """The permissions guide names exactly the commands in the list."""
    guide = (_ROOT / "scripts/permissions/github-reads.md").read_text()
    # Only the bullets at the top of the guide are the list.
    bullets = guide.partition("\n\n- ")[2].partition("\n\n")[0]
    listed = re.findall(r"`(gh [a-z\s]+)`", bullets)
    assert sorted(listed) == sorted(permissions.commands(_LIST))


def test_no_hosts_need_nothing() -> None:
    """Without a host there is nothing to read or render."""
    assert permissions.sources(()) == ()
    assert permissions.destinations(()) == ()
    assert permissions.render((), {}) == {}


@pytest.mark.parametrize(
    "command",
    [
        "",
        "gh",
        "gh pr",
        "gh search",
        "git log",
        "ls pr view",
        "/usr/bin/gh pr view",
        "gh api",
        "gh api user",
        "gh auth status",
        "gh pr merge",
        "gh issue edit",
        "gh repo delete",
        "gh run rerun",
        "gh release download",
        "gh workflow run",
        "gh pr view 1",
        "gh pr view --web",
        "gh --repo o/r pr view",
        "gh pr *",
        "gh pr view *",
        "gh * view",
        "GH pr view",
        "gh PR view",
        "gh  pr view",
        " gh pr view",
        "gh pr view ",
        "gh pr view\n",
        "gh\tpr view",
        "gh pr view\u0000",
        'gh pr view"',
        "gh search view",
        "gh pr code",
        5,
        ["gh", "pr", "view"],
        None,
    ],
)
def test_reject_unknown_command(command: object) -> None:
    """Only specific reads that this version knows can be listed."""
    source = _source("gh pr view", command).replace(b"null", b"true")
    with pytest.raises(permissions.PermissionSourceError) as caught:
        permissions.render(("codex",), {permissions.SOURCE: source})
    assert "is not a known GitHub read" in str(caught.value)
    assert "update workflow-kit and retry" in str(caught.value)


@pytest.mark.parametrize(
    "source, problem",
    [
        (b"", "expected only a commands list"),
        (b"commands = []\n", "expected at least one command"),
        (b'commands = "gh pr view"\n', "expected only a commands list"),
        (b"[commands]\n", "expected only a commands list"),
        (_source("gh pr view") + b"allow = true\n", "only a commands list"),
        (_source("gh pr view") * 2, permissions.SOURCE),
        (_source("gh pr view", "gh pr view"), "a command is repeated"),
        (b"commands = [\n", permissions.SOURCE),
        (b"\xff", permissions.SOURCE),
    ],
)
def test_reject_malformed_list(source: bytes, problem: str) -> None:
    """A list with another shape names the source and grants nothing."""
    with pytest.raises(permissions.PermissionSourceError) as caught:
        permissions.commands(source)
    assert str(caught.value).startswith(permissions.SOURCE)
    assert problem in str(caught.value)

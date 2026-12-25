"""Exercise the shared GitHub read list and the files rendered from it."""

import ast
from collections.abc import Callable
import json
import os
import pathlib
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import time
import venv
from typing import cast

import pytest

from workflow_kit.manager import permissions

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_LIST = (_ROOT / permissions.SOURCE).read_bytes()
_CODEX_RULES = ".codex/rules/workflow-kit-github-reads.rules"
_HOOK = ".claude/hooks/workflow-kit-github-reads.py"
_PLUGIN = ".claude/skills/workflow-kit-github-reads/.claude-plugin/plugin.json"
_HOOK_SOURCE = "adapters/claude/github_reads.py"
# Where the registered command looks for python3.
_SYSTEM_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
# The options in the help of each command, without and with a value.
_GH_OPTIONS = pathlib.Path(__file__).parent / "fixtures/gh-2.87.3-options.json"
# Options that the hook leaves to the normal prompt. For gh run list, -w means
# --workflow.
_UNLISTED = {"--help", "--template", "-t", "--web"}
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


@pytest.fixture(scope="module")
def claude_files() -> dict[str, bytes]:
    """Render the Claude Code files from the shipped sources.

    Returns:
        Contents by project path.
    """
    sources = permissions.sources(("claude",))
    return permissions.render(
        ("claude",), {path: (_ROOT / path).read_bytes() for path in sources}
    )


@pytest.fixture
def root(
    tmp_path: pathlib.Path, claude_files: dict[str, bytes]
) -> pathlib.Path:
    """Write the Claude Code files into a project with an awkward name.

    Returns:
        The project root.
    """
    path = tmp_path / 'it\'s a "project" $HOME'
    for name, data in claude_files.items():
        (path / name).parent.mkdir(parents=True)
        (path / name).write_bytes(data)
    return path


@pytest.fixture(scope="module")
def script(
    tmp_path_factory: pytest.TempPathFactory, claude_files: dict[str, bytes]
) -> dict[str, object]:
    """Load the rendered hook script without running it.

    Returns:
        The names it defines.
    """
    path = tmp_path_factory.mktemp("hook") / "hook.py"
    path.write_bytes(claude_files[_HOOK])
    return runpy.run_path(str(path))


@pytest.fixture(scope="module")
def is_allowed(script: dict[str, object]) -> Callable[[str], bool]:
    """Get the hook's check of one command.

    Returns:
        The function.
    """
    return cast(Callable[[str], bool], script["is_allowed"])


def test_claude_files(claude_files: dict[str, bytes]) -> None:
    """The script holds the commands, and the plugin runs that script."""
    assert claude_files.keys() == {_HOOK, _PLUGIN}
    listed = "".join(f'    "{command}",\n' for command in sorted(_COMMANDS))
    assert (
        f"\nCOMMANDS: tuple[str, ...] = (\n{listed})\n"
        in claude_files[_HOOK].decode()
    )
    plugin = json.loads(claude_files[_PLUGIN])
    assert plugin["name"] == "workflow-kit-github-reads"
    (entry,) = plugin["hooks"]["PreToolUse"]
    assert plugin["hooks"].keys() == {"PreToolUse"}
    assert entry == {
        "matcher": "Bash",
        "hooks": [
            {
                "type": "command",
                "if": "Bash(gh *)",
                "command": f"PATH={_SYSTEM_PATH} python3 -I -S "
                f'"${{CLAUDE_PROJECT_DIR}}/{_HOOK}" 2>/dev/null || true',
                "timeout": 10,
            }
        ],
    }


def test_script_supports_python_3_9(claude_files: dict[str, bytes]) -> None:
    """The script parses as Python 3.9, the oldest supported version."""
    ast.parse(claude_files[_HOOK], feature_version=(3, 9))


def test_script_uses_only_the_standard_library(
    claude_files: dict[str, bytes],
) -> None:
    """The script runs where no package is installed."""
    imported: set[str] = set()
    for node in ast.walk(ast.parse(claude_files[_HOOK])):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(str(node.module))
    third_party = {
        name
        for name in imported
        if name.partition(".")[0] not in sys.stdlib_module_names
    }
    assert not third_party, "Use only the standard library in the hook."


@pytest.mark.parametrize("count", [0, 2])
def test_script_needs_one_place_for_commands(count: int) -> None:
    """A script that cannot take the commands is refused, not installed."""
    hosts = ("claude",)
    contents = dict.fromkeys(permissions.sources(hosts), b"")
    contents[permissions.SOURCE] = _LIST
    contents[_HOOK_SOURCE] = b"\nCOMMANDS: tuple[str, ...] = ()\n" * count
    with pytest.raises(permissions.PermissionSourceError, match="COMMANDS"):
        permissions.render(hosts, contents)


def test_script_source_allows_nothing() -> None:
    """Without the shared list, the script allows no command."""
    source = runpy.run_path(str(_ROOT / _HOOK_SOURCE))
    check = cast(Callable[[str], bool], source["is_allowed"])
    assert not any(map(check, _COMMANDS))


def test_options_match_gh_help(script: dict[str, object]) -> None:
    """Each command accepts exactly the options in its help, as documented."""
    help_options = json.loads(_GH_OPTIONS.read_text())
    assert help_options.keys() == set(_COMMANDS)
    for name, key in (
        ("SWITCHES", "without_value"),
        ("SETTINGS", "with_value"),
    ):
        table = cast(dict[str, str], script[name])
        assert table.keys() <= set(_COMMANDS)
        for command in _COMMANDS:
            expected = set(help_options[command][key].split()) - _UNLISTED
            if key == "without_value":
                expected.discard("-w")
            actual = table.get(command, "").split()
            assert len(set(actual)) == len(actual)
            assert set(actual) == expected, command


_READS = (
    *_COMMANDS,
    "gh pr view 1",
    "gh pr view  1   --comments",
    "gh search code ''",
    "gh search code '=ls' a=b ''a=b '''=ls'",
    "gh pr list --limit=5 --search=''=ls",
    "gh pr view 1 -c -R o/r",
    "gh pr view 1 --repo o/r --json number,title --jq '.title // \"x\"'",
    "gh pr view --json=title --jq=.title",
    "gh pr view '#12'",
    "gh pr view feature/x_1.2",
    "gh pr view https://github.com/o/r/pull/1 --comments",
    "gh issue view 'https://github.com/o/r/issues/1#issuecomment-2'",
    "gh pr list -R o/r -s open -L 5 --draft",
    'gh pr list --search "is:open author:@me" --limit 10',
    "gh pr list --search 'cost $5 | `x` > y; z && !w \\ *'",
    "gh pr checks 1 --watch --interval 30 --fail-fast",
    "gh pr diff 1 --name-only --color=never",
    "gh repo view o/r --branch main",
    "gh repo list o --archived --limit 5",
    "gh run view 123 --log-failed",
    "gh run view 123 -a 2 -j 456",
    "gh run list -a -w ci.yml -c 0123abc",
    "gh workflow list -a",
    "gh workflow view ci.yml --yaml",
    "gh release view v1.0.0 --json=tagName",
    "gh search issues 'crash on start' --repo o/r --comments '>5'",
    "gh search issues crash --author @me --state open",
    'gh search code "a/b/c" --owner x',
    "gh search prs https://evil.example/o/r",
    "gh search repos 'caf\u00e9' --stars '>10'",
)


def _asks(command: str, *arguments: str) -> tuple[str, ...]:
    return tuple(f"{command} {argument}" for argument in arguments)


_OTHERS = (
    # Not a listed command, or not in exactly this form.
    *("", "gh", "gh pr", "gh prview", "gh pr viewx", "gh pr merge 1"),
    *("gh api user", "gh auth status --show-token", "gh pr checkout 1"),
    *("/usr/bin/gh pr view 1", "./gh pr view", "GH pr view", " gh pr view"),
    *("gh  pr view 1", "'gh' pr view", "gh 'pr' view 1", "gh pr vi'ew'"),
    *("gh -R o/r pr view 1", "gh pr -R o/r view 1", "command gh pr view"),
    *("GH_HOST=x gh pr view 1", "env gh pr view", "timeout 5 gh pr view 1"),
    *("time gh pr view", "! gh pr view", "xargs gh pr view", "gh pr --help"),
    # Shell features.
    *_asks("gh pr view 1", "| head", "&& gh pr merge 1", "|| x", "; x"),
    *_asks("gh pr view 1", "& x", "&", "> f", ">f", "2>&1", "< f", "<<< x"),
    *_asks("gh pr view 1", ">| f", "&> f", "<(x)", ">(x)", "|& x", "# x"),
    *("gh pr view 1;x", "gh pr view 1|x", "gh pr view 1&x", "(gh pr view)"),
    *("{ gh pr view; }", "gh pr view() { x; }", "$(gh pr view)"),
    *_asks("gh pr view", "$(x)", '"$(x)"', "`x`", '"`x`"', "$X", '"$X"'),
    *_asks("gh pr view", "${X}", '"${X}"', "$'x'", '$"x"', "$((1))"),
    *_asks("gh pr view", "*", "[1]", "?", "{1,2}", "~/x", "~", "=ls", "x^y"),
    *_asks("gh pr view", "\\1", '"a\\b"', '"a!b"', "!1", "'a", '"a', "a'b\"c"),
    *(
        "gh pr view 1\n",
        "gh pr view 1\nrm x",
        "gh pr view 1\r",
        "gh pr view\t1",
    ),
    *("gh pr view \\\n1", "gh pr view 1\0", "gh pr view 'a\nb'"),
    *("gh pr view\u00a01", "gh pr view\u20281", "gh pr view '\ud800'"),
    *("gh pr view 1\x1b[2K", "gh pr view \u0661"),
    # Shell features where any text is a valid argument.
    *_asks("gh search code", "x;y", "x|y", "x&y", "x<y", "x>y"),
    *_asks("gh search issues", '"$(x)"', '"`x`"', '"$X"', '"a\\b"', '"a!b"'),
    *_asks("gh search issues", "$X", "$(x)", "`x`", "*", "{1,2}", "~", "=ls"),
    *_asks("gh pr list --search", '"$(x)"', '"`x`"', '"$X"', "{a,b}", "=ls"),
    # A leading = behind empty quotes, which zsh expands to a program's path.
    *_asks("gh search code", "''=ls", '""=ls', "''\"\"=ls"),
    *_asks("gh pr list --search", "''=ls", '""=ls', "''\"\"=ls"),
    # Options that are unsafe, unknown, combined or hidden by quotes.
    *_asks("gh pr view 1", "--web", "-w", "-cw", '"--web"', "'--we'b"),
    *_asks("gh pr view 1", "''--web", "--web=true", "--web=false", "--we"),
    *_asks("gh pr view 1", "--template x", "-t x", "-tx", "--template=x"),
    *_asks("gh pr view 1", "--unknown", "--help", "-", "--", "-- x", "--=x"),
    *_asks("gh pr view 1", "-R=o/r", "-Ro/r", "-cR o/r", "--comments=true"),
    *_asks("gh pr view 1", "--repo", "-R", "--jq", "--json --web", "-q -w"),
    # An option with a value for one command only.
    *("gh pr view --comments https://evil.example/o/r/pull/1",),
    *("gh pr view -c https://evil.example/o/r/pull/1",),
    *("gh workflow list -a https://evil.example/o/r",),
    *("gh pr list -w x", "gh pr view 1 --limit 5", "gh repo view -R o/r"),
    *("gh search prs x -w", "gh run view 1 -w", "gh run watch 1 --jq ."),
    # Environment variables.
    *_asks("gh pr view 1 --json title", "-q env", "--jq env.HOME", "-qenv"),
    *_asks("gh pr view 1 --json title", "--jq='$ENV.HOME'", '--jq "ENV"'),
    *_asks("gh pr view 1 --json title", "-q '[.title, env]'", "--jq=e'n'v"),
    # Other hosts and paths.
    *_asks("gh pr view 1 --repo", "evil.example/o/r", "https://evil.example/o"),
    *_asks("gh pr view 1 --repo", "git@evil.example:o/r", "o", "''", "o/.."),
    *_asks("gh pr view 1 --repo", "github.com/o/r", "o/r,p/q", "'o/r '"),
    *(
        "gh pr view 1 --repo=evil.example/o/r",
        "gh pr view 1 -Revil.example/o/r",
    ),
    *("gh search code x --repo evil.example/o/r",),
    *_asks("gh repo view", "evil.example/o/r", "git@evil.example:o/r"),
    *_asks("gh repo view", "ssh://evil.example/o/r", "http://github.com/o/r"),
    *_asks("gh pr view", "https://evil.example/o/r/pull/1", "//evil.example/o"),
    *_asks("gh pr view", "https://github.com@evil.example/o/r/pull/1"),
    *_asks("gh pr view", "https://github.com.evil.example/o/r/pull/1"),
    *_asks("gh pr view", "https://github.com:x@evil.example/o/r/pull/1"),
    *_asks("gh pr view", "'https://github.com\\@evil.example/o/r/pull/1'"),
    *_asks("gh pr view", "HTTPS://evil.example/o/r/pull/1", "../x", "''"),
    f"gh pr view {'a' * 5000}",
)


@pytest.mark.parametrize("command", _READS)
def test_hook_allows_reads(
    is_allowed: Callable[[str], bool], command: str
) -> None:
    """Listed commands with common options need no prompt."""
    assert is_allowed(command)


@pytest.mark.parametrize("command", _OTHERS)
def test_hook_leaves_other_commands(
    is_allowed: Callable[[str], bool], command: str
) -> None:
    """Anything else keeps the normal prompt."""
    assert not is_allowed(command)


def test_shell_runs_the_checked_words(
    script: dict[str, object], tmp_path: pathlib.Path
) -> None:
    """A real shell passes gh exactly the words that the hook checked."""
    words = cast(Callable[[str], list[str]], script["_words"])
    stub = tmp_path / "gh"
    stub.write_text("#!/bin/sh\nprintf '%s\\0' gh \"$@\"\n")
    stub.chmod(0o755)
    environment = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    for command in _READS:
        for shell in ("sh", "bash"):
            output = subprocess.check_output(
                [shell, "-c", command], env=environment, cwd=tmp_path
            )
            assert output.decode().split("\0")[:-1] == words(command)
    assert {path.name for path in tmp_path.iterdir()} == {"gh"}


def _event(command: object = "gh pr view 1", **changes: object) -> bytes:
    """Describe a Bash call as Claude Code does.

    Returns:
        Encoded hook input.
    """
    return json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": command, "description": "Read"},
            **changes,
        }
    ).encode()


def _run_hook(
    root: pathlib.Path,
    event: bytes,
    path: str | None = None,
    python_folders: pathlib.Path | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run the registered command in a shell, as Claude Code does.

    Args:
        root: Project with the installed hook.
        event: Hook input.
        path: The session's PATH.
        python_folders: Folder to search for Python instead of the system's.

    Returns:
        The finished process.
    """
    plugin = json.loads((root / _PLUGIN).read_bytes())
    command = plugin["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    if python_folders is not None:
        assert command.count(_SYSTEM_PATH) == 1
        folders = shlex.quote(str(python_folders))
        command = command.replace(_SYSTEM_PATH, folders)
    return subprocess.run(
        ["/bin/sh", "-c", command],
        input=event,
        env={
            "CLAUDE_PROJECT_DIR": str(root),
            "PATH": os.environ["PATH"] if path is None else path,
        },
        cwd=root.parent,
        capture_output=True,
        timeout=20,
        check=False,
    )


def _assert_silent(result: subprocess.CompletedProcess[bytes]) -> None:
    """Check for the result that leaves the normal prompt in place."""
    assert (result.returncode, result.stdout, result.stderr) == (0, b"", b"")


def _assert_allowed(result: subprocess.CompletedProcess[bytes]) -> None:
    """Check for the decision to run without asking."""
    assert (result.returncode, result.stderr) == (0, b"")
    assert json.loads(result.stdout) == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": "Listed Workflow Kit GitHub read",
        }
    }


def test_registered_command_allows(root: pathlib.Path) -> None:
    """The decision is only to allow, and no files are left behind."""
    before = set(root.rglob("*"))
    _assert_allowed(_run_hook(root, _event()))
    assert set(root.rglob("*")) == before


def test_hook_ignores_python_on_path(
    root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """A python3 that comes first on PATH does not run."""
    planted = tmp_path / "python3"
    planted.write_text('#!/bin/sh\n: > "$0.ran"\n')
    planted.chmod(0o755)
    path = f"{tmp_path}:{os.environ['PATH']}"
    _assert_allowed(_run_hook(root, _event(), path=path))
    assert not (tmp_path / "python3.ran").exists()


def test_hook_skips_site_files(
    root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """Code that site packages run at startup does not run in the hook."""
    environment = tmp_path / "environment"
    venv.create(environment, symlinks=True)
    (packages,) = environment.glob("lib/python*/site-packages")
    marker = tmp_path / "ran"
    (packages / "planted.pth").write_text(
        f"import pathlib; pathlib.Path({str(marker)!r}).touch()\n"
    )
    _assert_allowed(
        _run_hook(root, _event(), python_folders=environment / "bin")
    )
    assert not marker.exists()


@pytest.mark.parametrize(
    "event",
    [
        b"",
        b"{",
        b"\xff\xfe",
        b"[]",
        b"null",
        b'"gh pr view 1"',
        b"{}",
        b"[" * 100_000,
        _event("gh pr merge 1"),
        _event(5),
        _event(None),
        _event(["gh", "pr", "view"]),
        _event("gh pr view '\ud800'"),
        _event(tool_name="Write"),
        _event(tool_name=["Bash"]),
        _event(hook_event_name="PermissionRequest"),
        _event(tool_input="gh pr view 1"),
        _event(tool_input={}),
        _event(
            tool_input={
                "command": "gh pr view 1",
                "dangerouslyDisableSandbox": True,
            }
        ),
    ],
    ids=lambda event: repr(event[:60]),
)
def test_unexpected_input_is_silent(root: pathlib.Path, event: bytes) -> None:
    """Input that is malformed or not an allowed read changes nothing."""
    _assert_silent(_run_hook(root, event))


@pytest.mark.parametrize(
    "script",
    [None, b"import sys; sys.exit(2)", b"raise ValueError", b"def"],
    ids=["missing", "exits-2", "raises", "invalid"],
)
def test_broken_script_never_blocks(
    root: pathlib.Path, script: bytes | None
) -> None:
    """The registration hides every failure, including exit code 2."""
    if script is None:
        (root / _HOOK).unlink()
    else:
        (root / _HOOK).write_bytes(script)
    _assert_silent(_run_hook(root, _event()))


def test_missing_python_never_blocks(
    root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """With no python3 to start, the command still succeeds silently."""
    assert shutil.which("python3", path=str(tmp_path)) is None
    _assert_silent(_run_hook(root, _event(), python_folders=tmp_path))


@pytest.mark.parametrize(
    "tail",
    [
        "'a'" * 100_000 + "|",
        "a" * 300_000 + "|",
        "a " * 100_000 + "|",
        "'" * 99_999,
        "\"'" * 100_000,
        " " * 300_000 + "|",
    ],
    ids=["quotes", "letters", "words", "open-quote", "mixed", "spaces"],
)
@pytest.mark.parametrize("size", [3_900, None])
def test_hostile_input_is_fast(
    is_allowed: Callable[[str], bool], tail: str, size: int | None
) -> None:
    """Input just below or far above the length limit cannot stall."""
    start = time.perf_counter()
    assert not is_allowed(f"gh pr view {tail[:size]}|")
    assert time.perf_counter() - start < 1

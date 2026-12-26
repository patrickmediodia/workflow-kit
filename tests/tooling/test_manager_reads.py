"""Exercise the GitHub read permission setting through the manager commands.

Releases are commits in a local Git repository, so these tests cover the
commands, release loading and rendering together.
"""

from collections.abc import Callable, Iterator, Sequence
import dataclasses
import functools
import itertools
import json
import os
import pathlib
import subprocess

import pytest

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import transaction

_SOURCE = pathlib.Path(__file__).resolve().parents[2]
_LIST = "adapters/github-reads.toml"
_SCRIPT = "adapters/claude/github_reads.py"
_ROLE_SOURCES = (
    "adapters/roles.toml",
    "adapters/codex/role.tmpl",
    "adapters/claude/role.tmpl",
)
_COPY = ".workflow-kit/adapters/github-reads.toml"
_RULES = ".codex/rules/workflow-kit-github-reads.rules"
_HOOK = ".claude/hooks/workflow-kit-github-reads.py"
_PLUGIN = ".claude/skills/workflow-kit-github-reads/.claude-plugin/plugin.json"
_GRANTS = {"codex": (_RULES,), "claude": (_HOOK, _PLUGIN)}
_ALL_GRANTS = (_RULES, _HOOK, _PLUGIN)
_HOST_SETS = (("codex",), ("claude",), ("codex", "claude"))
_FIRST = ("gh pr list", "gh pr view", "gh run view")
_SECOND = ("gh issue view", "gh pr list", "gh pr view", "gh search prs")
# Files that no command may touch.
_SETTINGS = {
    "CLAUDE.md": b"@AGENTS.md\n",
    ".claude.json": b"{}\n",
    ".claude/settings.json": b'{"permissions": {"ask": ["Bash(gh *)"]}}\n',
    ".claude/settings.local.json": b"{}\n",
    ".claude/hooks/local.py": b"print()\n",
    ".claude/skills/local/SKILL.md": b"---\nname: local\n---\n",
    ".codex/config.toml": b'approval_policy = "on-request"\n',
    ".codex/rules/local.rules": b"# Local rules\n",
}


def _git(directory: pathlib.Path, *args: str) -> str:
    """Run Git without the user's configuration.

    Returns:
        Decoded standard output.
    """
    options = (
        "user.name=Fixture",
        "user.email=fixture@example.invalid",
        "commit.gpgsign=false",
        "core.excludesFile=/dev/null",
    )
    flags = itertools.chain.from_iterable(("-c", item) for item in options)
    return subprocess.check_output(
        ["git", *flags, *args],
        cwd=directory,
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def _write(root: pathlib.Path, relative: str, data: bytes) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _list_source(commands: Sequence[str]) -> bytes:
    return f"commands = {json.dumps(commands)}\n".encode()


@dataclasses.dataclass
class Catalog:
    """Local fixture releases.

    v0.3.0 has no list, v0.4.0 lists _FIRST and v0.5.0 lists _SECOND. v0.6.0
    lists a write command and v0.7.0 lacks the hook script.
    """

    remote: pathlib.Path
    pins: dict[str, releases.ReleasePin]
    published: Sequence[str] = ("v0.3.0", "v0.4.0")

    def list_releases(self) -> tuple[release_catalog.Release, ...]:
        """List the published fixture releases.

        Returns:
            Records whose notes approve the tagged commits.
        """
        return tuple(
            release_catalog.Release(
                version, f"Approved-Commit: {self.pins[version].commit}"
            )
            for version in self.published
        )


@pytest.fixture(scope="module")
def repository(tmp_path_factory: pytest.TempPathFactory) -> Catalog:
    """Commit and tag the fixture releases once.

    Returns:
        The catalog of all releases.
    """
    root = tmp_path_factory.mktemp("releases")
    _git(root, "init")
    pins = {}

    def release(version: str) -> None:
        _git(root, "add", "--all")
        _git(root, "commit", "-m", version)
        _git(root, "tag", version)
        pins[version] = releases.ReleasePin(
            version, _git(root, "rev-parse", "HEAD")
        )

    for path in (
        *releases.BASE_FILES,
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
        *_ROLE_SOURCES,
        "adapters/claude/rule.md",
    ):
        _write(root, path, (_SOURCE / path).read_bytes())
    release("v0.3.0")
    for path in permissions.sources(roles.HOSTS):
        _write(root, path, (_SOURCE / path).read_bytes())
    _write(root, _LIST, _list_source(_FIRST))
    release("v0.4.0")
    _write(root, _LIST, _list_source(_SECOND))
    release("v0.5.0")
    _write(root, _LIST, _list_source((*_SECOND, "gh pr merge")))
    release("v0.6.0")
    _write(root, _LIST, _list_source(_SECOND))
    (root / _SCRIPT).unlink()
    release("v0.7.0")
    return Catalog(root, pins)


@pytest.fixture
def catalog(repository: Catalog, monkeypatch: pytest.MonkeyPatch) -> Catalog:
    """Point the commands at the fixture releases.

    Returns:
        A catalog whose published versions the test can change.
    """
    current = dataclasses.replace(repository)
    monkeypatch.setattr(release_catalog, "list_releases", current.list_releases)
    monkeypatch.setattr(
        releases,
        "load_release",
        functools.partial(releases.load_release, remote=str(current.remote)),
    )
    return current


@pytest.fixture
def root(tmp_path: pathlib.Path, catalog: Catalog) -> pathlib.Path:
    """Create a project with its own settings, rules, hooks and skills.

    Returns:
        The project root.
    """
    path = tmp_path / "project"
    for name, data in _SETTINGS.items():
        _write(path, name, data)
    return path


def _snapshot(root: pathlib.Path) -> dict[str, tuple[int, bytes]]:
    """Record every file and link below a project, outside .git.

    Returns:
        Modes with file contents or link targets.
    """
    return {
        path.relative_to(root).as_posix(): (
            path.lstat().st_mode,
            bytes(path.readlink()) if path.is_symlink() else path.read_bytes(),
        )
        for path in root.rglob("*")
        if (path.is_symlink() or path.is_file())
        and ".git" not in path.relative_to(root).parts
    }


def _run(root: pathlib.Path, command: str, *args: str) -> int:
    return cli.main([command, *args, "--project", str(root)])


def _apply(root: pathlib.Path, command: str, *args: str) -> None:
    assert _run(root, command, *args, "--apply") == 0


def _fail(
    capsys: pytest.CaptureFixture[str],
    root: pathlib.Path,
    command: str,
    *args: str,
) -> str:
    """Run a command that must stop without changes.

    Returns:
        The error message.
    """
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, command, *args, "--apply") == 1
    assert _snapshot(root) == before
    return capsys.readouterr().err


def _preview(
    capsys: pytest.CaptureFixture[str],
    root: pathlib.Path,
    command: str,
    *args: str,
) -> list[str]:
    """Preview a change, which must succeed.

    Returns:
        The lines about GitHub reads and their files.
    """
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, command, *args) == 0
    assert _snapshot(root) == before
    lines = capsys.readouterr().out.splitlines()
    return [
        line
        for line in lines
        if "allowed without" in line.lower()
        or "github-reads" in line
        or line.startswith(("GitHub reads:", "  "))
    ]


def _components(root: pathlib.Path) -> tuple[str, ...]:
    installed = project.Project(root).installed_manifest()
    assert installed is not None
    return installed.selection.components


def _grants(root: pathlib.Path) -> set[str]:
    return {path for path in (_COPY, *_ALL_GRANTS) if (root / path).exists()}


def _expected_grants(hosts: Sequence[str]) -> set[str]:
    """List the setting's files for some hosts.

    Returns:
        Project paths, or none without hosts.
    """
    if not hosts:
        return set()
    return {_COPY, *(path for host in hosts for path in _GRANTS[host])}


def _listed(root: pathlib.Path, path: str) -> set[str]:
    """Find the commands that an installed file names.

    Returns:
        The commands from either fixture list.
    """
    text = (root / path).read_text()
    if path == _RULES:
        text = text.replace('", "', " ")
    return {
        command
        for command in {*_FIRST, *_SECOND}
        if f'    "{command}",\n' in text or f'pattern=["{command}"]' in text
    }


@pytest.mark.parametrize("hosts", [(), *_HOST_SETS])
def test_off_by_default(root: pathlib.Path, hosts: tuple[str, ...]) -> None:
    """Installs, upgrades and host changes never turn the setting on."""
    _apply(root, "init", "--version", "v0.3.0", "--host", *(hosts or ("none",)))
    metadata = root / manifest.MANIFEST
    text = metadata.read_text()
    assert "github-reads" not in text
    _apply(root, "init")
    assert metadata.read_text() == text
    for command in (
        ("upgrade",),
        ("use", "--host", "codex"),
        ("use", "--host", "codex", "claude"),
        ("use", "--no-github-reads", "--templates"),
        ("rollback",),
    ):
        _apply(root, *command)
        assert "github-reads" not in metadata.read_text()
        assert _grants(root) == set()


@dataclasses.dataclass
class _Installation:
    """A project installed for some hosts, with or without the setting."""

    root: pathlib.Path
    hosts: tuple[str, ...]
    current: bool


@pytest.fixture
def installation(
    root: pathlib.Path, hosts: tuple[str, ...], current: bool
) -> _Installation:
    """Install the project that a later command changes.

    Returns:
        The project and the choices that it was installed with.
    """
    start = ("--github-reads",) if current else ()
    _apply(root, "init", "--host", *hosts, *start)
    return _Installation(root, hosts, current)


@dataclasses.dataclass
class _Option:
    """The options given and the choice that they set, if any."""

    options: tuple[str, ...]
    choice: bool | None


@pytest.mark.parametrize("hosts", _HOST_SETS)
@pytest.mark.parametrize("current", [False, True])
@pytest.mark.parametrize(
    "option",
    [
        _Option((), None),
        _Option(("--github-reads",), True),
        _Option(("--no-github-reads",), False),
    ],
    ids=["options0-None", "options1-True", "options2-False"],
)
@pytest.mark.parametrize("command", ["use", "upgrade"])
def test_option_changes_or_keeps_choice(
    installation: _Installation,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    option: _Option,
    command: str,
) -> None:
    """The option sets the choice, omission keeps it and status shows it."""
    root, hosts = installation.root, installation.hosts
    current = installation.current
    assert ("github-reads" in _components(root)) == current
    assert _grants(root) == _expected_grants(hosts if current else ())
    if command == "upgrade":
        catalog.published = ("v0.4.0", "v0.5.0")
    _apply(root, command, *option.options)
    expected = current if option.choice is None else option.choice
    assert _components(root) == (
        *(("github-reads",) if expected else ()),
        *hosts,
    )
    assert _grants(root) == _expected_grants(hosts if expected else ())
    capsys.readouterr()
    assert _run(root, "status") == 0
    lines = capsys.readouterr().out.splitlines()
    assert ("GitHub reads: yes" in lines) == expected
    assert "Components: default" in lines
    assert "Managed files and marker match the manifest." in lines


def test_choice_follows_hosts(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The setting covers added hosts, and ends with the last one."""
    needs_host = (
        "Error: --github-reads needs a host. "
        "Add --host codex or --host claude.\n"
    )
    assert _fail(capsys, root, "init", "--github-reads") == needs_host
    _apply(root, "init", "--host", "codex", "--github-reads")
    none = ("--host", "none")
    assert _fail(capsys, root, "use", "--github-reads", *none) == needs_host

    _apply(root, "use", "--host", "codex", "claude")
    assert _grants(root) == _expected_grants(("codex", "claude"))
    _apply(root, "use", "--host", "claude")
    assert _grants(root) == _expected_grants(("claude",))
    capsys.readouterr()
    _apply(root, "use", *none)
    assert "GitHub reads: no (was: yes)" in capsys.readouterr().out
    assert _components(root) == ()
    assert _grants(root) == set()
    assert _fail(capsys, root, "use", "--github-reads") == needs_host

    # Adding a host later does not bring the setting back.
    _apply(root, "use", "--host", "claude")
    assert _grants(root) == set()


def _assert_rollback_restores_choice(
    root: pathlib.Path, hosts: tuple[str, ...]
) -> None:
    """Turn the setting off, then roll back and forth, ending with it on."""
    _apply(root, "use", "--no-github-reads")
    assert _grants(root) == set()
    _apply(root, "rollback")
    assert _grants(root) == _expected_grants(hosts)
    _apply(root, "rollback")
    assert _grants(root) == set()
    _apply(root, "rollback")


@pytest.mark.parametrize("hosts", _HOST_SETS)
@pytest.mark.parametrize("local", [(), ("--local-roles",)])
def test_lifecycle(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    hosts: tuple[str, ...],
    local: tuple[str, ...],
) -> None:
    """Install, repeat, upgrade, roll back and uninstall each host set."""
    before = _snapshot(root)
    assert set(_SETTINGS) == set(before)
    options = ("--host", *hosts, "--github-reads", *local)
    _apply(root, "init", *options)
    installed = _snapshot(root)
    assert before.items() <= installed.items()
    assert (root / _COPY).read_bytes() == _list_source(_FIRST)
    capsys.readouterr()
    _apply(root, "init", *options)
    assert "No changes." in capsys.readouterr().out
    assert _snapshot(root) == installed

    grants = [path for host in hosts for path in _GRANTS[host]]
    lists = [path for path in grants if path != _PLUGIN]
    assert all(_listed(root, path) == set(_FIRST) for path in lists)
    catalog.published = ("v0.3.0", "v0.4.0", "v0.5.0")
    _apply(root, "upgrade")
    assert (root / _COPY).read_bytes() == _list_source(_SECOND)
    assert all(_listed(root, path) == set(_SECOND) for path in lists)
    assert before.items() <= _snapshot(root).items()
    _apply(root, "rollback")
    restored = _snapshot(root)
    del restored[manifest.MANIFEST], installed[manifest.MANIFEST]
    assert restored == installed

    _assert_rollback_restores_choice(root, hosts)

    _apply(root, "uninstall")
    assert _snapshot(root) == before


def test_release_without_list(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """A release that lacks the list or the script cannot have the setting."""
    options = ("--host", "codex", "claude", "--github-reads")
    message = (
        "Error: {} has no GitHub read permissions for these hosts. Choose a "
        "newer release, or add --no-github-reads with init or use.\n"
    )
    error = _fail(capsys, root, "init", "--version", "v0.3.0", *options)
    assert error == message.format("v0.3.0")
    _apply(root, "init", *options)
    error = _fail(capsys, root, "use", "v0.3.0")
    assert error == message.format("v0.3.0")
    catalog.published = ("v0.3.0", "v0.4.0", "v0.7.0")
    assert _fail(capsys, root, "upgrade") == message.format("v0.7.0")
    # Codex does not need the script.
    _apply(root, "upgrade", "--host", "codex")
    assert _grants(root) == {_COPY, _RULES}
    _apply(root, "use", "v0.3.0", "--no-github-reads")
    assert _grants(root) == set()


def test_unknown_command_in_release(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """The manager refuses a release that lists anything but known reads."""
    _apply(root, "init", "--host", "claude", "--github-reads")
    catalog.published = ("v0.4.0", "v0.6.0")
    error = _fail(capsys, root, "upgrade")
    assert error == (
        f"Error: {_LIST}: 'gh pr merge' is not a known GitHub read. If the "
        "source is correct, update workflow-kit and retry.\n"
    )


@pytest.mark.parametrize("path", _ALL_GRANTS)
def test_unmanaged_file_blocks(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """The project's own file is named and kept, even if identical."""
    options = ("--host", "codex", "claude")
    _apply(root, "init", *options, "--github-reads")
    data = (root / path).read_bytes()
    _apply(root, "use", "--no-github-reads")
    for content in (data, b"mine"):
        _write(root, path, content)
        error = _fail(capsys, root, "use", "--github-reads")
        assert error == (
            f"Error: Existing unmanaged file: {path}. "
            "Move or remove it, then retry.\n"
        )
    # A file at that path does not matter while the setting is off.
    _apply(root, "uninstall")
    assert (root / path).read_bytes() == b"mine"
    _apply(root, "init", *options)
    assert (root / path).read_bytes() == b"mine"


@pytest.mark.parametrize("path", [_COPY, *_ALL_GRANTS])
def test_edited_file_blocks_changes(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    path: str,
) -> None:
    """An edit is reported, stops changes and survives an uninstall."""
    _apply(root, "init", "--host", "codex", "claude", "--github-reads")
    edited = (root / path).read_bytes() + b"# Local edit\n"
    (root / path).write_bytes(edited)
    catalog.published = ("v0.4.0", "v0.5.0")
    for command in (
        ("upgrade",),
        ("use", "--no-github-reads"),
        ("use", "--host", "none"),
        ("init",),
    ):
        assert _fail(capsys, root, *command) == (
            f"Error: Modified: {path}. Restore it or move your changes, then "
            "retry. Run workflow-kit status to list every edit.\n"
        )
    assert _run(root, "status") == 0
    assert f"Modified: {path}\n" in capsys.readouterr().out

    _apply(root, "uninstall")
    assert _grants(root) == {path}
    assert (root / path).read_bytes() == edited
    output = capsys.readouterr().out
    assert f"Preserve modified: {path}\n" in output
    note = f"Note: {path} may still allow commands without asking."
    assert (note in output) == (path != _COPY)


@pytest.mark.parametrize("path", [_COPY, *_ALL_GRANTS])
def test_missing_file_blocks_changes(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """A deleted file is reported, and must be restored before changes."""
    _apply(root, "init", "--host", "codex", "claude", "--github-reads")
    (root / path).unlink()
    error = _fail(capsys, root, "use", "--no-github-reads")
    assert error.startswith(f"Error: Missing: {path}. Restore it, then retry.")
    _apply(root, "uninstall")
    assert _grants(root) == set()


@pytest.mark.parametrize("hosts", _HOST_SETS)
def test_eject_keeps_permissions(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    hosts: tuple[str, ...],
) -> None:
    """Ejecting keeps the files, and says how to turn them off."""
    _apply(root, "init", "--host", *hosts)
    assert _run(root, "eject") == 0
    assert "GitHub read" not in capsys.readouterr().out
    _apply(root, "use", "--github-reads")
    before = _snapshot(root)
    capsys.readouterr()
    _apply(root, "eject")
    paths = ", ".join(path for host in hosts for path in _GRANTS[host])
    assert (
        "Note: GitHub read permissions stay active. To turn them off, "
        f"delete {paths}.\n"
    ) in capsys.readouterr().out
    after = _snapshot(root)
    for path in _expected_grants(hosts):
        assert after[path] == before[path]


def _interrupt_after(
    monkeypatch: pytest.MonkeyPatch, writes: int, action: Callable[[], None]
) -> None:
    """Run an action, simulating a process exit after some file writes."""
    original = transaction._write
    count = itertools.count(1)

    def write(root: pathlib.Path, change: transaction.Change) -> None:
        """Stop once enough files changed.

        Raises:
            SystemExit: Simulated process interruption.
        """
        original(root, change)
        if next(count) == writes:
            raise SystemExit(99)

    with monkeypatch.context() as scoped:
        scoped.setattr(transaction, "_write", write)
        with pytest.raises(SystemExit):
            action()


def _check_recovery(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    root: pathlib.Path,
    *command: str,
) -> None:
    """Interrupt a change after each of its writes, and recover each time."""
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, *command) == 0
    lines = capsys.readouterr().out.splitlines()
    writes = sum(
        line.startswith(("Add: ", "Update: ", "Remove: ")) for line in lines
    )
    assert writes >= 3
    for count in range(1, writes + 1):
        _interrupt_after(monkeypatch, count, lambda: _apply(root, *command))
        assert _run(root, *command) == 1
        _apply(root, "recover")
        assert _snapshot(root) == before


def test_interrupted_changes_recover(
    root: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recovery works after each write of every kind of change."""
    check = functools.partial(_check_recovery, monkeypatch, capsys, root)
    options = ("--host", "codex", "claude")
    _apply(root, "init", *options)
    check("use", "--github-reads")
    _apply(root, "use", "--github-reads")
    catalog.published = ("v0.4.0", "v0.5.0")
    check("upgrade")
    check("use", "--no-github-reads")
    check("rollback")
    check("uninstall")


def test_previews_name_every_command(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Turning on, adding a host and upgrades list the commands affected."""
    first = [f"  {command}" for command in _FIRST]
    added = ["  gh issue view", "  gh search prs"]
    files = [f"Add: {path}" for path in (_COPY, *_ALL_GRANTS)]
    both = ("--host", "codex", "claude")
    assert _preview(capsys, root, "init", *both, "--github-reads") == [
        "GitHub reads: yes",
        "Newly allowed without asking in Codex and Claude Code:",
        *first,
        *files,
    ]
    _apply(root, "init", "--host", "claude")
    assert _preview(capsys, root, "use") == []
    assert _preview(capsys, root, "use", "--github-reads") == [
        "GitHub reads: yes (was: no)",
        "Newly allowed without asking in Claude Code:",
        *first,
        *(f"Add: {path}" for path in (_COPY, _HOOK, _PLUGIN)),
    ]
    _apply(root, "use", "--github-reads")
    assert _preview(capsys, root, "use") == ["GitHub reads: yes"]
    assert _preview(capsys, root, "use", *both) == [
        "GitHub reads: yes",
        "Newly allowed without asking in Codex:",
        *first,
        f"Add: {_RULES}",
    ]

    catalog.published = ("v0.4.0", "v0.5.0")
    updates = [f"Update: {_HOOK}", f"Update: {_COPY}"]
    assert _preview(capsys, root, "upgrade") == [
        "GitHub reads: yes",
        "Newly allowed without asking in Claude Code:",
        *added,
        "No longer allowed without asking in Claude Code:",
        "  gh run view",
        *updates,
    ]
    lines = _preview(capsys, root, "upgrade", *both)
    assert lines == [
        "GitHub reads: yes",
        "Newly allowed without asking in Codex:",
        *(f"  {command}" for command in _SECOND),
        "Newly allowed without asking in Claude Code:",
        *added,
        "No longer allowed without asking in Claude Code:",
        "  gh run view",
        f"Add: {_RULES}",
        *updates,
    ]
    _apply(root, "upgrade")
    assert _preview(capsys, root, "rollback") == [
        "GitHub reads: yes",
        "Newly allowed without asking in Claude Code:",
        "  gh run view",
        "No longer allowed without asking in Claude Code:",
        *added,
        *updates,
    ]
    assert _preview(capsys, root, "use", "--no-github-reads") == [
        "GitHub reads: no (was: yes)",
        *(f"Remove: {path}" for path in (_HOOK, _PLUGIN, _COPY)),
    ]


@pytest.fixture
def shared_umask() -> Iterator[None]:
    """Give the files that Git checks out the modes of installed files."""
    previous = os.umask(0o022)
    yield
    os.umask(previous)


@pytest.mark.usefixtures("shared_umask")
def test_files_stay_committed_with_local_roles(
    root: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """Git tracks the permission files, so a clone needs only its roles."""
    _git(root, "init")
    options = ("--host", "codex", "claude", "--github-reads", "--local-roles")
    _apply(root, "init", *options)
    _git(root, "add", "--all")
    _git(root, "commit", "-m", "install")
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", str(root), str(clone))
    assert _grants(clone) == _expected_grants(("codex", "claude"))
    _apply(clone, "roles")
    assert _snapshot(clone) == _snapshot(root)
    assert not _git(clone, "status", "--porcelain")


@pytest.mark.parametrize("where", ["current", "previous"])
def test_manifest_needs_host_and_every_file(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], where: str
) -> None:
    """Tampered metadata cannot claim or drop a permission file."""
    _apply(root, "init", "--host", "none")
    _apply(root, "use", "--host", "codex", "--github-reads")
    _apply(root, "rollback")
    if where == "current":
        _apply(root, "rollback")
    path = root / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    selection = data if where == "current" else data["previous"]
    assert selection["components"] == ["github-reads", "codex"]
    selection["components"] = ["github-reads"]
    path.write_text(json.dumps(data))
    error = _fail(capsys, root, "uninstall")
    assert error == "Error: GitHub read permissions need a host.\n"
    if where == "previous":
        return
    for components, dropped in (
        (["codex"], ()),
        (["github-reads", "codex"], (_RULES,)),
        (["github-reads", "codex"], (_COPY,)),
    ):
        changed = {**data, "components": components}
        changed["checksums"] = {
            name: checksum
            for name, checksum in data["checksums"].items()
            if name not in dropped
        }
        path.write_text(json.dumps(changed))
        assert "Manifest ownership" in _fail(capsys, root, "uninstall")


def test_roles_refuses_option_in_managed_project(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In a managed project, both options point to use."""
    _apply(root, "init", "--host", "claude", "--github-reads")
    for option in ("--github-reads", "--no-github-reads"):
        assert _fail(capsys, root, "roles", option) == (
            "Error: This project has a managed installation. "
            f"Run workflow-kit use {option} instead.\n"
        )
    _apply(root, "roles")


@pytest.fixture
def checkout(tmp_path: pathlib.Path) -> pathlib.Path:
    """Commit a minimal Workflow Kit checkout with the real ignore rules.

    Returns:
        The checkout root, with roles but no permission files.
    """
    path = tmp_path / "checkout"
    for name in (
        ".gitignore",
        *_ROLE_SOURCES,
        *permissions.sources(roles.HOSTS),
    ):
        _write(path, name, (_SOURCE / name).read_bytes())
    _write(path, _LIST, _list_source(_FIRST))
    _git(path, "init")
    _git(path, "add", ".")
    _git(path, "commit", "-m", "checkout")
    _apply(path, "roles")
    return path


def test_checkout_turns_on_repeats_and_turns_off(
    checkout: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The option adds both hosts' files from the working copy, or removes."""
    before = _snapshot(checkout)
    _apply(checkout, "roles")
    _apply(checkout, "roles", "--no-github-reads")
    assert _snapshot(checkout) == before
    assert _preview(capsys, checkout, "roles", "--github-reads") == [
        "Allowed without asking in Codex and Claude Code:",
        *(f"  {command}" for command in _FIRST),
        *(f"Add: {path}" for path in _ALL_GRANTS),
    ]
    _apply(checkout, "roles", "--github-reads")
    created = _snapshot(checkout)
    assert created.keys() - before.keys() == set(_ALL_GRANTS)
    assert not (checkout / manifest.KIT).exists()
    for options in ((), ("--github-reads",)):
        assert _preview(capsys, checkout, "roles", *options) == []

    # Edits to the kit's own files are replaced, or removed.
    for path in _ALL_GRANTS:
        (checkout / path).write_bytes(b"edited")
    lines = _preview(capsys, checkout, "roles")
    assert lines[-3:] == [f"Update: {path}" for path in _ALL_GRANTS]
    _apply(checkout, "roles")
    assert _snapshot(checkout) == created
    (checkout / _HOOK).write_bytes(b"edited")
    (checkout / _LIST).write_bytes(b"broken")
    _apply(checkout, "roles", "--no-github-reads")
    (checkout / _LIST).write_bytes(_list_source(_FIRST))
    assert _snapshot(checkout) == before


@pytest.mark.parametrize(
    "present, hosts",
    [
        ((), ""),
        ((_RULES,), "Codex"),
        ((_HOOK,), "Claude Code"),
        (_ALL_GRANTS, "Codex and Claude Code"),
    ],
    ids=["none", "codex", "script", "all"],
)
def test_checkout_refreshes_only_existing_files(
    checkout: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    present: tuple[str, ...],
    hosts: str,
) -> None:
    """After the list changes, plain roles never adds a permission file."""
    _apply(checkout, "roles", "--github-reads")
    for path in set(_ALL_GRANTS) - set(present):
        (checkout / path).unlink()
    (checkout / _LIST).write_bytes(_list_source(_SECOND))
    lines = _preview(capsys, checkout, "roles")
    changed = [path for path in present if path != _PLUGIN]
    if present:
        assert lines == [
            f"Allowed without asking in {hosts}:",
            *(f"  {command}" for command in _SECOND),
            *(f"Update: {path}" for path in changed),
        ]
    else:
        assert lines == []
    _apply(checkout, "roles")
    assert _grants(checkout) == set(present)
    assert all(_listed(checkout, path) == set(_SECOND) for path in changed)


def test_checkout_without_list(
    checkout: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Roles work without the list, which only permission files need."""
    (checkout / _LIST).unlink()
    _apply(checkout, "roles")
    error = _fail(capsys, checkout, "roles", "--github-reads")
    assert error.startswith(f"Error: No {_LIST} here.")


def test_checkout_with_linked_folder(
    checkout: pathlib.Path,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A link stops only the option, and is never written through."""
    target = tmp_path / "skills"
    _write(target, _PLUGIN.removeprefix(".claude/skills/"), b"mine")
    (checkout / ".claude/skills").symlink_to(target)
    before = _snapshot(tmp_path)
    _apply(checkout, "roles")
    for option in ("--github-reads", "--no-github-reads"):
        assert "Unsafe path: " in _fail(capsys, checkout, "roles", option)
    assert _snapshot(tmp_path) == before


def test_checkout_recovers(
    checkout: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recovery works after each write when turning on and off."""
    check = functools.partial(_check_recovery, monkeypatch, capsys, checkout)
    check("roles", "--github-reads")
    _apply(checkout, "roles", "--github-reads")
    check("roles", "--no-github-reads")


def test_checkout_matches_managed_project(
    checkout: pathlib.Path, root: pathlib.Path
) -> None:
    """The same sources give the same bytes and modes in both places."""
    _apply(checkout, "roles", "--github-reads")
    _apply(root, "init", "--host", "codex", "claude", "--github-reads")
    created, installed = _snapshot(checkout), _snapshot(root)
    for path in _ALL_GRANTS:
        assert created[path] == installed[path]


def test_checkout_ignores_only_generated_files(checkout: pathlib.Path) -> None:
    """Git hides the kit's files and still shows everything else."""
    _apply(checkout, "roles", "--github-reads")
    assert not _git(checkout, "status", "--porcelain")
    ignored = _git(
        checkout, "ls-files", "--others", "--ignored", "--exclude-standard"
    )
    assert {
        path for path in ignored.splitlines() if "/agents/" not in path
    } == set(_ALL_GRANTS)
    custom = {
        ".claude/hooks/mine.py",
        ".claude/settings.json",
        ".claude/skills/mine/SKILL.md",
        ".codex/config.toml",
        ".codex/rules/mine.rules",
        "adapters/.claude/hooks/workflow-kit-github-reads.py",
    }
    for path in custom:
        _write(checkout, path, b"mine")
    status = _git(checkout, "status", "--porcelain", "--untracked-files=all")
    assert set(status.splitlines()) == {f"?? {path}" for path in custom}

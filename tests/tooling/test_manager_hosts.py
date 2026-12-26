"""Exercise host selection and worker roles through the manager commands.

Releases are commits in a local Git repository, so these tests cover the
commands, release loading and rendering together.
"""

from collections.abc import Callable, Sequence
import dataclasses
import functools
import itertools
import json
import pathlib
import subprocess

import pytest

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import transaction

_SOURCE = pathlib.Path(__file__).resolve().parents[2]
_ROLES_TOML = "adapters/roles.toml"
_CODEX_TEMPLATE = "adapters/codex/role.tmpl"
_CLAUDE_TEMPLATE = "adapters/claude/role.tmpl"
_CODEX_PLANNER = ".codex/agents/planner.toml"
_CLAUDE_PLANNER = ".claude/agents/planner.md"
_CLAUDE_RULE = ".claude/rules/workflow-kit.md"
_CLAUDE_RULE_SOURCE = "adapters/claude/rule.md"
_HOST_SETS = (("codex",), ("claude",), ("codex", "claude"))
_ROLES = ("artifact-writer", "planner", "reviewer")
# v0.7.0 removes reviewer, renames planner to strategist and adds auditor.
_CHANGED_ROLES = ("artifact-writer", "auditor", "strategist")
_UNSAFE_NAMES = (
    "",
    "..",
    "../escape",
    "/absolute",
    "team/local",
    "Local",
    "local\n",
    "local.toml",
    "loc\u00e4l",
)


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


def _copy_sources(root: pathlib.Path, paths: Sequence[str]) -> None:
    """Copy files from this checkout."""
    for path in paths:
        _write(root, path, (_SOURCE / path).read_bytes())


def _drop_codex(root: pathlib.Path) -> None:
    """Define roles for Claude Code only, without the Codex template."""
    _write(root, _ROLES_TOML, _role_source(_ROLES, ("claude",)))
    (root / _CODEX_TEMPLATE).unlink()


def _role_source(
    names: Sequence[str], hosts: Sequence[str] = ("codex", "claude")
) -> bytes:
    """Define roles that are independent of the shipped ones.

    Returns:
        A complete role source.
    """
    models = (
        f'[models.{host}]\nadvanced = "large"\ngeneral = "small"\n'
        for host in hosts
    )
    tables = (
        f"[roles.{json.dumps(name)}]\n"
        'description = "Research and report."\n'
        'tier = "advanced"\n'
        'effort = "low"\n'
        'instructions = """\n'
        'Follow AGENTS.md, workflow/planning.md.\n"""\n'
        for name in names
    )
    return "\n".join((*models, *tables)).encode()


@dataclasses.dataclass
class Catalog:
    """Local fixture releases.

    v0.2.0 has no roles, v0.3.0 adds them and v0.4.0 changes every role's text
    and adds the Claude Code rule. v0.5.0 and v0.6.0 are broken. v0.7.0 has
    _CHANGED_ROLES, v0.8.0 drops Codex and each v1.0.x adds the unsafe name at
    that index.
    """

    remote: pathlib.Path
    pins: dict[str, releases.ReleasePin]
    published: Sequence[str] = ("v0.2.0", "v0.3.0", "v0.4.0")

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
        _git(root, "add", ".")
        _git(root, "commit", "-m", version)
        _git(root, "tag", version)
        pins[version] = releases.ReleasePin(
            version, _git(root, "rev-parse", "HEAD")
        )

    _copy_sources(
        root,
        (
            *releases.BASE_FILES,
            *releases.WORKER_TEMPLATES,
            *releases.GITHUB_TEMPLATES,
        ),
    )
    release("v0.2.0")
    _copy_sources(root, (_CODEX_TEMPLATE, _CLAUDE_TEMPLATE))
    source = _role_source(_ROLES)
    _write(root, _ROLES_TOML, source)
    release("v0.3.0")
    _write(
        root,
        _ROLES_TOML,
        source.replace(b'instructions = """\n', b'instructions = """\nNew.\n'),
    )
    _copy_sources(root, (_CLAUDE_RULE_SOURCE,))
    release("v0.4.0")
    _write(root, _ROLES_TOML, source.replace(b'tier = "', b'tier = "un', 1))
    release("v0.5.0")
    _write(root, _ROLES_TOML, source)
    for path in (_CODEX_TEMPLATE, _CLAUDE_TEMPLATE):
        _write(root, path, (root / path).read_bytes() + b"$tools\n")
    release("v0.6.0")
    _copy_sources(root, (_CODEX_TEMPLATE, _CLAUDE_TEMPLATE))
    _write(root, _ROLES_TOML, _role_source(_CHANGED_ROLES))
    release("v0.7.0")
    for index, name in enumerate(_UNSAFE_NAMES):
        _write(root, _ROLES_TOML, _role_source((*_ROLES, name)))
        release(f"v1.0.{index}")
    _drop_codex(root)
    release("v0.8.0")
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
def root(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a project with settings that no command may touch.

    Returns:
        The project root.
    """
    path = tmp_path / "project"
    _write(path, "CLAUDE.md", b"Local instructions\n")
    _write(path, ".claude/settings.json", b"{}\n")
    _write(path, ".claude/agents/helper.md", b"---\nname: helper\n---\n")
    _write(path, ".claude/rules/local.md", b"Local rule\n")
    _write(path, ".codex/config.toml", b"[agents]\nenabled = true\n")
    _write(path, ".codex/agents/helper.toml", b'name = "helper"\n')
    return path


def _snapshot(root: pathlib.Path) -> dict[str, tuple[int, bytes]]:
    """Record every file, link and directory below a project.

    Returns:
        Modes with file contents or link targets.
    """
    entries = {}
    for path in root.rglob("*"):
        data = b""
        if path.is_symlink():
            data = bytes(path.readlink())
        elif path.is_file():
            data = path.read_bytes()
        entries[path.relative_to(root).as_posix()] = path.lstat().st_mode, data
    return entries


def _run(root: pathlib.Path, command: str, *args: str) -> int:
    return cli.main([command, *args, "--project", str(root)])


def _apply(root: pathlib.Path, command: str, *args: str) -> None:
    assert _run(root, command, *args, "--apply") == 0


def _selection(root: pathlib.Path) -> manifest.Selection:
    installed = project.Project(root).installed_manifest()
    assert installed is not None
    return installed.selection


def _hosts_on_disk(
    root: pathlib.Path, names: Sequence[str] = _ROLES
) -> tuple[str, ...]:
    """Identify hosts with exactly the named kit roles.

    Returns:
        Host names, after checking that other hosts have no kit role.
    """
    found = []
    for host in ("codex", "claude"):
        files = {path.stem for path in (root / f".{host}/agents").iterdir()}
        files.remove("helper")
        assert files in (set(), set(names))
        if files:
            found.append(host)
    return tuple(found)


@dataclasses.dataclass
class _HostChange:
    """The installed hosts, the options given and the hosts that result."""

    current: tuple[str, ...]
    options: tuple[str, ...]
    expected: tuple[str, ...]


@pytest.mark.parametrize(
    "change",
    [
        _HostChange(("codex",), (), ("codex",)),
        _HostChange(("codex",), ("--host", "claude"), ("claude",)),
        _HostChange(
            ("codex",), ("--host", "claude", "codex"), ("codex", "claude")
        ),
        _HostChange(
            ("claude",),
            ("--host", "codex", "--host", "claude"),
            ("codex", "claude"),
        ),
        _HostChange(("codex", "claude"), ("--host", "codex"), ("codex",)),
        _HostChange(("codex", "claude"), ("--host", "none"), ()),
        _HostChange((), ("--host", "claude"), ("claude",)),
    ],
    ids=[
        "codex-kept",
        "codex-to-claude",
        "codex-to-both",
        "claude-to-both",
        "both-to-codex",
        "both-to-none",
        "none-to-claude",
    ],
)
@pytest.mark.parametrize("command", ["use", "upgrade"])
def test_host_option_replaces_or_keeps_hosts(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
    change: _HostChange,
) -> None:
    """The listed hosts replace the current ones, and omission keeps them."""
    current, expected = change.current, change.expected
    catalog.published = ("v0.3.0",)
    _apply(root, "init", "--templates", "--host", *(current or ("none",)))
    assert _hosts_on_disk(root) == current
    catalog.published = ("v0.3.0", "v0.4.0")
    before = _snapshot(root)
    capsys.readouterr()

    assert _run(root, command, *change.options) == 0
    assert _snapshot(root) == before
    output = capsys.readouterr().out
    line = f"Hosts: {', '.join(expected) or 'none'}"
    if expected != current:
        line += f" (was: {', '.join(current) or 'none'})"
    assert line in output.splitlines()

    _apply(root, command, *change.options)
    version = "v0.3.0" if command == "use" else "v0.4.0"
    assert _selection(root) == manifest.Selection(
        catalog.pins[version], ("templates", *expected)
    )
    assert _hosts_on_disk(root) == expected
    capsys.readouterr()
    assert _run(root, "status") == 0
    assert capsys.readouterr().out.splitlines()[1:] == [
        f"Hosts: {', '.join(expected) or 'none'}",
        "Components: templates",
        "Managed files and marker match the manifest.",
    ]


def test_use_keeps_version_and_changes_templates(
    root: pathlib.Path, catalog: Catalog
) -> None:
    """Neither a newer release nor the hosts affect a template change."""
    _apply(root, "init", "--version", "v0.3.0", "--host", "claude")
    _apply(root, "use", "--templates")
    pin = catalog.pins["v0.3.0"]
    assert _selection(root) == manifest.Selection(pin, ("templates", "claude"))
    _apply(root, "use", "v0.4.0", "--no-templates", "--host", "codex")
    pin = catalog.pins["v0.4.0"]
    assert _selection(root) == manifest.Selection(pin, ("codex",))


def _local_role_lines(capsys: pytest.CaptureFixture[str]) -> list[str]:
    """Read the lines about local roles from the output so far.

    Returns:
        The matching lines.
    """
    lines = capsys.readouterr().out.splitlines()
    return [line for line in lines if line.startswith("Local roles:")]


@dataclasses.dataclass
class _LocalRolesChoice:
    """The installed choice, the option given and what results."""

    current: bool
    option: tuple[str, ...]
    expected: bool
    shown: list[str]


@pytest.mark.parametrize("command", ["use", "upgrade"])
@pytest.mark.parametrize(
    "choice",
    [
        _LocalRolesChoice(False, (), False, []),
        _LocalRolesChoice(False, ("--no-local-roles",), False, []),
        _LocalRolesChoice(
            False, ("--local-roles",), True, ["Local roles: yes (was: no)"]
        ),
        _LocalRolesChoice(True, (), True, ["Local roles: yes"]),
        _LocalRolesChoice(True, ("--local-roles",), True, ["Local roles: yes"]),
        _LocalRolesChoice(
            True,
            ("--no-local-roles",),
            False,
            ["Local roles: no (was: yes)"],
        ),
    ],
    ids=[
        "off-kept",
        "off-stays-off",
        "turned-on",
        "on-kept",
        "on-stays-on",
        "turned-off",
    ],
)
def test_local_roles_option_changes_or_keeps_choice(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
    choice: _LocalRolesChoice,
) -> None:
    """The option sets the choice, and omission keeps it."""
    first = ("--local-roles",) if choice.current else ()
    _apply(root, "init", "--version", "v0.3.0", "--host", "claude", *first)
    assert _selection(root).local_roles == choice.current
    before = _snapshot(root)
    capsys.readouterr()

    # The second option shows that other choices do not affect this one.
    assert _run(root, command, "--templates", *choice.option) == 0
    assert _local_role_lines(capsys) == choice.shown
    assert _snapshot(root) == before

    _apply(root, command, "--templates", *choice.option)
    components = ("templates", *(("local-roles",) if choice.expected else ()))
    version = "v0.3.0" if command == "use" else "v0.4.0"
    assert _selection(root) == manifest.Selection(
        catalog.pins[version], (*components, "claude")
    )
    capsys.readouterr()
    assert _run(root, "status") == 0
    assert capsys.readouterr().out.splitlines()[1:] == [
        "Hosts: claude",
        *(["Local roles: yes"] if choice.expected else []),
        "Components: templates",
        "Managed files and marker match the manifest.",
    ]


@pytest.mark.parametrize(
    ("hosts", "noted"),
    [
        (("claude", "claude"), True),
        (("none", "claude"), False),
        (("claude", "none"), False),
    ],
)
def test_tracked_roles_note_needs_roles_before_and_after(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    hosts: tuple[str, str],
    noted: bool,
) -> None:
    """Only committed roles that stay in use need to leave Git."""
    current, chosen = hosts
    _apply(root, "init", "--version", "v0.3.0", "--host", current)
    capsys.readouterr()

    assert _run(root, "use", "--host", chosen, "--local-roles") == 0
    output = capsys.readouterr().out
    assert ("Note: Git still tracks any roles" in output) is noted


@pytest.mark.parametrize("command", ["init", "use"])
def test_no_host_excludes_other_hosts(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    """Refuse the choice as a usage error before reading the project."""
    with pytest.raises(SystemExit) as error:
        _run(root, command, "--host", "none", "claude")
    assert error.value.code == 2
    assert capsys.readouterr().err.endswith(
        "error: argument --host: none cannot be combined with a host\n"
    )


def test_new_install_can_choose_local_roles(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first install records the choice, and a repeat keeps it."""
    for options, shown in (
        ((), []),
        (("--no-local-roles",), []),
        (("--local-roles",), ["Local roles: yes"]),
    ):
        assert _run(root, "init", "--host", "codex", *options) == 0
        assert _local_role_lines(capsys) == shown
    _apply(root, "init", "--host", "codex", "--local-roles")
    before = _snapshot(root)
    data = json.loads((root / manifest.MANIFEST).read_bytes())
    assert data["schema"] == 1
    assert data["components"] == ["local-roles", "codex"]
    capsys.readouterr()
    _apply(root, "init")
    assert _local_role_lines(capsys) == ["Local roles: yes"]
    assert _run(root, "init", "--no-local-roles", "--apply") == 1
    assert capsys.readouterr().err == (
        "Error: Already installed. Run workflow-kit use to change the version, "
        "hosts, templates, local roles or GitHub reads.\n"
    )
    assert _snapshot(root) == before


def test_local_roles_choice_survives_other_changes(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Removing every host keeps the choice, and rollback restores it."""
    _apply(root, "init", "--host", "claude", "--local-roles")
    _apply(root, "use", "--host", "none")
    assert _selection(root).components == ("local-roles",)
    _apply(root, "use", "--host", "claude", "--no-local-roles")
    assert _selection(root).components == ("claude",)
    capsys.readouterr()
    _apply(root, "rollback")
    assert _local_role_lines(capsys) == ["Local roles: yes (was: no)"]
    assert _selection(root).components == ("local-roles",)


def test_upgrade_without_newer_release_keeps_local_roles_choice(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without a newer release, upgrade points to use for this change."""
    _apply(root, "init", "--host", "claude")
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "upgrade", "--local-roles", "--apply") == 1
    assert capsys.readouterr().err == (
        "Error: No newer release. To change hosts, templates, local roles or "
        "GitHub reads, run workflow-kit use with the same options.\n"
    )
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "arguments",
    [
        ("--host", "none", "codex"),
        ("--host", "claude", "--host", "none"),
        ("--host", "cursor"),
        ("--host",),
        ("--host", "claude", "v0.3.0"),
        ("--codex",),
        ("--no-codex",),
    ],
)
@pytest.mark.parametrize("command", ["init", "use", "upgrade"])
def test_usage_errors(
    root: pathlib.Path,
    catalog: Catalog,
    command: str,
    arguments: tuple[str, ...],
) -> None:
    """Contradictory, unknown and removed options stop before any change."""
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex")
    before = _snapshot(root)
    with pytest.raises(SystemExit) as caught:
        cli.main([command, "--project", str(root), "--apply", *arguments])
    assert caught.value.code == 2
    assert _snapshot(root) == before


def test_first_install_previews(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Previews name the hosts and list their files, or suggest --host."""
    before = _snapshot(root)
    assert _run(root, "init") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == [
        f"Release: v0.4.0 ({catalog.pins['v0.4.0'].commit})",
        "Hosts: none (add worker roles with --host codex or --host claude)",
    ]
    assert not any("agents/" in line for line in lines)

    assert _run(root, "init", "--host", "codex", "claude") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "Hosts: codex, claude"
    assert [line for line in lines if "/agents/" in line] == [
        *(f"Add: .codex/agents/{name}.toml" for name in _ROLES),
        *(f"Add: .claude/agents/{name}.md" for name in _ROLES),
    ]
    assert _snapshot(root) == before


@pytest.mark.parametrize("hosts", _HOST_SETS)
def test_lifecycle(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    hosts: tuple[str, ...],
) -> None:
    """Install, repeat, upgrade, roll back and uninstall each host set."""
    before = _snapshot(root)
    _apply(root, "init", "--version", "v0.3.0", "--host", *hosts)
    installed = _snapshot(root)
    assert before.items() <= installed.items()
    capsys.readouterr()
    _apply(root, "init")
    assert "No changes." in capsys.readouterr().out
    assert _snapshot(root) == installed

    _apply(root, "upgrade")
    for host, path in (("codex", _CODEX_PLANNER), ("claude", _CLAUDE_PLANNER)):
        if host in hosts:
            text = (root / path).read_text()
            assert "New.\nFollow AGENTS.md, .workflow-kit/workflow/" in text
    # A rollback restores the earlier hosts, not only the release.
    _apply(root, "use", "--host", "none")
    _apply(root, "rollback")
    assert _selection(root).hosts == hosts
    _apply(root, "use", "v0.3.0")
    restored = _snapshot(root)
    del restored[manifest.MANIFEST], installed[manifest.MANIFEST]
    assert restored == installed

    _apply(root, "uninstall")
    assert _snapshot(root) == before


@pytest.mark.parametrize("hosts", _HOST_SETS)
@pytest.mark.parametrize(
    "version, names", [("v0.4.0", _ROLES), ("v0.7.0", _CHANGED_ROLES)]
)
def test_eject_keeps_roles(
    root: pathlib.Path,
    catalog: Catalog,
    hosts: tuple[str, ...],
    version: str,
    names: tuple[str, ...],
) -> None:
    """Ejecting keeps every role as an ordinary project file."""
    catalog.published = (version,)
    _apply(root, "init", "--host", *hosts)
    before = _snapshot(root)
    _apply(root, "eject")
    after = _snapshot(root)
    del before[manifest.MANIFEST]
    assert after.keys() == before.keys()
    assert _hosts_on_disk(root, names) == hosts


@pytest.mark.parametrize("path", [_CODEX_PLANNER, _CLAUDE_PLANNER])
def test_edited_role_blocks_changes(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    path: str,
) -> None:
    """An edit is named, survives an uninstall and is never overwritten."""
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex", "claude")
    edited = (root / path).read_bytes() + b"# Local edit\n"
    (root / path).write_bytes(edited)
    before = _snapshot(root)
    for command in (("use", "--host", "none"), ("upgrade",)):
        capsys.readouterr()
        assert _run(root, *command, "--apply") == 1
        assert capsys.readouterr().err == (
            f"Error: Modified: {path}. Restore it or move your changes, then "
            "retry. Run workflow-kit status to list every edit.\n"
        )
        assert _snapshot(root) == before
    assert _run(root, "status") == 0
    assert f"Modified: {path}" in capsys.readouterr().out
    _apply(root, "uninstall")
    assert (root / path).read_bytes() == edited


def _interrupt_after(writes: int, action: Callable[[], None]) -> None:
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

    with pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(transaction, "_write", write)
        with pytest.raises(SystemExit):
            action()


@pytest.mark.parametrize("hosts", _HOST_SETS)
@pytest.mark.parametrize("change", ["hosts", "roles"])
@pytest.mark.parametrize("writes", [1, 4])
def test_interrupted_change_recovers(
    root: pathlib.Path,
    catalog: Catalog,
    hosts: tuple[str, ...],
    change: str,
    writes: int,
) -> None:
    """Recovery restores the files and hosts from before the change."""
    _apply(root, "init", "--version", "v0.3.0", "--host", *hosts)
    before = _snapshot(root)
    catalog.published = ("v0.3.0", "v0.7.0")
    command: tuple[str, ...] = ("upgrade",)
    if change == "hosts":
        target = "claude" if hosts == ("codex",) else "codex"
        command = ("use", "--host", target)
    _interrupt_after(writes, lambda: _apply(root, *command))
    assert transaction.pending(root)
    assert _run(root, *command) == 1
    _apply(root, "recover")
    assert _snapshot(root) == before


def test_old_release_with_roles(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Upgrade from a release without role sources, but not back with roles."""
    selection = manifest.Selection(catalog.pins["v0.2.0"], ("codex",))
    content = releases.load_release(catalog.pins["v0.3.0"], ("codex",))
    project.Project(root).plan_init(selection, content).execute()
    assert _run(root, "status") == 0
    catalog.published = ("v0.2.0", "v0.3.0")
    _apply(root, "upgrade")
    assert _hosts_on_disk(root) == ("codex",)

    before = _snapshot(root)
    for command, reported in (
        (("rollback",), "codex"),
        (("use", "v0.2.0"), "codex"),
        (("use", "v0.2.0", "--host", "codex", "claude"), "codex or claude"),
    ):
        capsys.readouterr()
        assert _run(root, *command, "--apply") == 1
        assert capsys.readouterr().err.startswith(
            f"Error: v0.2.0 has no worker roles for {reported} that this"
        )
        assert _snapshot(root) == before
    _apply(root, "use", "v0.2.0", "--host", "none")
    assert _selection(root) == manifest.Selection(catalog.pins["v0.2.0"])
    assert _hosts_on_disk(root) == ()


@dataclasses.dataclass
class _RoleFault:
    """A release with a fault and the message that names it."""

    version: str
    message: str


@pytest.fixture
def faulty_project(
    root: pathlib.Path,
    catalog: Catalog,
    command: str,
    host: str,
    fault: _RoleFault,
) -> pathlib.Path:
    """Install v0.3.0 unless the command does, then publish a faulty release.

    Returns:
        The project that the command changes.
    """
    if command != "init":
        _apply(root, "init", "--version", "v0.3.0", "--host", host)
    catalog.published = ("v0.3.0", fault.version)
    return root


@pytest.mark.parametrize(
    "fault",
    [
        _RoleFault("v0.5.0", "[roles.artifact-writer]: unknown tier"),
        _RoleFault("v0.6.0", "role.tmpl: undefined variable 'tools'"),
    ],
    ids=lambda fault: f"{fault.version}-{fault.message}",
)
@pytest.mark.parametrize("host", ["codex", "claude"])
@pytest.mark.parametrize("command", ["init", "use", "upgrade"])
def test_invalid_role_source_changes_nothing(
    faulty_project: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    fault: _RoleFault,
    host: str,
    command: str,
) -> None:
    """A role fault in a release is reported before any write."""
    before = _snapshot(faulty_project)
    args = (fault.version,) if command == "use" else ()
    capsys.readouterr()
    command_line = (command, *args, "--host", host, "--apply")
    assert _run(faulty_project, *command_line) == 1
    error = capsys.readouterr().err
    assert error.startswith("Error: ")
    assert fault.message in error
    assert _snapshot(faulty_project) == before


@dataclasses.dataclass
class _File:
    """A file that the project already has."""

    path: str
    content: bytes


def _file_id(file: _File) -> str:
    return f"{file.path}-{file.content.decode('latin-1')}"


@pytest.mark.usefixtures("catalog")
@pytest.mark.parametrize(
    "host, rival",
    [
        ("codex", _File(".codex/agents/local.toml", b'name = "planner"')),
        ("codex", _File(".codex/agents/a/b/local.toml", b"name = 'planner'")),
        ("codex", _File(_CODEX_PLANNER, b'name = "planner"')),
        ("codex", _File(".codex/config.toml", b"[agents.planner]")),
        (
            "claude",
            _File(".claude/agents/local.md", b"---\nname: planner\n---\n"),
        ),
        (
            "claude",
            _File(".claude/agents/a/b/x.md", b"---\nname: 'planner'\n---\n"),
        ),
        (
            "claude",
            _File(".claude/agents/x.md", b'---\nname: "planner" # x\n---\n'),
        ),
        (
            "claude",
            _File(".claude/agents/x.md", b"---\r\nname: planner\r\n---\r\n"),
        ),
        ("claude", _File(_CLAUDE_PLANNER, b"---\nname: planner\n---\n")),
    ],
    ids=lambda value: _file_id(value) if isinstance(value, _File) else None,
)
@pytest.mark.parametrize("command", ["init", "use"])
def test_competing_role_blocks(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    command: str,
    host: str,
    rival: _File,
) -> None:
    """Another definition of a kit role blocks only its own host."""
    other = "claude" if host == "codex" else "codex"
    if command == "use":
        _apply(root, "init", "--host", other)
    _write(root, rival.path, rival.content)
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, command, "--host", "codex", "claude", "--apply") == 1
    assert capsys.readouterr().err == (
        f'Error: {rival.path} already defines the role "planner". '
        f"Rename or remove it, or choose hosts without {host}.\n"
    )
    assert _snapshot(root) == before
    _apply(root, command, "--host", other)


@pytest.mark.parametrize(
    "path, content",
    [
        (".claude/agents/x.md", "# No frontmatter\nname: planner\n"),
        (".claude/agents/x.md", "---\nname: x\n---\nname: planner\n"),
        (".claude/agents/x.md", "---\nmeta:\n  name: planner\n---\n"),
        (".claude/agents/notes.txt", "---\nname: planner\n---\n"),
        (".codex/agents/x.toml", 'title = "planner"\n'),
        (".codex/agents/x.toml", '[meta]\nname = "planner"\n'),
    ],
)
def test_unrelated_files_do_not_block(
    root: pathlib.Path, catalog: Catalog, path: str, content: str
) -> None:
    """Files that declare no kit role are left alone."""
    _write(root, path, content.encode())
    _apply(root, "init", "--host", "codex", "claude")
    assert (root / path).read_text() == content


@pytest.mark.parametrize(
    "host, path",
    [
        ("codex", ".codex/agents/notes.toml"),
        ("claude", ".claude/agents/notes.md"),
    ],
)
def test_directory_named_like_a_role_does_not_block(
    root: pathlib.Path, catalog: Catalog, host: str, path: str
) -> None:
    """A directory with a role file's suffix is not read as a role."""
    _write(root, f"{path}/keep.txt", b"Local notes\n")
    before = _snapshot(root)
    _apply(root, "init", "--host", host)
    assert _selection(root).hosts == (host,)
    _apply(root, "uninstall")
    assert _snapshot(root) == before


@pytest.mark.usefixtures("catalog")
@pytest.mark.parametrize(
    "host, file, message",
    [
        (
            "codex",
            _File(".codex/agents/x.toml", b"name ="),
            "or choose hosts without codex.",
        ),
        (
            "codex",
            _File(".codex/agents/x.toml", b"\xff"),
            "Could not read the role",
        ),
        (
            "codex",
            _File(".codex/config.toml", b"["),
            "or choose hosts without codex.",
        ),
        (
            "codex",
            _File(_CODEX_PLANNER, b'name = "x"'),
            "Move or remove it, then retry.",
        ),
        (
            "claude",
            _File(_CLAUDE_PLANNER, b"Notes"),
            "Move or remove it, then retry.",
        ),
    ],
    ids=lambda value: _file_id(value) if isinstance(value, _File) else None,
)
def test_unusable_file_blocks(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    host: str,
    file: _File,
    message: str,
) -> None:
    """Unreadable TOML and occupied destinations block with the file named."""
    _write(root, file.path, file.content)
    before = _snapshot(root)
    assert _run(root, "init", "--host", host, "--apply") == 1
    error = capsys.readouterr().err
    assert message in error
    assert file.path in error
    assert _snapshot(root) == before


@pytest.mark.usefixtures("catalog")
@pytest.mark.parametrize("host", ["codex", "claude"])
@pytest.mark.parametrize("linked", ["agents", "agents/team", "agents/role"])
def test_links_block(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    tmp_path: pathlib.Path,
    host: str,
    linked: str,
) -> None:
    """A link that could hide a role is named, and its target is untouched."""
    path = f".{host}/{linked}"
    outside = tmp_path / "outside"
    if linked == "agents/role":
        path += ".toml" if host == "codex" else ".md"
        outside.write_bytes(b"")
    else:
        _write(outside, "planner.md", b"---\nname: planner\n---\n")
    if linked == "agents":
        for file in (root / path).iterdir():
            file.unlink()
        (root / path).rmdir()
    (root / path).symlink_to(outside)
    before = _snapshot(tmp_path)
    assert _run(root, "init", "--host", host, "--apply") == 1
    assert f"Error: {path} is a symbolic link" in capsys.readouterr().err
    assert _snapshot(tmp_path) == before


def _import_notes(capsys: pytest.CaptureFixture[str]) -> list[str]:
    """Collect the Claude Code notes printed since the last capture.

    Returns:
        Complete output lines.
    """
    lines = capsys.readouterr().out.splitlines()
    return [line for line in lines if line.startswith("Note: ")]


def _import_note(name: str, *, rule: bool = True) -> str:
    subject = "your own instructions in " if rule else ""
    return (
        f"Note: Claude Code may not load {subject}AGENTS.md because this "
        f"project has {name}. Add this line to CLAUDE.md in the project root "
        "(create it if needed): @AGENTS.md"
    )


def test_import_note_for_each_command(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Previews and changes print the note only when Claude is selected."""
    for rule, command, *options in (
        (False, "init", "--version", "v0.3.0", "--host", "claude"),
        (False, "use", "--templates", "--host", "codex", "claude"),
        (True, "upgrade"),
        (False, "rollback"),
    ):
        note = _import_note("CLAUDE.md", rule=rule)
        before = _snapshot(root)
        assert _run(root, command, *options) == 0
        assert _import_notes(capsys) == [note]
        assert _snapshot(root) == before
        _apply(root, command, *options)
        assert _import_notes(capsys) == [note]
        assert (root / "CLAUDE.md").read_bytes() == b"Local instructions\n"
    _apply(root, "use", "--host", "codex")
    assert not _import_notes(capsys)


@pytest.mark.parametrize(
    "files, expected",
    [
        ({}, None),
        ({"CLAUDE.md": b"Notes"}, "CLAUDE.md"),
        ({".claude/CLAUDE.md": b"Notes"}, ".claude/CLAUDE.md"),
        ({"CLAUDE.local.md": b"\xff"}, "CLAUDE.local.md"),
        ({"CLAUDE.md": b"See docs@AGENTS.md"}, "CLAUDE.md"),
        ({"CLAUDE.md": b"@AGENTS.md.bak"}, "CLAUDE.md"),
        ({"CLAUDE.md": b"@AGENTS-md"}, "CLAUDE.md"),
        ({".claude/CLAUDE.md": b"docs@../AGENTS.md"}, ".claude/CLAUDE.md"),
        ({".claude/CLAUDE.md": b"@../AGENTS.md.bak"}, ".claude/CLAUDE.md"),
        ({".claude/CLAUDE.md": b"@../AGENTS-md"}, ".claude/CLAUDE.md"),
        # Imports are relative to the file that contains them.
        ({"CLAUDE.md": b"@../AGENTS.md"}, "CLAUDE.md"),
        ({"CLAUDE.local.md": b"@../AGENTS.md"}, "CLAUDE.local.md"),
        ({".claude/CLAUDE.md": b"@AGENTS.md"}, ".claude/CLAUDE.md"),
        ({".claude/CLAUDE.md": b"@./AGENTS.md"}, ".claude/CLAUDE.md"),
        ({"CLAUDE.md": b"1", ".claude/CLAUDE.md": b"2"}, "CLAUDE.md"),
        ({"CLAUDE.md": b"@AGENTS.md"}, None),
        ({"CLAUDE.md": b"\xff\r\nSee @./AGENTS.md first\r\n"}, None),
        ({".claude/CLAUDE.md": b"@../AGENTS.md\n"}, None),
        ({"CLAUDE.md": b"Notes", "CLAUDE.local.md": b"@AGENTS.md"}, None),
        # Text values are link targets.
        ({"CLAUDE.md": ".claude/agents/helper.md"}, "CLAUDE.md"),
        ({"CLAUDE.md": "AGENTS.md"}, None),
        ({".claude/CLAUDE.md": "../AGENTS.md"}, None),
        ({"CLAUDE.md": "missing.md"}, None),
        ({"CLAUDE.md": "CLAUDE.md"}, None),
        ({"CLAUDE.md": ".claude"}, None),
    ],
)
def test_import_note_for_each_file(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, bytes | str],
    expected: str | None,
) -> None:
    """The note names the first file unless one of them loads AGENTS.md."""
    (root / "CLAUDE.md").unlink()
    for path, content in files.items():
        if isinstance(content, str):
            (root / path).symlink_to(content)
        else:
            _write(root, path, content)
    before = _snapshot(root)
    notes = [] if expected is None else [_import_note(expected)]
    assert _run(root, "init", "--host", "claude") == 0
    assert _import_notes(capsys) == notes
    assert _snapshot(root) == before
    _apply(root, "init", "--host", "claude")
    assert _import_notes(capsys) == notes
    assert before.items() <= _snapshot(root).items()
    # A link to AGENTS.md now has a target.
    assert _run(root, "init") == 0
    assert _import_notes(capsys) == notes


def test_import_note_for_unreadable_file(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unreadable file neither stops the command nor hides an import."""
    (root / "CLAUDE.md").chmod(0)
    _apply(root, "init", "--host", "claude")
    assert _import_notes(capsys) == [_import_note("CLAUDE.md")]
    _write(root, "CLAUDE.local.md", b"@AGENTS.md")
    assert _run(root, "init") == 0
    assert not _import_notes(capsys)


def test_claude_rule_lifecycle(root: pathlib.Path, catalog: Catalog) -> None:
    """The rule follows the release and the Claude Code host."""
    rule = root / _CLAUDE_RULE
    _apply(root, "init", "--version", "v0.3.0", "--host", "claude")
    assert not rule.exists()
    _apply(root, "upgrade")
    assert rule.read_bytes() == (_SOURCE / _CLAUDE_RULE_SOURCE).read_bytes()
    _apply(root, "init")
    _apply(root, "rollback")
    assert not rule.exists()
    _apply(root, "init")
    _apply(root, "upgrade", "--host", "codex")
    assert not rule.exists()
    _apply(root, "use", "--host", "claude")
    assert rule.exists()
    _apply(root, "eject")
    assert rule.exists()


@pytest.mark.parametrize("command", ["init", "upgrade"])
def test_existing_claude_rule_is_kept(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """A project's own file at the rule's path stops the command."""
    if command == "upgrade":
        _apply(root, "init", "--version", "v0.3.0", "--host", "claude")
    _write(root, _CLAUDE_RULE, b"Mine\n")
    before = _snapshot(root)
    assert _run(root, command, "--host", "claude", "--apply") == 1
    assert f"Existing unmanaged file: {_CLAUDE_RULE}" in capsys.readouterr().err
    assert _snapshot(root) == before


def test_old_manifest_component_order(
    root: pathlib.Path, catalog: Catalog
) -> None:
    """A stored component list parses in its saved order."""
    _apply(root, "init", "--templates", "--github", "--host", "codex")
    path = root / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    assert data["schema"] == 1
    assert data["components"] == ["templates", "github", "codex"]
    assert manifest.parse(path.read_bytes()).selection.hosts == ("codex",)


@pytest.fixture
def checkout(tmp_path: pathlib.Path) -> pathlib.Path:
    """Commit a minimal Workflow Kit checkout with the real ignore rules.

    Returns:
        The checkout root.
    """
    root = tmp_path / "checkout"
    for path in (".gitignore", _CODEX_TEMPLATE, _CLAUDE_TEMPLATE):
        _write(root, path, (_SOURCE / path).read_bytes())
    _write(root, _ROLES_TOML, _role_source(_ROLES))
    _git(root, "init")
    _git(root, "add", ".")
    _git(root, "commit", "-m", "checkout")
    return root


def test_checkout_roles(
    checkout: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Preview, create and refresh ignored roles from the working copy."""
    before = _snapshot(checkout)
    assert _run(checkout, "roles") == 0
    output = capsys.readouterr().out
    assert output.count("Add: ") == 2 * len(_ROLES)
    assert "Preview only." in output
    assert _snapshot(checkout) == before

    _apply(checkout, "roles")
    created = _snapshot(checkout).keys() - before.keys()
    assert created >= {_CODEX_PLANNER, _CLAUDE_PLANNER}
    assert len(created) == 2 * len(_ROLES) + 4
    assert not (checkout / manifest.KIT).exists()
    assert not _git(checkout, "status", "--porcelain")
    planner = (checkout / _CLAUDE_PLANNER).read_text()
    assert "Follow AGENTS.md, workflow/planning.md" in planner

    capsys.readouterr()
    assert _run(checkout, "roles") == 0
    assert "No changes." in capsys.readouterr().out
    source = checkout / _ROLES_TOML
    text = source.read_text()
    start = text.index('[roles."planner"]')
    source.write_text(
        text[:start] + text[start:].replace("Research and", "Study and", 1)
    )
    _apply(checkout, "roles")
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        f"Update: {_CODEX_PLANNER}",
        f"Update: {_CLAUDE_PLANNER}",
        "Complete.",
    ]
    assert "Study and" in (checkout / _CODEX_PLANNER).read_text()


def test_checkout_roles_refuse_old_link(
    checkout: pathlib.Path,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The former link is ignored by Git, named and never written through."""
    target = checkout / "adapters/codex/agents"
    _write(target, "planner.toml", b"keep me")
    _git(checkout, "add", ".")
    _git(checkout, "commit", "-m", "tracked roles")
    link = checkout / ".codex/agents"
    link.parent.mkdir()
    link.symlink_to("../adapters/codex/agents")
    assert not _git(checkout, "status", "--porcelain")
    before = _snapshot(tmp_path)
    assert _run(checkout, "roles", "--apply") == 1
    assert "Error: .codex/agents is a symbolic link" in capsys.readouterr().err
    assert _snapshot(tmp_path) == before
    link.unlink()
    _apply(checkout, "roles")
    assert (target / "planner.toml").read_bytes() == b"keep me"


def test_checkout_roles_need_a_checkout(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Point users of ordinary projects to init."""
    before = _snapshot(root)
    assert _run(root, "roles", "--apply") == 1
    assert capsys.readouterr().err == (
        "Error: No adapters/roles.toml here. Run this from a Workflow Kit "
        "checkout. In your own project, use workflow-kit init --host.\n"
    )
    assert _snapshot(root) == before


@pytest.mark.parametrize("hosts", _HOST_SETS)
def test_changed_roles_lifecycle(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    hosts: tuple[str, ...],
) -> None:
    """Releases add, remove and rename roles without a reinstall."""
    before = _snapshot(root)
    _apply(root, "init", "--version", "v0.3.0", "--host", *hosts)
    installed = _snapshot(root)
    catalog.published = ("v0.3.0", "v0.7.0")
    capsys.readouterr()
    assert _run(root, "upgrade") == 0
    lines = capsys.readouterr().out.splitlines()
    for host in hosts:
        path = f".{host}/agents/{{}}.{'toml' if host == 'codex' else 'md'}"
        assert {line for line in lines if f".{host}/agents/" in line} == {
            f"Add: {path.format('auditor')}",
            f"Add: {path.format('strategist')}",
            f"Remove: {path.format('planner')}",
            f"Remove: {path.format('reviewer')}",
        }
    assert _snapshot(root) == installed

    _apply(root, "upgrade")
    assert _hosts_on_disk(root, _CHANGED_ROLES) == hosts
    capsys.readouterr()
    assert _run(root, "status") == 0
    assert "Managed files and marker match" in capsys.readouterr().out
    _apply(root, "rollback")
    restored = _snapshot(root)
    del restored[manifest.MANIFEST], installed[manifest.MANIFEST]
    assert restored == installed

    # Hosts and roles can change together.
    other = "claude" if hosts == ("codex",) else "codex"
    _apply(root, "use", "v0.7.0", "--host", other)
    assert _hosts_on_disk(root, _CHANGED_ROLES) == (other,)
    _apply(root, "rollback")
    assert _hosts_on_disk(root) == hosts
    _apply(root, "upgrade")
    _apply(root, "uninstall")
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "path, content",
    [
        (".codex/agents/auditor.toml", 'name = "mine"'),
        (".codex/agents/team/mine.toml", 'name = "auditor"'),
        (".codex/config.toml", "[agents.auditor]"),
        (".claude/agents/auditor.md", "---\nname: mine\n---\n"),
        (".claude/agents/team/mine.md", "---\nname: auditor\n---\n"),
    ],
)
def test_new_role_conflicts_with_project_role(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    path: str,
    content: str,
) -> None:
    """Only the names in the release being installed are reserved."""
    _write(root, path, content.encode())
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex", "claude")
    catalog.published = ("v0.3.0", "v0.7.0")
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "upgrade", "--apply") == 1
    assert path in capsys.readouterr().err
    assert _snapshot(root) == before


def test_edited_role_blocks_its_removal(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """An edit to a role that the release removes is never lost."""
    _apply(root, "init", "--version", "v0.3.0", "--host", "claude")
    catalog.published = ("v0.3.0", "v0.7.0")
    with (root / _CLAUDE_PLANNER).open("ab") as file:
        file.write(b"Local edit\n")
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "upgrade", "--apply") == 1
    assert f"Modified: {_CLAUDE_PLANNER}" in capsys.readouterr().err
    assert _snapshot(root) == before


@pytest.mark.parametrize("index", range(len(_UNSAFE_NAMES)))
def test_unsafe_name_in_release(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    index: int,
) -> None:
    """A release cannot introduce an unsafe role name."""
    version = f"v1.0.{index}"
    catalog.published = ("v0.3.0", version)
    before = _snapshot(root.parent)
    assert _run(root, "init", "--host", "codex", "--apply") == 1
    assert repr(_UNSAFE_NAMES[index]) in capsys.readouterr().err
    assert _snapshot(root.parent) == before
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex")
    before = _snapshot(root.parent)
    assert _run(root, "upgrade", "--apply") == 1
    assert _snapshot(root.parent) == before


@pytest.mark.parametrize(
    "path",
    [
        *(f".codex/agents/{name}.toml" for name in _UNSAFE_NAMES),
        ".codex/agents/local.md",
        ".codex/agents/local.toml\n",
        ".codex/config.toml",
        ".claude/settings.json",
        ".cursor/agents/local.md",
        "/local.toml",
        # Safe, but not owned here. A journal can hold these.
        ".claude/agents/local.md",
        ".codex/agents/.gitignore",
    ],
)
def test_unsafe_path_in_manifest_or_journal(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    path: str,
) -> None:
    """Tampered metadata cannot make any command touch another path."""
    _apply(root, "init", "--host", "codex")
    metadata = root / manifest.MANIFEST
    original = metadata.read_bytes()
    data = json.loads(original)
    data["checksums"][path] = manifest.digest(b"mine")
    metadata.write_text(json.dumps(data))
    before = _snapshot(root.parent)
    for command in ("uninstall", "eject", "upgrade", "use", "rollback"):
        capsys.readouterr()
        assert _run(root, command, "--apply") == 1
        assert "Manifest ownership" in capsys.readouterr().err
    assert _run(root, "status") == 1
    assert _snapshot(root.parent) == before

    if manifest.is_destination(path):
        return
    metadata.write_bytes(original)
    # Restoring this change would delete the file.
    state = {"data": "bWluZQ==", "mode": 0o644}
    change = {"path": path, "before": None, "after": state}
    journal = {"schema": 1, "created": [], "changes": [change]}
    _write(root, transaction._RECORD, json.dumps(journal).encode())
    before = _snapshot(root.parent)
    capsys.readouterr()
    assert _run(root, "recover", "--apply") == 1
    assert "Unsupported destination" in capsys.readouterr().err
    assert _snapshot(root.parent) == before


@dataclasses.dataclass
class _Recovery:
    """A journaled change, the file's present content and the preview."""

    before: bytes | None
    after: bytes | None
    current: bytes | None
    expected: str


@pytest.mark.parametrize(
    "case",
    [
        _Recovery(None, b"new", b"new", "Remove: .claude/agents/local.md"),
        _Recovery(b"old", b"new", b"new", "Update: .claude/agents/local.md"),
        _Recovery(b"old", None, None, "Add: .claude/agents/local.md"),
        _Recovery(b"old", b"new", b"old", "Finish transaction cleanup."),
        _Recovery(None, b"new", None, "Finish transaction cleanup."),
    ],
    ids=["remove", "update", "add", "already-restored", "not-yet-added"],
)
def test_recovery_preview_shows_actions(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    case: _Recovery,
) -> None:
    """The preview names what recovery does to a file, then recovery does it."""
    path = ".claude/agents/local.md"
    states = [
        None if data is None else transaction.FileState(data)
        for data in (case.before, case.after)
    ]
    if case.current is not None:
        _write(root, path, case.current)
        (root / path).chmod(transaction.FileState(case.current).mode)
    change = transaction.Change(path, *states)
    _write(root, transaction._RECORD, transaction._encode_journal([change], []))
    pending = _snapshot(root)

    assert _run(root, "recover") == 0
    assert capsys.readouterr().out.splitlines()[:-1] == [case.expected]
    assert _snapshot(root) == pending

    _apply(root, "recover")
    assert transaction.read(root, path) == states[0]
    assert not transaction.pending(root)


@pytest.mark.parametrize(
    "hosts, removed, added",
    [
        (("codex", "claude"), (_CODEX_PLANNER,), ()),
        (("codex", "claude"), (), (".codex/agents/local.toml",)),
        (("codex",), tuple(f".codex/agents/{n}.toml" for n in _ROLES), ()),
        (("none",), (), (".codex/agents/local.toml",)),
    ],
    ids=["missing-for-one", "extra-for-one", "no-roles", "no-hosts"],
)
def test_manifest_needs_same_roles_for_each_host(
    root: pathlib.Path,
    catalog: Catalog,
    hosts: tuple[str, ...],
    removed: tuple[str, ...],
    added: tuple[str, ...],
) -> None:
    """Every selected host owns the same nonempty set of roles."""
    _apply(root, "init", "--host", *hosts)
    path = root / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    for role in removed:
        del data["checksums"][role]
    for role in added:
        data["checksums"][role] = manifest.digest(b"mine")
    path.write_text(json.dumps(data))
    before = _snapshot(root)
    assert _run(root, "uninstall", "--apply") == 1
    assert _snapshot(root) == before


@pytest.fixture
def retire_codex(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Let a test retire Codex after installing it.

    Returns:
        A function that substitutes the host table.
    """
    codex = dataclasses.replace(roles.HOSTS["codex"], retired=True)
    table = {**roles.HOSTS, "codex": codex}
    return lambda: monkeypatch.setattr(roles, "HOSTS", table)


def test_retired_host_is_not_offered(
    root: pathlib.Path,
    checkout: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    retire_codex: Callable[[], None],
) -> None:
    """Neither options, hints nor checkout roles include a retired host."""
    retire_codex()
    assert _run(root, "init") == 0
    hint = "Hosts: none (add worker roles with --host claude)"
    assert hint in capsys.readouterr().out.splitlines()
    with pytest.raises(SystemExit):
        _run(root, "init", "--host", "codex")
    _apply(checkout, "roles")
    assert (checkout / _CLAUDE_PLANNER).exists()
    assert not (checkout / ".codex").exists()


@pytest.mark.parametrize("hosts", [("codex",), ("codex", "claude")])
def test_retired_host_can_be_kept_or_left(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    retire_codex: Callable[[], None],
    hosts: tuple[str, ...],
) -> None:
    """Keep a retired host while releases support it, then switch away."""
    original = _snapshot(root)
    _apply(root, "init", "--version", "v0.3.0", "--host", *hosts)
    retire_codex()
    _apply(root, "upgrade")
    assert _hosts_on_disk(root) == hosts

    catalog.published = ("v0.3.0", "v0.4.0", "v0.8.0")
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "upgrade", "--apply") == 1
    assert capsys.readouterr().err == (
        "Error: v0.8.0 has no worker roles for codex. Choose other hosts or "
        "--host none with init, use or upgrade.\n"
    )
    assert _snapshot(root) == before

    _apply(root, "upgrade", "--host", "claude")
    # Codex is now only in the previous selection.
    assert _hosts_on_disk(root) == ("claude",)
    assert _run(root, "status") == 0
    _apply(root, "rollback")
    assert _hosts_on_disk(root) == hosts
    _apply(root, "upgrade", "--host", "none")
    assert _hosts_on_disk(root) == ()
    _apply(root, "uninstall")
    assert _snapshot(root) == original


def test_new_role_conflicts_for_retired_host(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    retire_codex: Callable[[], None],
) -> None:
    """A kept host is still checked for conflicts after it is retired."""
    path = ".codex/agents/mine.toml"
    _write(root, path, b'name = "auditor"\n')
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex")
    retire_codex()
    catalog.published = ("v0.3.0", "v0.7.0")
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "upgrade", "--apply") == 1
    assert (
        f'{path} already defines the role "auditor"' in capsys.readouterr().err
    )
    assert _snapshot(root) == before


def test_release_lacks_roles_for_retired_and_active_hosts(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    retire_codex: Callable[[], None],
) -> None:
    """One message names both hosts and gives the retired host advice."""
    _apply(root, "init", "--version", "v0.3.0", "--host", "codex", "claude")
    retire_codex()
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, "use", "v0.2.0", "--apply") == 1
    assert capsys.readouterr().err == (
        "Error: v0.2.0 has no worker roles for codex or claude. Choose other "
        "hosts or --host none with init, use or upgrade.\n"
    )
    assert _snapshot(root) == before
    # Without the retired host, the message gives the active host's own advice.
    assert _run(root, "use", "v0.2.0", "--host", "claude", "--apply") == 1
    assert "Choose a newer release" in capsys.readouterr().err
    assert _snapshot(root) == before
    _apply(root, "use", "v0.2.0", "--host", "none")
    assert _hosts_on_disk(root) == ()


@pytest.mark.parametrize("command", ["uninstall", "eject"])
@pytest.mark.parametrize("current", [True, False])
def test_retired_host_can_exit(
    root: pathlib.Path,
    catalog: Catalog,
    retire_codex: Callable[[], None],
    command: str,
    current: bool,
) -> None:
    """Leave with a retired host in the current or previous selection."""
    _apply(root, "init", "--host", "codex")
    if not current:
        _apply(root, "use", "--host", "claude")
    retire_codex()
    kept = ("codex",) if current else ("claude",)
    _apply(root, command)
    assert _hosts_on_disk(root) == (kept if command == "eject" else ())
    assert not (root / manifest.MANIFEST).exists()


@pytest.mark.parametrize("existing", [False, True])
def test_interrupted_checkout_roles_recover(
    checkout: pathlib.Path, existing: bool
) -> None:
    """Recovery restores a checkout and creates no kit directory."""
    if existing:
        _apply(checkout, "roles")
        source = checkout / _ROLES_TOML
        source.write_text(source.read_text().replace("Follow ", "Read "))
    before = _snapshot(checkout)
    _interrupt_after(4, lambda: _apply(checkout, "roles"))
    assert transaction.pending(checkout)
    assert _run(checkout, "roles") == 1
    _apply(checkout, "recover")
    assert _snapshot(checkout) == before


_BOTH = ("--host", "codex", "claude")
_IGNORES = (".codex/agents/.gitignore", ".claude/agents/.gitignore")
_REFRESH = "To create or refresh worker roles, run: workflow-kit roles --apply"


def _role_paths(names: Sequence[str] = _ROLES) -> set[str]:
    return set(roles.destinations(("codex", "claude"), names))


def _commit(root: pathlib.Path, message: str) -> None:
    _git(root, "add", "--all")
    _git(root, "commit", "-m", message)


def _pull(root: pathlib.Path) -> None:
    _git(root, "pull", "--ff-only")


def _untrack_roles(root: pathlib.Path) -> None:
    """Stop tracking ignored roles, as the setup guide describes."""
    listed = _git(
        root,
        *("ls-files", "-ciz", "--exclude-standard"),
        *("--", ".claude/agents", ".codex/agents"),
    )
    _git(root, "rm", "--cached", "--", *listed.rstrip("\0").split("\0"))


def _status_lines(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> list[str]:
    """Run status, which must succeed.

    Returns:
        The lines after the release, hosts, local roles and components.
    """
    capsys.readouterr()
    assert _run(root, "status") == 0
    lines = capsys.readouterr().out.splitlines()
    return lines[
        1 + next(i for i, x in enumerate(lines) if "Components" in x) :
    ]


@pytest.fixture
def owner(root: pathlib.Path, catalog: Catalog) -> pathlib.Path:
    """Commit a project that uses local roles from v0.3.0.

    Returns:
        The project root, which has its roles on disk.
    """
    _git(root, "init")
    _commit(root, "project")
    _apply(root, "init", "--version", "v0.3.0", *_BOTH, "--local-roles")
    _commit(root, "install")
    return root


@pytest.fixture
def clone(owner: pathlib.Path, tmp_path: pathlib.Path) -> pathlib.Path:
    """Clone the project as a teammate, without any kit role.

    Returns:
        The clone's root.
    """
    path = tmp_path / "clone"
    _git(tmp_path, "clone", str(owner), str(path))
    return path


def _forbid_release_api(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any later use of the GitHub release API."""

    def fail() -> tuple[release_catalog.Release, ...]:
        """Refuse to list releases.

        Raises:
            AssertionError: Always.
        """
        raise AssertionError("The release API was used.")

    monkeypatch.setattr(release_catalog, "list_releases", fail)


def _go_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(
        pin: releases.ReleasePin, components: tuple[str, ...]
    ) -> dict[str, bytes]:
        """Simulate a failed fetch.

        Raises:
            releases.ReleaseError: Always.
        """
        raise releases.ReleaseError("Git fetch failed (exit status 128).")

    monkeypatch.setattr(releases, "load_release", fail)


def test_git_ignores_only_generated_files(owner: pathlib.Path) -> None:
    """Custom roles and settings stay visible, and roles never appear."""
    assert not _git(owner, "status", "--porcelain")
    assert not _role_paths() & set(_git(owner, "ls-files").splitlines())
    custom = {
        ".claude/agents/mine.md",
        ".claude/agents/planner.txt",
        ".claude/agents/team/planner.md",
        ".claude/planner.md",
        ".claude/skills/x/SKILL.md",
        ".codex/agents/mine.toml",
        ".codex/rules/x.rules",
        "planner.md",
    }
    for path in custom:
        _write(owner, path, b"mine")
    status = _git(owner, "status", "--porcelain", "--untracked-files=all")
    assert set(status.splitlines()) == {f"?? {path}" for path in custom}
    ignored = _git(
        owner, "ls-files", "--others", "--ignored", "--exclude-standard"
    )
    assert set(ignored.splitlines()) == {*_role_paths(), *_IGNORES}
    for path in (*_role_paths(), *_IGNORES):
        assert _git(owner, "check-ignore", path) == path


def test_ignore_file_format(owner: pathlib.Path) -> None:
    """The file lists itself, then each role after its checksum."""
    checksums = {
        name: manifest.digest((owner / f".claude/agents/{name}").read_bytes())
        for name in ("artifact-writer.md", "planner.md", "reviewer.md")
    }
    assert (owner / _IGNORES[1]).read_text() == (
        "# Created by workflow-kit. To refresh: workflow-kit roles --apply\n"
        "/.gitignore\n"
        + "".join(f"# sha256 {c}\n/{name}\n" for name, c in checksums.items())
    )


def test_roles_create_missing_roles_in_clone(
    owner: pathlib.Path,
    clone: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Status shows the command, which gives a clone the owner's files."""
    # An agents folder may not exist at all.
    for path in (".claude/agents/helper.md", ".codex/agents/helper.toml"):
        _git(owner, "rm", path)
    _commit(owner, "no custom roles")
    _pull(clone)
    _forbid_release_api(monkeypatch)
    assert not (clone / ".claude/agents").exists()
    index = (clone / ".git/index").read_bytes()
    before = _snapshot(clone)
    missing = {*_role_paths(), *_IGNORES}

    lines = _status_lines(clone, capsys)
    assert set(lines[:-1]) == {f"Not created: {path}" for path in missing}
    assert lines[-1] == _REFRESH
    assert _run(clone, "roles") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("Release: v0.3.0 (")
    assert set(lines[1:-1]) == {f"Add: {path}" for path in missing}
    assert lines[-1] == "Preview only. Use --apply to apply changes."
    assert _snapshot(clone) == before

    _apply(clone, "roles")
    for path in missing:
        assert (clone / path).read_bytes() == (owner / path).read_bytes()
    assert (clone / ".git/index").read_bytes() == index
    assert not _git(clone, "status", "--porcelain")
    current = _snapshot(clone)

    # Nothing more is needed, so this works offline.
    _go_offline(monkeypatch)
    capsys.readouterr()
    _apply(clone, "roles")
    assert capsys.readouterr().out == "No changes.\nComplete.\n"
    assert _status_lines(clone, capsys) == [
        "Managed files and marker match the manifest."
    ]
    assert _snapshot(clone) == current


def test_worktree_gets_its_own_roles(
    owner: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """A manual worktree starts without roles and does not share them."""
    path = tmp_path / "worktree"
    _git(owner, "worktree", "add", str(path))
    assert not (path / _CLAUDE_PLANNER).exists()
    _apply(path, "roles")
    assert not _git(path, "status", "--porcelain")
    _apply(path, "upgrade")
    assert not _git(owner, "status", "--porcelain")
    assert "New." in (path / _CLAUDE_PLANNER).read_text()
    assert "New." not in (owner / _CLAUDE_PLANNER).read_text()


@pytest.mark.parametrize("fault", ["fetch", "tag", "checksum"])
@pytest.mark.parametrize("missing", [1, 6])
def test_unavailable_or_wrong_content_changes_nothing(
    owner: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fault: str,
    missing: int,
) -> None:
    """Every role must match the manifest before any is written."""
    for path in sorted(_role_paths())[:missing]:
        (owner / path).unlink()
    message = "Could not get the worker roles from GitHub: Git fetch failed"
    metadata = owner / manifest.MANIFEST
    data = json.loads(metadata.read_bytes())
    if fault == "fetch":
        _go_offline(monkeypatch)
    elif fault == "tag":
        data["commit"] = "a" * 40
        message = "GitHub: v0.3.0 no longer resolves to " + "a" * 40
    else:
        data["checksums"][min(_role_paths())] = "0" * 64
        (owner / min(_role_paths())).unlink(missing_ok=True)
        message = (
            "The worker roles in v0.3.0 do not match the manifest checksums. "
            "Update workflow-kit, then retry."
        )
    metadata.write_text(json.dumps(data))
    before = _snapshot(owner)
    assert _run(owner, "roles", "--apply") == 1
    assert message in capsys.readouterr().err
    assert _snapshot(owner) == before


@pytest.mark.parametrize("command", ["roles", "init", "use", "upgrade"])
def test_clone_catches_up_after_several_releases(
    owner: pathlib.Path,
    clone: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """Changed, renamed, added and removed roles all follow the manifest."""
    _apply(clone, "roles")
    catalog.published = ("v0.3.0", "v0.4.0", "v0.7.0")
    _apply(owner, "use", "v0.4.0")
    _commit(owner, "v0.4.0")
    _apply(owner, "upgrade")
    _commit(owner, "v0.7.0")
    _pull(clone)
    # artifact-writer has the same text in v0.3.0 and v0.7.0.
    stale = _role_paths(("planner", "reviewer"))
    new = _role_paths(("auditor", "strategist"))
    lines = _status_lines(clone, capsys)
    assert set(lines[:-1]) == {
        *(f"Outdated: {path}" for path in (*stale, *_IGNORES)),
        *(f"Not created: {path}" for path in new),
    }
    assert lines[-1] == _REFRESH

    assert _run(clone, command) == 0
    lines = capsys.readouterr().out.splitlines()
    assert {line for line in lines if "/agents/" in line} == {
        *(f"Remove: {path}" for path in stale),
        *(f"Add: {path}" for path in new),
        *(f"Update: {path}" for path in _IGNORES),
    }
    _apply(clone, command)
    assert _hosts_on_disk_local(clone, _CHANGED_ROLES) == ("codex", "claude")
    assert not _git(clone, "status", "--porcelain")
    assert "Managed files" in _status_lines(clone, capsys)[0]


def _hosts_on_disk_local(
    root: pathlib.Path, names: Sequence[str] = _ROLES
) -> tuple[str, ...]:
    """Identify hosts with the named kit roles and a matching ignore file.

    Returns:
        Host names, after checking that other hosts have neither.
    """
    found = []
    for host in ("codex", "claude"):
        folder = root / f".{host}/agents"
        files = {path.name for path in folder.iterdir()}
        files = {name for name in files if not name.startswith("helper")}
        if not files:
            continue
        assert {pathlib.Path(name).stem for name in files} == {
            ".gitignore",
            *names,
        }
        generated = roles.parse_ignore(
            host, (folder / ".gitignore").read_bytes()
        )
        assert generated == {
            f".{host}/agents/{name}": manifest.digest(
                (folder / name).read_bytes()
            )
            for name in files - {".gitignore"}
        }
        found.append(host)
    return tuple(found)


def test_outdated_role_text_is_replaced(
    owner: pathlib.Path, clone: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A role keeps its name but gets the text of the pulled release."""
    _outdate(owner, clone)
    (clone / _CODEX_PLANNER).unlink()
    (clone / _CLAUDE_PLANNER).chmod(0o600)
    _forbid_release_api(monkeypatch)
    _apply(clone, "roles")
    for path in _role_paths():
        assert "New." in (clone / path).read_text()
    assert (clone / _CLAUDE_PLANNER).stat().st_mode & 0o777 == 0o600


def _outdate(owner: pathlib.Path, clone: pathlib.Path) -> None:
    """Leave a clone with v0.3.0 roles and the v0.4.0 manifest."""
    _apply(clone, "roles")
    _apply(owner, "upgrade")
    _commit(owner, "v0.4.0")
    _pull(clone)


@pytest.fixture
def dropped_host(owner: pathlib.Path, clone: pathlib.Path, host: str) -> None:
    """Drop hosts for which a teammate's clone already has roles."""
    _apply(clone, "roles")
    _apply(owner, "use", "--host", host)
    _commit(owner, "drop hosts")
    _pull(clone)


@pytest.mark.usefixtures("dropped_host")
@pytest.mark.parametrize("host", ["claude", "none"])
@pytest.mark.parametrize("edited", [False, True])
def test_dropped_host_is_cleaned_up(
    clone: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    host: str,
    edited: bool,
) -> None:
    """A clone removes the roles of hosts that a teammate dropped."""
    _go_offline(monkeypatch)
    if edited:
        (clone / _CODEX_PLANNER).write_bytes(b"mine")
        before = _snapshot(clone)
        capsys.readouterr()
        assert _run(clone, "roles", "--apply") == 1
        assert capsys.readouterr().err == (
            f"Error: Edited: {_CODEX_PLANNER}. It is no longer a kit role. To "
            "keep it, move it out of the folder, retry, then move it back.\n"
        )
        assert f"Edited: {_CODEX_PLANNER}" in _status_lines(clone, capsys)
        assert _snapshot(clone) == before
        (clone / _CODEX_PLANNER).rename(clone / "saved")
    _apply(clone, "roles")
    kept = ("claude",) if host == "claude" else ()
    assert _hosts_on_disk_local(clone) == kept
    if edited:
        (clone / "saved").rename(clone / _CODEX_PLANNER)
        assert "Managed files" in _status_lines(clone, capsys)[0]
        # Git shows the kept file again.
        shown = _git(clone, "status", "--porcelain")
        assert shown == f"?? {_CODEX_PLANNER}"


@pytest.mark.parametrize("ignore_file", ["kept", "deleted"])
@pytest.mark.parametrize(
    "command",
    [
        ("roles",),
        ("init",),
        ("use",),
        ("use", "--host", "claude"),
        ("use", "--no-local-roles"),
        ("upgrade",),
        ("rollback",),
    ],
)
def test_edited_local_role_blocks(
    owner: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
    ignore_file: str,
) -> None:
    """Every changing command stops at an edit and names it."""
    _apply(owner, "use", "--templates")
    (owner / _CODEX_PLANNER).write_bytes(b"mine")
    # Missing roles must not hide the edit.
    (owner / ".codex/agents/artifact-writer.toml").unlink()
    if ignore_file == "deleted":
        (owner / _IGNORES[0]).unlink()
    before = _snapshot(owner)
    capsys.readouterr()
    assert _run(owner, *command, "--apply") == 1
    assert capsys.readouterr().err == (
        f"Error: Edited: {_CODEX_PLANNER}. To keep your changes, move them to "
        "a role with a new name. Then delete this file and retry.\n"
    )
    assert f"Edited: {_CODEX_PLANNER}" in _status_lines(owner, capsys)
    assert _snapshot(owner) == before
    (owner / _CODEX_PLANNER).unlink()
    _apply(owner, *command)


def test_mismatch_without_ignore_file_is_an_edit(
    owner: pathlib.Path, clone: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An old role cannot be recognized once its checksum is gone."""
    _outdate(owner, clone)
    (clone / _IGNORES[1]).unlink()
    lines = _status_lines(clone, capsys)
    assert f"Edited: {_CLAUDE_PLANNER}" in lines
    assert f"Outdated: {_CODEX_PLANNER}" in lines
    before = _snapshot(clone)
    assert _run(clone, "roles", "--apply") == 1
    assert _snapshot(clone) == before


@pytest.mark.parametrize("state", ["missing", "outdated"])
@pytest.mark.parametrize(
    "command",
    [
        ("init",),
        ("use",),
        ("use", "--host", "claude"),
        ("use", "--templates"),
        ("use", "--no-local-roles"),
        ("upgrade",),
        ("rollback",),
    ],
)
def test_missing_or_outdated_roles_do_not_block(
    owner: pathlib.Path,
    clone: pathlib.Path,
    catalog: Catalog,
    state: str,
    command: tuple[str, ...],
) -> None:
    """A change also brings the clone's roles up to date."""
    if state == "missing":
        _apply(owner, "upgrade")
        _commit(owner, "v0.4.0")
        _pull(clone)
    else:
        _outdate(owner, clone)
    catalog.published = ("v0.3.0", "v0.4.0", "v0.7.0")
    _apply(clone, *command)
    installed = project.Project(clone).installed_manifest()
    assert installed is not None
    assert not project.Project(clone).drift(installed)
    assert not project.Project(clone).outdated_roles(installed)
    hosts = ("claude",) if "claude" in command else ("codex", "claude")
    if "--no-local-roles" in command:
        assert _hosts_on_disk(clone) == hosts
    else:
        names = _CHANGED_ROLES if command == ("upgrade",) else _ROLES
        assert _hosts_on_disk_local(clone, names) == hosts


def test_uninstall_local_roles(
    owner: pathlib.Path,
    clone: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Unedited roles of any release go, and edited ones stay visible."""
    _apply(clone, "roles")
    catalog.published = ("v0.3.0", "v0.7.0")
    _apply(owner, "upgrade")
    _commit(owner, "v0.7.0")
    _pull(clone)
    _go_offline(monkeypatch)
    edited = {_CODEX_PLANNER, ".claude/agents/artifact-writer.md"}
    for path in edited:
        (clone / path).write_bytes(b"mine")
    capsys.readouterr()
    _apply(clone, "uninstall")
    output = capsys.readouterr().out.splitlines()
    preserved = {f"Preserve modified: {path}" for path in edited}
    assert {x for x in output if x.startswith("Preserve")} == preserved
    assert not (clone / manifest.KIT).exists()
    status = _git(clone, "status", "--porcelain")
    assert {x[3:] for x in status.splitlines() if x.startswith("??")} == edited
    assert all((clone / path).read_bytes() == b"mine" for path in edited)
    assert not any((clone / path).exists() for path in _IGNORES)
    assert not (clone / _CLAUDE_PLANNER).exists()


def test_eject_local_roles(
    owner: pathlib.Path,
    clone: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Eject needs complete, current roles and then shows them to Git."""
    hint = "Run workflow-kit roles --apply, then retry.\n"
    before = _snapshot(clone)
    capsys.readouterr()
    assert _run(clone, "eject", "--apply") == 1
    error = capsys.readouterr().err
    assert error.startswith("Error: Cannot eject missing file: .claude/agents/")
    assert error.endswith(hint)
    assert _snapshot(clone) == before

    _outdate(owner, clone)
    before = _snapshot(clone)
    capsys.readouterr()
    assert _run(clone, "eject", "--apply") == 1
    error = capsys.readouterr().err
    assert error.startswith(
        "Error: Cannot eject outdated role: .claude/agents/"
    )
    assert error.endswith(hint)
    assert _snapshot(clone) == before

    _apply(clone, "roles")
    (clone / _CODEX_PLANNER).write_bytes(b"mine")
    _go_offline(monkeypatch)
    _apply(clone, "eject")
    assert (clone / _CODEX_PLANNER).read_bytes() == b"mine"
    status = _git(clone, "status", "--porcelain").splitlines()
    assert {x[3:] for x in status if x.startswith("??")} == _role_paths()


def test_eject_stops_at_leftover_role(
    owner: pathlib.Path,
    clone: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A role of a dropped host must not become a project file."""
    _apply(clone, "roles")
    _apply(owner, "use", "--host", "claude")
    _commit(owner, "drop codex")
    _pull(clone)
    capsys.readouterr()
    assert _run(clone, "eject", "--apply") == 1
    assert "Cannot eject outdated role: .codex/" in capsys.readouterr().err


def _put_foreign_ignore(path: pathlib.Path, kind: str, edited: bytes) -> None:
    """Replace a path with an ignore file that the kit did not generate."""
    path.unlink(missing_ok=True)
    if kind == "link":
        path.symlink_to("../../CLAUDE.md")
    elif kind == "directory":
        path.mkdir()
    else:
        path.write_bytes(b"/mine\n" if kind == "own" else edited)


def _assert_ignore_file_stops(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    command: str,
    *args: str,
) -> None:
    """Expect a command to name the ignore file and change nothing."""
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, command, *args, "--apply") == 1
    error = capsys.readouterr().err
    assert _IGNORES[1] in error
    if kind in ("own", "edited"):
        assert error == (
            f"Error: {_IGNORES[1]} was not created by workflow-kit, or was "
            "edited. Move its rules to another .gitignore, delete this "
            "file, then retry.\n"
        )
    assert _snapshot(root) == before


@pytest.mark.parametrize("kind", ["own", "edited", "link", "directory"])
def test_foreign_ignore_file_blocks(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    """Commands with local roles stop, change nothing and name the file."""
    path = root / _IGNORES[1]
    expect_stop = functools.partial(
        _assert_ignore_file_stops, root, capsys, kind
    )

    edited = roles.render_ignore("claude", {}) + b"/mine\n"
    _put_foreign_ignore(path, kind, edited)
    expect_stop("init", *_BOTH, "--local-roles")
    if kind != "edited":  # Commands never take over their own header.
        _apply(root, "init", *_BOTH)
        expect_stop("use", "--local-roles")
        _apply(root, "uninstall")
    if kind == "directory":
        path.rmdir()
    else:
        path.unlink()

    _apply(root, "init", "--version", "v0.3.0", *_BOTH, "--local-roles")
    _apply(root, "use", "--templates")
    _put_foreign_ignore(path, kind, path.read_bytes() + b"/mine\n")
    for command, *args in (
        ("roles",),
        ("init",),
        ("use", "--host", "none"),
        ("use", "--no-local-roles"),
        ("upgrade",),
        ("rollback",),
        ("eject",),
    ):
        expect_stop(command, *args)
    assert any(_IGNORES[1] in line for line in _status_lines(root, capsys))
    kept = path.lstat().st_mode, kind == "directory" or path.read_bytes()
    _apply(root, "uninstall")
    assert not (root / _CLAUDE_PLANNER).exists()
    assert kept == (
        path.lstat().st_mode,
        kind == "directory" or path.read_bytes(),
    )


@pytest.mark.parametrize(
    "name",
    [
        "../settings.json",
        "../../CLAUDE.md",
        "/etc/passwd",
        "team/x.md",
        "helper.toml",
        "Helper.md",
        "*.md",
        ".gitignore",
        "helper.md\r",
    ],
)
def test_unsafe_ignore_file_entry(
    owner: pathlib.Path,
    clone: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
) -> None:
    """A tampered ignore file cannot name anything but a role beside it."""
    _outdate(owner, clone)
    path = clone / _IGNORES[1]
    target = clone / ".claude/agents" / name
    data = target.read_bytes() if target.is_file() else b""
    entry = f"# sha256 {manifest.digest(data)}\n/{name}\n"
    with path.open("ab") as file:
        file.write(entry.encode())
    before = _snapshot(clone.parent)
    for command in ("roles", "init", "use", "upgrade", "rollback", "eject"):
        capsys.readouterr()
        assert _run(clone, command, "--apply") == 1
        assert _IGNORES[1] in capsys.readouterr().err
    assert _run(clone, "status") == 0
    assert _snapshot(clone.parent) == before
    # Its checksums are not trusted either, so mismatched roles are kept.
    _apply(clone, "uninstall")
    after = _snapshot(clone.parent)
    changed = {path for path in before if before.get(path) != after.get(path)}
    assert {path for path in changed if ".claude/" in path} == {
        f"clone/{_CLAUDE_RULE}"
    }


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.replace(b"\n", b"\r\n"),
        lambda data: data[:-1],
        lambda data: data + data[-1:],
        lambda data: data + b"\xff",
        lambda data: data.replace(b"/.gitignore\n", b""),
        lambda data: data.replace(b"# sha256 ", b"# sha256 A", 1),
        lambda data: data + b"".join(data.splitlines(keepends=True)[-2:]),
    ],
    ids=["crlf", "cut", "blank", "binary", "visible", "checksum", "twice"],
)
def test_malformed_ignore_file(change: Callable[[bytes], bytes]) -> None:
    """Only exact generated content is accepted."""
    checksums = {
        ".claude/agents/a.md": "0" * 64,
        ".claude/agents/b.md": "1" * 64,
    }
    data = roles.render_ignore("claude", checksums)
    assert roles.parse_ignore("claude", data) == checksums
    with pytest.raises(roles.RoleError):
        roles.parse_ignore("claude", change(data))
    # An intact file from the other host is not accepted here.
    with pytest.raises(roles.RoleError):
        roles.parse_ignore("codex", data)


def test_listed_custom_role_is_kept_unless_it_matches(
    owner: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A made-up checksum for a custom role stops the command."""
    path = ".claude/agents/helper.md"
    checksums = {
        item: manifest.digest((owner / item).read_bytes())
        for item in _role_paths()
    }
    (owner / _IGNORES[1]).write_bytes(
        roles.render_ignore("claude", {**checksums, path: "0" * 64})
    )
    before = _snapshot(owner)
    for command in ("roles", "init", "use", "upgrade"):
        capsys.readouterr()
        assert _run(owner, command, "--apply") == 1
        assert f"Edited: {path}. It is no longer" in capsys.readouterr().err
    assert _snapshot(owner) == before


@pytest.mark.parametrize("state", ["own", "link", "folder-link"])
def test_projects_with_committed_roles_keep_their_ignore_files(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    state: str,
) -> None:
    """Without local roles, an ignore file never affects a command."""
    path = root / _IGNORES[1]
    if state == "own":
        path.write_bytes(b"/mine\n")
    elif state == "link":
        path.symlink_to("../../CLAUDE.md")
    else:
        # Only an unselected host can have a linked folder.
        (root / ".claude/agents").rename(root / "agents")
        (root / ".claude/agents").symlink_to("../agents")
    before = _snapshot(root)
    host = "codex" if state == "folder-link" else "claude"
    _apply(root, "init", "--version", "v0.3.0", "--host", host)
    assert _status_lines(root, capsys) == [
        "Managed files and marker match the manifest."
    ]
    _apply(root, "use", "--templates")
    _apply(root, "upgrade")
    _apply(root, "roles")
    _apply(root, "rollback")
    _apply(root, "uninstall")
    assert "Preserve" not in capsys.readouterr().out
    assert _snapshot(root) == before


def test_roles_restore_missing_committed_roles(
    root: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A project that commits its roles can restore deleted ones."""
    _apply(root, "init", "--version", "v0.3.0", *_BOTH)
    before = _snapshot(root)
    _forbid_release_api(monkeypatch)
    (root / _CLAUDE_PLANNER).unlink()
    assert _status_lines(root, capsys) == [f"Missing: {_CLAUDE_PLANNER}"]
    _apply(root, "roles")
    assert _snapshot(root) == before
    (root / _CLAUDE_PLANNER).write_bytes(b"mine")
    assert _status_lines(root, capsys) == [f"Modified: {_CLAUDE_PLANNER}"]
    assert _run(root, "roles", "--apply") == 1
    assert (root / _CLAUDE_PLANNER).read_bytes() == b"mine"


def test_roles_stop_at_competing_role(
    owner: pathlib.Path, clone: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A clone's own role with a kit role's name is reported, not joined."""
    _write(clone, ".claude/agents/mine.md", b"---\nname: planner\n---\n")
    before = _snapshot(clone)
    assert _run(clone, "roles", "--apply") == 1
    assert "mine.md already defines the role" in capsys.readouterr().err
    assert _snapshot(clone) == before


@pytest.mark.parametrize(
    "command",
    [
        ("roles",),
        ("upgrade",),
        ("use", "--no-local-roles"),
        ("use", "--host", "claude"),
        ("uninstall",),
    ],
)
def test_interrupted_local_role_changes_recover(
    owner: pathlib.Path,
    clone: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """Recovery works after each write, with roles in several states."""
    _outdate(owner, clone)
    (clone / _CODEX_PLANNER).unlink()
    catalog.published = ("v0.3.0", "v0.4.0", "v0.7.0")
    before = _snapshot(clone)
    capsys.readouterr()
    assert _run(clone, *command) == 0
    actions = ("Add: ", "Update: ", "Remove: ")
    lines = capsys.readouterr().out.splitlines()
    writes = sum(line.startswith(actions) for line in lines)
    assert writes > 6
    for count in range(1, writes + 1):
        _interrupt_after(count, lambda: _apply(clone, *command))
        assert _run(clone, "roles") == 1
        _apply(clone, "recover")
        assert _snapshot(clone) == before


def test_interrupted_first_roles_recover(clone: pathlib.Path) -> None:
    """Recovery also removes the ignore files of a first setup."""
    before = _snapshot(clone)
    for count in range(1, 9):
        _interrupt_after(count, lambda: _apply(clone, "roles"))
        _apply(clone, "recover")
        assert _snapshot(clone) == before


def test_switch_in_both_directions(
    root: pathlib.Path,
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two clones move to local roles and back without losing an edit."""
    _git(root, "init")
    _apply(root, "init", "--version", "v0.3.0", *_BOTH)
    _commit(root, "committed roles")
    for name in ("clean", "edited"):
        _git(tmp_path, "clone", str(root), name)
    clean, edited = tmp_path / "clean", tmp_path / "edited"
    (edited / _CLAUDE_PLANNER).write_bytes(b"mine")

    _switch_to_local_roles_keeping_files(root, capsys)
    _untrack_roles(root)
    _commit(root, "local roles")
    assert not _role_paths() & set(_git(root, "ls-files").splitlines())
    _apply(root, "use", "--templates")
    assert "Note: Git" not in capsys.readouterr().out
    _commit(root, "templates")

    _assert_pull_spares_edited_roles(clean, edited)

    # Back again, with another release at the same time.
    catalog.published = ("v0.3.0", "v0.7.0")
    _apply(root, "upgrade", "--no-local-roles")
    assert not any((root / path).exists() for path in _IGNORES)
    _commit(root, "committed again")
    tracked = set(_git(root, "ls-files").splitlines())
    assert _role_paths(_CHANGED_ROLES) <= tracked
    _pull(clean)
    # The clone still has its ignore files and two roles that are gone.
    leftover = (*_role_paths(("planner", "reviewer")), *_IGNORES)
    lines = _status_lines(clean, capsys)
    assert set(lines[:-1]) == {f"Outdated: {path}" for path in leftover}
    assert lines[-1] == _REFRESH
    _apply(clean, "roles")
    assert _hosts_on_disk(clean, _CHANGED_ROLES) == ("codex", "claude")
    assert not _git(clean, "status", "--porcelain")


def _assert_pull_spares_edited_roles(
    clean: pathlib.Path, edited: pathlib.Path
) -> None:
    """Expect Git to delete unedited roles and refuse to touch an edited one."""
    _pull(clean)
    assert not (clean / _CLAUDE_PLANNER).exists()
    _apply(clean, "roles")
    assert _hosts_on_disk_local(clean) == ("codex", "claude")
    with pytest.raises(subprocess.CalledProcessError):
        _pull(edited)
    assert (edited / _CLAUDE_PLANNER).read_bytes() == b"mine"


def _switch_to_local_roles_keeping_files(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Switch to local roles, keeping the files and the index.

    Both the preview and the change must name the guide section that says how
    to stop tracking the roles.
    """
    index = _git(root, "ls-files", "--stage")
    files = {path: (root / path).read_bytes() for path in _role_paths()}
    note = (
        "Note: Git still tracks any roles that were committed. For the "
        "commands to stop tracking them, see https://github.com/"
        "patrickmediodia/workflow-kit/blob/main/docs/setup/README.md"
        "#keep-roles-out-of-git"
    )
    guide = (_SOURCE / "docs/setup/README.md").read_text(encoding="utf-8")
    assert "### Keep roles out of Git" in guide.splitlines()
    capsys.readouterr()
    assert _run(root, "use", "--local-roles") == 0
    assert note in capsys.readouterr().out.splitlines()
    _apply(root, "use", "--local-roles")
    assert note in capsys.readouterr().out.splitlines()
    assert _git(root, "ls-files", "--stage") == index
    assert files == {path: (root / path).read_bytes() for path in files}


def test_claude_rule_stays_committed_with_local_roles(
    root: pathlib.Path,
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Switching to local roles leaves the rule in Git and in new clones."""
    _git(root, "init")
    _apply(root, "init", *_BOTH)
    _commit(root, "committed roles")
    _apply(root, "use", "--local-roles")
    _untrack_roles(root)
    _commit(root, "local roles")
    tracked = _git(root, "ls-files").splitlines()
    assert _CLAUDE_RULE in tracked
    assert not _role_paths() & set(tracked)
    _git(tmp_path, "clone", str(root), "clone")
    clone = tmp_path / "clone"
    rule = (clone / _CLAUDE_RULE).read_bytes()
    assert rule == (_SOURCE / _CLAUDE_RULE_SOURCE).read_bytes()

    created = {*_role_paths(), *_IGNORES}
    lines = _status_lines(clone, capsys)
    assert set(lines[:-1]) == {f"Not created: {path}" for path in created}
    assert _run(clone, "roles") == 0
    assert _CLAUDE_RULE not in capsys.readouterr().out
    _apply(clone, "roles")
    ignored = _git(
        clone, "ls-files", "--others", "--ignored", "--exclude-standard"
    )
    assert set(ignored.splitlines()) == created
    for path in _IGNORES:
        assert "workflow-kit.md" not in (clone / path).read_text()
    (clone / _CLAUDE_RULE).write_bytes(b"mine")
    assert _git(clone, "status", "--porcelain") == f"M {_CLAUDE_RULE}"


def _assert_reported_and_blocks_changes(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], problem: str
) -> None:
    """Expect status, and each command that replaces files, to name a file."""
    before = _snapshot(root)
    assert _status_lines(root, capsys) == [problem]
    for command in (
        ("init",),
        ("use", "--templates"),
        ("use", "--host", "codex"),
        ("upgrade",),
        ("rollback",),
    ):
        capsys.readouterr()
        assert _run(root, *command, "--apply") == 1
        assert capsys.readouterr().err.startswith(f"Error: {problem}. ")
        assert _snapshot(root) == before


@pytest.mark.parametrize("local", [False, True])
@pytest.mark.parametrize("state", ["missing", "edited"])
def test_changed_claude_rule_is_not_a_role(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    state: str,
    local: bool,
) -> None:
    """A changed rule is reported and handled like the copied guidance."""
    options = ("--local-roles",) if local else ()
    _apply(root, "init", "--version", "v0.3.0", *_BOTH, *options)
    _apply(root, "upgrade")
    catalog.published = ("v0.3.0", "v0.4.0", "v0.7.0")
    rule = root / _CLAUDE_RULE
    if state == "missing":
        rule.unlink()
        problem = f"Missing: {_CLAUDE_RULE}"
    else:
        rule.write_bytes(b"mine")
        problem = f"Modified: {_CLAUDE_RULE}"
    changed = _snapshot(root)
    _assert_reported_and_blocks_changes(root, capsys, problem)

    (root / _CLAUDE_PLANNER).unlink()
    capsys.readouterr()
    _apply(root, "roles")
    assert _CLAUDE_RULE not in capsys.readouterr().out
    assert _snapshot(root) == changed

    if state == "missing":
        assert _run(root, "eject", "--apply") == 1
        assert capsys.readouterr().err == (
            f"Error: Cannot eject missing file: {_CLAUDE_RULE}\n"
        )
    else:
        assert _run(root, "eject") == 0
    assert _snapshot(root) == changed

    capsys.readouterr()
    _apply(root, "uninstall")
    preserved = f"Preserve modified: {_CLAUDE_RULE}" in capsys.readouterr().out
    assert preserved == rule.exists() == (state == "edited")
    assert not preserved or rule.read_bytes() == b"mine"


@pytest.mark.parametrize("command", ["eject", "uninstall"])
def test_exit_with_local_roles_and_claude_rule(
    root: pathlib.Path, catalog: Catalog, command: str
) -> None:
    """Eject keeps the unedited rule for the project, and uninstall does not."""
    _apply(root, "init", *_BOTH, "--local-roles")
    assert (root / _CLAUDE_RULE).exists()
    _apply(root, command)
    assert (root / _CLAUDE_RULE).exists() == (command == "eject")
    assert not any((root / path).exists() for path in _IGNORES)


def test_moving_between_branches(
    owner: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refresh works on branches with committed, older and newer roles."""
    _git(owner, "branch", "old")
    _git(owner, "checkout", "-b", "committed")
    _apply(owner, "use", "--no-local-roles")
    _commit(owner, "committed roles")
    _git(owner, "checkout", "-b", "new", "old")
    assert not (owner / _CLAUDE_PLANNER).exists()
    catalog.published = ("v0.3.0", "v0.7.0")
    _apply(owner, "upgrade")
    _commit(owner, "v0.7.0")
    for branch, names, local in (
        ("old", _ROLES, True),
        ("committed", _ROLES, False),
        ("new", _CHANGED_ROLES, True),
        ("committed", _ROLES, False),
        ("old", _ROLES, True),
    ):
        _git(owner, "checkout", branch)
        assert _run(owner, "status") == 0
        _apply(owner, "roles")
        check = _hosts_on_disk_local if local else _hosts_on_disk
        assert check(owner, names) == ("codex", "claude")
        assert not _git(owner, "status", "--porcelain")
        assert "Managed files" in _status_lines(owner, capsys)[0]


@pytest.mark.parametrize("local", [False, True])
def test_install_after_teammate_uninstalled(
    owner: pathlib.Path,
    clone: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    local: bool,
) -> None:
    """A new install recognizes the roles that an old one left in a clone."""
    _apply(clone, "roles")
    _apply(owner, "uninstall")
    _commit(owner, "uninstall")
    _pull(clone)
    assert (clone / _CLAUDE_PLANNER).exists()
    options = ("--host", "claude", *(("--local-roles",) if local else ()))
    (clone / _CLAUDE_PLANNER).write_bytes(b"mine")
    capsys.readouterr()
    assert _run(clone, "init", *options, "--apply") == 1
    assert f"Edited: {_CLAUDE_PLANNER}. To keep" in capsys.readouterr().err
    (clone / _CLAUDE_PLANNER).unlink()
    _apply(clone, "init", *options)
    check = _hosts_on_disk_local if local else _hosts_on_disk
    assert check(clone) == ("claude",)


def test_commands_leave_git_and_settings_alone(
    owner: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No command changes the index, history, settings or project rules."""
    _write(owner, ".gitignore", b"/build\n")
    _write(owner, ".claude/.gitignore", b"/cache\n")
    _commit(owner, "rules")
    kept = (
        *("CLAUDE.md", ".claude/settings.json", ".codex/config.toml"),
        *(".gitignore", ".claude/.gitignore", ".claude/agents/helper.md"),
    )

    def guarded() -> dict[str, tuple[int, bytes]]:
        return {
            path: state
            for path, state in _snapshot(owner).items()
            if path in kept or path.startswith(".git/")
        }

    before = guarded()
    for command in (
        ("status",),
        ("roles", "--apply"),
        ("init", "--apply"),
        ("use", "--no-local-roles", "--apply"),
        ("use", "--local-roles", "--apply"),
        ("upgrade", "--apply"),
        ("rollback", "--apply"),
        ("eject",),
        ("uninstall", "--apply"),
    ):
        assert _run(owner, *command) == 0
        assert guarded() == before

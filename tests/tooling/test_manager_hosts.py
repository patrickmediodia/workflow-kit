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
        'Follow AGENTS.md, docs/workflow/planning.md.\n"""\n'
        for name in names
    )
    return "\n".join((*models, *tables)).encode()


@dataclasses.dataclass
class Catalog:
    """Local fixture releases.

    v0.2.0 has neither the handoff guide nor role templates, v0.3.0 has the
    current layout and v0.4.0 changes every role's text. v0.5.0 and v0.6.0 are
    broken. v0.7.0 has _CHANGED_ROLES, v0.8.0 drops Codex and each v1.0.x adds
    the unsafe name at that index.
    """

    remote: pathlib.Path
    pins: dict[str, releases.ReleasePin]
    published: Sequence[str] = ("v0.2.0", "v0.3.0", "v0.4.0")

    def list_releases(self) -> tuple[releases.Release, ...]:
        """List the published fixture releases.

        Returns:
            Records whose notes approve the tagged commits.
        """
        return tuple(
            releases.Release(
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

    for path in (
        *releases.BASE_FILES,
        *releases.LENS_FILES,
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
    ):
        _write(root, path, (_SOURCE / path).read_bytes())
    release("v0.2.0")
    for path in (releases.HANDOFF_FILE, _CODEX_TEMPLATE, _CLAUDE_TEMPLATE):
        _write(root, path, (_SOURCE / path).read_bytes())
    source = _role_source(_ROLES)
    _write(root, _ROLES_TOML, source)
    release("v0.3.0")
    _write(
        root,
        _ROLES_TOML,
        source.replace(b'instructions = """\n', b'instructions = """\nNew.\n'),
    )
    release("v0.4.0")
    _write(root, _ROLES_TOML, source.replace(b'tier = "', b'tier = "un', 1))
    release("v0.5.0")
    _write(root, _ROLES_TOML, source)
    for path in (_CODEX_TEMPLATE, _CLAUDE_TEMPLATE):
        _write(root, path, (root / path).read_bytes() + b"$tools\n")
    release("v0.6.0")
    for path in (_CODEX_TEMPLATE, _CLAUDE_TEMPLATE):
        _write(root, path, (_SOURCE / path).read_bytes())
    _write(root, _ROLES_TOML, _role_source(_CHANGED_ROLES))
    release("v0.7.0")
    for index, name in enumerate(_UNSAFE_NAMES):
        _write(root, _ROLES_TOML, _role_source((*_ROLES, name)))
        release(f"v1.0.{index}")
    _write(root, _ROLES_TOML, _role_source(_ROLES, ("claude",)))
    (root / _CODEX_TEMPLATE).unlink()
    release("v0.8.0")
    return Catalog(root, pins)


@pytest.fixture
def catalog(repository: Catalog, monkeypatch: pytest.MonkeyPatch) -> Catalog:
    """Point the commands at the fixture releases.

    Returns:
        A catalog whose published versions the test can change.
    """
    current = dataclasses.replace(repository)
    monkeypatch.setattr(releases, "list_releases", current.list_releases)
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


@pytest.mark.parametrize(
    "current, options, expected",
    [
        (("codex",), (), ("codex",)),
        (("codex",), ("--host", "claude"), ("claude",)),
        (("codex",), ("--host", "claude", "codex"), ("codex", "claude")),
        (
            ("claude",),
            ("--host", "codex", "--host", "claude"),
            ("codex", "claude"),
        ),
        (("codex", "claude"), ("--host", "codex"), ("codex",)),
        (("codex", "claude"), ("--host", "none"), ()),
        ((), ("--host", "claude"), ("claude",)),
    ],
)
@pytest.mark.parametrize("command", ["use", "upgrade"])
def test_host_option_replaces_or_keeps_hosts(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
    current: tuple[str, ...],
    options: tuple[str, ...],
    expected: tuple[str, ...],
) -> None:
    """The listed hosts replace the current ones, and omission keeps them."""
    catalog.published = ("v0.3.0",)
    _apply(root, "init", "--templates", "--host", *(current or ("none",)))
    assert _hosts_on_disk(root) == current
    catalog.published = ("v0.3.0", "v0.4.0")
    before = _snapshot(root)
    capsys.readouterr()

    assert _run(root, command, *options) == 0
    assert _snapshot(root) == before
    output = capsys.readouterr().out
    line = f"Hosts: {', '.join(expected) or 'none'}"
    if expected != current:
        line += f" (was: {', '.join(current) or 'none'})"
    assert line in output.splitlines()

    _apply(root, command, *options)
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


@pytest.mark.parametrize("command", ["use", "upgrade"])
@pytest.mark.parametrize(
    "current, option, expected, shown",
    [
        (False, (), False, []),
        (False, ("--no-local-roles",), False, []),
        (False, ("--local-roles",), True, ["Local roles: yes (was: no)"]),
        (True, (), True, ["Local roles: yes"]),
        (True, ("--local-roles",), True, ["Local roles: yes"]),
        (True, ("--no-local-roles",), False, ["Local roles: no (was: yes)"]),
    ],
)
def test_local_roles_option_changes_or_keeps_choice(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
    current: bool,
    option: tuple[str, ...],
    expected: bool,
    shown: list[str],
) -> None:
    """The option sets the choice, and omission keeps it."""
    first = ("--local-roles",) if current else ()
    _apply(root, "init", "--version", "v0.3.0", "--host", "claude", *first)
    assert _selection(root).local_roles == current
    before = _snapshot(root)
    capsys.readouterr()

    # The second option shows that other choices do not affect this one.
    assert _run(root, command, "--templates", *option) == 0
    assert _local_role_lines(capsys) == shown
    assert _snapshot(root) == before

    _apply(root, command, "--templates", *option)
    components = ("templates", *(("local-roles",) if expected else ()))
    version = "v0.3.0" if command == "use" else "v0.4.0"
    assert _selection(root) == manifest.Selection(
        catalog.pins[version], (*components, "claude")
    )
    capsys.readouterr()
    assert _run(root, "status") == 0
    assert capsys.readouterr().out.splitlines()[1:] == [
        "Hosts: claude",
        *(["Local roles: yes"] if expected else []),
        "Components: templates",
        "Managed files and marker match the manifest.",
    ]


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
    assert "use to change the version, hosts, templates or local roles" in (
        capsys.readouterr().err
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
        "Error: No newer release. To change hosts, templates or local roles, "
        "run workflow-kit use with the same options.\n"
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
            assert "New.\nFollow AGENTS.md, .workflow-kit/docs/" in text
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


@pytest.mark.parametrize("hosts", _HOST_SETS)
@pytest.mark.parametrize("change", ["hosts", "roles"])
@pytest.mark.parametrize("writes", [1, 4])
def test_interrupted_change_recovers(
    root: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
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
    _interrupt_after(monkeypatch, writes, lambda: _apply(root, *command))
    assert transaction.pending(root)
    assert _run(root, *command) == 1
    _apply(root, "recover")
    assert _snapshot(root) == before


def test_old_release_with_roles(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Cross the guide and role layout boundaries in both directions."""
    # Apart from the handoff guide, a v0.2.0 installation has the same files.
    selection = manifest.Selection(catalog.pins["v0.2.0"], ("codex",))
    content = releases.load_release(catalog.pins["v0.3.0"], ("codex",))
    del content[releases.HANDOFF_FILE]
    project.Project(root).plan_init(selection, content).execute()
    handoff = root / manifest.KIT / releases.HANDOFF_FILE
    assert not handoff.exists()
    assert _run(root, "status") == 0
    catalog.published = ("v0.2.0", "v0.3.0")
    _apply(root, "upgrade")
    assert _hosts_on_disk(root) == ("codex",)
    assert handoff.is_file()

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
    assert not handoff.exists()


@pytest.mark.parametrize(
    "version, message",
    [
        ("v0.5.0", "[roles.artifact-writer]: unknown tier"),
        ("v0.6.0", "role.tmpl: undefined variable 'tools'"),
    ],
)
@pytest.mark.parametrize("host", ["codex", "claude"])
@pytest.mark.parametrize("command", ["init", "use", "upgrade"])
def test_invalid_role_source_changes_nothing(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    version: str,
    message: str,
    host: str,
    command: str,
) -> None:
    """A role fault in a release is reported before any write."""
    if command != "init":
        _apply(root, "init", "--version", "v0.3.0", "--host", host)
    before = _snapshot(root)
    catalog.published = ("v0.3.0", version)
    args = (version,) if command == "use" else ()
    capsys.readouterr()
    assert _run(root, command, *args, "--host", host, "--apply") == 1
    error = capsys.readouterr().err
    assert error.startswith("Error: ")
    assert message in error
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "host, path, content",
    [
        ("codex", ".codex/agents/local.toml", 'name = "planner"'),
        ("codex", ".codex/agents/a/b/local.toml", "name = 'planner'"),
        ("codex", _CODEX_PLANNER, 'name = "planner"'),
        ("codex", ".codex/config.toml", "[agents.planner]"),
        ("claude", ".claude/agents/local.md", "---\nname: planner\n---\n"),
        ("claude", ".claude/agents/a/b/x.md", "---\nname: 'planner'\n---\n"),
        ("claude", ".claude/agents/x.md", '---\nname: "planner" # x\n---\n'),
        ("claude", ".claude/agents/x.md", "---\r\nname: planner\r\n---\r\n"),
        ("claude", _CLAUDE_PLANNER, "---\nname: planner\n---\n"),
    ],
)
@pytest.mark.parametrize("command", ["init", "use"])
def test_competing_role_blocks(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
    host: str,
    path: str,
    content: str,
) -> None:
    """Another definition of a kit role blocks only its own host."""
    other = "claude" if host == "codex" else "codex"
    if command == "use":
        _apply(root, "init", "--host", other)
    _write(root, path, content.encode())
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, command, "--host", "codex", "claude", "--apply") == 1
    assert capsys.readouterr().err == (
        f'Error: {path} already defines the role "planner". '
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


@pytest.mark.parametrize(
    "host, path, content, message",
    [
        (
            "codex",
            ".codex/agents/x.toml",
            b"name =",
            "or choose hosts without codex.",
        ),
        ("codex", ".codex/agents/x.toml", b"\xff", "Could not read the role"),
        ("codex", ".codex/config.toml", b"[", "or choose hosts without codex."),
        (
            "codex",
            _CODEX_PLANNER,
            b'name = "x"',
            "Move or remove it, then retry.",
        ),
        ("claude", _CLAUDE_PLANNER, b"Notes", "Move or remove it, then retry."),
    ],
)
def test_unusable_file_blocks(
    root: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    host: str,
    path: str,
    content: bytes,
    message: str,
) -> None:
    """Unreadable TOML and occupied destinations block with the file named."""
    _write(root, path, content)
    before = _snapshot(root)
    assert _run(root, "init", "--host", host, "--apply") == 1
    error = capsys.readouterr().err
    assert message in error
    assert path in error
    assert _snapshot(root) == before


@pytest.mark.parametrize("host", ["codex", "claude"])
@pytest.mark.parametrize("linked", ["agents", "agents/team", "agents/role"])
def test_links_block(
    root: pathlib.Path,
    catalog: Catalog,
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


def _import_note(name: str) -> str:
    return (
        "Note: Claude Code may not load AGENTS.md because this project has "
        f"{name}. Add this line to CLAUDE.md in the project root "
        "(create it if needed): @AGENTS.md"
    )


def test_import_note_for_each_command(
    root: pathlib.Path, catalog: Catalog, capsys: pytest.CaptureFixture[str]
) -> None:
    """Previews and changes print the note only when Claude is selected."""
    for command, *options in (
        ("init", "--version", "v0.3.0", "--host", "claude"),
        ("use", "--templates", "--host", "codex", "claude"),
        ("upgrade",),
        ("rollback",),
    ):
        before = _snapshot(root)
        assert _run(root, command, *options) == 0
        assert _import_notes(capsys) == [_import_note("CLAUDE.md")]
        assert _snapshot(root) == before
        _apply(root, command, *options)
        assert _import_notes(capsys) == [_import_note("CLAUDE.md")]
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


def test_old_manifest_component_order(
    root: pathlib.Path, catalog: Catalog
) -> None:
    """A stored v0.2.0 component list still parses."""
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
    assert "Follow AGENTS.md, docs/workflow/planning.md" in planner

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
    _git(checkout, "commit", "-m", "old layout")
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
        # Safe, but its host is not selected. A journal can span both hosts.
        ".claude/agents/local.md",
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

    if path == ".claude/agents/local.md":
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


@pytest.mark.parametrize(
    "before, after, current, expected",
    [
        (None, b"new", b"new", "Remove: .claude/agents/local.md"),
        (b"old", b"new", b"new", "Update: .claude/agents/local.md"),
        (b"old", None, None, "Add: .claude/agents/local.md"),
        (b"old", b"new", b"old", "Finish transaction cleanup."),
        (None, b"new", None, "Finish transaction cleanup."),
    ],
    ids=["remove", "update", "add", "already-restored", "not-yet-added"],
)
def test_recovery_preview_shows_actions(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    before: bytes | None,
    after: bytes | None,
    current: bytes | None,
    expected: str,
) -> None:
    """The preview names what recovery does to a file, then recovery does it."""
    path = ".claude/agents/local.md"
    states = [
        None if data is None else transaction.FileState(data)
        for data in (before, after)
    ]
    if current is not None:
        _write(root, path, current)
        (root / path).chmod(transaction.FileState(current).mode)
    change = transaction.Change(path, *states)
    _write(root, transaction._RECORD, transaction._encode_journal([change], []))
    pending = _snapshot(root)

    assert _run(root, "recover") == 0
    assert capsys.readouterr().out.splitlines()[:-1] == [expected]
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
    checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch, existing: bool
) -> None:
    """Recovery restores a checkout and creates no kit directory."""
    if existing:
        _apply(checkout, "roles")
        source = checkout / _ROLES_TOML
        source.write_text(source.read_text().replace("Follow ", "Read "))
    before = _snapshot(checkout)
    _interrupt_after(monkeypatch, 4, lambda: _apply(checkout, "roles"))
    assert transaction.pending(checkout)
    assert _run(checkout, "roles") == 1
    _apply(checkout, "recover")
    assert _snapshot(checkout) == before

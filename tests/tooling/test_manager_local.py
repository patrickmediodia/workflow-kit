"""Exercise the local setting, which keeps the host folders out of Git."""

from collections.abc import Callable, Mapping
import dataclasses
import functools
import json
import pathlib
import re
import shutil
import subprocess

import pytest

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import skills
from workflow_kit.manager import transaction

_SOURCE = pathlib.Path(__file__).resolve().parents[2]
_BOTH = ("--host", "codex", "claude")
_LOCAL = (*_BOTH, "--local")
_BLOCK = (
    b"# workflow-kit:start\n/.claude/\n/.codex/\n/.agents/\n"
    b"# workflow-kit:end\n"
)
_SKILL_FILES = tuple(
    sorted(
        path.relative_to(_SOURCE).as_posix()
        for path in (_SOURCE / "skills").rglob("*")
        if path.is_file()
    )
)
_ADDED = "skills/new-skill"
_CHANGED = "skills/pause-work/SKILL.md"
_DROPPED = "review-overview"
_ARTIFACT = "skills/review-artifact/SKILL.md"
_METADATA = "skills/review-artifact/agents/openai.yaml"
_WRITING = "skills/write-docs-and-issues"
_WRITING_FILES = (f"{_WRITING}/SKILL.md", f"{_WRITING}/agents/openai.yaml")
_TEAM = ".claude/skills/team/SKILL.md"
_PAUSE = ".claude/skills/pause-work/SKILL.md"
# Each later version is v0.5.0 with one file that must be refused.
_REFUSED = {
    "script": ("skills/pause-work/scripts/run.sh", b"echo\n"),
    "plugin": ("skills/pause-work/.claude-plugin/plugin.json", b"{}\n"),
    "stray": ("skills/README.md", b"Skills\n"),
    "tools": (_ARTIFACT, b"allowed-tools: Bash\n"),
    "dependency": (_METADATA, b"dependencies:\n  tools: []\n"),
}


def _git(directory: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(
        [
            "git",
            *("-c", "user.name=Fixture", "-c", "user.email=f@example.invalid"),
            *("-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"),
            *("-c", "core.excludesFile=", "-c", "core.autocrlf=false"),
            *args,
        ],
        cwd=directory,
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def _write(root: pathlib.Path, path: str, data: bytes) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _kit(path: str) -> bytes:
    return (_SOURCE / path).read_bytes()


@dataclasses.dataclass
class Catalog:
    """Local fixture releases.

    v0.5.0 has the kit's skills. v0.6.0 adds new-skill, changes pause-work and
    drops review-overview. v0.7.0 has no skills, and each v1.0.x has one of
    the refused files. v0.4.0 and v0.8.0 are v0.5.0 without the session start
    step.
    """

    remote: pathlib.Path
    pins: dict[str, releases.ReleasePin]
    published: tuple[str, ...] = ("v0.5.0",)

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


def _change_skills(root: pathlib.Path) -> None:
    """Add one skill to the fixture source, change one and drop one."""
    for file in ("SKILL.md", "agents/openai.yaml"):
        data = _kit(f"skills/pause-work/{file}")
        _write(
            root,
            f"{_ADDED}/{file}",
            data.replace(b"name: pause-work", b"name: new-skill"),
        )
    _write(root, _CHANGED, _kit(_CHANGED) + b"Changed.\n")
    shutil.rmtree(root / "skills" / _DROPPED)


def _refused_content(path: str, extra: bytes) -> bytes:
    """Build a refused file, keeping the kit's content around the addition.

    Returns:
        The file's bytes.
    """
    if path == _METADATA:
        return _kit(path) + extra
    if path == _ARTIFACT:
        return _kit(path).replace(b"---\n", b"---\n" + extra, 1)
    return extra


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
        *roles.sources(roles.HOSTS),
        *roles.rules(roles.HOSTS),
        *_SKILL_FILES,
        "adapters/github-reads.toml",
        "adapters/claude/github_reads.py",
        "adapters/claude/github_reads.json",
    ):
        _write(root, path, _kit(path))
    entry = _kit("AGENTS.md")
    without_step = re.sub(
        rb"## Start of a session\n.*?(?=\n## )", b"", entry, flags=re.DOTALL
    )
    assert without_step != entry
    _write(root, "AGENTS.md", without_step)
    release("v0.4.0")
    _write(root, "AGENTS.md", entry)
    release("v0.5.0")
    _change_skills(root)
    release("v0.6.0")
    shutil.rmtree(root / "skills")
    release("v0.7.0")
    _git(root, "checkout", "v0.5.0", "--", "skills")
    _write(root, "AGENTS.md", without_step)
    release("v0.8.0")
    _write(root, "AGENTS.md", entry)
    shutil.rmtree(root / "skills")
    for index, (path, extra) in enumerate(_REFUSED.values()):
        _git(root, "checkout", "v0.5.0", "--", "skills")
        _write(root, path, _refused_content(path, extra))
        release(f"v1.0.{index}")
        shutil.rmtree(root / "skills")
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


def _run(root: pathlib.Path, command: str, *args: str) -> int:
    return cli.main([command, "--project", str(root), *args, "--apply"])


def _apply(root: pathlib.Path, command: str, *args: str) -> None:
    assert _run(root, command, *args) == 0


def _status(root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> str:
    capsys.readouterr()
    assert cli.main(["status", "--project", str(root)]) == 0
    return capsys.readouterr().out


def _snapshot(root: pathlib.Path) -> dict[str, bytes]:
    """Record every file, link and directory, outside Git's own folder.

    Returns:
        File contents or link targets by project path.
    """
    entries = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if ".git" in name.split("/"):
            continue
        data = b""
        if path.is_symlink():
            data = bytes(path.readlink())
        elif path.is_file():
            data = path.read_bytes()
        entries[name] = data
    return entries


def _fetched(root: pathlib.Path) -> set[str]:
    """List the roles and skill files on disk.

    Returns:
        Project paths.
    """
    paths = tuple(_snapshot(root))
    found = (
        *roles.files(roles.HOSTS, paths),
        *skills.files(roles.HOSTS, paths),
    )
    return {path for path in found if (root / path).is_file()}


def _changes(root: pathlib.Path) -> set[str]:
    """List what Git shows as changed below the project.

    Returns:
        Paths relative to the project.
    """
    listed = _git(
        root, "status", "--porcelain", "--untracked-files=all", "--", "."
    )
    prefix = _git(root, "rev-parse", "--show-prefix")
    return {
        line.split()[-1].removeprefix(prefix) for line in listed.split("\n")
    }


def _expected(
    names: tuple[str, ...] = (), added: tuple[str, ...] = ()
) -> set[str]:
    """List the installed skill files of both hosts.

    Returns:
        Project paths of the kit's skills, without the dropped names.
    """
    sources = [
        x for x in (*_SKILL_FILES, *added) if x.split("/")[1] not in names
    ]
    return set(skills.destinations(roles.HOSTS, sources))


@pytest.fixture(params=["root", "subfolder"])
def owner(
    tmp_path: pathlib.Path, catalog: Catalog, request: pytest.FixtureRequest
) -> pathlib.Path:
    """Commit a project that installed v0.5.0 with --local.

    Returns:
        The project root, which has its roles and skills on disk.
    """
    repo = tmp_path / "owner"
    root = repo / "sub" if request.param == "subfolder" else repo
    _write(root, ".claude/settings.json", b"{}\n")
    _write(root, _TEAM, b"team\n")
    _write(root, ".gitignore", b"*.log")
    _git(repo, "init")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", "project")
    _apply(root, "init", "--version", "v0.5.0", *_LOCAL)
    assert all(
        x in (".gitignore", "AGENTS.md") or x.startswith(".workflow-kit/")
        for x in _changes(root)
    )
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", "install")
    return root


def _clone(owner: pathlib.Path, target: pathlib.Path) -> pathlib.Path:
    repo = pathlib.Path(_git(owner, "rev-parse", "--show-toplevel"))
    _git(repo, "clone", str(repo), str(target))
    return target / owner.relative_to(repo)


@pytest.fixture
def clone(owner: pathlib.Path, tmp_path: pathlib.Path) -> pathlib.Path:
    """Clone the project as a teammate, without any role or kit skill.

    Returns:
        The clone's project root.
    """
    return _clone(owner, tmp_path / "clone")


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(
        pin: releases.ReleasePin, components: tuple[str, ...]
    ) -> dict[str, bytes]:
        """Simulate a failed fetch.

        Raises:
            releases.ReleaseError: Always.
        """
        raise releases.ReleaseError("Git fetch failed (exit status 128).")

    monkeypatch.setattr(releases, "load_release", fail)


def test_install_ignores_roles_and_skills(owner: pathlib.Path) -> None:
    """Git tracks none of them, and other lines and files stay."""
    assert (owner / ".gitignore").read_bytes() == b"*.log\n" + _BLOCK
    assert _expected() < _fetched(owner)
    for path in _fetched(owner) - {_TEAM}:
        assert _git(owner, "check-ignore", "--no-index", path) == path
    tracked = _git(owner, "ls-files", "--", ".").split("\n")
    assert _TEAM in tracked and ".claude/settings.json" in tracked
    assert not [x for x in tracked if x.startswith((".codex/", ".agents/"))]
    assert not (owner / ".claude/rules/workflow-kit.md").exists()
    installed = manifest.parse((owner / manifest.MANIFEST).read_bytes())
    assert installed.selection.components == ("local", "codex", "claude")
    for path in _fetched(owner) - {_TEAM}:
        digest = manifest.digest((owner / path).read_bytes())
        assert installed.checksums[path] == digest


@pytest.mark.parametrize("host", [".agents", ".claude"])
def test_prepare_release_install(owner: pathlib.Path, host: str) -> None:
    """Local setup preserves the release procedure and invocation policy."""
    for file in ("SKILL.md", "agents/openai.yaml"):
        path = f"skills/prepare-release/{file}"
        assert (owner / host / path).read_bytes() == _kit(path)


def test_installed_skills_name_installed_guides(owner: pathlib.Path) -> None:
    """Guide paths lead to the kit's folder, and other guides to the web."""
    pin = json.loads((owner / manifest.MANIFEST).read_bytes())["commit"]
    routes = set()
    for path in _expected():
        text = (owner / path).read_text()
        routes.update(
            re.findall(r"(?<![\w./-])[\w./-]*workflow/[\w/-]+\.md", text)
        )
        assert not re.search(r"(?<![\w./-])docs/setup/", text), path
    assert routes
    assert all((owner / route).is_file() for route in routes)
    drive = (owner / ".claude/skills/drive-to-completion/SKILL.md").read_text()
    assert f"/blob/{pin}/docs/setup/github-settings.md`" in drive


@pytest.mark.parametrize("kind", ["clone", "worktree"])
def test_roles_fetch_what_is_missing(
    owner: pathlib.Path,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    """A copy gets the same files, and then needs no network."""
    if kind == "clone":
        root = _clone(owner, tmp_path / "copy")
    else:
        _git(owner, "worktree", "add", str(tmp_path / "copy"))
        repo = pathlib.Path(_git(owner, "rev-parse", "--show-toplevel"))
        root = tmp_path / "copy" / owner.relative_to(repo)
    assert _fetched(root) == {_TEAM}
    output = _status(root, capsys)
    assert "Local: yes" in output
    assert f"Not created: {_PAUSE}" in output
    assert "refresh worker roles and skills, run:" in output

    _apply(root, "roles")

    assert _snapshot(root) == _snapshot(owner)
    assert not _git(root, "status", "--porcelain")
    _offline(monkeypatch)
    before = {x: x.stat().st_mtime_ns for x in root.rglob("*") if x.is_file()}
    capsys.readouterr()
    _apply(root, "roles")
    assert capsys.readouterr().out == "No changes.\nComplete.\n"
    after = {x: x.stat().st_mtime_ns for x in root.rglob("*") if x.is_file()}
    assert after == before


@pytest.mark.parametrize("fault", ["fetch", "tag", "checksum"])
def test_unverified_skills_are_not_written(
    clone: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fault: str,
) -> None:
    """Nothing is written unless everything matches the manifest."""
    metadata = clone / manifest.MANIFEST
    data = json.loads(metadata.read_bytes())
    message = "Could not get the worker roles and skills from GitHub"
    if fault == "fetch":
        _offline(monkeypatch)
    elif fault == "tag":
        data["commit"] = "a" * 40
    else:
        data["checksums"][_PAUSE] = "0" * 64
        message = "The worker roles and skills in v0.5.0 do not match"
    metadata.write_text(json.dumps(data))
    before = _snapshot(clone)
    assert _run(clone, "roles") == 1
    assert message in capsys.readouterr().err
    assert _snapshot(clone) == before


@pytest.mark.parametrize("command", ["roles", "use"])
def test_clone_follows_changed_skills(
    owner: pathlib.Path,
    clone: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """Added, changed and dropped skills follow the release."""
    _apply(clone, "roles")
    catalog.published = ("v0.5.0", "v0.6.0")
    added = tuple(f"{_ADDED}/{x}" for x in ("SKILL.md", "agents/openai.yaml"))
    _apply(owner, "upgrade")
    _git(owner, "add", "--all")
    _git(owner, "commit", "-m", "v0.6.0")
    assert _fetched(owner) >= _expected((_DROPPED,), added)
    assert not (owner / ".claude/skills" / _DROPPED).exists()
    _git(clone, "pull", "--ff-only")
    output = _status(clone, capsys)
    assert f"Outdated: {_PAUSE}" in output
    assert f"Outdated: .agents/skills/{_DROPPED}/SKILL.md" in output
    assert "Not created: .claude/skills/new-skill/SKILL.md" in output

    _apply(clone, command)

    assert _snapshot(clone) == _snapshot(owner)
    assert (clone / _PAUSE).read_text().endswith("Changed.\n")
    assert (clone / _TEAM).read_bytes() == b"team\n"
    assert not _git(clone, "status", "--porcelain")


def test_release_without_skills_installs_none(
    owner: pathlib.Path, catalog: Catalog
) -> None:
    """The kit's skills and their ignore files leave with the release."""
    catalog.published = ("v0.5.0", "v0.7.0")
    _apply(owner, "upgrade")
    assert _fetched(owner) & _expected() == set()
    assert not (owner / ".claude/skills/.gitignore").exists()
    assert not (owner / ".agents/skills/.gitignore").exists()
    assert (owner / _TEAM).exists()
    _apply(owner, "rollback")
    assert _fetched(owner) >= _expected()


@pytest.mark.parametrize("index", range(len(_REFUSED)), ids=_REFUSED)
def test_release_with_unknown_skill_content(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    index: int,
) -> None:
    """A skill cannot bring other files or settings."""
    version = f"v1.0.{index}"
    catalog.published = (version,)
    root = tmp_path / "project"
    root.mkdir()
    assert _run(root, "init", *_LOCAL) == 1
    assert "Update workflow-kit" in capsys.readouterr().err
    assert not _snapshot(root)


@pytest.mark.parametrize(
    "path",
    [
        ".claude/skills/pause-work/.claude-plugin/plugin.json",
        ".claude/skills/pause-work/scripts/run.sh",
        ".claude/skills/../settings.json",
        ".claude/settings.json",
    ],
)
def test_manifest_naming_other_files(
    clone: pathlib.Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """The committed manifest cannot make a clone write other files."""
    metadata = clone / manifest.MANIFEST
    data = json.loads(metadata.read_bytes())
    data["checksums"][path] = "0" * 64
    metadata.write_text(json.dumps(data))
    before = _snapshot(clone)
    assert _run(clone, "roles") == 1
    assert "Manifest ownership" in capsys.readouterr().err
    assert _snapshot(clone) == before


@pytest.mark.parametrize(
    "path", ["team/SKILL.md/../../x", "pause-work/scripts/run.sh", "../x"]
)
def test_ignore_file_naming_other_files(
    clone: pathlib.Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """A checksum file that names another path is refused."""
    _write(clone, f".claude/skills/{path.split('/')[0]}.txt", b"")
    folder = skills.folder("claude")
    data = folder.render({}) + f"# sha256 {'0' * 64}\n/{path}\n".encode()
    _write(clone, folder.path, data)
    before = _snapshot(clone)
    assert _run(clone, "roles") == 1
    assert folder.path in capsys.readouterr().err
    assert _snapshot(clone) == before


def _edit(root: pathlib.Path) -> str:
    _write(root, _PAUSE, b"mine\n")
    return f"Edited: {_PAUSE}. To keep your changes, move them to a skill"


def _foreign(root: pathlib.Path) -> str:
    _write(root, ".agents/skills/.gitignore", b"*\n")
    return ".agents/skills/.gitignore was not created by workflow-kit"


def _link_folder(root: pathlib.Path) -> str:
    target = root.parent / "elsewhere"
    target.mkdir()
    (root / ".agents").mkdir()
    (root / ".agents/skills").symlink_to(target)
    return ".agents/skills is a symbolic link, so the skills behind it"


def _link_skill(root: pathlib.Path) -> str:
    target = root.parent / "elsewhere"
    target.mkdir()
    (root / ".claude/skills/pause-work").symlink_to(target)
    return ".claude/skills/pause-work"


_CONFLICTS = (_edit, _foreign, _link_folder, _link_skill)


@pytest.mark.parametrize("conflict", _CONFLICTS)
def test_conflicting_skill_stops_fetch(
    clone: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    conflict: Callable[[pathlib.Path], str],
) -> None:
    """The message names the file, and nothing is written."""
    message = conflict(clone)
    before = _snapshot(clone)
    assert _run(clone, "roles") == 1
    assert message in capsys.readouterr().err
    assert _snapshot(clone) == before


def test_clone_accepts_identical_copy(
    owner: pathlib.Path, clone: pathlib.Path
) -> None:
    """A copy that matches the manifest is taken over."""
    _write(clone, _PAUSE, (owner / _PAUSE).read_bytes())
    _apply(clone, "roles")
    assert _snapshot(clone) == _snapshot(owner)


@pytest.mark.parametrize("command", ["init", "use"])
def test_install_keeps_existing_copy(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """Even an identical copy must be moved first."""
    root = tmp_path / "project"
    _write(root, _PAUSE, _kit(_CHANGED).replace(b"`workflow/", b"`x/"))
    if command == "use":
        _apply(root, "init", *_BOTH)
    before = _snapshot(root)
    args: tuple[str, ...] = ("--local",) if command == "use" else _LOCAL
    assert _run(root, command, *args) == 1
    assert f"Existing unmanaged file: {_PAUSE}" in capsys.readouterr().err
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "original",
    [None, b"", b"*.log\n", b"*.log", b"a\r\nb\r\n", b"a\n\n!keep\n"],
)
def test_switching_keeps_other_ignore_lines(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    original: bytes | None,
) -> None:
    """Only the kit's block comes and goes."""
    root = tmp_path / "project"
    root.mkdir()
    if original is not None:
        (root / ".gitignore").write_bytes(original)
    _apply(root, "init", *_BOTH)
    assert not (root / ".claude/skills").exists()
    _apply(root, "use", "--local")
    newline = b"\r\n" if original and b"\r\n" in original else b"\n"
    block = _BLOCK.replace(b"\n", newline)
    kept = original or b""
    if kept and not kept.endswith(b"\n"):
        kept += newline
    assert (root / ".gitignore").read_bytes() == kept + block
    assert _fetched(root) >= _expected()
    assert not (root / ".claude/rules/workflow-kit.md").exists()
    after = b"later\n"
    with (root / ".gitignore").open("ab") as stream:
        stream.write(after)

    _apply(root, "use", "--no-local")

    assert (root / ".gitignore").read_bytes() == kept + after
    assert not _fetched(root) & _expected()
    assert (root / ".claude/rules/workflow-kit.md").is_file()


def test_rollback_and_uninstall_leave_matching_ignore_lines(
    tmp_path: pathlib.Path, catalog: Catalog
) -> None:
    """The block follows the selection, and a file of its own is removed."""
    root = tmp_path / "project"
    root.mkdir()
    _apply(root, "init", *_BOTH)
    _apply(root, "use", "--local")
    _apply(root, "rollback")
    assert not (root / ".gitignore").exists()
    _apply(root, "rollback")
    assert (root / ".gitignore").read_bytes() == _BLOCK
    _apply(root, "uninstall")
    assert not (root / ".gitignore").exists()
    assert not _fetched(root)


@pytest.mark.parametrize("command", ["upgrade", "rollback", "uninstall"])
def test_change_without_fetched_files(
    owner: pathlib.Path, clone: pathlib.Path, catalog: Catalog, command: str
) -> None:
    """A clone needs no roles or skills to move on, go back or leave."""
    catalog.published = ("v0.5.0", "v0.6.0")
    if command == "rollback":
        _apply(owner, "upgrade")
        _git(owner, "add", "--all")
        _git(owner, "commit", "-m", "v0.6.0")
        _git(clone, "pull", "--ff-only")
    _apply(clone, command)
    assert (_TEAM in _fetched(clone)) is True
    assert bool(_fetched(clone) - {_TEAM}) == (command != "uninstall")


def test_eject_keeps_skills_visible(
    clone: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Eject needs every file, and Git then shows them."""
    assert _run(clone, "eject") == 1
    assert "Run workflow-kit roles --apply" in capsys.readouterr().err
    _apply(clone, "roles")
    fetched = _fetched(clone)
    _apply(clone, "eject")
    assert _fetched(clone) == fetched
    assert (clone / ".gitignore").read_bytes() == b"*.log\n"
    assert fetched - {_TEAM} <= _changes(clone)


@pytest.mark.parametrize(
    "command",
    [("use", "--no-local"), ("uninstall",), ("use", "--host", "claude")],
)
def test_edited_ignore_lines_stop_changes(
    owner: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """The kit does not guess which lines are its own."""
    path = owner / ".gitignore"
    path.write_bytes(path.read_bytes().replace(b"/.codex/\n", b""))
    before = _snapshot(owner)
    assert _run(owner, *command) == 1
    assert "has edited workflow-kit lines" in capsys.readouterr().err
    assert _snapshot(owner) == before
    assert "has edited workflow-kit lines" in _status(owner, capsys)


@pytest.mark.parametrize(
    "old, new",
    [
        (b"# workflow-kit:end\n", b""),
        (b"# workflow-kit:start\n", b""),
        (b"# workflow-kit:", b"#workflow-kit:"),
        (b"# workflow-kit:", b"workflow-kit:"),
        (b":start\n", b":start (kept)\n"),
        (b"# workflow-kit:", b"# workflow-kit: "),
    ],
)
def test_damaged_marker_lines_stop_changes(
    owner: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    old: bytes,
    new: bytes,
) -> None:
    """A changed or partial block is never removed or added to."""
    path = owner / ".gitignore"
    path.write_bytes(path.read_bytes().replace(old, new))
    before = _snapshot(owner)
    assert _run(owner, "use", "--no-local") == 1
    assert "has edited workflow-kit lines" in capsys.readouterr().err
    assert _snapshot(owner) == before


def test_comment_naming_the_kit_is_not_a_marker(owner: pathlib.Path) -> None:
    """Only the marker lines belong to the kit."""
    path = owner / ".gitignore"
    comment = b"# workflow-kit: our notes, see workflow-kit:start\n"
    path.write_bytes(comment + path.read_bytes())
    _apply(owner, "use", "--no-local")
    assert path.read_bytes() == comment + b"*.log\n"


@pytest.mark.parametrize(
    "option, hint",
    [
        ("--local-roles", "use --no-local --local-roles."),
        ("--no-local-roles", "To commit the roles, use --no-local."),
    ],
)
def test_local_roles_option_is_explained(
    owner: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    option: str,
    hint: str,
) -> None:
    """An option that the local setting overrides says so."""
    capsys.readouterr()
    _apply(owner, "use", option)
    out = capsys.readouterr().out
    assert f"Note: {option} has no effect" in out
    assert hint in out


def test_missing_ignore_lines_are_added_again(
    owner: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Status reports them, roles leaves them and use adds them."""
    (owner / ".gitignore").write_bytes(b"*.log\n")
    assert "Missing: the .gitignore lines" in _status(owner, capsys)
    _apply(owner, "roles")
    assert (owner / ".gitignore").read_bytes() == b"*.log\n"
    _apply(owner, "use")
    assert (owner / ".gitignore").read_bytes() == b"*.log\n" + _BLOCK


def _refused_without_step(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    version: str,
    command: tuple[str, ...],
) -> None:
    """Expect a command to stop at a stepless release, changing nothing."""
    before = _snapshot(root)
    capsys.readouterr()
    assert _run(root, *command) == 1
    error = capsys.readouterr().err
    assert f"{version} has no session start step" in error
    assert f"use '{version}' --no-local" in error
    assert _snapshot(root) == before


@dataclasses.dataclass
class _Refusal:
    """A stepless release, what is installed and the command that stops."""

    version: str
    installed: tuple[str, ...] | None
    command: tuple[str, ...]


@pytest.mark.parametrize(
    "case",
    [
        _Refusal("v0.4.0", None, ("init", "--version", "v0.4.0", *_LOCAL)),
        _Refusal("v0.4.0", ("v0.5.0", *_LOCAL), ("use", "v0.4.0")),
        _Refusal("v0.4.0", ("v0.4.0", *_BOTH), ("use", "--local")),
        _Refusal("v0.8.0", ("v0.5.0", *_LOCAL), ("upgrade",)),
        _Refusal("v0.8.0", ("v0.5.0", *_BOTH), ("upgrade", "--local")),
    ],
    ids=["init", "use-release", "use-local", "upgrade", "upgrade-local"],
)
def test_release_without_start_step_is_refused(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    case: _Refusal,
) -> None:
    """Nothing would fetch the files of such a --local project."""
    catalog.published = ("v0.4.0", "v0.5.0", "v0.8.0")
    root = tmp_path / "project"
    root.mkdir()
    if case.installed is not None:
        _apply(root, "init", "--version", *case.installed)

    _refused_without_step(root, capsys, case.version, case.command)


def _install_without_step(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Install a --local project that the commands would now refuse."""
    with monkeypatch.context() as patch:
        patch.setattr(releases, "require_session_start", lambda *_: None)
        _apply(root, "init", "--version", "v0.4.0", *_LOCAL)


@pytest.mark.parametrize("command", [("use", "v0.5.0"), ("uninstall",)])
def test_project_without_start_step_can_leave(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """Status, roles, a good release and uninstall still work."""
    catalog.published = ("v0.4.0", "v0.5.0")
    root = tmp_path / "project"
    root.mkdir()
    _install_without_step(root, monkeypatch)
    assert "Installed: v0.4.0" in _status(root, capsys)
    _apply(root, "roles")

    _apply(root, *command)

    assert bool(_fetched(root)) == (command != ("uninstall",))


def test_rollback_to_release_without_start_step_is_refused(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Going back stops too, and use can go there without --local."""
    catalog.published = ("v0.4.0", "v0.5.0")
    root = tmp_path / "project"
    root.mkdir()
    _install_without_step(root, monkeypatch)
    _apply(root, "use", "v0.5.0")

    _refused_without_step(root, capsys, "v0.4.0", ("rollback",))

    _apply(root, "use", "v0.4.0", "--no-local")


@pytest.mark.parametrize("existing", [False, True])
def test_github_reads_are_refused(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    existing: bool,
) -> None:
    """No clone fetches its own permissions."""
    root = tmp_path / "project"
    root.mkdir()
    if existing:
        _apply(root, "init", *_BOTH, "--github-reads")
        command: tuple[str, ...] = ("use", "--local")
    else:
        command = ("init", *_LOCAL, "--github-reads")
    before = _snapshot(root)
    assert _run(root, *command) == 1
    error = capsys.readouterr().err
    assert "--local cannot be used with GitHub reads" in error
    assert "--no-local to use GitHub reads" in error
    assert _snapshot(root) == before


def test_manifest_with_local_reads_is_refused() -> None:
    """A committed manifest cannot combine them either."""
    pin = releases.ReleasePin("v0.5.0", "a" * 40)
    with pytest.raises(manifest.ProjectError, match="cannot be used"):
        manifest.Selection(pin, ("local", "github-reads", "claude"))


@pytest.mark.parametrize("back", ["--local-roles", "--no-local"])
def test_local_replaces_local_roles(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    back: str,
) -> None:
    """One setting is recorded, and leaving it commits the roles."""
    root = tmp_path / "project"
    root.mkdir()
    _apply(root, "init", *_BOTH, "--local-roles", "--local")

    def components() -> tuple[str, ...]:
        data = (root / manifest.MANIFEST).read_bytes()
        return manifest.parse(data).selection.components

    assert components() == ("local", "codex", "claude")
    extra = () if back == "--no-local" else (back,)
    _apply(root, "use", "--no-local", *extra)
    assert ("local-roles" in components()) == (back == "--local-roles")
    assert (root / ".claude/agents/.gitignore").exists() == (
        back == "--local-roles"
    )
    assert not (root / ".claude/skills").is_dir() or not list(
        (root / ".claude/skills").iterdir()
    )


@pytest.mark.parametrize("command", [("use", "--local"), ("uninstall",)])
def test_interrupted_switch_recovers(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    monkeypatch: pytest.MonkeyPatch,
    command: tuple[str, ...],
) -> None:
    """Recovery restores .gitignore, roles and skills together."""
    root = tmp_path / "project"
    _write(root, ".gitignore", b"*.log\n")
    _apply(root, "init", *(_LOCAL if command == ("uninstall",) else _BOTH))
    before = _snapshot(root)
    write = transaction._write
    count = 0

    def interrupt(target: pathlib.Path, change: transaction.Change) -> None:
        nonlocal count
        count += 1
        if count == 8:
            raise SystemExit(1)
        write(target, change)

    with monkeypatch.context() as patch:
        patch.setattr(transaction, "_write", interrupt)
        with pytest.raises(SystemExit):
            _run(root, *command)
    assert _snapshot(root) != before
    assert _run(root, "recover") == 0
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "files, noted",
    [
        ({}, False),
        ({"CLAUDE.md": b"Mine\n"}, True),
        ({"CLAUDE.md": b"@AGENTS.md\n"}, False),
    ],
)
def test_claude_import_note(
    tmp_path: pathlib.Path,
    catalog: Catalog,
    capsys: pytest.CaptureFixture[str],
    files: Mapping[str, bytes],
    noted: bool,
) -> None:
    """The preview and status say which line Claude Code needs."""
    root = tmp_path / "project"
    root.mkdir()
    for path, data in files.items():
        _write(root, path, data)
    assert cli.main(["init", "--project", str(root), *_LOCAL]) == 0
    assert ("@AGENTS.md" in capsys.readouterr().out) == noted
    _apply(root, "init", *_LOCAL)
    assert ("@AGENTS.md" in _status(root, capsys)) == noted


def test_kit_skills_are_accepted() -> None:
    """The manager can install every skill the kit ships, for every host."""
    assert skills.sources(_SKILL_FILES) == _SKILL_FILES
    skills.check({path: _kit(path) for path in _SKILL_FILES})
    assert skills.DIRECTORIES.keys() == roles.HOSTS.keys()


@pytest.mark.parametrize(
    "old, new",
    [
        (b"description: ", b'description: "'),
        (b"description: ", b"description: a: "),
        (b"description: ", b"description: a\xe2\x80\xa8allowed-tools: "),
        (b"invocation: true", b"invocation: false"),
        (b"disable-model-invocation: true\n", b""),
        (b"name: review-artifact", b"name: other"),
        (b"---\n", b""),
    ],
)
def test_refused_skill_settings(old: bytes, new: bytes) -> None:
    """A setting cannot hide another or let a skill start by itself."""
    data = _kit(_ARTIFACT).replace(old, new, 1)
    with pytest.raises(skills.SkillError):
        skills.check({_ARTIFACT: data})


@pytest.mark.parametrize("path", _WRITING_FILES)
def test_only_the_writing_skill_may_self_start(path: str) -> None:
    """The same settings are refused under another name."""
    skills.check({path: _kit(path)})
    renamed = path.replace(_WRITING, "skills/other")
    data = _kit(path).replace(b"write-docs-and-issues", b"other")

    with pytest.raises(skills.SkillError):
        skills.check({renamed: data})


@pytest.mark.parametrize(
    "path, old, new",
    [
        (_WRITING_FILES[1], b"true", b"false"),
        (
            _WRITING_FILES[0],
            b"\n---\n\n",
            b"\ndisable-model-invocation: true\n---\n\n",
        ),
    ],
)
def test_writing_skill_may_be_explicit_only(
    path: str, old: bytes, new: bytes
) -> None:
    """The writing skill may also use the settings of the other skills."""
    data = _kit(path).replace(old, new, 1)
    assert data != _kit(path)
    skills.check({path: data})


@pytest.mark.parametrize(
    "path, old, new",
    [
        (
            _WRITING_FILES[0],
            b"\n---\n\n",
            b"\ndisable-model-invocation: false\n---\n\n",
        ),
        (_WRITING_FILES[0], b"\n---\n\n", b"\nallowed-tools: Bash\n---\n\n"),
        (_WRITING_FILES[0], b"name: write-docs-and-issues", b"name: other"),
        (_WRITING_FILES[1], b"true", b"true\ndependencies:"),
    ],
)
def test_refused_writing_skill_settings(
    path: str, old: bytes, new: bytes
) -> None:
    """Self-starting is the writing skill's only extra allowance."""
    data = _kit(path).replace(old, new, 1)
    assert data != _kit(path)
    with pytest.raises(skills.SkillError):
        skills.check({path: data})


@pytest.mark.parametrize(
    "path",
    [_ARTIFACT, "skills/review-artifact/assets/notes.md"],
)
@pytest.mark.parametrize(
    "command", [b"Diff: !`git diff`\n", b"```!\ngit status\n```\n"]
)
def test_refused_load_commands(path: str, command: bytes) -> None:
    """No installed skill file runs a command while it loads."""
    data = _kit(_ARTIFACT) + command
    with pytest.raises(skills.SkillError, match="while it loads"):
        skills.check({path: data})

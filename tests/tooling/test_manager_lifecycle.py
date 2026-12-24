"""Exercise version transitions, optional integrations and offline exit."""

from collections.abc import Collection
import itertools
import pathlib
import re
import tomllib

import pytest

from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import transaction

_OLD = releases.ReleasePin("v0.1.0", "a" * 40)
_LENSES = releases.ReleasePin("v0.2.0", "b" * 40)
_NEW = releases.ReleasePin("v0.3.0", "d" * 40)
_LAYOUTS = dict(zip((_OLD, _LENSES, _NEW), releases.LAYOUTS, strict=True))
_SOURCE = pathlib.Path(__file__).resolve().parents[2]
# Any shipped role serves, so role changes need no edit here.
_ROLE = next(iter(tomllib.loads((_SOURCE / roles.SOURCE).read_text())["roles"]))
_TRANSITIONS = [
    pytest.param(start, end, id=f"{start.version}-{end.version}")
    for start, end in itertools.permutations(_LAYOUTS, 2)
]
_EVERYTHING = ("--templates", "--github", "--host", "codex", "claude")


def _tree(root: pathlib.Path) -> dict[str, bytes]:
    """Snapshot regular files.

    Returns:
        Project-relative paths and contents.
    """
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _paths(root: pathlib.Path) -> dict[str, bytes | None]:
    """Snapshot files and directories, including empty ones.

    Returns:
        Project-relative paths, with contents for files.
    """
    return {
        path.relative_to(root).as_posix(): (
            path.read_bytes() if path.is_file() else None
        )
        for path in root.rglob("*")
    }


def _release(pin: releases.ReleasePin) -> releases.Release:
    """Represent a published release with its approved SHA.

    Returns:
        Release catalog record for the supplied pin.
    """
    return releases.Release(pin.version, f"Approved-Commit: {pin.commit}")


class Catalog:
    """An injected release catalog with one release for each layout."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Bind discovery and acquisition to deterministic local fixtures."""
        self.available = [_release(pin) for pin in _LAYOUTS]
        self.acquired: list[releases.ReleasePin] = []
        monkeypatch.setattr(releases, "list_releases", self.discover)
        monkeypatch.setattr(releases, "load_release", self.acquire)

    def discover(self) -> tuple[releases.Release, ...]:
        """List the currently published fixture releases.

        Returns:
            The available release records.
        """
        return tuple(self.available)

    def acquire(
        self,
        pin: releases.ReleasePin,
        components: Collection[str] = (),
    ) -> dict[str, bytes]:
        """Read selected source files for a known fixture release.

        Returns:
            Selected release content.

        Raises:
            releases.ReleaseError: A fixture pin does not match.
        """
        if pin not in _LAYOUTS:
            raise releases.ReleaseError("Fixture tag moved.")
        self.acquired.append(pin)
        paths = list(_LAYOUTS[pin])
        if "templates" in components:
            paths.extend(releases.WORKER_TEMPLATES)
        if "github" in components:
            paths.extend(releases.GITHUB_TEMPLATES)
        paths.extend(
            roles.sources([host for host in roles.HOSTS if host in components])
        )
        if pin == _NEW:
            return {path: (_SOURCE / path).read_bytes() for path in paths}
        return {
            path: (
                f"Fixture {pin.version}: {path}\n".encode()
                if path in _LAYOUTS[pin]
                else (_SOURCE / path).read_bytes()
            )
            for path in paths
        }


def _command(
    root: pathlib.Path, command: str, *args: str, apply: bool = True
) -> int:
    """Invoke the real CLI entry with a disposable project path.

    Returns:
        CLI exit code.
    """
    options = [command, "--project", str(root), *args]
    if apply:
        options.append("--apply")
    return cli.main(options)


def _installed(root: pathlib.Path) -> manifest.Manifest:
    """Inspect the current installation.

    Returns:
        The installation manifest.
    """
    installed = project.Project(root).installed_manifest()
    assert installed is not None
    return installed


def test_switch_and_rollback(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Upgrade, change components, downgrade and restore previous selection."""
    Catalog(monkeypatch)
    (tmp_path / manifest.ENTRY).write_bytes(b"Project\r\nRules")
    assert (
        _command(tmp_path, "init", "--version", _OLD.version, "--templates")
        == 0
    )
    installed = _installed(tmp_path)
    old_tree = _tree(tmp_path)
    assert installed.selection.pin == _OLD
    assert installed.selection.components == ("templates",)
    added_sources = (
        *releases.LENS_FILES,
        releases.CLEANUP_FILE,
        releases.HANDOFF_FILE,
    )
    added_paths = {f"{manifest.KIT}/{path}" for path in added_sources}
    assert added_paths.isdisjoint(old_tree)
    assert _command(tmp_path, "upgrade", "--github", apply=False) == 0
    assert _tree(tmp_path) == old_tree
    assert _command(tmp_path, "upgrade", "--github") == 0
    newer = _installed(tmp_path)
    assert newer.selection.pin == _NEW
    assert newer.selection.components == ("templates", "github")
    assert newer.previous == installed.selection
    assert added_paths <= set(_tree(tmp_path))
    for source in added_sources:
        assert (tmp_path / manifest.KIT / source).read_bytes() == (
            _SOURCE / source
        ).read_bytes()

    unchanged = _tree(tmp_path)
    assert _command(tmp_path, "upgrade") == 0
    assert _command(tmp_path, "use", _NEW.version) == 0
    assert _command(tmp_path, "init") == 0
    assert _tree(tmp_path) == unchanged

    assert _command(tmp_path, "rollback") == 0
    restored = _installed(tmp_path)
    assert restored.selection == installed.selection
    assert restored.previous == newer.selection
    assert {
        path: data
        for path, data in _tree(tmp_path).items()
        if path != manifest.MANIFEST
    } == {
        path: data
        for path, data in old_tree.items()
        if path != manifest.MANIFEST
    }
    assert _command(tmp_path, "rollback") == 0
    assert _installed(tmp_path).selection == newer.selection
    assert (
        _command(tmp_path, "use", _OLD.version, "--no-github", "--no-templates")
        == 0
    )
    assert _installed(tmp_path).selection == manifest.Selection(_OLD)
    assert not (tmp_path / ".workflow-kit/templates/dispatch.md").exists()
    assert added_paths.isdisjoint(_tree(tmp_path))
    assert not (tmp_path / manifest.KIT / "docs/workflow/lenses").exists()


def _guides(root: pathlib.Path) -> set[str]:
    """List the installed kit files other than the manifest.

    Returns:
        Source paths of the installed files.
    """
    return {
        path.removeprefix(f"{manifest.KIT}/")
        for path in _tree(root)
        if path.startswith(f"{manifest.KIT}/") and path != manifest.MANIFEST
    }


@pytest.mark.parametrize("start, end", _TRANSITIONS)
def test_layout_transitions(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    start: releases.ReleasePin,
    end: releases.ReleasePin,
) -> None:
    """Switch, report, roll back and remove between any two layouts."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", start.version) == 0
    for command, current in (
        (("use", end.version), end),
        (("rollback",), start),
        (("rollback",), end),
    ):
        assert _command(tmp_path, *command) == 0
        assert _guides(tmp_path) == set(_LAYOUTS[current])
        capsys.readouterr()
        assert cli.main(["status", "--project", str(tmp_path)]) == 0
        output = capsys.readouterr().out
        assert f"Installed: {current.version} " in output
        assert "Managed files and marker match the manifest." in output
    assert _command(tmp_path, "uninstall") == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("start, end", _TRANSITIONS)
def test_interrupted_transition_recovers(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    start: releases.ReleasePin,
    end: releases.ReleasePin,
) -> None:
    """Undo a layout change stopped after any of its file writes."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", start.version) == 0
    before = _paths(tmp_path)
    original = transaction._write
    # Every kit file changes, and the manifest is written last.
    total = len({*_LAYOUTS[start], *_LAYOUTS[end]}) + 1
    for stop in range(1, total + 1):
        written: list[str] = []

        def interrupt(
            root: pathlib.Path,
            change: transaction.Change,
            stop: int = stop,
            written: list[str] = written,
        ) -> None:
            """Exit once enough files changed, leaving the journal.

            Raises:
                SystemExit: Simulated process interruption.
            """
            original(root, change)
            written.append(change.path)
            if len(written) == stop:
                raise SystemExit(99)

        with monkeypatch.context() as scoped:
            scoped.setattr(transaction, "_write", interrupt)
            with pytest.raises(SystemExit):
                _command(tmp_path, "use", end.version)
        assert transaction.pending(tmp_path)
        assert (written[-1] == manifest.MANIFEST) == (stop == total)
        assert _command(tmp_path, "recover") == 0
        assert _paths(tmp_path) == before
    assert _command(tmp_path, "use", end.version) == 0
    assert _guides(tmp_path) == set(_LAYOUTS[end])


@pytest.mark.parametrize("start, end", _TRANSITIONS)
def test_interrupted_cleanup_keeps_new_layout(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    start: releases.ReleasePin,
    end: releases.ReleasePin,
) -> None:
    """Finish a layout change that stopped after it was committed."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", start.version) == 0

    def interrupt(*_args: object) -> None:
        """Exit before cleanup starts.

        Raises:
            SystemExit: Simulated process interruption.
        """
        raise SystemExit(99)

    with monkeypatch.context() as scoped:
        scoped.setattr(transaction, "_finish_committed", interrupt)
        with pytest.raises(SystemExit):
            _command(tmp_path, "use", end.version)
    assert transaction.pending(tmp_path)
    assert _command(tmp_path, "recover") == 0
    assert _installed(tmp_path).selection.pin == end
    assert _guides(tmp_path) == set(_LAYOUTS[end])
    lenses = tmp_path / manifest.KIT / "docs/workflow/lenses"
    assert lenses.exists() == (end != _OLD)


def test_role_and_template_references(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Install opt-in integrations with working root-relative references."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", *_EVERYTHING) == 0
    installed = _installed(tmp_path)
    assert installed.selection.components == manifest.COMPONENTS
    for relative in installed.checksums:
        path = tmp_path / relative
        if relative.startswith(".workflow-kit/") and not relative.startswith(
            ".workflow-kit/templates/"
        ):
            continue
        routes = re.findall(
            r"(?<![\w./-])(?:\.workflow-kit/)?(?:docs/workflow[\w/.-]*\.md"
            r"|templates/[\w-]+\.md)",
            path.read_text(),
        )
        assert routes or "/agents/" not in relative
        for route in routes:
            assert (tmp_path / route).is_file(), route
            assert route.startswith(".workflow-kit/")
    delegation = tmp_path / ".workflow-kit/docs/workflow/delegation.md"
    assert ".workflow-kit/templates/dispatch.md" in delegation.read_text()
    assert not (tmp_path / ".codex/config.toml").exists()
    assert not (tmp_path / ".codex/rules").exists()
    assert not (tmp_path / "CLAUDE.md").exists()
    assert not list((tmp_path / ".claude").glob("settings*"))


@pytest.mark.parametrize(
    "path, content",
    [
        (".github/ISSUE_TEMPLATE/task.md", b"Local issue template"),
        (f".codex/agents/{_ROLE}.toml", b'name = "other"\n'),
        (".codex/agents/local.toml", f'name = "{_ROLE}"\n'.encode()),
        (".codex/config.toml", f"[agents.{_ROLE}]\n".encode()),
    ],
)
def test_new_integration_conflict_leaves_state(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    content: bytes,
) -> None:
    """Refuse a competing destination or role declaration on switch."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", _OLD.version) == 0
    local = tmp_path / path
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(content)
    before = _tree(tmp_path)
    assert _command(tmp_path, "upgrade", "--github", "--host", "codex") == 1
    assert _tree(tmp_path) == before


@pytest.mark.parametrize(
    "source",
    [releases.LENS_FILES[0], releases.CLEANUP_FILE, releases.HANDOFF_FILE],
)
def test_new_guide_conflict_leaves_state(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    """Keep pre-existing local files at the destinations of new guides."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", _OLD.version) == 0
    path = tmp_path / manifest.KIT / source
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"Local guidance")
    before = _tree(tmp_path)
    assert _command(tmp_path, "upgrade") == 1
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("command", ["use", "upgrade", "rollback"])
def test_release_errors_preserve_installation(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:
    """Refuse missing or moved target versions without changing any files."""
    catalog = Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", _OLD.version) == 0
    args: tuple[str, ...] = ()
    if command == "rollback":
        assert _command(tmp_path, "upgrade") == 0
        catalog.available = [_release(_NEW)]
    elif command == "use":
        args = (_OLD.version,)
        catalog.available[0] = _release(
            releases.ReleasePin(_OLD.version, "c" * 40)
        )
    else:
        catalog.available[-1] = _release(
            releases.ReleasePin(_NEW.version, "c" * 40)
        )
    before = _tree(tmp_path)
    assert _command(tmp_path, command, *args) == 1
    assert _tree(tmp_path) == before


def test_edited_managed_files_prevent_switch(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject modifications that an upgrade would overwrite."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", _OLD.version) == 0
    changed = tmp_path / ".workflow-kit/docs/workflow.md"
    changed.write_bytes(changed.read_bytes() + b"Local edit\n")
    before = _tree(tmp_path)
    assert _command(tmp_path, "upgrade") == 1
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("existing_entry", [None, b"", b"Project\r\nRules"])
def test_uninstall_clean_round_trip(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    existing_entry: bytes | None,
) -> None:
    """Remove only owned files and preserve the original entry byte-for-byte."""
    Catalog(monkeypatch)
    if existing_entry is not None:
        (tmp_path / manifest.ENTRY).write_bytes(existing_entry)
    rules = tmp_path / ".codex/rules/existing.rules"
    rules.parent.mkdir(parents=True)
    rules.write_bytes(b"Existing permissions")
    before = _tree(tmp_path)
    assert _command(tmp_path, "init", *_EVERYTHING) == 0
    installed = _tree(tmp_path)
    monkeypatch.setattr(releases, "list_releases", _offline)
    assert _command(tmp_path, "uninstall", apply=False) == 0
    assert _tree(tmp_path) == installed
    assert _command(tmp_path, "uninstall") == 0
    assert _tree(tmp_path) == before
    assert not (tmp_path / ".workflow-kit").exists()


@pytest.mark.parametrize("command", ["uninstall", "eject"])
def test_legacy_manifest_offline_exit(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    """Keep legacy schema-1 manifests usable without contacting GitHub."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--version", _OLD.version) == 0
    before = _tree(tmp_path)
    monkeypatch.setattr(releases, "list_releases", _offline)
    assert cli.main(["status", "--project", str(tmp_path)]) == 0
    assert _command(tmp_path, command, apply=False) == 0
    assert _tree(tmp_path) == before
    assert _command(tmp_path, command) == 0
    if command == "uninstall":
        assert not list(tmp_path.iterdir())
    else:
        del before[manifest.MANIFEST]
        before[manifest.ENTRY] = manifest.LINK + b"\n"
        assert _tree(tmp_path) == before


def _offline() -> tuple[releases.Release, ...]:
    """Simulate unavailable release discovery.

    Raises:
        releases.ReleaseError: Network is unavailable.
    """
    raise releases.ReleaseError("offline")


def test_uninstall_retains_edits_and_unknown_paths(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Retain locally modified files and report which files survive."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init", "--host", "codex") == 0
    entry = tmp_path / manifest.ENTRY
    entry.write_bytes(entry.read_bytes() + b"Added local entry guidance\n")
    changed = tmp_path / f".codex/agents/{_ROLE}.toml"
    changed.write_bytes(changed.read_bytes() + b"# Local edit\n")
    unknown = tmp_path / ".workflow-kit/local.md"
    unknown.write_bytes(b"Unknown file")
    monkeypatch.setattr(releases, "list_releases", _offline)
    assert _command(tmp_path, "uninstall") == 0
    assert f"Preserve modified: .codex/agents/{_ROLE}.toml" in (
        capsys.readouterr().out
    )
    assert _tree(tmp_path) == {
        ".workflow-kit/local.md": b"Unknown file",
        f".codex/agents/{_ROLE}.toml": changed.read_bytes(),
        manifest.ENTRY: b"Added local entry guidance\n",
    }


def test_eject_preserves_contents_offline(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Retain guidance and integrations with an ordinary, working entry link."""
    Catalog(monkeypatch)
    entry = tmp_path / manifest.ENTRY
    entry.write_bytes(b"Local instructions\r\nNext line")
    assert _command(tmp_path, "init", *_EVERYTHING) == 0
    changed = tmp_path / ".workflow-kit/docs/workflow.md"
    changed.write_bytes(changed.read_bytes() + b"Local guidance.\n")
    before = _tree(tmp_path)
    monkeypatch.setattr(releases, "list_releases", _offline)
    assert _command(tmp_path, "eject", apply=False) == 0
    assert _tree(tmp_path) == before
    assert _command(tmp_path, "eject") == 0
    del before[manifest.MANIFEST]
    before[manifest.ENTRY] = (
        b"Local instructions\r\nNext line\r\n" + manifest.LINK + b"\r\n"
    )
    assert _tree(tmp_path) == before
    assert (tmp_path / ".workflow-kit/AGENTS.md").is_file()


@pytest.mark.parametrize("command", ["uninstall", "eject"])
def test_ambiguous_marker_prevents_exit(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:
    """Reject an edited marker instead of modifying ambiguous root guidance."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init") == 0
    entry = tmp_path / manifest.ENTRY
    entry.write_bytes(entry.read_bytes() + manifest.END)
    before = _tree(tmp_path)
    assert _command(tmp_path, command) == 1
    assert _tree(tmp_path) == before


def test_rollback_without_history_and_eject_missing_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preserve an installation with missing history or guidance."""
    Catalog(monkeypatch)
    assert _command(tmp_path, "init") == 0
    before = _tree(tmp_path)
    assert _command(tmp_path, "rollback") == 1
    assert _tree(tmp_path) == before
    (tmp_path / ".workflow-kit/AGENTS.md").unlink()
    before = _tree(tmp_path)
    assert _command(tmp_path, "eject") == 1
    assert _tree(tmp_path) == before

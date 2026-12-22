"""Check installation previews, file ownership and interruption recovery."""

import json
import os
import pathlib
import re

import pytest

from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import transaction

_PIN = releases.ReleasePin("v0.1.0", "a" * 40)
_SELECTION = manifest.Selection(_PIN)
_SOURCE = pathlib.Path(__file__).resolve().parents[2]


def _content(selection: manifest.Selection = _SELECTION) -> dict[str, bytes]:
    """Read the real source layout as a release content fixture.

    Returns:
        Source paths and bytes for the selected files.
    """
    return {
        source: (_SOURCE / source).read_bytes()
        for source in manifest.selected_paths(selection)
    }


def _tree(root: pathlib.Path) -> dict[str, bytes]:
    """Record all regular file contents in a disposable project.

    Returns:
        Relative paths and contents.
    """
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.mark.parametrize(
    "entry",
    [
        None,
        b"",
        b"Local rules\n",
        b"Local rules",
        b"Local rules\r\nSecond line",
        b"Local rules\r\n",
    ],
)
def test_install_and_repeat(
    tmp_path: pathlib.Path, entry: bytes | None
) -> None:
    """Install the exact release layout, preserving surrounding entry bytes."""
    if entry is not None:
        (tmp_path / manifest.ENTRY).write_bytes(entry)
    permissions = tmp_path / ".codex/rules/existing.rules"
    permissions.parent.mkdir(parents=True)
    permissions.write_bytes(b"local permission policy")
    baseline = _tree(tmp_path)
    target = project.Project(tmp_path)
    content = _content()
    plan = target.plan_init(_SELECTION, content)
    assert plan.describe()
    assert _tree(tmp_path) == baseline

    plan.execute()
    installed = target.installed_manifest()
    assert installed is not None
    assert installed.selection == _SELECTION
    assert installed.previous is None
    assert not target.drift(installed)
    assert (
        installed.marker.remove((tmp_path / manifest.ENTRY).read_bytes())
        == entry
    )
    for source, destination in manifest.selected_paths(_SELECTION).items():
        assert (tmp_path / destination).read_bytes() == content[source]
    assert set(_tree(tmp_path)) == {
        *baseline,
        *installed.checksums,
        manifest.ENTRY,
        manifest.MANIFEST,
    }
    assert permissions.read_bytes() == baseline[".codex/rules/existing.rules"]

    # Check relative Markdown file routes in the complete installed guide.
    for relative in installed.checksums:
        if not relative.endswith(".md"):
            continue
        path = tmp_path / relative
        for route in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if "://" not in route and not route.startswith("#"):
                assert (path.parent / route.split("#", 1)[0]).is_file()

    contents = _tree(tmp_path)
    repeated = target.plan_init(_SELECTION, content)
    assert not repeated.describe()
    repeated.execute()
    assert _tree(tmp_path) == contents


def test_templates_are_contained(tmp_path: pathlib.Path) -> None:
    """Optional worker templates stay inside the hidden kit directory."""
    selection = manifest.Selection(_PIN, ("templates",))
    target = project.Project(tmp_path)
    target.plan_init(selection, _content(selection)).execute()
    assert (tmp_path / ".workflow-kit/templates/dispatch.md").is_file()
    assert not (tmp_path / "templates").exists()


def test_cli_preview_and_status(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI resolves releases before writing and status works offline."""
    monkeypatch.setattr(
        releases,
        "list_releases",
        lambda: (
            releases.Release(_PIN.version, f"Approved-Commit: {_PIN.commit}"),
        ),
    )
    monkeypatch.setattr(
        releases, "load_release", lambda pin, **kwargs: _content()
    )
    args = ["init", "--project", str(tmp_path)]
    assert cli.main(args) == 0
    assert not list(tmp_path.iterdir())
    assert "Preview only" in capsys.readouterr().out
    assert cli.main([*args, "--apply"]) == 0

    def offline() -> tuple[releases.Release, ...]:
        """Simulate a failed network lookup.

        Raises:
            releases.ReleaseError: The connection is unavailable.
        """
        raise releases.ReleaseError("offline")

    monkeypatch.setattr(releases, "list_releases", offline)
    assert cli.main(["status", "--project", str(tmp_path)]) == 0
    assert _PIN.version in capsys.readouterr().out
    assert cli.main(["status", "--project", str(tmp_path), "--check"]) == 1


@pytest.mark.parametrize(
    "path", [manifest.ENTRY, ".workflow-kit/docs/workflow.md"]
)
def test_local_drift_blocks_repeat(tmp_path: pathlib.Path, path: str) -> None:
    """Edited files and ambiguous entry markers prevent mutation."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    destination = tmp_path / path
    destination.write_bytes(
        destination.read_bytes()
        + (manifest.START if path == manifest.ENTRY else b"local change")
    )
    baseline = _tree(tmp_path)
    installed = target.installed_manifest()
    assert installed is not None
    assert target.drift(installed)
    with pytest.raises(manifest.ProjectError):
        target.plan_init(_SELECTION, _content())
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "field, value",
    [
        ("schema", 2),
        ("schema", True),
        ("checksums", {"../local": "a" * 64}),
        ("repository", "other/repo"),
    ],
)
def test_invalid_manifest(
    tmp_path: pathlib.Path, field: str, value: object
) -> None:
    """Reject invalid schema and ownership before reading manifest paths."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    data[field] = value
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError):
        target.installed_manifest()
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize("relative", [manifest.ENTRY, manifest.KIT])
def test_unsafe_destination(tmp_path: pathlib.Path, relative: str) -> None:
    """A symlink at either selected entry cannot change an external target."""
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / relative).symlink_to(outside, target_is_directory=True)
    with pytest.raises(manifest.ProjectError):
        project.Project(root).plan_init(_SELECTION, _content())
    assert not list(outside.iterdir())


def test_migration_detection(tmp_path: pathlib.Path) -> None:
    """Possible previous copy-based adoption requires explicit review."""
    license_path = tmp_path / "LICENSE.workflow-kit"
    license_path.write_bytes(b"existing license")
    target = project.Project(tmp_path)
    assert target.legacy_paths() == ("LICENSE.workflow-kit",)
    with pytest.raises(manifest.ProjectError, match="migration"):
        target.plan_init(_SELECTION, _content())
    assert _tree(tmp_path) == {"LICENSE.workflow-kit": b"existing license"}


def test_stale_preview(tmp_path: pathlib.Path) -> None:
    """Recheck destinations before creating directories or writing files."""
    target = project.Project(tmp_path)
    plan = target.plan_init(_SELECTION, _content())
    (tmp_path / manifest.ENTRY).write_bytes(b"late local edit")
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="since preview"):
        plan.execute()
    assert _tree(tmp_path) == baseline
    assert not (tmp_path / manifest.KIT).exists()


def test_handled_failure_restores_project(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An I/O failure after replacements restores the initial project state."""
    (tmp_path / manifest.ENTRY).write_bytes(b"Local guidance")
    baseline = _tree(tmp_path)
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    original = transaction._write
    failed = False

    def fail_once(root: pathlib.Path, change: transaction.Change) -> None:
        """Fail once during application, allowing recovery writes to finish.

        Raises:
            OSError: Simulated write failure after a change.
        """
        nonlocal failed
        original(root, change)
        if not failed and change.path == manifest.ENTRY:
            failed = True
            raise OSError("injected failure")

    monkeypatch.setattr(transaction, "_write", fail_once)
    with pytest.raises(OSError, match="injected failure"):
        plan.execute()
    assert _tree(tmp_path) == baseline
    assert not (tmp_path / manifest.KIT).exists()


def test_interrupted_operation_can_recover(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulate abrupt process exit after one atomic file changed."""
    original = transaction._write

    def interrupt(root: pathlib.Path, change: transaction.Change) -> None:
        """Stop the application after a write, leaving its durable journal.

        Raises:
            SystemExit: Simulated process interruption.
        """
        original(root, change)
        raise SystemExit(99)

    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    with monkeypatch.context() as scoped:
        scoped.setattr(transaction, "_write", interrupt)
        with pytest.raises(SystemExit):
            plan.execute()
    before = _tree(tmp_path)
    assert transaction.pending(tmp_path)
    assert cli.main(["recover", "--project", str(tmp_path)]) == 0
    assert _tree(tmp_path) == before
    assert cli.main(["recover", "--project", str(tmp_path), "--apply"]) == 0
    assert not list(tmp_path.iterdir())


def test_pending_transaction_preserves_new_local_edits(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recovery refuses to overwrite a newer edit to an affected file."""
    original = transaction._write

    def interrupt(root: pathlib.Path, change: transaction.Change) -> None:
        """Stop once a changed file contains newer local work.

        Raises:
            SystemExit: Simulated process interruption.
        """
        original(root, change)
        (root / change.path).write_bytes(b"newer local edit")
        raise SystemExit(99)

    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    with monkeypatch.context() as scoped:
        scoped.setattr(transaction, "_write", interrupt)
        with pytest.raises(SystemExit):
            plan.execute()
    before = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="Local edits"):
        transaction.recover(tmp_path)
    assert _tree(tmp_path) == before


@pytest.mark.skipif(os.name != "posix", reason="Directory flock is POSIX-only.")
def test_concurrent_mutations_blocked(tmp_path: pathlib.Path) -> None:
    """Apply and recovery cannot race an already active manager operation."""
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    with transaction._exclusive(tmp_path):
        with pytest.raises(manifest.ProjectError, match="operation is active"):
            plan.execute()
        with pytest.raises(manifest.ProjectError, match="operation is active"):
            transaction.recover(tmp_path)
    assert not list(tmp_path.iterdir())

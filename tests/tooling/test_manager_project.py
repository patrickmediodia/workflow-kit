"""Check installation previews, file ownership and interruption recovery."""

from collections.abc import Sequence
import json
import os
import pathlib
import re

import pytest

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import contents
from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import transaction

_PIN = releases.ReleasePin("v0.1.0", "a" * 40)
_SELECTION = manifest.Selection(_PIN)
_SOURCE = pathlib.Path(__file__).resolve().parents[2]
_LENSES = tuple(
    path for path in releases.BASE_FILES if path.startswith("workflow/lenses/")
)


def _content(selection: manifest.Selection = _SELECTION) -> dict[str, bytes]:
    """Read the current sources as a release content fixture.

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


def _assert_release_files(
    root: pathlib.Path, content: dict[str, bytes]
) -> None:
    """Expect each selected file to hold the release's bytes."""
    for source, destination in manifest.selected_paths(_SELECTION).items():
        data = (root / destination).read_bytes()
        if source != "workflow/delegation.md":
            assert data == content[source]


def _assert_guide_routes_resolve(
    root: pathlib.Path, installed: manifest.Manifest
) -> None:
    """Expect each relative Markdown file route in the guide to exist."""
    for relative in installed.checksums:
        if not relative.endswith(".md"):
            continue
        path = root / relative
        for route in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if "://" not in route and not route.startswith("#"):
                assert (path.parent / route.split("#", 1)[0]).is_file()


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
    """Install the exact release files, preserving surrounding entry bytes."""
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
    _assert_release_files(tmp_path, content)
    assert set(_tree(tmp_path)) == {
        *baseline,
        *installed.checksums,
        manifest.ENTRY,
        manifest.MANIFEST,
    }
    assert permissions.read_bytes() == baseline[".codex/rules/existing.rules"]
    _assert_guide_routes_resolve(tmp_path, installed)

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
    assert (tmp_path / ".workflow-kit/workflow/templates/dispatch.md").is_file()
    assert not (tmp_path / "workflow").exists()


def test_cli_preview_and_status(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI resolves releases before writing and status works offline."""
    monkeypatch.setattr(
        release_catalog,
        "list_releases",
        lambda: (
            release_catalog.Release(
                _PIN.version, f"Approved-Commit: {_PIN.commit}"
            ),
        ),
    )
    monkeypatch.setattr(
        releases, "load_release", lambda pin, components: _content()
    )
    args = ["init", "--project", str(tmp_path)]
    assert cli.main(args) == 0
    assert not list(tmp_path.iterdir())
    assert "Preview only" in capsys.readouterr().out
    assert cli.main([*args, "--apply"]) == 0

    def offline() -> tuple[release_catalog.Release, ...]:
        """Simulate a failed network lookup.

        Raises:
            releases.ReleaseError: The connection is unavailable.
        """
        raise releases.ReleaseError("offline")

    monkeypatch.setattr(release_catalog, "list_releases", offline)
    assert cli.main(["status", "--project", str(tmp_path)]) == 0
    assert _PIN.version in capsys.readouterr().out
    assert cli.main(["status", "--project", str(tmp_path), "--check"]) == 1


@pytest.mark.parametrize(
    "path", [manifest.ENTRY, ".workflow-kit/workflow/README.md"]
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
    "field, value, message",
    [
        ("schema", 2, "Unsupported manifest schema"),
        ("schema", True, "Unsupported manifest schema"),
        ("checksums", {"../local": "a" * 64}, "ownership does not match"),
        ("checksums", [manifest.ENTRY], "Invalid checksums"),
        ("repository", "other/repo", "Unsupported manifest schema"),
    ],
)
def test_invalid_manifest(
    tmp_path: pathlib.Path, field: str, value: object, message: str
) -> None:
    """Reject invalid schema and ownership before reading manifest paths."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    data[field] = value
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match=message):
        target.installed_manifest()
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "field, value", [("newline", 1), ("separator", "no"), ("root_created", 1)]
)
def test_invalid_marker_types(
    tmp_path: pathlib.Path, field: str, value: object
) -> None:
    """Refuse a marker field of the wrong type, before any later check."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    data["marker"][field] = value
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="Invalid marker fields"):
        target.installed_manifest()
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "marker", [manifest.START, manifest.END], ids=["start", "end"]
)
def test_lone_marker_blocks_install(
    tmp_path: pathlib.Path, marker: bytes
) -> None:
    """Refuse to install over an entry with only one of the two markers."""
    (tmp_path / manifest.ENTRY).write_bytes(b"Local rules\n" + marker + b"\n")
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="already contains"):
        project.Project(tmp_path).plan_init(_SELECTION, _content())
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "change",
    ["extra", "missing", "extra-in-marker", "marker-list", "extra-in-previous"],
)
def test_unexpected_manifest_fields(
    tmp_path: pathlib.Path, change: str
) -> None:
    """Refuse extra, missing and wrongly shaped fields with a clear error."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    match change:
        case "extra":
            data["extra"] = 1
        case "missing":
            del data["previous"]
        case "extra-in-marker":
            data["marker"]["extra"] = 1
        case "marker-list":
            # The list holds the expected names, so only its type is wrong.
            data["marker"] = list(data["marker"])
        case "extra-in-previous":
            data["previous"] = {
                "version": _PIN.version,
                "commit": _PIN.commit,
                "components": [],
                "extra": 1,
            }
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(
        manifest.ProjectError, match="Unexpected metadata fields"
    ):
        target.installed_manifest()
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize("eject", [False, True], ids=["uninstall", "eject"])
@pytest.mark.parametrize("deleted", [False, True], ids=["changed", "deleted"])
def test_stale_manifest_blocks_exit(
    tmp_path: pathlib.Path, deleted: bool, eject: bool
) -> None:
    """Stop when the manifest changed or disappeared since it was read."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    installed = target.installed_manifest()
    assert installed is not None
    path = tmp_path / manifest.MANIFEST
    if deleted:
        path.unlink()
    else:
        data = json.loads(path.read_bytes())
        data["commit"] = "b" * 40
        path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="changed since inspection"):
        target.plan_exit(installed, eject=eject)
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "missing, extra",
    [
        (("workflow/lenses/architecture.md",), ()),
        (_LENSES, ()),
        (("workflow/verification.md",), ()),
        (("workflow/README.md",), ()),
        ((), ("workflow/local.md",)),
        ((), ("workflow/lenses/local.md",)),
        ((), ("workflow/templates/dispatch.md",)),
    ],
    ids=[
        "one-lens",
        "all-lenses",
        "core-guide",
        "index",
        "extra-guide",
        "extra-lens",
        "unselected-template",
    ],
)
def test_unexpected_content(
    tmp_path: pathlib.Path, missing: Sequence[str], extra: Sequence[str]
) -> None:
    """Reject other files even when acquisition is injected."""
    content = _content()
    for path in missing:
        del content[path]
    content.update((path, b"Unknown") for path in extra)
    with pytest.raises(manifest.ProjectError, match="Release files"):
        project.Project(tmp_path).plan_init(_SELECTION, content)
    assert not list(tmp_path.iterdir())


def _change_guides(checksums: dict[str, str], change: str) -> dict[str, str]:
    """Edit manifest checksums so that they name another set of guides.

    Returns:
        The edited checksums.
    """
    guides = f"{manifest.KIT}/workflow/"
    omitted = {
        "missing-lens": f"{guides}lenses/testing.md",
        "no-lenses": f"{guides}lenses/",
        "missing-index": f"{guides}README.md",
    }
    added = {
        "extra-guide": f"{guides}local.md",
        "extra-lens": f"{guides}lenses/local.md",
        "unselected-template": f"{guides}templates/dispatch.md",
    }
    if change in omitted:
        return {
            path: checksum
            for path, checksum in checksums.items()
            if not path.startswith(omitted[change])
        }
    if change in added:
        return {**checksums, added[change]: "a" * 64}
    assert change == "moved"
    return {
        path.replace(guides, f"{manifest.KIT}/guides/"): checksum
        for path, checksum in checksums.items()
    }


@pytest.mark.parametrize(
    "change",
    [
        "missing-lens",
        "no-lenses",
        "missing-index",
        "extra-guide",
        "extra-lens",
        "unselected-template",
        "moved",
    ],
)
def test_manifest_with_other_guides(
    tmp_path: pathlib.Path, change: str
) -> None:
    """Refuse a manifest that owns any other set of guides."""
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    checksums = _change_guides(data["checksums"], change)
    assert checksums != data["checksums"]
    data["checksums"] = checksums
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    with pytest.raises(manifest.ProjectError, match="ownership"):
        target.installed_manifest()
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize("change", ["missing-lens", "extra-guide", "moved"])
@pytest.mark.parametrize(
    "command",
    [
        ("status",),
        ("roles",),
        ("roles", "--apply"),
        ("init", "--apply"),
        ("use", _PIN.version, "--apply"),
        ("upgrade", "--apply"),
        ("rollback", "--apply"),
        ("uninstall", "--apply"),
        ("eject", "--apply"),
    ],
    ids=" ".join,
)
def test_commands_refuse_other_guides(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
    change: str,
) -> None:
    """Every command stops at another set of guides and changes nothing."""
    project.Project(tmp_path).plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    data["checksums"] = _change_guides(data["checksums"], change)
    path.write_text(json.dumps(data))
    baseline = _tree(tmp_path)
    record = release_catalog.Release(
        _PIN.version, f"Approved-Commit: {_PIN.commit}"
    )
    monkeypatch.setattr(release_catalog, "list_releases", lambda: (record,))
    monkeypatch.setattr(
        releases, "load_release", lambda pin, components: _content()
    )

    assert cli.main([*command, "--project", str(tmp_path)]) == 1

    assert "Manifest ownership does not match" in capsys.readouterr().err
    assert _tree(tmp_path) == baseline


@pytest.mark.parametrize(
    "text, expected",
    [
        ("workflow/risk.md", ".workflow-kit/workflow/risk.md"),
        ("`workflow/README.md`.", "`.workflow-kit/workflow/README.md`."),
        (
            "Read\nworkflow/lenses/testing.md, then act",
            "Read\n.workflow-kit/workflow/lenses/testing.md, then act",
        ),
        (
            "(workflow/templates/review.md)",
            "(.workflow-kit/workflow/templates/review.md)",
        ),
        (
            "workflow/artifact-notes.md#ticket-files",
            ".workflow-kit/workflow/artifact-notes.md#ticket-files",
        ),
        (".github/workflows/checks.yml", None),
        (".github/workflow/risk.md", None),
        (".workflow-kit/workflow/risk.md", None),
        ("https://example.com/workflow/risk.md", None),
        ("../workflow/risk.md", None),
        ("./workflow/risk.md", None),
        ("guides/workflow/risk.md", None),
        ("my-workflow/risk.md", None),
        ("workflow/Snakefile", None),
        ("workflow/approval gates", None),
        ("workflow/risk.mdx", None),
        ("a workflow in risk.md", None),
    ],
)
def test_path_rule(text: str, expected: str | None) -> None:
    """Adapt only guides and templates named from the project root."""
    selection = manifest.Selection(_PIN, ("templates", "github"))
    adapted = {
        "workflow/delegation.md",
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
    }
    paths = manifest.selected_paths(selection)
    content = dict.fromkeys(paths, text.encode())

    files = contents.destination_files(selection, content)

    result = (text if expected is None else expected).encode()
    for source, destination in paths.items():
        assert files[destination] == (
            result if source in adapted else text.encode()
        ), source
    again = contents.destination_files(selection, dict.fromkeys(paths, result))
    assert set(again.values()) == {result}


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


def test_copied_index_detection(tmp_path: pathlib.Path) -> None:
    """A copied workflow index requires review even without its license."""
    index = tmp_path / "workflow/README.md"
    index.parent.mkdir()
    index.write_bytes((_SOURCE / "workflow/README.md").read_bytes())
    baseline = _tree(tmp_path)
    target = project.Project(tmp_path)
    assert target.legacy_paths() == ("workflow/README.md",)
    with pytest.raises(manifest.ProjectError, match="workflow/README.md"):
        target.plan_init(_SELECTION, _content())
    assert _tree(tmp_path) == baseline


def test_other_workflow_folder_is_kept(tmp_path: pathlib.Path) -> None:
    """A project's own workflow folder does not prevent an installation."""
    index = tmp_path / "workflow/README.md"
    index.parent.mkdir()
    index.write_bytes(b"# Pipeline\n\nRun the Snakefile.\n")
    target = project.Project(tmp_path)
    assert target.legacy_paths() == ()
    target.plan_init(_SELECTION, _content()).execute()
    assert index.read_bytes() == b"# Pipeline\n\nRun the Snakefile.\n"
    assert list(index.parent.iterdir()) == [index]


@pytest.mark.parametrize(
    "name, kind",
    [
        ("workflow", "file"),
        ("workflow", "link"),
        ("workflow", "dangling link"),
        ("workflow/README.md", "link"),
        ("workflow/README.md", "dangling link"),
    ],
)
def test_unrelated_workflow_path_is_kept(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    kind: str,
) -> None:
    """Files and links at the index path are neither followed nor changed."""
    record = release_catalog.Release(
        _PIN.version, f"Approved-Commit: {_PIN.commit}"
    )
    monkeypatch.setattr(release_catalog, "list_releases", lambda: (record,))
    monkeypatch.setattr(
        releases, "load_release", lambda pin, components: _content()
    )
    root = tmp_path / "project"
    path = root / name
    path.parent.mkdir(parents=True)
    # Following a link would find a copied index.
    outside = tmp_path / "outside"
    outside.mkdir()
    index = (_SOURCE / "workflow/README.md").read_bytes()
    (outside / "README.md").write_bytes(index)
    target = outside if name == "workflow" else outside / "README.md"
    if kind == "file":
        path.write_bytes(b"#!/bin/sh\n")
    else:
        path.symlink_to(target if kind == "link" else tmp_path / "absent")
    link = path.readlink() if path.is_symlink() else None

    assert cli.main(["status", "--project", str(root)]) == 0
    output = capsys.readouterr().out
    assert "not installed" in output
    assert "copy-based" not in output
    assert cli.main(["init", "--apply", "--project", str(root)]) == 0
    assert cli.main(["status", "--project", str(root)]) == 0

    assert (root / manifest.MANIFEST).is_file()
    if link is None:
        assert path.read_bytes() == b"#!/bin/sh\n"
    else:
        assert path.readlink() == link
    assert _tree(outside) == {"README.md": index}


def test_manifest_mismatch_advice(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A manifest naming other files explains which command to use."""
    project.Project(tmp_path).plan_init(_SELECTION, _content()).execute()
    path = tmp_path / manifest.MANIFEST
    data = json.loads(path.read_bytes())
    data["checksums"][".workflow-kit/guides/other.md"] = "a" * 64
    path.write_text(json.dumps(data))

    assert cli.main(["status", "--project", str(tmp_path)]) == 1

    assert capsys.readouterr().err == (
        "Error: Manifest ownership does not match selected files. "
        "Use the version of the workflow-kit command that installed or last "
        "changed this project. If you already do, check "
        ".workflow-kit/manifest.json for edits.\n"
    )


def test_journal_mismatch_advice(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A journal naming other files explains which command to use."""
    path = ".workflow-kit/guides/other.md"
    change = {"path": path, "before": None, "after": None}
    journal = {"schema": 1, "created": [], "changes": [change]}
    record = tmp_path / transaction.JOURNAL / "journal.json"
    record.parent.mkdir()
    record.write_text(json.dumps(journal))
    baseline = _tree(tmp_path)

    assert cli.main(["recover", "--project", str(tmp_path)]) == 1

    assert capsys.readouterr().err == (
        f"Error: Unsupported destination: {path}. "
        "Use the version of the workflow-kit command that installed or last "
        "changed this project. If you already do, check the journal in "
        ".workflow-kit.transaction/ for edits.\n"
    )
    assert _tree(tmp_path) == baseline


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


def test_install_keeps_entry_mode(tmp_path: pathlib.Path) -> None:
    """Adding the link does not change who can read an existing entry."""
    entry = tmp_path / manifest.ENTRY
    entry.write_bytes(b"Local instructions\n")
    entry.chmod(0o600)
    project.Project(tmp_path).plan_init(_SELECTION, _content()).execute()
    assert manifest.LINK in entry.read_bytes()
    assert entry.stat().st_mode & 0o777 == 0o600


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
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recovery and its preview stop at a newer edit to an affected file."""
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
    errors = []
    for options in ((), ("--apply",)):
        assert cli.main(["recover", "--project", str(tmp_path), *options]) == 1
        output = capsys.readouterr()
        assert not output.out
        errors.append(output.err)
    assert errors[0].startswith("Error: Local edits prevent recovery: ")
    assert errors[0] == errors[1]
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


def _directories(root: pathlib.Path) -> set[str]:
    """Record directories, including empty ones, in a disposable project.

    Returns:
        All relative directory paths.
    """
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_dir()
    }


@pytest.mark.parametrize("stale_preview", [False, True])
def test_empty_unmanaged_kit_is_preserved(
    tmp_path: pathlib.Path, stale_preview: bool
) -> None:
    """Reject even an empty unmanaged directory at preview or application."""
    target = project.Project(tmp_path)
    plan = target.plan_init(_SELECTION, _content())
    (tmp_path / manifest.KIT).mkdir()

    with pytest.raises(manifest.ProjectError, match="unmanaged"):
        if stale_preview:
            plan.execute()
        else:
            target.plan_init(_SELECTION, _content())
    assert _tree(tmp_path) == {}
    assert _directories(tmp_path) == {manifest.KIT}


def test_journal_creation_failure(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed journal creation cannot leave an unmanaged kit directory."""
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    original = pathlib.Path.mkdir

    def fail(
        path: pathlib.Path,
        mode: int = 0o777,
        parents: bool = False,
        exist_ok: bool = False,
    ) -> None:
        """Fail journal creation.

        Raises:
            OSError: Injected journal creation failure.
        """
        if path == tmp_path / transaction.JOURNAL:
            raise OSError("injected mkdir failure")
        original(path, mode, parents, exist_ok)

    monkeypatch.setattr(pathlib.Path, "mkdir", fail)
    with pytest.raises(OSError, match="injected mkdir failure"):
        plan.execute()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("error_type", [OSError, SystemExit])
def test_failure_before_journal_record(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    error_type: type[BaseException],
) -> None:
    """Early failure or interruption restores both files and directories."""
    (tmp_path / "local").mkdir()
    baseline = _directories(tmp_path)
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())

    def fail(root: pathlib.Path, state: transaction.FileState) -> pathlib.Path:
        """Simulate an incomplete initial record.

        Raises:
            BaseException: Injected error of the selected type.
        """
        (root / transaction._STAGE).write_bytes(state.data[:8])
        raise error_type("injected record failure")

    with monkeypatch.context() as scoped:
        scoped.setattr(transaction, "_write_stage", fail)
        with pytest.raises(error_type):
            plan.execute()
    if error_type is SystemExit:
        assert transaction.pending(tmp_path)
        transaction.recover(tmp_path)
    assert _tree(tmp_path) == {}
    assert _directories(tmp_path) == baseline


def test_failed_commit_restores_tree(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure publishing the commit marker is still a rollback."""
    (tmp_path / "local").mkdir()
    baseline = _directories(tmp_path)
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    original = os.replace

    def fail(source: pathlib.Path, destination: pathlib.Path) -> None:
        """Inject a failure immediately before the commit point.

        Raises:
            OSError: Injected commit failure.
        """
        if destination == tmp_path / transaction._COMMITTED:
            raise OSError("injected commit failure")
        original(source, destination)

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match="injected commit failure"):
        plan.execute()
    assert _tree(tmp_path) == {}
    assert _directories(tmp_path) == baseline


def _fail_cleanup(
    patch: pytest.MonkeyPatch,
    root: pathlib.Path,
    destination: str,
    error_type: type[BaseException],
) -> None:
    """Raise when cleanup removes the record, the journal or the kit folder."""
    unlink = pathlib.Path.unlink
    rmdir = pathlib.Path.rmdir

    def fail_unlink(path: pathlib.Path, missing_ok: bool = False) -> None:
        """Simulate a failure removing the committed recovery record.

        Raises:
            BaseException: Injected error of the selected type.
        """
        if destination == "record" and path == root / transaction._COMMITTED:
            raise error_type("injected record cleanup failure")
        unlink(path, missing_ok=missing_ok)

    def fail_rmdir(path: pathlib.Path) -> None:
        """Simulate a failure removing a journal or empty kit directory.

        Raises:
            BaseException: Injected error of the selected type.
        """
        if (
            destination == "journal" and path == root / transaction.JOURNAL
        ) or (destination == "prune" and path == root / manifest.KIT):
            raise error_type("injected directory cleanup failure")
        rmdir(path)

    patch.setattr(pathlib.Path, "unlink", fail_unlink)
    patch.setattr(pathlib.Path, "rmdir", fail_rmdir)


@pytest.mark.parametrize("destination", ["record", "journal", "prune"])
@pytest.mark.parametrize("error_type", [OSError, SystemExit])
def test_cleanup_failure_retains_committed_changes(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    destination: str,
    error_type: type[BaseException],
) -> None:
    """Cleanup failure or interruption never rolls back committed changes."""
    (tmp_path / "local").mkdir()
    baseline = _directories(tmp_path)
    target = project.Project(tmp_path)
    target.plan_init(_SELECTION, _content()).execute()
    installed = target.installed_manifest()
    assert installed is not None
    plan = target.plan_exit(installed, eject=False)

    with monkeypatch.context() as scoped:
        _fail_cleanup(scoped, tmp_path, destination, error_type)
        if error_type is SystemExit:
            with pytest.raises(SystemExit):
                plan.execute()
        else:
            assert (
                cli.main(["uninstall", "--project", str(tmp_path), "--apply"])
                == 0
            )
            output = capsys.readouterr()
            assert "Complete." in output.out
            assert "Warning: Changes committed" in output.err

    assert transaction.pending(tmp_path)
    assert _tree(tmp_path).keys() <= {transaction._COMMITTED}
    args = ["recover", "--project", str(tmp_path)]
    assert cli.main(args) == 0
    assert "Finish transaction cleanup." in capsys.readouterr().out
    assert cli.main([*args, "--apply"]) == 0
    assert _tree(tmp_path) == {}
    assert _directories(tmp_path) == baseline


def test_failure_creating_kit_children(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recover directories created before a later directory creation fails."""
    plan = project.Project(tmp_path).plan_init(_SELECTION, _content())
    original = pathlib.Path.mkdir

    def fail(
        path: pathlib.Path,
        mode: int = 0o777,
        parents: bool = False,
        exist_ok: bool = False,
    ) -> None:
        """Fail directory creation after the kit root has been created.

        Raises:
            OSError: Injected directory creation failure.
        """
        if path == tmp_path / manifest.KIT / "workflow":
            raise OSError("injected child mkdir failure")
        original(path, mode, parents, exist_ok)

    monkeypatch.setattr(pathlib.Path, "mkdir", fail)
    with pytest.raises(OSError, match="injected child mkdir failure"):
        plan.execute()
    assert not list(tmp_path.iterdir())

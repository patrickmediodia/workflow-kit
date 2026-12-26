"""Check every line that status prints, with and without a release check."""

import pathlib
from unittest import mock

import pytest

from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import releases
from workflow_kit.manager import roles

_SOURCE = pathlib.Path(__file__).resolve().parents[2]
_PIN = releases.ReleasePin("v0.2.0", "b" * 40)
_INSTALLED = f"Installed: v0.2.0 ({'b' * 40})"
_MATCHES = "Managed files and marker match the manifest."
_REFRESH = "To create or refresh worker roles, run: workflow-kit roles --apply"
_EDITED = "Modified: .workflow-kit/workflow/README.md"
_REMOVED = "Missing: .claude/agents/verifier.md"
_OUTDATED = "Not created: .claude/agents/verifier.md"


def _release(version: str) -> release_catalog.Release:
    return release_catalog.Release(version, f"Approved-Commit: {_PIN.commit}")


def _content(
    pin: releases.ReleasePin, components: tuple[str, ...]
) -> dict[str, bytes]:
    selection = manifest.Selection(pin, components)
    paths = [
        *manifest.selected_paths(selection),
        *roles.sources(selection.hosts),
    ]
    if selection.github_reads:
        paths.extend(permissions.sources(selection.hosts))
    return {source: (_SOURCE / source).read_bytes() for source in paths}


@pytest.fixture(autouse=True)
def published(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Publish releases whose files are the current sources.

    Returns:
        The published versions, which the test can change.
    """
    versions = [_PIN.version]
    monkeypatch.setattr(
        release_catalog,
        "list_releases",
        lambda: tuple(_release(version) for version in versions),
    )
    monkeypatch.setattr(releases, "load_release", _content)
    return versions


def _run(
    capsys: pytest.CaptureFixture[str], root: pathlib.Path, *args: str
) -> list[str]:
    capsys.readouterr()
    assert cli.main([*args, "--project", str(root)]) == 0
    return capsys.readouterr().out.splitlines()


@pytest.mark.parametrize(
    ("options", "lines"),
    [
        ((), ["Hosts: none", "Components: default", _MATCHES]),
        (
            ("--templates", "--github", "--host", "codex", "claude"),
            [
                "Hosts: codex, claude",
                "Components: templates, github",
                _MATCHES,
            ],
        ),
        (
            ("--host", "claude", "--local-roles", "--github-reads"),
            [
                "Hosts: claude",
                "Local roles: yes",
                "GitHub reads: yes",
                "Components: default",
                _MATCHES,
            ],
        ),
    ],
)
def test_status_of_an_installation(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
    lines: list[str],
) -> None:
    """Show the pin, each choice and the state of the managed files."""
    _run(capsys, tmp_path, "init", "--apply", *options)
    assert _run(capsys, tmp_path, "status") == [_INSTALLED, *lines]


@pytest.mark.parametrize(
    ("local", "changes", "lines"),
    [
        (False, (True, False), [_EDITED]),
        (False, (False, True), [_REMOVED]),
        (True, (True, False), [_EDITED]),
        (True, (False, True), [_OUTDATED, _REFRESH]),
        (True, (True, True), [_EDITED, _OUTDATED, _REFRESH]),
    ],
)
def test_status_of_changed_files(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    local: bool,
    changes: tuple[bool, bool],
    lines: list[str],
) -> None:
    """Report drift before outdated local roles, and how to refresh them."""
    options = ("--local-roles",) if local else ()
    _run(capsys, tmp_path, "init", "--apply", "--host", "claude", *options)
    edited, removed = changes
    if edited:
        (tmp_path / ".workflow-kit/workflow/README.md").write_bytes(b"Edit\n")
    if removed:
        (tmp_path / ".claude/agents/verifier.md").unlink()
    output = _run(capsys, tmp_path, "status")
    assert output[output.index("Components: default") + 1 :] == lines


@pytest.mark.parametrize(
    ("files", "lines"),
    [
        ({}, ["Workflow Kit is not installed."]),
        (
            {"LICENSE.workflow-kit": "license", "workflow/README.md": "index"},
            [
                "Workflow Kit is not installed.",
                (
                    "Possible copy-based adoption: "
                    "LICENSE.workflow-kit, workflow/README.md"
                ),
            ],
        ),
    ],
)
def test_status_without_an_installation(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    lines: list[str],
) -> None:
    """Name possible copies of an earlier adoption."""
    for name, source in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = b"license"
        if source == "index":
            data = (_SOURCE / name).read_bytes()
        path.write_bytes(data)
    assert _run(capsys, tmp_path, "status") == lines


@pytest.mark.parametrize(
    ("given", "lines"),
    [
        ((False, []), ["No published stable releases."]),
        ((False, ["v0.3.0"]), ["Latest published release: v0.3.0"]),
        ((True, []), ["No published stable releases."]),
        ((True, ["v0.1.0"]), ["Latest published release: v0.1.0"]),
        ((True, ["v0.2.0"]), ["Latest published release: v0.2.0"]),
        (
            (True, ["v0.2.0", "v0.10.0"]),
            ["Latest published release: v0.10.0", "Update available."],
        ),
    ],
)
def test_status_release_check(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    published: list[str],
    given: tuple[bool, list[str]],
    lines: list[str],
) -> None:
    """After the local state, report the latest release and any update."""
    installed, versions = given
    if installed:
        _run(capsys, tmp_path, "init", "--apply")
    local = _run(capsys, tmp_path, "status")
    published[:] = versions
    assert _run(capsys, tmp_path, "status", "--check") == local + lines


def test_failed_release_check_still_reports_the_local_state(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The local state is printed before the releases are fetched."""
    local = _run(capsys, tmp_path, "status")
    offline = mock.Mock(side_effect=OSError("offline"))
    monkeypatch.setattr(release_catalog, "list_releases", offline)
    assert cli.main(["status", "--check", "--project", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert output.out.splitlines() == local
    assert output.err == "Error: offline\n"

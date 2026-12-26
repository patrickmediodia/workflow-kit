"""Exercise release discovery, provenance and the manager entry point."""

from collections.abc import Sequence
import functools
import pathlib
import subprocess
from unittest import mock

import pytest

from scripts import init
from workflow_kit.manager import catalog as release_catalog
from workflow_kit.manager import cli
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles

_SHA = "a" * 40
_OTHER_SHA = "b" * 40
_UNSUPPORTED = "Unsupported workflow documentation layout."
_ROLE_SOURCES = (
    "adapters/roles.toml",
    "adapters/codex/role.tmpl",
    "adapters/claude/role.tmpl",
)


def _metadata(
    version: str,
    *,
    draft: bool = False,
    prerelease: bool = False,
    published: str | None = "2026-12-22T00:00:00Z",
) -> dict[str, object]:
    """Construct a release record shaped like the public GitHub response.

    Returns:
        Mock GitHub release metadata.
    """
    return {
        "tag_name": version,
        "draft": draft,
        "prerelease": prerelease,
        "published_at": published,
        "body": f"Approved-Commit: {_SHA}",
    }


def test_catalog_pagination_and_order() -> None:
    """Every page contributes only published stable versions."""
    calls: list[int] = []

    def fetch(page: int) -> tuple[object, bool]:
        """Return intentionally shuffled release metadata.

        Returns:
            The release records and whether another page is available.
        """
        calls.append(page)
        if page == 1:
            return [
                _metadata("v0.9.2"),
                _metadata("v8.0.0", draft=True),
                _metadata("v9.0.0", prerelease=True),
                _metadata("v6.0.0-beta"),
            ], True
        return [
            _metadata("v0.10.0"),
            _metadata("v1.0.0"),
            _metadata("v3.0.0", published=None),
        ], False

    catalog = release_catalog.list_releases(fetch)
    assert calls == [1, 2]
    assert [release.version for release in catalog] == [
        "v1.0.0",
        "v0.10.0",
        "v0.9.2",
    ]
    assert release_catalog.select_release(catalog) == catalog[0]
    assert release_catalog.select_release(catalog, "v0.9.2") == catalog[2]
    with pytest.raises(releases.ReleaseError, match="unavailable"):
        release_catalog.select_release(catalog, "v2.0.0")


@pytest.mark.parametrize(
    "contents",
    [
        {"message": "rate limit"},
        [{"tag_name": "v0.1.0"}],
        [_metadata("v0.1.0"), _metadata("v0.1.0")],
        ["unexpected"],
    ],
)
def test_catalog_rejects_unexpected_response(contents: object) -> None:
    """Malformed and ambiguous catalog responses fail closed."""
    with pytest.raises(releases.ReleaseError):
        release_catalog.list_releases(lambda _: (contents, False))


def test_catalog_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Network failure provides a release error instead of a partial list."""

    def offline(*_args: object, **_kwargs: object) -> None:
        """Simulate a failed HTTP connection.

        Raises:
            OSError: The fixture network is unavailable.
        """
        raise OSError("offline")

    monkeypatch.setattr("urllib.request.urlopen", offline)
    with pytest.raises(releases.ReleaseError, match="Could not read"):
        release_catalog.list_releases()


@pytest.mark.parametrize(
    ("notes", "explicit", "expected"),
    [
        (f"Approved-Commit: {_SHA}", None, _SHA),
        ("old record", _SHA, _SHA),
        (f"Approved-Commit: {_SHA}", _SHA, _SHA),
    ],
)
def test_approved_pin(notes: str, explicit: str | None, expected: str) -> None:
    """New release notes and explicit pins support both record formats."""
    record = release_catalog.Release("v0.1.0", notes)
    assert release_catalog.approved_pin(
        record, explicit
    ) == releases.ReleasePin("v0.1.0", expected)


@pytest.mark.parametrize(
    ("notes", "explicit", "message"),
    [
        ("", None, "Supply the full maintainer-approved"),
        ("Approved-Commit: main", None, "Invalid Approved-Commit"),
        ("Approved-Commit: invalid", _SHA, "Invalid Approved-Commit"),
        (f"Approved-Commit: {_SHA}", _OTHER_SHA, "Supplied SHA conflicts"),
        (
            f"Approved-Commit: {_SHA}\nApproved-Commit: {_SHA}",
            None,
            "multiple Approved-Commit fields",
        ),
        ("", "short", "full lowercase 40-character SHA"),
    ],
    ids=[
        "-None",
        "Approved-Commit: main-None",
        f"Approved-Commit: invalid-{_SHA}",
        f"Approved-Commit: {_SHA}-{_OTHER_SHA}",
        "notes4-None",
        "-short",
    ],
)
def test_reject_unapproved_pin(
    notes: str, explicit: str | None, message: str
) -> None:
    """Approval must establish one full commit identifier."""
    with pytest.raises(releases.ReleaseError, match=message):
        release_catalog.approved_pin(
            release_catalog.Release("v0.1.0", notes), explicit
        )


@pytest.mark.parametrize("version", ["main", "v01.2.3", "v1.0.0-beta", "-bad"])
def test_reject_invalid_tag(version: str) -> None:
    """Invalid stable tags cannot enter the acquisition API."""
    with pytest.raises(releases.ReleaseError):
        releases.ReleasePin(version, _SHA)


def _git(repository: pathlib.Path, *args: str) -> str:
    """Run a fixture Git command.

    Returns:
        Decoded standard output.
    """
    return subprocess.check_output(
        [
            "git",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "tag.gpgsign=false",
            *args,
        ],
        cwd=repository,
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def _commit(repository: pathlib.Path, message: str) -> str:
    """Commit fixture paths.

    Returns:
        Commit identifier of the new source version.
    """
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", message)
    return _git(repository, "rev-parse", "HEAD")


def _write_paths(repository: pathlib.Path, paths: Sequence[str]) -> None:
    """Write distinguishable fixture bytes at each expected source path."""
    for name in paths:
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())


def _fixture_repository(repository: pathlib.Path) -> str:
    """Create a release with every file that can be installed.

    Returns:
        Commit identifier of the initial source version.
    """
    _git(repository, "init")
    _write_paths(
        repository,
        (
            *releases.BASE_FILES,
            *releases.WORKER_TEMPLATES,
            *releases.GITHUB_TEMPLATES,
            *_ROLE_SOURCES,
        ),
    )
    return _commit(repository, "source fixture")


def _serve(
    monkeypatch: pytest.MonkeyPatch, repository: pathlib.Path, commit: str
) -> None:
    """Publish a fixture commit as the only release."""
    _git(repository, "tag", "v0.1.0")
    record = release_catalog.Release("v0.1.0", f"Approved-Commit: {commit}")
    monkeypatch.setattr(release_catalog, "list_releases", lambda: (record,))
    monkeypatch.setattr(
        releases,
        "load_release",
        functools.partial(releases.load_release, remote=str(repository)),
    )


def test_files_match_standalone_installer() -> None:
    """Keep standalone adoption and manager source selection aligned."""
    assert set(releases.BASE_FILES) == {source for source, _ in init.BASE_FILES}
    assert releases.WORKER_TEMPLATES == init.WORKER_TEMPLATES
    assert releases.GITHUB_TEMPLATES == init.GITHUB_TEMPLATES


def test_load_lightweight_and_annotated_tags(tmp_path: pathlib.Path) -> None:
    """Acquisition selects pinned Git content from both tag types."""
    commit = _fixture_repository(tmp_path)
    _git(tmp_path, "tag", "v0.1.0")
    (tmp_path / "AGENTS.md").write_bytes(b"Second release")
    second_commit = _commit(tmp_path, "second release")
    _git(tmp_path, "tag", "-a", "v0.2.0", "-m", "second")
    (tmp_path / "AGENTS.md").write_bytes(b"Uncommitted local content")

    first = releases.load_release(
        releases.ReleasePin("v0.1.0", commit), remote=str(tmp_path)
    )
    second = releases.load_release(
        releases.ReleasePin("v0.2.0", second_commit),
        ("templates", "github", "codex", "claude"),
        remote=str(tmp_path),
    )

    assert first == {path: path.encode() for path in releases.BASE_FILES}
    assert set(second) == {
        *releases.BASE_FILES,
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
        *_ROLE_SOURCES,
    }
    assert second["AGENTS.md"] == b"Second release"


@pytest.mark.parametrize(
    "removed, hosts, reported",
    [
        ("adapters/claude/role.tmpl", ("codex",), None),
        ("adapters/claude/role.tmpl", ("codex", "claude"), "claude"),
        ("adapters/codex/role.tmpl", ("codex",), "codex"),
        ("adapters/roles.toml", ("codex", "claude"), "codex or claude"),
        ("adapters/roles.toml", (), None),
    ],
)
def test_release_without_role_sources(
    tmp_path: pathlib.Path,
    removed: str,
    hosts: tuple[str, ...],
    reported: str | None,
) -> None:
    """Name the release and only the hosts it has no roles for."""
    _fixture_repository(tmp_path)
    (tmp_path / removed).unlink()
    commit = _commit(tmp_path, "remove role source")
    _git(tmp_path, "tag", "v0.1.0")
    pin = releases.ReleasePin("v0.1.0", commit)
    if reported is None:
        loaded = releases.load_release(pin, hosts, remote=str(tmp_path))
        assert set(roles.sources(hosts)) <= set(loaded)
        return
    with pytest.raises(releases.ReleaseError) as caught:
        releases.load_release(pin, hosts, remote=str(tmp_path))
    assert str(caught.value) == (
        f"v0.1.0 has no worker roles for {reported} that this version can "
        "install. Choose a newer release, or select it without roles: "
        "--host none with init or use."
    )


def test_reject_moved_and_missing_tags(tmp_path: pathlib.Path) -> None:
    """The requested tag must exist and point at the approved SHA."""
    commit = _fixture_repository(tmp_path)
    _git(tmp_path, "tag", "v0.1.0")
    (tmp_path / "AGENTS.md").write_bytes(b"Second release")
    _commit(tmp_path, "second release")
    _git(tmp_path, "tag", "-f", "v0.1.0")
    with pytest.raises(releases.ReleaseError, match="no longer resolves"):
        releases.load_release(
            releases.ReleasePin("v0.1.0", commit), remote=str(tmp_path)
        )
    with pytest.raises(releases.ReleaseError, match="fetch failed"):
        releases.load_release(
            releases.ReleasePin("v0.2.0", commit), remote=str(tmp_path)
        )


@pytest.fixture
def project_for_damaged_release(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    change: str,
) -> pathlib.Path:
    """Publish a release with one path that is damaged as named.

    Returns:
        An empty project to install it in.
    """
    remote = tmp_path / "remote"
    remote.mkdir()
    _fixture_repository(remote)
    target = remote / path
    if change == "extra":
        target.write_bytes(b"Unknown guide")
    elif change == "moved":
        (remote / "guides").mkdir()
        target.rename(remote / "guides/workflow")
    else:
        original = remote / "original"
        target.rename(original)
        if change == "linked":
            target.symlink_to(original)
    _serve(monkeypatch, remote, _commit(remote, change))
    root = tmp_path / "project"
    root.mkdir()
    return root


@pytest.mark.parametrize(
    "path, change, message",
    [
        ("AGENTS.md", "missing", "Missing release file: AGENTS.md"),
        ("LICENSE", "linked", "Expected a regular file: LICENSE"),
        ("workflow/README.md", "missing", _UNSUPPORTED),
        ("workflow/handoff.md", "missing", _UNSUPPORTED),
        ("workflow/lenses/security.md", "missing", _UNSUPPORTED),
        ("workflow/lenses", "missing", _UNSUPPORTED),
        ("workflow/local.md", "extra", _UNSUPPORTED),
        ("workflow/lenses/local.md", "extra", _UNSUPPORTED),
        ("workflow/README.md", "linked", "Expected a regular file"),
        ("workflow/review.md", "linked", "Expected a regular file"),
        ("workflow/lenses/testing.md", "linked", "Expected a regular file"),
        ("workflow/lenses", "linked", _UNSUPPORTED),
        ("workflow", "linked", _UNSUPPORTED),
        ("workflow", "moved", _UNSUPPORTED),
        ("workflow/templates/review.md", "missing", "Missing release file"),
        ("workflow/templates/review.md", "linked", "Expected a regular file"),
    ],
)
def test_unsupported_release_files(
    project_for_damaged_release: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    message: str,
) -> None:
    """Refuse missing, extra, linked and moved files, and install nothing."""
    root = project_for_damaged_release
    command = ["init", "--project", str(root), "--templates", "--apply"]
    assert cli.main(command) == 1

    assert message in capsys.readouterr().err
    assert not list(root.iterdir())


def test_unknown_template_is_left_out(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A template that this version does not know is not part of the guides."""
    remote = tmp_path / "remote"
    remote.mkdir()
    _fixture_repository(remote)
    (remote / "workflow/templates/local.md").write_bytes(b"Unknown template")
    _serve(monkeypatch, remote, _commit(remote, "extra template"))
    root = tmp_path / "project"
    root.mkdir()

    command = ["init", "--project", str(root), "--templates", "--apply"]
    assert cli.main(command) == 0

    installed = root / ".workflow-kit/workflow/templates"
    assert {path.name for path in installed.iterdir()} == {
        "dispatch.md",
        "handoff.md",
        "review.md",
    }


def test_cli_lists_versions(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The console command presents the release catalog."""
    monkeypatch.setattr(
        release_catalog,
        "list_releases",
        lambda: (release_catalog.Release("v2.0.0", ""),),
    )
    assert cli.main(["versions"]) == 0
    assert capsys.readouterr().out == "v2.0.0\n"


@pytest.mark.parametrize("failure", [ValueError, OSError, KeyboardInterrupt])
def test_stopped_command_reports_the_error(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    failure: type[BaseException],
) -> None:
    """A refusal, a system error or an interrupt is printed, not raised."""
    with mock.patch.object(project, "Project", side_effect=failure("stop")):
        try:
            code = cli.main(["status", "--project", str(tmp_path)])
        except KeyboardInterrupt:
            pytest.fail("The interrupt escaped")
    assert code == 1
    assert capsys.readouterr().err == "Error: stop\n"


def test_versions_opens_no_project() -> None:
    """Listing releases works whatever the current directory holds."""
    with (
        mock.patch.object(project, "Project", side_effect=OSError("opened")),
        mock.patch.object(release_catalog, "list_releases", return_value=[]),
    ):
        assert cli.main(["versions"]) == 0

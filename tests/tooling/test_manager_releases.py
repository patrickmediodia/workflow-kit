"""Exercise release discovery, provenance and the manager entry point."""

from collections.abc import Sequence
import pathlib
import shutil
import subprocess

import pytest

from scripts import init
from workflow_kit.manager import cli
from workflow_kit.manager import releases
from workflow_kit.manager import roles

_SHA = "a" * 40
_OTHER_SHA = "b" * 40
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

    catalog = releases.list_releases(fetch)
    assert calls == [1, 2]
    assert [release.version for release in catalog] == [
        "v1.0.0",
        "v0.10.0",
        "v0.9.2",
    ]
    assert releases.select_release(catalog) == catalog[0]
    assert releases.select_release(catalog, "v0.9.2") == catalog[2]
    with pytest.raises(releases.ReleaseError, match="unavailable"):
        releases.select_release(catalog, "v2.0.0")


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
        releases.list_releases(lambda _: (contents, False))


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
        releases.list_releases()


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
    record = releases.Release("v0.1.0", notes)
    assert releases.approved_pin(record, explicit) == releases.ReleasePin(
        "v0.1.0", expected
    )


@pytest.mark.parametrize(
    ("notes", "explicit"),
    [
        ("", None),
        ("Approved-Commit: main", None),
        ("Approved-Commit: invalid", _SHA),
        (f"Approved-Commit: {_SHA}", _OTHER_SHA),
        (f"Approved-Commit: {_SHA}\nApproved-Commit: {_SHA}", None),
        ("", "short"),
    ],
)
def test_reject_unapproved_pin(notes: str, explicit: str | None) -> None:
    """Approval must establish one full commit identifier."""
    with pytest.raises(releases.ReleaseError):
        releases.approved_pin(releases.Release("v0.1.0", notes), explicit)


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
    """Create a release using the established file layout.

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


def test_current_layout_matches_standalone_installer() -> None:
    """Keep standalone adoption and manager source selection aligned."""
    assert set(releases.LAYOUTS[-1]) == {
        source for source, _ in init.BASE_FILES
    }
    assert releases.WORKER_TEMPLATES == init.WORKER_TEMPLATES
    assert releases.GITHUB_TEMPLATES == init.GITHUB_TEMPLATES
    assert init.CODEX_GITHUB_READ_RULES not in roles.sources(roles.HOSTS)


def test_load_lightweight_and_annotated_tags(tmp_path: pathlib.Path) -> None:
    """Acquisition selects pinned Git content from both tag types."""
    commit = _fixture_repository(tmp_path)
    _git(tmp_path, "tag", "v0.1.0")
    (tmp_path / "AGENTS.md").write_bytes(b"Second release")
    _write_paths(tmp_path, releases.LENS_FILES)
    second_commit = _commit(tmp_path, "second release")
    _git(tmp_path, "tag", "-a", "v0.2.0", "-m", "second")
    _write_paths(tmp_path, (releases.CLEANUP_FILE, releases.HANDOFF_FILE))
    third_commit = _commit(tmp_path, "third release")
    _git(tmp_path, "tag", "v0.3.0")
    (tmp_path / "AGENTS.md").write_bytes(b"Uncommitted local content")

    first = releases.load_release(
        releases.ReleasePin("v0.1.0", commit), remote=str(tmp_path)
    )
    second = releases.load_release(
        releases.ReleasePin("v0.2.0", second_commit),
        ("templates", "github", "codex", "claude"),
        remote=str(tmp_path),
    )
    third = releases.load_release(
        releases.ReleasePin("v0.3.0", third_commit), remote=str(tmp_path)
    )

    assert first == {path: path.encode() for path in releases.BASE_FILES}
    assert set(second) == {
        *releases.BASE_FILES,
        *releases.LENS_FILES,
        *releases.WORKER_TEMPLATES,
        *releases.GITHUB_TEMPLATES,
        *_ROLE_SOURCES,
    }
    assert second["AGENTS.md"] == b"Second release"
    assert set(third) == {
        *releases.BASE_FILES,
        *releases.LENS_FILES,
        releases.CLEANUP_FILE,
        releases.HANDOFF_FILE,
    }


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


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "symlink",
        "new-module",
        "partial-lenses",
        "unsafe-lens",
        "unknown-lens",
        "handoff-without-cleanup",
        "handoff-without-lenses",
        "handoff-with-partial-lenses",
        "handoff-with-unknown",
        "unsafe-handoff",
    ],
)
def test_unsupported_layout(tmp_path: pathlib.Path, change: str) -> None:
    """Reject missing core paths, links and unexpected workflow modules."""
    _fixture_repository(tmp_path)
    if change == "missing":
        (tmp_path / "AGENTS.md").unlink()
    elif change == "symlink":
        source = tmp_path / "LICENSE"
        source.unlink()
        source.symlink_to("AGENTS.md")
    elif change == "new-module":
        (tmp_path / "docs/workflow/unknown.md").write_bytes(b"unknown")
    elif "handoff" in change:
        _write_paths(tmp_path, releases.LAYOUTS[-1])
        handoff = tmp_path / releases.HANDOFF_FILE
        if change == "handoff-without-cleanup":
            (tmp_path / releases.CLEANUP_FILE).unlink()
        elif change == "handoff-without-lenses":
            shutil.rmtree(tmp_path / "docs/workflow/lenses")
        elif change == "handoff-with-partial-lenses":
            (tmp_path / releases.LENS_FILES[0]).unlink()
        elif change == "handoff-with-unknown":
            handoff.with_name("unknown.md").write_bytes(b"unknown")
        else:
            handoff.unlink()
            handoff.symlink_to("review.md")
    else:
        _write_paths(tmp_path, releases.LENS_FILES)
        lens = tmp_path / releases.LENS_FILES[0]
        if change == "partial-lenses":
            lens.unlink()
        elif change == "unsafe-lens":
            lens.unlink()
            lens.symlink_to("compatibility.md")
        else:
            lens.with_name("unknown.md").write_bytes(b"unknown")
    commit = _commit(tmp_path, change)
    _git(tmp_path, "tag", "v0.1.0")
    with pytest.raises(releases.ReleaseError):
        releases.load_release(
            releases.ReleasePin("v0.1.0", commit), remote=str(tmp_path)
        )


def test_cli_lists_versions(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The console command presents the release catalog."""
    monkeypatch.setattr(
        releases,
        "list_releases",
        lambda: (releases.Release("v2.0.0", ""),),
    )
    assert cli.main(["versions"]) == 0
    assert capsys.readouterr().out == "v2.0.0\n"

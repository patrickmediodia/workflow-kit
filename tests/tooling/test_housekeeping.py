"""Check inventory and cleanup primitives in disposable repositories."""

import hashlib
import os
import pathlib
import shutil
import subprocess

import pytest

from workflow_kit import housekeeping


def _git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", *args],
        cwd=repo,
        stderr=subprocess.STDOUT,
        text=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        },
    ).strip()


@pytest.fixture
def repository(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a main branch with one commit.

    Returns:
        Path of the disposable repository.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    (repo / "tracked").write_text("initial")
    _git(repo, "add", "tracked")
    _git(repo, "commit", "-m", "initial")
    return repo


def _snapshot(
    root: pathlib.Path,
) -> dict[pathlib.Path, tuple[str, int]]:
    return {
        path.relative_to(root): (
            hashlib.sha256(path.read_bytes()).hexdigest()
            if path.is_file()
            else "directory",
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
    }


def test_inventory_is_read_only(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """List merged, detached, locked and prunable resources without mutation."""
    repo = repository
    linked = repo.parent / "path with space\nand newline"
    stale = repo.parent / "stale"
    detached = repo.parent / "detached"
    _git(repo, "worktree", "add", "--detach", str(detached))
    _git(repo, "worktree", "add", "-b", "merged", str(linked))
    _git(repo, "worktree", "add", "-b", "old", str(stale))
    _git(repo, "branch", "free")
    _git(repo, "branch", "release/main")
    _git(repo, "worktree", "lock", str(linked))
    shutil.rmtree(stale)
    (linked / "untracked").write_text("retain")
    before = _snapshot(repo.parent)

    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    output = capsys.readouterr().out
    assert "path with space\\nand newline" in output
    assert "skipped (locked)" in output
    assert "refs/heads/merged" in next(
        line for line in output.splitlines() if "path with space" in line
    )
    assert "skipped (attached merged branch unverified)" in next(
        line for line in output.splitlines() if str(detached) in line
    )
    assert "candidate (PR, ownership and dependencies unverified)" in next(
        line
        for line in output.splitlines()
        if "refs/heads/release/main" in line
    )
    assert "candidate registration" in output
    assert "refs/heads/free" in output
    assert "candidate (registered worktree must be resolved first)" in output
    assert "no network lookups or file status checks" in output
    assert _snapshot(repo.parent) == before


def test_inventory_skips_unmerged(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Keep divergent tips and default branch separate from candidates."""
    repo = repository
    _git(repo, "switch", "-c", "ahead")
    (repo / "tracked").write_text("change")
    _git(repo, "commit", "-am", "ahead")
    _git(repo, "switch", "main")
    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    lines = capsys.readouterr().out.splitlines()
    ahead = next(line for line in lines if "refs/heads/ahead" in line)
    assert "skipped (integration unverified)" in ahead
    main = next(
        line for line in lines if line.startswith("  'refs/heads/main'")
    )
    assert "skipped (symbolic ref or main)" in main


def test_requires_dry_run(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse invocation without explicit dry-run or with an apply flag."""
    for args in ([], ["--dry-run", "--apply"]):
        with pytest.raises(SystemExit) as raised:
            housekeeping.main(["--repo", str(repository), *args])
        assert raised.value.code == 2
    assert capsys.readouterr().out == ""


def test_inventory_error(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report an inaccessible checkout as an incomplete inventory."""
    assert housekeeping.main(["--dry-run", "--repo", str(tmp_path / "x")]) == 1
    assert "Inventory incomplete" in capsys.readouterr().err


def test_inventory_uses_requested_root(
    repository: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Git context from another repository cannot redirect the preview."""
    repo = repository
    other = repo.parent / "other"
    other.mkdir()
    _git(other, "init", "-b", "other-only")
    _git(repo, "branch", "requested-only")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    monkeypatch.setenv("GIT_COMMON_DIR", str(other / ".git"))
    before = _snapshot(repo.parent)

    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    output = capsys.readouterr().out
    assert f"Repository root: {str(repo)!a}" in output
    assert "refs/heads/requested-only" in output
    assert "other-only" not in output
    assert _snapshot(repo.parent) == before


def test_inventory_rejects_parent_discovery(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Reject a directory inside a repository when selected as its root."""
    nested = repository / "nested"
    nested.mkdir()
    assert housekeeping.main(["--dry-run", "--repo", str(nested)]) == 1
    captured = capsys.readouterr()
    assert "Expected repository root" in captured.err
    assert "Inventory incomplete" in captured.err
    assert not captured.out


def test_inventory_supports_bare_and_linked_roots(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Resolve each supported checkout or bare repository to its exact root."""
    linked = repository.parent / "linked"
    bare = repository.parent / "bare"
    _git(repository, "worktree", "add", "-b", "linked", str(linked))
    _git(repository, "clone", "--bare", str(repository), str(bare))
    for root in (linked, bare):
        assert housekeeping.main(["--dry-run", "--repo", str(root)]) == 0
        assert f"Repository root: {str(root)!a}" in capsys.readouterr().out


def test_inventory_disables_git_tracing(
    repository: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Prevent trace files from inherited environment and global settings."""
    repo = repository
    config_file = repo.parent / "global.gitconfig"
    trace_file = repo / "trace.log"
    trace2_file = repo / "trace2.log"
    _git(
        repo,
        "config",
        "--file",
        str(config_file),
        "trace2.normalTarget",
        str(trace2_file),
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config_file))
    monkeypatch.setenv("GIT_TRACE", str(trace_file))
    before = _snapshot(repo.parent)

    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    assert "No changes applied" in capsys.readouterr().out
    assert _snapshot(repo.parent) == before


def test_inventory_discloses_broken_ref(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Expose Git's warning even when the metadata command exits zero."""
    repo = repository
    (repo / ".git/refs/heads/broken").write_text("garbage\n")
    before = _snapshot(repo.parent)
    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 1
    captured = capsys.readouterr()
    assert "Inventory incomplete" in captured.err
    assert "ignoring broken ref" in captured.err
    assert "refs/heads/broken" in captured.err
    assert "No changes applied" not in captured.out
    assert _snapshot(repo.parent) == before


def test_inventory_discloses_possible_ref_omissions(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Disclose a partial view even when Git silently omits a dangling ref."""
    repo = repository
    _git(
        repo,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        "refs/remotes/origin/missing",
    )
    before = _snapshot(repo.parent)

    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    output = capsys.readouterr().out
    assert (
        "Git may silently omit refs, including dangling symbolic refs" in output
    )
    assert "No changes applied" in output
    assert _snapshot(repo.parent) == before


@pytest.mark.parametrize("concealment", ["mtime", "filter"])
def test_raw_inspection_detects_hidden_changes(
    repository: pathlib.Path, concealment: str
) -> None:
    """The documented raw comparison detects changes normal status misses."""
    repo = repository
    tracked = repo / "tracked"
    if concealment == "mtime":
        _git(repo, "config", "core.trustctime", "false")
        os.utime(tracked, (1_000_000_000, 1_000_000_000))
        _git(repo, "update-index", "--refresh")
    else:
        _git(repo, "config", "filter.fixture.clean", "sed s/changed/initial/g")
        (repo / ".gitattributes").write_text("tracked filter=fixture\n")
        _git(repo, "add", ".gitattributes")
        _git(repo, "commit", "-m", "filter")
    previous = tracked.stat()
    tracked.write_text("changed")
    os.utime(tracked, ns=(previous.st_atime_ns, previous.st_mtime_ns))
    assert (
        _git(
            repo,
            "--no-optional-locks",
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--ignored",
            "--ignore-submodules=none",
        )
        == ""
    )
    oid = _git(repo, "rev-parse", "HEAD:tracked")
    assert (
        _git(repo, "--no-replace-objects", "cat-file", "blob", oid) == "initial"
    )
    assert tracked.read_bytes() == b"changed"
    assert _git(repo, "hash-object", "--no-filters", "tracked") != oid


def test_missing_registration_retains_staging(repository: pathlib.Path) -> None:
    """A prunable registration may still store an unpublished index entry."""
    repo = repository
    tree = repo.parent / "missing"
    _git(repo, "worktree", "add", "-b", "missing", str(tree))
    (tree / "tracked").write_text("unique staged content")
    _git(tree, "add", "tracked")
    registration = pathlib.Path(_git(tree, "rev-parse", "--absolute-git-dir"))
    shutil.rmtree(tree)
    head_oid = _git(repo, "rev-parse", "HEAD:tracked")
    staged = _git(repo, f"--git-dir={registration}", "ls-files", "--stage")
    index_oid = staged.split()[1]
    assert head_oid != index_oid
    cutoff = "2099-01-01T00:00:00Z"
    preview = _git(
        repo,
        "worktree",
        "prune",
        "--dry-run",
        "--verbose",
        f"--expire={cutoff}",
    )
    assert "worktrees/missing" in preview
    assert _git(repo, "cat-file", "blob", index_oid) == "unique staged content"
    assert (registration / "index").is_file()


def test_documented_cleanup_primitives(repository: pathlib.Path) -> None:
    """Check successful clean removal and exact expected remote deletion."""
    repo = repository
    remote = repo.parent / "remote"
    remote.mkdir()
    _git(remote, "init", "--bare", "-b", "main")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "origin", "main")
    feature = repo.parent / "feature"
    _git(repo, "worktree", "add", "-b", "ticket", str(feature))
    (feature / "tracked").write_text("feature")
    _git(feature, "commit", "-am", "ticket")
    head = _git(feature, "rev-parse", "HEAD")
    _git(feature, "push", "origin", "ticket")
    _git(repo, "merge", "--ff-only", head)
    _git(repo, "push", "origin", "main")
    _git(repo, "update-ref", "refs/remotes/origin/unrelated", head)
    _git(repo, "config", "fetch.prune", "true")
    _git(
        repo,
        "fetch",
        "--no-tags",
        "--no-prune",
        "--no-prune-tags",
        "--no-auto-maintenance",
        "--no-recurse-submodules",
        "--refmap=",
        "origin",
        "refs/heads/main",
    )
    _git(
        repo,
        "--no-replace-objects",
        "merge-base",
        "--is-ancestor",
        head,
        "FETCH_HEAD",
    )
    assert _git(repo, "rev-parse", "refs/remotes/origin/unrelated") == head
    assert _git(feature, "status", "--porcelain", "--ignored") == ""
    _git(repo, "worktree", "remove", str(feature))
    _git(repo, "branch", "-d", "--", "ticket")
    _git(
        repo,
        "push",
        "--no-mirror",
        "--no-follow-tags",
        "--no-prune",
        "--recurse-submodules=no",
        f"--force-with-lease=refs/heads/ticket:{head}",
        "origin",
        ":refs/heads/ticket",
    )
    assert _git(repo, "ls-remote", "origin", "refs/heads/ticket") == ""
    assert _git(repo, "branch", "--list", "ticket") == ""
    assert not feature.exists()


def test_guarded_remote_deletion_refuses_changed_tip(
    repository: pathlib.Path,
) -> None:
    """Retain the advanced remote tip after a lease rejection."""
    repo = repository
    remote = repo.parent / "remote"
    remote.mkdir()
    _git(remote, "init", "--bare", "-b", "main")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "switch", "-c", "ticket")
    old = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "ticket")
    (repo / "tracked").write_text("advanced")
    _git(repo, "commit", "-am", "advance")
    _git(repo, "push", "origin", "ticket")
    new = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(subprocess.CalledProcessError):
        _git(
            repo,
            "push",
            "--no-mirror",
            "--no-follow-tags",
            "--no-prune",
            "--recurse-submodules=no",
            f"--force-with-lease=refs/heads/ticket:{old}",
            "origin",
            ":refs/heads/ticket",
        )
    assert _git(remote, "rev-parse", "refs/heads/ticket") == new


def test_git_preserves_dirty_locked_worktree(repository: pathlib.Path) -> None:
    """Git refuses ordinary deletion of a dirty or locked linked worktree."""
    repo = repository
    tree = repo.parent / "feature"
    _git(repo, "worktree", "add", "-b", "ticket", str(tree))
    (tree / "local").write_text("local work")
    with pytest.raises(subprocess.CalledProcessError):
        _git(repo, "worktree", "remove", str(tree))
    assert (tree / "local").read_text() == "local work"
    (tree / "local").unlink()
    _git(repo, "worktree", "lock", str(tree))
    with pytest.raises(subprocess.CalledProcessError):
        _git(repo, "worktree", "remove", str(tree))
    assert tree.is_dir()


def test_worktree_ignored_files_visible(
    repository: pathlib.Path,
) -> None:
    """The pre-removal status check must expose ignored local content."""
    repo = repository
    (repo / ".gitignore").write_text("scratch\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore")
    tree = repo.parent / "feature"
    _git(repo, "worktree", "add", "-b", "ticket", str(tree))
    (tree / "scratch").write_text("local data")
    status = _git(
        tree,
        "--no-optional-locks",
        "status",
        "--porcelain",
        "--untracked-files=all",
        "--ignored",
        "--ignore-submodules=none",
    )
    assert status == "!! scratch"
    assert (tree / "scratch").read_text() == "local data"


def test_update_main_only_fast_forward(
    repository: pathlib.Path,
) -> None:
    """The documented fast-forward refuses divergence without overwriting."""
    repo = repository
    root = _git(repo, "rev-parse", "HEAD")
    _git(repo, "switch", "-c", "other")
    (repo / "tracked").write_text("remote data")
    _git(repo, "commit", "-am", "remote")
    remote_tip = _git(repo, "rev-parse", "HEAD")
    _git(repo, "switch", "main")
    _git(repo, "merge-base", "--is-ancestor", root, remote_tip)
    _git(
        repo,
        "merge",
        "--ff-only",
        "--no-autostash",
        "--no-overwrite-ignore",
        remote_tip,
    )
    assert _git(repo, "rev-parse", "HEAD") == remote_tip
    _git(repo, "switch", "-c", "divergent", root)
    (repo / "tracked").write_text("local data")
    _git(repo, "commit", "-am", "local")
    divergent = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(subprocess.CalledProcessError):
        _git(
            repo,
            "merge",
            "--ff-only",
            "--no-autostash",
            "--no-overwrite-ignore",
            remote_tip,
        )
    assert _git(repo, "rev-parse", "HEAD") == divergent
    assert (repo / "tracked").read_text() == "local data"


def test_remote_tracking_inventory(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Cached origin/main defines the displayed local ancestry comparison."""
    repo = repository
    head = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/remotes/origin/main", head)
    _git(repo, "update-ref", "refs/remotes/origin/old", head)
    _git(
        repo,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        "refs/remotes/origin/main",
    )
    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    output = capsys.readouterr().out
    assert "Local ancestry compared to 'refs/remotes/origin/main'" in output
    assert "'refs/remotes/origin/old'" in output
    assert "Current remote branches, PRs, protection" in output


def test_prune_preview_mixed_registrations(repository: pathlib.Path) -> None:
    """Detect unrelated registrations before any repository-wide pruning."""
    repo = repository
    for branch in ("ticket", "other"):
        tree = repo.parent / branch
        _git(repo, "worktree", "add", "-b", branch, str(tree))
        shutil.rmtree(tree)
    before = _snapshot(repo.parent)
    preview = _git(repo, "worktree", "prune", "--dry-run", "--verbose")
    assert "worktrees/ticket" in preview
    assert "worktrees/other" in preview
    assert _snapshot(repo.parent) == before


def test_squash_does_not_prove_head_ancestry(
    repository: pathlib.Path,
) -> None:
    """Integrated content alone does not establish preservation of the head."""
    repo = repository
    _git(repo, "switch", "-c", "ticket")
    (repo / "tracked").write_text("feature")
    _git(repo, "commit", "-am", "ticket")
    head = _git(repo, "rev-parse", "HEAD")
    _git(repo, "switch", "main")
    _git(repo, "merge", "--squash", "ticket")
    _git(repo, "commit", "-m", "squashed")
    assert (repo / "tracked").read_text() == "feature"
    with pytest.raises(subprocess.CalledProcessError) as rejected:
        _git(
            repo,
            "--no-replace-objects",
            "merge-base",
            "--is-ancestor",
            head,
            "main",
        )
    assert rejected.value.returncode == 1

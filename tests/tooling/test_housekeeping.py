"""Check inventory and cleanup primitives in disposable repositories."""

import hashlib
import os
import pathlib
import re
import shlex
import shutil
import subprocess

import pytest

from workflow_kit import housekeeping

_WORKFLOW = pathlib.Path(__file__).parents[2] / "docs/workflow"


def _execute(repo: pathlib.Path, command: list[str], **extra: str) -> str:
    return subprocess.check_output(
        command,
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
            **extra,
        },
    ).strip()


def _git(repo: pathlib.Path, *args: str) -> str:
    return _execute(repo, ["git", *args])


def _documented(
    repo: pathlib.Path,
    start: str,
    values: dict[str, str],
    guide: str = "cleanup.md",
    **extra: str,
) -> str:
    """Run the one command in a workflow guide that begins with `start`.

    Returns:
        The command's output.
    """
    text = (_WORKFLOW / guide).read_text()
    (match,) = re.finditer(rf"{re.escape(start)}\s", text)
    script = text[match.start() :].split("`")[0]
    if text[match.start() - 1] == "`":
        script = " ".join(script.split())  # Inline commands wrap as prose.
    for name, value in values.items():
        assert f"<{name}>" in script
        script = script.replace(f"<{name}>", shlex.quote(value))
    assert not re.search(r"<[\w-]+>", script)
    return _execute(repo, ["bash", "-c", script], **extra)


def _fetch(repo: pathlib.Path) -> str:
    """Fetch the base as documented.

    Returns:
        The only commit in `FETCH_HEAD`.
    """
    _documented(
        repo,
        "git -c fetch.writeCommitGraph=false fetch",
        {"remote": "origin", "base": "main"},
    )
    (line,) = (repo / ".git/FETCH_HEAD").read_text().splitlines()
    return line.split()[0]


def _status(tree: pathlib.Path) -> str:
    return _documented(tree, "git --no-optional-locks status", {})


def _remove_worktree(repo: pathlib.Path, tree: pathlib.Path) -> None:
    _documented(repo, "git worktree remove", {"path": str(tree)})


def _preview_prune(repo: pathlib.Path) -> str:
    return _documented(
        repo,
        "git worktree prune --dry-run",
        {"cutoff": "2099-01-01T00:00:00Z"},
    )


def _fast_forward(repo: pathlib.Path, commit: str) -> None:
    _documented(
        repo,
        "git --no-replace-objects -c maintenance.auto=false",
        {"fetched-sha": commit},
    )


def _delete_remote(repo: pathlib.Path, branch: str, commit: str) -> None:
    _documented(
        repo,
        "git push --no-mirror",
        {"remote": "origin", "branch": branch, "approved-sha": commit},
    )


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
    assert "skipped (branch detached or not verified as merged)" in next(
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
    assert "skipped (symbolic ref or default branch)" in main


def _commit(repo: pathlib.Path, content: str) -> str:
    (repo / "tracked").write_text(content)
    _git(repo, "commit", "-am", content)
    return _git(repo, "rev-parse", "HEAD")


def _diverge(repo: pathlib.Path) -> tuple[str, str]:
    """Commit separately to a new `upstream` branch and to `main`.

    Returns:
        The unpublished commit on `main` and the `upstream` tip.
    """
    _git(repo, "switch", "-c", "upstream")
    upstream = _commit(repo, "upstream")
    _git(repo, "switch", "main")
    return _commit(repo, "local work"), upstream


def _graft(repo: pathlib.Path, commit: str, parent: str) -> pathlib.Path:
    """Make Git report a false parent without its deprecation hint.

    Returns:
        Path of the graft file.
    """
    _git(repo, "config", "advice.graftFileDeprecated", "false")
    grafts = repo / ".git/info/grafts"
    grafts.write_text(f"{commit} {parent}\n")
    return grafts


def _preview_line(
    repo: pathlib.Path, ref: str, capsys: pytest.CaptureFixture[str]
) -> str:
    """Run the preview and require it to leave every file unchanged.

    Returns:
        The line reporting the ref.
    """
    before = _snapshot(repo.parent)
    assert housekeeping.main(["--dry-run", "--repo", str(repo)]) == 0
    assert _snapshot(repo.parent) == before
    return next(
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith(f"  '{ref}'")
    )


@pytest.mark.parametrize("linked", [False, True])
def test_inventory_rejects_grafted_ancestry(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    linked: bool,
) -> None:
    """A graft cannot present an unmerged branch as integrated."""
    repo = repository
    root = _git(repo, "rev-parse", "HEAD")
    _, upstream = _diverge(repo)
    _git(repo, "branch", "integrated", root)
    _graft(repo, _git(repo, "rev-parse", "HEAD"), upstream)
    selected = repo
    if linked:
        selected = repo.parent / "linked"
        _git(repo, "worktree", "add", "--detach", str(selected))
    for branch in ("upstream", "integrated"):
        line = _preview_line(selected, f"refs/heads/{branch}", capsys)
        assert "skipped (integration unverified)" in line


def test_inventory_rejects_shallow_ancestry(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Incomplete history cannot establish a cleanup candidate."""
    _commit(repository, "second")
    shallow = repository.parent / "shallow"
    _git(repository, "clone", "--depth=1", repository.as_uri(), str(shallow))
    _git(shallow, "branch", "free")
    line = _preview_line(shallow, "refs/heads/free", capsys)
    assert "skipped (integration unverified)" in line


def test_inventory_ignores_replacements(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A replacement ref cannot present an unmerged branch as integrated."""
    local, upstream = _diverge(repository)
    _git(repository, "replace", "--graft", local, upstream)
    line = _preview_line(repository, "refs/heads/upstream", capsys)
    assert "skipped (integration unverified)" in line


def _lose_commit_behind_graph(repo: pathlib.Path) -> str:
    """Delete a commit on `main` that the commit-graph still describes.

    Returns:
        An ancestor of `main` that is reachable only through the lost commit.
    """
    root = _git(repo, "rev-parse", "HEAD")
    lost = _commit(repo, "lost")
    _commit(repo, "tip")
    _git(repo, "commit-graph", "write", "--reachable")
    (repo / ".git/objects" / lost[:2] / lost[2:]).unlink()
    return root


def test_inventory_discloses_missing_history(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A commit-graph cannot vouch for commits that no longer exist."""
    _git(repository, "branch", "old", _lose_commit_behind_graph(repository))
    before = _snapshot(repository.parent)
    assert housekeeping.main(["--dry-run", "--repo", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "Inventory incomplete" in captured.err
    assert "candidate" not in captured.out
    assert _snapshot(repository.parent) == before


def test_inventory_discloses_silent_git_failure(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Git command killed without an error message is not an empty result."""
    git = shutil.which("git")
    assert git is not None
    wrapper = repository.parent / "bin/git"
    wrapper.parent.mkdir()
    wrapper.write_text(
        "#!/bin/sh\n"
        'case " $* " in *" worktree list "*) kill -KILL $$ ;; esac\n'
        f'exec {shlex.quote(git)} "$@"\n'
    )
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", str(wrapper.parent), prepend=os.pathsep)
    assert housekeeping.main(["--dry-run", "--repo", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "Inventory incomplete" in captured.err
    assert "candidate" not in captured.out


def test_inventory_discloses_timeout(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Git command that never finishes is reported as incomplete."""

    def expire(command: list[str], *, timeout: float, **_: object) -> None:
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(subprocess, "run", expire)
    assert housekeeping.main(["--dry-run", "--repo", str(repository)]) == 1
    error = capsys.readouterr().err
    assert "Inventory incomplete" in error
    assert "timed out" in error


def test_inventory_stays_offline(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A partial clone does not download a commit it is missing."""
    _git(repository, "config", "uploadpack.allowFilter", "true")
    clone = repository.parent / "clone"
    url = repository.as_uri()
    _git(repository, "clone", "--filter=blob:none", url, str(clone))
    missing = _commit(repository, "remote only")
    (clone / ".git/refs/heads/missing").write_text(f"{missing}\n")
    line = _preview_line(clone, "refs/heads/missing", capsys)
    assert "skipped (integration unverified)" in line


def _ancestry_verified(
    repo: pathlib.Path, tip: str, base: str, **environment: str
) -> bool:
    """Run the ancestry check exactly as the cleanup guide gives it.

    Returns:
        Whether the check permits the operation.
    """
    try:
        _documented(
            repo,
            '[ "$(git rev-parse --is-shallow-repository)" = false ]',
            {"tip-sha": tip, "base-sha": base},
            **environment,
        )
    except subprocess.CalledProcessError:
        return False
    return True


def test_ancestry_check_prevents_grafted_fast_forward(
    repository: pathlib.Path,
) -> None:
    """The guide rejects a graft that lets a fast-forward drop local work."""
    repo = repository
    local, upstream = _diverge(repo)
    linked = repo.parent / "linked"
    _git(repo, "worktree", "add", "--detach", str(linked))
    grafts = _graft(repo, upstream, local)
    # The previous check passes, so only the full check stops the merge.
    _git(
        repo,
        "--no-replace-objects",
        "merge-base",
        "--is-ancestor",
        local,
        upstream,
    )
    assert not _ancestry_verified(repo, local, upstream)
    assert not _ancestry_verified(linked, local, upstream)

    _fast_forward(repo, upstream)
    grafts.unlink()
    assert _git(repo, "rev-parse", "main") == upstream
    assert local not in _git(repo, "rev-list", "main").splitlines()
    assert (repo / "tracked").read_text() == "upstream"


def test_ancestry_check_accepts_only_real_ancestors(
    repository: pathlib.Path,
) -> None:
    """Complete history passes for an ancestor and fails for divergence."""
    root = _git(repository, "rev-parse", "HEAD")
    local, upstream = _diverge(repository)
    assert _ancestry_verified(repository, root, upstream)
    assert not _ancestry_verified(repository, local, upstream)


def test_ancestry_check_needs_commit_shas(repository: pathlib.Path) -> None:
    """A tag can hide a diverged branch of the same name, but not its SHA."""
    repo = repository
    root = _git(repo, "rev-parse", "HEAD")
    base, diverged = _diverge(repo)
    _git(repo, "branch", "feature", diverged)
    _git(repo, "tag", "feature", root)
    # The name resolves to the merged tag, so the guide must require SHAs.
    assert _ancestry_verified(repo, "feature", base)
    assert not _ancestry_verified(repo, diverged, base)


@pytest.mark.parametrize(
    "alteration",
    ["environment-graft", "replacement", "environment-replacement"],
)
def test_ancestry_check_rejects_altered_history(
    repository: pathlib.Path, alteration: str
) -> None:
    """Overrides are rejected even when the real history is an ancestor."""
    repo = repository
    root = _git(repo, "rev-parse", "HEAD")
    local, upstream = _diverge(repo)
    environment = {}
    if alteration == "environment-graft":
        grafts = _graft(repo, upstream, local)
        moved = grafts.rename(repo.parent / "grafts")
        environment["GIT_GRAFT_FILE"] = str(moved)
    else:
        _git(repo, "replace", "--graft", upstream, local)
        if alteration == "environment-replacement":
            replacement = _git(repo, "rev-parse", f"refs/replace/{upstream}")
            _git(repo, "update-ref", f"refs/other/{upstream}", replacement)
            _git(repo, "replace", "-d", upstream)
            environment["GIT_REPLACE_REF_BASE"] = "refs/other/"
    assert not _ancestry_verified(repo, root, upstream, **environment)
    if environment:
        assert _ancestry_verified(repo, root, upstream)


@pytest.mark.parametrize("incomplete", ["shallow", "missing"])
def test_ancestry_check_rejects_incomplete_history(
    repository: pathlib.Path, incomplete: str
) -> None:
    """Shallow and damaged repositories cannot prove preservation."""
    repo = repository
    if incomplete == "missing":
        tip = _lose_commit_behind_graph(repo)
        base = _git(repo, "rev-parse", "main")
    else:
        tip = _commit(repo, "second")
        base = _commit(repo, "third")
        clone = repo.parent / "clone"
        _git(repo, "clone", "--depth=2", repo.as_uri(), str(clone))
        repo = clone
    _git(repo, "merge-base", "--is-ancestor", tip, base)
    assert not _ancestry_verified(repo, tip, base)


def test_ancestry_check_walks_history_below_tip(
    repository: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A commit lost below the tip is noticed only by the full walk."""
    repo = repository
    _lose_commit_behind_graph(repo)
    tip = _commit(repo, "approved")
    # A newer base lets merge-base stop at the tip, before the lost commit.
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2099-01-01T00:00:00Z")
    base = _commit(repo, "base")
    _git(
        repo,
        "--no-replace-objects",
        "--no-lazy-fetch",
        "-c",
        "core.commitGraph=false",
        "merge-base",
        "--is-ancestor",
        tip,
        base,
    )
    assert not _ancestry_verified(repo, tip, base)


def test_ancestry_check_accepts_partial_clone(
    repository: pathlib.Path,
) -> None:
    """A clone with every commit passes even when old file content is absent."""
    tip = _commit(repository, "second")
    base = _commit(repository, "third")
    _git(repository, "config", "uploadpack.allowFilter", "true")
    clone = repository.parent / "clone"
    url = repository.as_uri()
    _git(repository, "clone", "--filter=blob:none", url, str(clone))
    objects = _git(clone, "rev-list", "--objects", "--missing=print", base)
    assert "\n?" in objects
    assert _ancestry_verified(clone, tip, base)


def test_inventory_checks_worktree_integration(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only a linked worktree on a merged branch is a candidate."""
    repo = repository
    _git(repo, "switch", "-c", "merged-primary")
    reasons = {
        "repo": "skipped (primary or default branch worktree)",
        "merged": "candidate (cleanliness, liveness and ownership unverified)",
        "ahead": "skipped (branch detached or not verified as merged)",
    }
    for branch in ("merged", "ahead"):
        _git(repo, "worktree", "add", "-b", branch, str(repo.parent / branch))
    _commit(repo.parent / "ahead", "ahead")
    for name, reason in reasons.items():
        line = _preview_line(repo, str(repo.parent / name), capsys)
        assert line.endswith(f" - {reason}")


def test_inventory_skips_remote_default_branches(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The branch that a remote's cached HEAD names is never a candidate."""
    repo = repository
    tree = repo.parent / "develop"
    _git(repo, "worktree", "add", "-b", "develop", str(tree))
    for name in ("origin/develop", "origin/old", "team/fork/trunk"):
        _git(repo, "update-ref", f"refs/remotes/{name}", "main")
    for name in ("origin/develop", "team/fork/trunk"):
        head = f"refs/remotes/{name.rpartition('/')[0]}/HEAD"
        _git(repo, "symbolic-ref", head, f"refs/remotes/{name}")
    for ref in (
        "refs/heads/develop",
        "refs/remotes/origin/develop",
        "refs/remotes/team/fork/trunk",
    ):
        line = _preview_line(repo, ref, capsys)
        assert line.endswith(" - skipped (symbolic ref or default branch)")
    line = _preview_line(repo, str(tree), capsys)
    assert line.endswith(" - skipped (primary or default branch worktree)")
    line = _preview_line(repo, "refs/remotes/origin/old", capsys)
    assert " - candidate (PR, ownership" in line


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize(
    "operation",
    [
        "rebase --merge --onto other start",
        "rebase --merge --update-refs --onto other start",
        "rebase --apply --onto other start",
        "bisect start",
    ],
)
def test_inventory_warns_about_busy_branch(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    operation: str,
    linked: bool,
) -> None:
    """A rebase or bisect hides its branch from Git's worktree list."""
    repo = repository
    _git(repo, "tag", "start")
    _git(repo, "switch", "-c", "other")
    _commit(repo, "conflict")
    _git(repo, "switch", "-c", "team/ticket", "start")
    _commit(repo, "first")
    _git(repo, "branch", "stacked")
    tip = _commit(repo, "second")
    _git(repo, "branch", "--force", "main", tip)
    tree = repo
    if linked:
        _git(repo, "switch", "main")
        tree = repo.parent / "linked"
        _git(repo, "worktree", "add", str(tree), "team/ticket")
    if operation.startswith("rebase"):
        with pytest.raises(subprocess.CalledProcessError):
            _git(tree, *operation.split())
    else:
        _git(tree, *operation.split())
        _git(tree, "checkout", "--detach")
    busy = ["team/ticket"]
    if "--update-refs" in operation:
        busy.append("stacked")
    for branch in busy:
        line = _preview_line(repo, f"refs/heads/{branch}", capsys)
        assert "registered worktree must be resolved first" in line


def test_inventory_output_is_ascii(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every line can be printed on a terminal without UTF-8."""
    _git(repository, "branch", "caf\u00e9")
    assert housekeeping.main(["--dry-run", "--repo", str(repository)]) == 0
    output = capsys.readouterr().out
    assert "caf\\" in output
    assert output.isascii()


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


def test_inventory_explains_git_failure(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Say that Git failed and why, without escaped line breaks."""
    (tmp_path / ".git").write_text("gitdir: missing\n")
    assert housekeeping.main(["--dry-run", "--repo", str(tmp_path)]) == 1
    error = capsys.readouterr().err
    # Git's wording varies by version, so ask the installed Git for it.
    with pytest.raises(subprocess.CalledProcessError) as failure:
        _git(tmp_path, "rev-parse", "--is-bare-repository")
    reason = " ".join(failure.value.output.split())
    assert reason
    message = f"Git rev-parse failed (exit 128): {reason}"
    assert error == f"Inventory incomplete: {message!a}\n"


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
    assert "Git for-each-ref reported incomplete results: " in captured.err
    assert "\\n" not in captured.err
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
    assert _status(repo) == ""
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
    assert "worktrees/missing" in _preview_prune(repo)
    assert _git(repo, "cat-file", "blob", index_oid) == "unique staged content"
    assert (registration / "index").is_file()


def _add_origin(repo: pathlib.Path) -> pathlib.Path:
    """Publish `main` to a new bare `origin`.

    Returns:
        Path of the remote repository.
    """
    remote = repo.parent / "remote"
    _git(repo, "init", "--bare", "-b", "main", str(remote))
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "origin", "main")
    return remote


def test_documented_cleanup(repository: pathlib.Path) -> None:
    """The guides' own commands clean up a ticket merged by someone else."""
    repo = repository
    remote = _add_origin(repo)
    feature = repo.parent / "feature"
    _git(repo, "fetch", "origin", "main")
    _documented(
        repo,
        "git worktree add",
        {"branch": "ticket", "path": str(feature)},
        guide="implementation.md",
    )
    head = _commit(feature, "ticket")
    _git(feature, "push", "origin", "ticket")
    other = repo.parent / "other"
    _git(repo, "clone", str(remote), str(other))
    _git(other, "merge", "--no-ff", "-m", "merge", "origin/ticket")
    _git(other, "push", "origin", "main")
    _git(repo, "update-ref", "refs/remotes/origin/unrelated", head)
    _git(repo, "config", "fetch.prune", "true")

    base = _fetch(repo)
    assert base == _git(remote, "rev-parse", "main")
    assert _git(repo, "rev-parse", "refs/remotes/origin/unrelated") == head
    assert _git(repo, "rev-parse", "refs/remotes/origin/main") != base
    assert _ancestry_verified(repo, head, base)
    _remove_worktree(repo, feature)
    _fast_forward(repo, base)
    assert _git(repo, "rev-parse", "main") == base
    _documented(repo, "git branch -d --", {"branch": "ticket"})
    _git(repo, "config", "push.followTags", "true")
    _git(repo, "tag", "-a", "-m", "private", "private", head)
    _delete_remote(repo, "ticket", head)
    assert _git(remote, "tag") == ""
    assert not feature.exists()
    assert _git(repo, "branch", "--list", "ticket") == ""
    assert _git(repo, "ls-remote", "origin", "refs/heads/ticket") == ""


def test_branch_deletion_needs_current_main(repository: pathlib.Path) -> None:
    """Without an upstream, Git keeps a merged branch until main is current."""
    repo = repository
    _git(repo, "switch", "-c", "ticket")
    merged = _commit(repo, "ticket")
    _git(repo, "switch", "main")
    with pytest.raises(subprocess.CalledProcessError):
        _git(repo, "branch", "-d", "--", "ticket")
    assert _git(repo, "rev-parse", "refs/heads/ticket") == merged
    _git(repo, "merge", "--ff-only", merged)
    _git(repo, "branch", "-d", "--", "ticket")
    assert _git(repo, "branch", "--list", "ticket") == ""


def test_guarded_remote_deletion_refuses_changed_tip(
    repository: pathlib.Path,
) -> None:
    """Retain the advanced remote tip after a lease rejection."""
    repo = repository
    remote = _add_origin(repo)
    _git(repo, "switch", "-c", "ticket")
    old = _commit(repo, "ticket")
    _git(repo, "push", "origin", "ticket")
    new = _commit(repo, "advanced")
    _git(repo, "push", "origin", "ticket")
    with pytest.raises(subprocess.CalledProcessError):
        _delete_remote(repo, "ticket", old)
    assert _git(remote, "rev-parse", "refs/heads/ticket") == new


def test_git_preserves_dirty_locked_worktree(repository: pathlib.Path) -> None:
    """Git refuses ordinary deletion of a dirty or locked linked worktree."""
    repo = repository
    tree = repo.parent / "feature"
    _git(repo, "worktree", "add", "-b", "ticket", str(tree))
    (tree / "local").write_text("local work")
    with pytest.raises(subprocess.CalledProcessError):
        _remove_worktree(repo, tree)
    assert (tree / "local").read_text() == "local work"
    (tree / "local").unlink()
    _git(repo, "worktree", "lock", str(tree))
    with pytest.raises(subprocess.CalledProcessError):
        _remove_worktree(repo, tree)
    assert tree.is_dir()


def test_worktree_ignored_files_visible(
    repository: pathlib.Path,
) -> None:
    """The pre-removal status check exposes untracked and ignored content."""
    repo = repository
    (repo / ".gitignore").write_text("scratch\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore")
    tree = repo.parent / "feature"
    _git(repo, "worktree", "add", "-b", "ticket", str(tree))
    (tree / "scratch").write_text("local data")
    (tree / "new").mkdir()
    (tree / "new/file").write_text("local work")
    assert _status(tree).splitlines() == ["?? new/file", "!! scratch"]
    assert (tree / "scratch").read_text() == "local data"


def test_update_main_only_fast_forward(
    repository: pathlib.Path,
) -> None:
    """The documented fast-forward refuses divergence without overwriting."""
    repo = repository
    local, upstream = _diverge(repo)
    with pytest.raises(subprocess.CalledProcessError):
        _fast_forward(repo, upstream)
    assert _git(repo, "rev-parse", "HEAD") == local
    assert (repo / "tracked").read_text() == "local work"


def test_update_main_ignores_merge_options(repository: pathlib.Path) -> None:
    """Configured merge options cannot replace the fast-forward."""
    repo = repository
    _git(repo, "switch", "-c", "upstream")
    upstream = _commit(repo, "upstream")
    _git(repo, "switch", "main")
    _git(repo, "config", "branch.main.mergeOptions", "--strategy=ours")
    _fast_forward(repo, upstream)
    assert _git(repo, "rev-parse", "HEAD") == upstream
    assert (repo / "tracked").read_text() == "upstream"


@pytest.mark.parametrize("collides", [False, True])
def test_update_main_keeps_ignored_files(
    repository: pathlib.Path, collides: bool
) -> None:
    """Ignored files may remain, and an incoming file cannot replace one."""
    repo = repository
    (repo / ".gitignore").write_text("cache\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore")
    before = _git(repo, "rev-parse", "HEAD")
    _git(repo, "switch", "-c", "upstream")
    if collides:
        (repo / "cache").write_text("incoming")
        _git(repo, "add", "--force", "cache")
    upstream = _commit(repo, "upstream")
    _git(repo, "switch", "main")
    (repo / "cache").write_text("local data")
    if collides:
        with pytest.raises(subprocess.CalledProcessError):
            _fast_forward(repo, upstream)
    else:
        _fast_forward(repo, upstream)
    expected = before if collides else upstream
    assert _git(repo, "rev-parse", "HEAD") == expected
    assert (repo / "cache").read_text() == "local data"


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
    preview = _preview_prune(repo)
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

"""Exercise the scoped operations against disposable repositories."""

import dataclasses
import functools
import importlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import types
from unittest import mock

import pytest

from scripts.permissions import scoped_git
from scripts.permissions import scoped_github

_INSTALLED_FILES = (
    "binding.json",
    "permissions/__init__.py",
    "permissions/scoped_git.py",
    "permissions/scoped_github.py",
    "permissions/__pycache__/scoped_github.cpython-314.pyc",
    # Not part of the package, but Python could import it.
    "permissions/extra.so",
)


def _git(cwd: pathlib.Path, *args: str) -> str:
    return scoped_git.git(cwd, *args).strip()


def _check(repo: str, branch: str, issue: int) -> None:
    assert repo == "owner/repo"
    assert branch == "12-example"
    assert issue == 12


def _github(
    repo: str, branch: str, issue: int, action: str, args: list[str]
) -> None:
    pytest.fail(
        f"Unexpected GitHub operation: {repo} {branch} {issue} {action} {args}"
    )


@pytest.fixture
def binding(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> scoped_git.Binding:
    """Set up a local bare origin and a distinct issue branch destination.

    Returns:
        A binding for the disposable repository and separate worktree.
    """
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(scoped_git, "_trusted_home", lambda: str(home))
    remote = tmp_path / "remote.git"
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    _git(tmp_path, "init", "--bare", "-b", "main", str(remote))
    _git(checkout, "init", "-b", "main")
    _git(checkout, "config", "user.name", "Fixture")
    _git(checkout, "config", "user.email", "fixture@example.invalid")
    for name in ["selected.txt", "unrelated.txt", "delete.txt"]:
        (checkout / name).write_text("original\n")
    _git(checkout, "add", "--", "selected.txt", "unrelated.txt", "delete.txt")
    _git(checkout, "commit", "-m", "initial")
    _git(checkout, "remote", "add", "origin", str(remote))
    _git(checkout, "push", "origin", "refs/heads/main")
    return scoped_git.Binding(
        "owner/repo",
        checkout,
        tmp_path / "worktree",
        checkout / ".git",
        "12-example",
        12,
        str(remote),
        "main",
    )


def _run(binding: scoped_git.Binding, action: str, *args: str) -> None:
    cwd = binding.checkout if action == "worktree-create" else binding.worktree
    scoped_git.run(
        binding,
        cwd,
        action,
        list(args),
        github=scoped_git.GitHub(_check, _github),
    )


def test_creation_and_first_and_subsequent_push(
    binding: scoped_git.Binding,
) -> None:
    """Create from remote main and leave the primary checkout unchanged."""
    main = _git(binding.checkout, "rev-parse", "HEAD")
    _run(binding, "worktree-create")
    assert _git(binding.worktree, "rev-parse", "HEAD") == main
    assert _git(binding.checkout, "symbolic-ref", "HEAD") == "refs/heads/main"
    _run(binding, "push")
    assert _git(
        binding.worktree, "ls-remote", "origin", binding.ref
    ).startswith(main)
    (binding.worktree / "selected.txt").write_text("changed\n")
    _run(binding, "stage", "selected.txt")
    _run(binding, "commit", "Change selected", "selected.txt")
    head = _git(binding.worktree, "rev-parse", "HEAD")
    _run(binding, "push")
    assert head != main
    assert _git(
        binding.worktree, "ls-remote", "origin", binding.ref
    ).startswith(head)
    assert _git(binding.checkout, "rev-parse", "HEAD") == main
    assert _git(
        binding.checkout, "ls-remote", "origin", "refs/heads/main"
    ).startswith(main)
    assert _git(binding.checkout, "status", "--porcelain") == ""


def test_commit_selected_preserves_unrelated_staging_and_deletion(
    binding: scoped_git.Binding,
) -> None:
    """A partial commit uses staged paths and preserves unrelated edits."""
    _run(binding, "worktree-create")
    worktree = binding.worktree
    (worktree / "selected.txt").write_text("selected\n")
    (worktree / "unrelated.txt").write_text("staged\n")
    (worktree / "delete.txt").unlink()
    _run(binding, "stage", "selected.txt", "unrelated.txt", "delete.txt")
    (worktree / "unrelated.txt").write_text("unstaged\n")
    _run(
        binding,
        "commit",
        "Change and delete selected paths",
        "selected.txt",
        "delete.txt",
    )
    assert _git(worktree, "diff", "--cached", "--name-only") == "unrelated.txt"
    assert _git(worktree, "show", ":unrelated.txt") == "staged"
    assert (worktree / "unrelated.txt").read_text() == "unstaged\n"
    assert _git(worktree, "show", "HEAD:unrelated.txt") == "original"
    assert _git(worktree, "show", "HEAD:selected.txt") == "selected"
    assert not _git(worktree, "ls-tree", "HEAD", "--", "delete.txt")


@pytest.mark.parametrize(
    "name", [".", "../checkout", ".git", "--all", "missing", "dir", "link"]
)
def test_stage_refuses_unsafe_paths(
    binding: scoped_git.Binding, name: str
) -> None:
    """Reject directories, metadata, argument-like paths and path escapes."""
    _run(binding, "worktree-create")
    (binding.worktree / "dir").mkdir()
    (binding.worktree / "link").symlink_to(binding.checkout / "selected.txt")
    with pytest.raises(ValueError):
        _run(binding, "stage", name)
    assert _git(binding.worktree, "diff", "--cached", "--name-only") == ""


def test_commit_requires_selected_worktree_matches_index(
    binding: scoped_git.Binding,
) -> None:
    """Refuse a commit when selected working bytes differ from staging."""
    _run(binding, "worktree-create")
    path = binding.worktree / "selected.txt"
    path.write_text("staged\n")
    _run(binding, "stage", "selected.txt")
    path.write_text("unstaged\n")
    with pytest.raises(ValueError, match="staged changes only"):
        _run(binding, "commit", "Change", "selected.txt")
    assert _git(binding.worktree, "show", ":selected.txt") == "staged"


def test_rejects_detached_main_and_alternate_origin(
    binding: scoped_git.Binding,
) -> None:
    """Verify the current worktree and both URLs before mutation."""
    _run(binding, "worktree-create")
    with pytest.raises(ValueError, match="worktree root"):
        scoped_git.run(
            binding,
            binding.checkout,
            "push",
            [],
            github=scoped_git.GitHub(_check, _github),
        )
    with pytest.raises(ValueError, match="non-main"):
        _run(dataclasses.replace(binding, branch="main"), "push")
    _git(binding.worktree, "switch", "--detach")
    with pytest.raises(subprocess.CalledProcessError):
        _run(binding, "push")
    _git(binding.worktree, "switch", binding.branch)
    _git(
        binding.worktree, "remote", "set-url", "--push", "origin", "/tmp/wrong"
    )
    with pytest.raises(ValueError, match="origin URL"):
        _run(binding, "push")


def test_refuses_unsafe_push_and_checks_remote_lease(
    binding: scoped_git.Binding,
) -> None:
    """A lease check only observes the exact scoped remote branch."""
    _run(binding, "worktree-create")
    _run(binding, "push")
    head = _git(binding.worktree, "rev-parse", "HEAD")
    _run(binding, "lease", head)
    with pytest.raises(ValueError, match="changed"):
        _run(binding, "lease", "a" * 40)
    for arg in ["--force", "main", ":refs/heads/main", "--delete"]:
        with pytest.raises(ValueError, match="no arguments"):
            _run(binding, "push", arg)
    assert _git(
        binding.worktree, "ls-remote", "origin", binding.ref
    ).startswith(head)


def _advance_remote(binding: scoped_git.Binding, tmp_path: pathlib.Path) -> str:
    other = tmp_path / "other"
    _git(
        tmp_path, "clone", "-b", binding.branch, binding.origin_url, str(other)
    )
    _git(other, "config", "user.name", "Other fixture")
    _git(other, "config", "user.email", "other@example.invalid")
    (other / "selected.txt").write_text("remote\n")
    _git(other, "add", "selected.txt")
    _git(other, "commit", "-m", "advance")
    _git(other, "push", "origin", binding.ref)
    return _git(other, "rev-parse", "HEAD")


def test_sync_fast_forward_and_stale_lease(
    binding: scoped_git.Binding,
    tmp_path: pathlib.Path,
) -> None:
    """Synchronize only the scoped branch and reject a changed lease."""
    _run(binding, "worktree-create")
    _run(binding, "push")
    previous = _git(binding.worktree, "rev-parse", "HEAD")
    current = _advance_remote(binding, tmp_path)
    with pytest.raises(ValueError, match="changed"):
        _run(binding, "lease", previous)
    _run(binding, "sync")
    assert _git(binding.worktree, "rev-parse", "HEAD") == current
    _run(binding, "lease", current)


def test_divergent_sync_and_push_fail(
    binding: scoped_git.Binding,
    tmp_path: pathlib.Path,
) -> None:
    """Divergent commits require normal reviewed reconciliation."""
    _run(binding, "worktree-create")
    _run(binding, "push")
    current = _advance_remote(binding, tmp_path)
    (binding.worktree / "selected.txt").write_text("local\n")
    _run(binding, "stage", "selected.txt")
    _run(binding, "commit", "local", "selected.txt")
    head = _git(binding.worktree, "rev-parse", "HEAD")
    with pytest.raises(subprocess.CalledProcessError):
        _run(binding, "sync")
    with pytest.raises(subprocess.CalledProcessError):
        _run(binding, "push")
    assert _git(binding.worktree, "rev-parse", "HEAD") == head
    assert _git(
        binding.worktree, "ls-remote", "origin", binding.ref
    ).startswith(current)


def test_rejects_mutation_when_remote_check_fails(
    binding: scoped_git.Binding,
) -> None:
    """A failed GitHub safeguard leaves the branch untouched."""
    _run(binding, "worktree-create")

    def deny(_: str, __: str, ___: int) -> None:
        raise ValueError("Auto-merge is enabled")

    with pytest.raises(ValueError, match="Auto-merge"):
        scoped_git.run(
            binding,
            binding.worktree,
            "push",
            [],
            github=scoped_git.GitHub(deny, _github),
        )
    assert _git(binding.worktree, "ls-remote", "origin", binding.ref) == ""


@pytest.mark.parametrize(
    ("action", "args"),
    [
        ("worktree-create", []),
        ("fetch", []),
        ("stage", ["selected.txt"]),
        ("commit", ["Change selected", "selected.txt"]),
        ("sync", []),
        ("push", []),
        ("lease", ["a" * 40]),
    ],
)
@pytest.mark.parametrize("issue_state", ["missing", "mismatched", "closed"])
def test_invalid_issue_stops_git_operations(
    binding: scoped_git.Binding,
    action: str,
    args: list[str],
    issue_state: str,
) -> None:
    """The real GitHub check blocks every scoped Git write on invalid issues."""
    cwd = binding.checkout
    if action != "worktree-create":
        _run(binding, "worktree-create")
        cwd = binding.worktree
    scope = {
        "data": {
            "repository": {
                "nameWithOwner": binding.repository,
                "isFork": False,
                "defaultBranchRef": {"name": "main"},
                "pullRequests": {"totalCount": 0, "nodes": []},
            }
        }
    }
    issue: object = {
        "repository_url": f"https://api.github.com/repos/{binding.repository}",
        "number": 99 if issue_state == "mismatched" else binding.issue,
        "state": "closed" if issue_state == "closed" else "open",
    }
    expected_error: type[Exception] = ValueError
    if issue_state == "missing":
        issue = subprocess.CalledProcessError(1, ["gh", "api"])
        expected_error = subprocess.CalledProcessError
    with (
        mock.patch.object(
            scoped_github, "_api", side_effect=[scope, issue]
        ) as api,
        mock.patch.object(scoped_git, "git", wraps=scoped_git.git) as git,
        pytest.raises(expected_error),
    ):
        scoped_git.run(
            binding,
            cwd,
            action,
            args,
            github=scoped_git.GitHub(scoped_github.check, _github),
        )
    assert api.call_count == 2
    api.assert_called_with(
        "GET", f"repos/{binding.repository}/issues/{binding.issue}"
    )
    # Only read commands that verify the local binding may run.
    assert {call.args[1] for call in git.call_args_list} <= {
        "rev-parse",
        "symbolic-ref",
        "remote",
    }
    if action == "worktree-create":
        assert not binding.worktree.exists()


def _binding_data(binding: scoped_git.Binding) -> dict[str, object]:
    """Represent the fixture binding as the fields of a valid binding file.

    Returns:
        JSON-compatible fields with an accepted GitHub origin.
    """
    return dataclasses.asdict(binding) | {
        "checkout": str(binding.checkout),
        "worktree": str(binding.worktree),
        "git_common_dir": str(binding.git_common_dir),
        "origin_url": "git@github.com:owner/repo.git",
    }


def test_binding_validation(
    binding: scoped_git.Binding, tmp_path: pathlib.Path
) -> None:
    """Allow only the precise non-main repository/worktree schema."""
    data = _binding_data(binding)
    path = tmp_path / "binding.json"
    path.write_text(json.dumps(data))
    assert scoped_git.read_binding(path).branch == binding.branch
    changes: list[dict[str, object]] = [
        {"branch": "main"},
        {"branch": "13-other"},
        {"issue": 0},
        {"origin_url": "git@github.com:someone/else.git"},
        {"default_branch": "trunk"},
        {"worktree": str(binding.checkout)},
        {"unknown": 1},
    ]
    for change in changes:
        path.write_text(json.dumps(data | change))
        with pytest.raises(ValueError):
            scoped_git.read_binding(path)


@pytest.mark.parametrize(
    ("locations", "message"),
    [
        (
            {"worktree": "checkout/nested"},
            "must be separate from the checkout",
        ),
        ({"checkout": "worktree/nested"}, "cannot contain the checkout"),
        (
            {"git_common_dir": "metadata", "worktree": "metadata/nested"},
            "must be separate from repository metadata",
        ),
        (
            {"git_common_dir": "worktree/nested"},
            "must be separate from repository metadata",
        ),
    ],
    ids=[
        "worktree-in-checkout",
        "checkout-in-worktree",
        "worktree-in-metadata",
        "metadata-in-worktree",
    ],
)
def test_binding_refuses_nested_locations(
    binding: scoped_git.Binding,
    tmp_path: pathlib.Path,
    locations: dict[str, str],
    message: str,
) -> None:
    """Refuse a worktree that contains or is inside another location."""
    data = _binding_data(binding)
    path = tmp_path / "binding.json"
    path.write_text(json.dumps(data))
    assert scoped_git.read_binding(path).worktree == binding.worktree
    nested = {
        name: str(tmp_path / location) for name, location in locations.items()
    }
    path.write_text(json.dumps(data | nested))
    with pytest.raises(ValueError, match=message):
        scoped_git.read_binding(path)


def test_refuses_python_without_isolation() -> None:
    """Running the helper with plain Python fails for that reason."""
    result = subprocess.run(
        [sys.executable, scoped_git.__file__, "refs"],
        check=False,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 1
    assert "requires isolated Python" in result.stderr


def test_untrusted_executable_refuses_checkout_installation() -> None:
    """Direct invocation from an ordinary writable checkout fails closed."""
    result = subprocess.run(
        [str(pathlib.Path(scoped_git.__file__).resolve()), "refs"],
        check=False,
        text=True,
        capture_output=True,
    )
    assert result.returncode != 0
    assert "Scoped Git operation refused" in result.stderr
    assert "must be host-protected" in result.stderr


def test_accepts_host_protected_file() -> None:
    """Accept a real file owned by root, which the helper itself requires."""
    scoped_git._protected(pathlib.Path(scoped_git.GIT))


@pytest.mark.parametrize(
    ("faulty", "mode", "owner"),
    [
        ("/opt/helper", stat.S_IFREG | 0o755, 1000),
        ("/opt", stat.S_IFDIR | 0o755, 1000),
        ("/", stat.S_IFDIR | 0o755, 1000),
        ("/opt/helper", stat.S_IFREG | 0o775, 0),
        ("/opt", stat.S_IFDIR | 0o757, 0),
        # Real links are mode 0777. These are not writable, so that only the
        # link itself can be the reason for refusal.
        ("/opt/helper", stat.S_IFLNK | 0o755, 0),
        ("/opt", stat.S_IFLNK | 0o755, 0),
    ],
    ids=[
        "file-owner",
        "parent-owner",
        "top-parent-owner",
        "file-group-writable",
        "parent-world-writable",
        "file-link",
        "parent-link",
    ],
)
def test_refuses_unprotected_path(faulty: str, mode: int, owner: int) -> None:
    """Refuse one fault at a time in a file or its parent folders.

    The file details are simulated, because an ordinary test run cannot create
    files owned by root. This shows how the helper judges those details, not
    that a real installation is protected.
    """
    details = {
        "/": (stat.S_IFDIR | 0o755, 0),
        "/opt": (stat.S_IFDIR | 0o755, 0),
        "/opt/helper": (stat.S_IFREG | 0o755, 0),
    }

    def lstat(path: pathlib.Path) -> os.stat_result:
        path_mode, path_owner = details[str(path)]
        return os.stat_result((path_mode, 0, 0, 1, path_owner, 0, 0, 0, 0, 0))

    helper = pathlib.Path("/opt/helper")
    with mock.patch.object(pathlib.Path, "lstat", lstat):
        scoped_git._protected(helper)
        details[faulty] = (mode, owner)
        with pytest.raises(
            ValueError, match=f"must be host-protected: {re.escape(faulty)}$"
        ):
            scoped_git._protected(helper)


@pytest.mark.parametrize("unprotected", _INSTALLED_FILES)
def test_checks_every_installed_file(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    unprotected: str,
) -> None:
    """Refuse an installation when any one of its files is unprotected.

    Isolated mode and the judgment of each path are simulated.
    """
    package = tmp_path / "permissions"
    (package / "__pycache__").mkdir(parents=True)
    for name in _INSTALLED_FILES:
        (tmp_path / name).touch()
    refused: set[pathlib.Path] = set()

    def protected(path: pathlib.Path) -> None:
        if path in refused:
            raise ValueError(f"Unprotected: {path}")

    monkeypatch.setattr(scoped_git, "__file__", str(package / "scoped_git.py"))
    monkeypatch.setattr(
        scoped_git,
        "sys",
        types.SimpleNamespace(flags=types.SimpleNamespace(isolated=1)),
    )
    monkeypatch.setattr(scoped_git, "_protected", protected)
    assert scoped_git._trusted_binding_path() == tmp_path / "binding.json"
    refused.add(tmp_path / unprotected)
    with pytest.raises(ValueError, match=re.escape(unprotected)):
        scoped_git._trusted_binding_path()


def test_entry_point_uses_relocated_helper(
    binding: scoped_git.Binding,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After host verification, dispatch through the installed package."""
    source = pathlib.Path(scoped_git.__file__).resolve()
    assert source.parent == pathlib.Path(__file__).resolve().parents[2] / (
        "scripts/permissions"
    )
    deployment = tmp_path / "deployment"
    package = deployment / "permissions"
    package.mkdir(parents=True)
    for name in ("__init__.py", "scoped_git.py", "scoped_github.py"):
        shutil.copy2(source.parent / name, package / name)
    expected_binding = deployment / "binding.json"
    monkeypatch.setattr(sys, "path", [str(deployment), *sys.path])
    monkeypatch.chdir(binding.checkout)
    with mock.patch.dict(sys.modules):
        installed = importlib.import_module("permissions.scoped_git")
        # Recreate isolated interpreter lookup before invoking main().
        sys.path.pop(0)
        with (
            mock.patch.object(
                installed,
                "_trusted_binding_path",
                return_value=expected_binding,
            ),
            mock.patch.object(
                installed, "read_binding", return_value=binding
            ) as read_binding,
            mock.patch.object(installed, "run") as run,
            mock.patch.object(
                sys, "argv", [str(package / source.name), "refs"]
            ),
        ):
            assert installed.main() == 0
        assert sys.path[0] == str(deployment)
        installed_github = importlib.import_module("permissions.scoped_github")
        assert pathlib.Path(installed_github.__file__ or "") == (
            package / "scoped_github.py"
        )
        read_binding.assert_called_once_with(expected_binding)
        run.assert_called_once_with(
            binding,
            binding.checkout,
            "refs",
            [],
            github=installed.GitHub(
                installed_github.check, installed_github.run
            ),
        )


def test_host_environment_limits_git_overrides(
    binding: scoped_git.Binding, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Caller Git environment variables cannot redirect an operation."""
    _run(binding, "worktree-create")
    monkeypatch.setenv("GIT_DIR", str(binding.checkout / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(binding.checkout))
    monkeypatch.setenv("GIT_INDEX_FILE", str(binding.checkout / "alternate"))
    monkeypatch.setenv("HOME", str(binding.checkout))
    (binding.worktree / "selected.txt").write_text("selected\n")
    _run(binding, "stage", "selected.txt")
    assert (
        _git(binding.worktree, "diff", "--cached", "--name-only")
        == "selected.txt"
    )
    assert _git(binding.checkout, "status", "--porcelain") == ""
    assert not (binding.checkout / "alternate").exists()


def test_sync_rejects_dirty_worktree(binding: scoped_git.Binding) -> None:
    """Synchronization preserves unrelated dirty files by refusing."""
    _run(binding, "worktree-create")
    _run(binding, "push")
    (binding.worktree / "unrelated.txt").write_text("dirty\n")
    with pytest.raises(ValueError, match="clean worktree"):
        _run(binding, "sync")
    assert (binding.worktree / "unrelated.txt").read_text() == "dirty\n"


def test_commit_rejects_untracked_recreation_after_staged_deletion(
    binding: scoped_git.Binding,
) -> None:
    """A staged deletion cannot commit a file recreated outside the index."""
    _run(binding, "worktree-create")
    path = binding.worktree / "delete.txt"
    path.unlink()
    _run(binding, "stage", "delete.txt")
    path.write_text("recreated\n")
    with pytest.raises(ValueError, match="staged changes only"):
        _run(binding, "commit", "Delete selected", "delete.txt")
    assert (
        _git(binding.worktree, "diff", "--cached", "--name-only")
        == "delete.txt"
    )
    assert path.read_text() == "recreated\n"


@pytest.mark.parametrize(
    "change",
    [
        {"issue": 0},
        {"issue": -1},
        {"branch": "main", "default_branch": "trunk"},
        {"branch": "trunk", "default_branch": "trunk"},
    ],
)
def test_unapproved_binding_is_refused_before_the_location(
    binding: scoped_git.Binding, change: dict[str, object]
) -> None:
    """The issue and branch are checked before the worktree."""
    with pytest.raises(ValueError) as error:
        _run(functools.partial(dataclasses.replace, binding)(**change), "push")
    assert str(error.value) == "An approved non-main issue branch is required"


@pytest.mark.parametrize(
    "action", ["refs", "fetch", "push", "sync", "worktree-create"]
)
def test_arguments_are_refused_before_the_remote_check(
    binding: scoped_git.Binding, action: str
) -> None:
    """An operation without arguments refuses them without asking GitHub."""
    if action != "worktree-create":
        _run(binding, "worktree-create")
    checked: list[str] = []
    with pytest.raises(ValueError) as error:
        scoped_git.run(
            binding,
            binding.checkout
            if action == "worktree-create"
            else binding.worktree,
            action,
            ["extra"],
            github=scoped_git.GitHub(
                lambda *_: checked.append("check"), _github
            ),
        )
    assert str(error.value) == "This operation accepts no arguments"
    assert not checked


def test_github_operations_receive_the_binding_and_arguments(
    binding: scoped_git.Binding,
) -> None:
    """Pass other operations on unchanged, without the Git remote check."""
    _run(binding, "worktree-create")
    calls: list[tuple[str, str, int, str, list[str]]] = []
    scoped_git.run(
        binding,
        binding.worktree,
        "issue-view",
        ["one", "two"],
        github=scoped_git.GitHub(
            lambda *_: pytest.fail("Unexpected remote check"),
            lambda *call: calls.append(call),
        ),
    )
    assert calls == [
        ("owner/repo", "12-example", 12, "issue-view", ["one", "two"])
    ]


def test_refs_prints_sorted_json_without_the_remote_check(
    binding: scoped_git.Binding, capsys: pytest.CaptureFixture[str]
) -> None:
    """Reading refs needs no GitHub check, before or after publication."""
    _run(binding, "worktree-create")
    _run(binding, "fetch")
    _run(binding, "push")
    capsys.readouterr()
    scoped_git.run(
        binding,
        binding.worktree,
        "refs",
        [],
        github=scoped_git.GitHub(
            lambda *_: pytest.fail("Unexpected remote check"), _github
        ),
    )
    head = _git(binding.worktree, "rev-parse", "HEAD")
    assert capsys.readouterr().out == (
        f'{{"refs/heads/12-example": "{head}", "refs/heads/main": "{head}"}}\n'
    )


def test_github_operations_are_refused_outside_the_worktree(
    binding: scoped_git.Binding,
) -> None:
    """A GitHub operation runs only from the authorized worktree."""
    _run(binding, "worktree-create")
    calls: list[tuple[str, str, int, str, list[str]]] = []
    with pytest.raises(ValueError) as error:
        scoped_git.run(
            binding,
            binding.checkout,
            "pr-create",
            [],
            github=scoped_git.GitHub(
                lambda *_: pytest.fail("Unexpected remote check"),
                lambda *call: calls.append(call),
            ),
        )
    assert str(error.value) == "Run from the authorized worktree root"
    assert not calls

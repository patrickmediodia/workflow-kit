#!/usr/bin/python3 -I
"""Opt-in Git operations for a host-authorized issue worktree."""

from __future__ import annotations

from collections.abc import Callable, Sequence
import dataclasses
import importlib
import json
import os
import pathlib
import pwd
import re
import stat
import subprocess
import sys
from typing import TYPE_CHECKING

GIT = "/usr/bin/git"
BRANCH = re.compile(r"[1-9][0-9]*-[a-z0-9]+(?:-[a-z0-9]+)*")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
GIT_ACTIONS = frozenset(
    {
        "refs",
        "fetch",
        "worktree-create",
        "stage",
        "commit",
        "sync",
        "push",
        "lease",
    }
)


@dataclasses.dataclass(frozen=True)
class Binding:
    """The host-approved repository and worktree identity."""

    repository: str
    checkout: pathlib.Path
    worktree: pathlib.Path
    git_common_dir: pathlib.Path
    branch: str
    issue: int
    origin_url: str
    default_branch: str

    @property
    def ref(self) -> str:
        """Return the full local and remote ref for the scoped branch."""
        return f"refs/heads/{self.branch}"

    def remote_ref(self, branch: str) -> str:
        """Return the origin tracking ref for the selected branch."""
        return f"refs/remotes/origin/{branch}"


@dataclasses.dataclass(frozen=True)
class GitHub:
    """The GitHub operations that the helper hands off."""

    check: Callable[[str, str, int], object]
    run: Callable[[str, str, int, str, list[str]], None]


def _field(data: object, name: str) -> str:
    if isinstance(data, dict):
        value: object = data.get(name)
        if isinstance(value, str) and value:
            return value
    raise ValueError(f"Binding requires a nonempty string: {name}")


def _absolute_path(data: object, name: str) -> pathlib.Path:
    path = pathlib.Path(_field(data, name))
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError(f"Binding requires a canonical absolute path: {name}")
    return path


def read_binding(path: pathlib.Path) -> Binding:
    """Read a binding with a fixed schema and canonical identities.

    Returns:
        The validated repository and issue worktree binding.

    Raises:
        ValueError: The binding is invalid.
        OSError: The binding cannot be read.
    """
    data: object = json.loads(path.read_text(encoding="utf-8"))
    fields = {field.name for field in dataclasses.fields(Binding)}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("Unexpected binding fields")
    issue: object = data["issue"]
    if not isinstance(issue, int) or isinstance(issue, bool) or issue <= 0:
        raise ValueError("Binding requires a positive approved issue number")
    repository = _field(data, "repository")
    branch = _field(data, "branch")
    default_branch = _field(data, "default_branch")
    origin_url = _field(data, "origin_url")
    if (
        not REPOSITORY.fullmatch(repository)
        or repository.split("/")[1] in {".", ".."}
        or origin_url
        not in {
            f"https://github.com/{repository}.git",
            f"git@github.com:{repository}.git",
        }
    ):
        raise ValueError("Binding requires a matching GitHub origin URL")
    if (
        default_branch != "main"
        or not BRANCH.fullmatch(branch)
        or not branch.startswith(f"{issue}-")
    ):
        raise ValueError("Binding requires the approved non-main issue branch")
    checkout = _absolute_path(data, "checkout")
    worktree = _absolute_path(data, "worktree")
    common_dir = _absolute_path(data, "git_common_dir")
    if worktree == checkout or worktree.is_relative_to(checkout):
        raise ValueError(
            "The issue worktree must be separate from the checkout"
        )
    if checkout.is_relative_to(worktree):
        raise ValueError("The issue worktree cannot contain the checkout")
    if worktree.is_relative_to(common_dir) or common_dir.is_relative_to(
        worktree
    ):
        raise ValueError(
            "Issue worktree must be separate from repository metadata"
        )
    return Binding(
        repository,
        checkout,
        worktree,
        common_dir,
        branch,
        issue,
        origin_url,
        default_branch,
    )


def _trusted_home() -> str:
    return pwd.getpwuid(os.getuid()).pw_dir


def _git_environment() -> dict[str, str]:
    # Resolve credentials/config from the host account, never caller-provided
    # HOME, PATH, executable loaders, Git configuration or index overrides.
    env = {
        "HOME": _trusted_home(),
        "PATH": "/usr/bin:/bin",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C.UTF-8",
    }
    # The host must establish and protect the SSH agent socket before use.
    if "SSH_AUTH_SOCK" in os.environ:
        env["SSH_AUTH_SOCK"] = os.environ["SSH_AUTH_SOCK"]
    return env


def git(cwd: pathlib.Path, *args: str) -> str:
    """Run a fixed Git operation in the given repository.

    Returns:
        The command's standard output.

    Raises:
        subprocess.CalledProcessError: Git refused the operation.
        OSError: Git could not be started.
    """
    return subprocess.run(
        [
            GIT,
            "-c",
            "core.fsmonitor=false",
            "-c",
            "push.followTags=false",
            "-c",
            "push.recurseSubmodules=no",
            "--literal-pathspecs",
            *args,
        ],
        cwd=cwd,
        env=_git_environment(),
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout


def verify_location(
    binding: Binding, cwd: pathlib.Path, *, create: bool
) -> None:
    """Verify worktree, metadata, branch and both effective origin URLs.

    Raises:
        ValueError: The actual checkout differs from its authorization.
    """
    expected_path = binding.checkout if create else binding.worktree
    expected_branch = binding.default_branch if create else binding.branch
    if cwd != expected_path or cwd.resolve() != cwd:
        raise ValueError("Run from the authorized worktree root")
    if git(cwd, "rev-parse", "--show-toplevel").rstrip("\n") != str(cwd):
        raise ValueError("Unexpected repository root")
    common_dir = git(
        cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"
    ).rstrip("\n")
    if pathlib.Path(common_dir).resolve() != binding.git_common_dir:
        raise ValueError("Unexpected repository metadata directory")
    if (
        git(cwd, "symbolic-ref", "HEAD").strip()
        != f"refs/heads/{expected_branch}"
    ):
        raise ValueError("Unexpected current branch")
    for options in (["--all"], ["--push", "--all"]):
        urls = git(cwd, "remote", "get-url", *options, "origin").splitlines()
        if urls != [binding.origin_url]:
            raise ValueError("Unexpected or ambiguous origin URL")


def _remote_refs(binding: Binding, cwd: pathlib.Path) -> dict[str, str]:
    refs: dict[str, str] = {}
    default_ref = f"refs/heads/{binding.default_branch}"
    output = git(cwd, "ls-remote", "--refs", "origin", default_ref, binding.ref)
    for line in output.splitlines():
        sha, name = line.split("\t")
        if not SHA.fullmatch(sha) or name not in {default_ref, binding.ref}:
            raise ValueError("Unexpected remote ref")
        if name in refs:
            raise ValueError("Duplicate remote ref")
        refs[name] = sha
    if default_ref not in refs:
        raise ValueError("Authoritative main ref unavailable")
    return refs


def _fetch(
    binding: Binding,
    cwd: pathlib.Path,
    *,
    create: bool = False,
    require_branch: bool = False,
) -> None:
    refs = _remote_refs(binding, cwd)
    if require_branch and binding.ref not in refs:
        raise ValueError("Issue branch does not exist on origin")
    branches = [binding.default_branch]
    if binding.ref in refs:
        if create:
            raise ValueError("Issue branch already exists on origin")
        branches.append(binding.branch)
    refspecs = [
        f"refs/heads/{branch}:{binding.remote_ref(branch)}"
        for branch in branches
    ]
    git(
        cwd,
        "fetch",
        "--no-tags",
        "--no-prune",
        "--no-prune-tags",
        "--no-recurse-submodules",
        "--no-write-fetch-head",
        "--no-auto-maintenance",
        "--refmap=",
        "origin",
        *refspecs,
    )


def _create(binding: Binding, cwd: pathlib.Path) -> None:
    if binding.worktree.exists() or binding.worktree.is_symlink():
        raise ValueError("Issue worktree path already exists")
    if binding.worktree.resolve() != binding.worktree:
        raise ValueError("Issue worktree path is no longer canonical")
    if not binding.worktree.parent.is_dir():
        raise ValueError("Issue worktree parent is unavailable")
    if git(cwd, "for-each-ref", "--format=%(refname)", binding.ref):
        raise ValueError("Issue branch already exists locally")
    _fetch(binding, cwd, create=True)
    git(
        cwd,
        "worktree",
        "add",
        "--no-track",
        "-b",
        binding.branch,
        str(binding.worktree),
        binding.remote_ref(binding.default_branch),
    )
    verify_location(binding, binding.worktree, create=False)


def _file_paths(cwd: pathlib.Path, paths: Sequence[str]) -> list[str]:
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("Supply unique explicit file paths")
    for name in paths:
        path = pathlib.Path(name)
        if (
            path.is_absolute()
            or path.as_posix() != name
            or name.startswith("-")
            or any(
                part in {".", ".."} or part.casefold() == ".git"
                for part in path.parts
            )
            or any(ord(char) < 32 for char in name)
        ):
            raise ValueError(f"Unsafe file path: {name!r}")
        absolute = cwd / path
        if absolute.resolve() != absolute or absolute == cwd:
            raise ValueError(f"File path contains a symlink: {name!r}")
        if absolute.exists():
            status = absolute.stat()
            if not stat.S_ISREG(status.st_mode) or status.st_nlink != 1:
                raise ValueError(f"Expected a regular file: {name!r}")
        else:
            indexed = git(cwd, "ls-files", "-z", "--", name)
            committed = git(
                cwd, "ls-tree", "-rz", "--name-only", "HEAD", "--", name
            )
            if f"{name}\0" not in {indexed, committed}:
                raise ValueError(
                    f"Missing path is not a tracked file: {name!r}"
                )
    return list(paths)


def _commit(cwd: pathlib.Path, args: list[str]) -> None:
    if len(args) < 2 or not args[0].strip():
        raise ValueError("Commit requires a message and explicit staged paths")
    message, *names = args
    paths = _file_paths(cwd, names)
    for path in paths:
        staged = git(cwd, "diff", "--cached", "--name-only", "-z", "--", path)
        unstaged = git(cwd, "diff", "--name-only", "-z", "--", path)
        indexed = git(cwd, "ls-files", "-z", "--", path) == f"{path}\0"
        # A recreated untracked file after staging a deletion does not appear
        # in git diff. Committing with --only would use those unstaged bytes.
        if (
            staged != f"{path}\0"
            or unstaged
            or indexed != (cwd / path).exists()
        ):
            raise ValueError(
                f"Commit path must have staged changes only: {path}"
            )
    git(cwd, "commit", "--only", "-m", message, "--", *paths)


def _sync(binding: Binding, cwd: pathlib.Path) -> None:
    if git(cwd, "status", "--porcelain", "-z"):
        raise ValueError("Synchronizing requires a clean worktree")
    _fetch(binding, cwd, require_branch=True)
    git(
        cwd,
        "merge",
        "--ff-only",
        "--no-autostash",
        "--no-overwrite-ignore",
        binding.remote_ref(binding.branch),
    )


def _push(binding: Binding, cwd: pathlib.Path) -> None:
    sha = git(cwd, "rev-parse", "HEAD").strip()
    if not SHA.fullmatch(sha):
        raise ValueError("Cannot establish the current commit")
    git(
        cwd,
        "push",
        "--no-follow-tags",
        "--no-mirror",
        "--no-force",
        "--recurse-submodules=no",
        "origin",
        f"{sha}:{binding.ref}",
    )


def _lease(binding: Binding, cwd: pathlib.Path, args: list[str]) -> None:
    if len(args) != 1 or not SHA.fullmatch(args[0]):
        raise ValueError("Provide the full expected remote commit SHA")
    if _remote_refs(binding, cwd).get(binding.ref) != args[0]:
        raise ValueError(
            "Expected remote branch commit has changed or is absent"
        )
    print(f"Verified {binding.ref} at {args[0]}; no remote changes made")


def run(
    binding: Binding,
    cwd: pathlib.Path,
    action: str,
    args: list[str],
    *,
    github: GitHub,
) -> None:
    """Dispatch only the fixed Git and GitHub operations.

    Raises:
        ValueError: The operation or binding is unauthorized.
    """
    if binding.issue <= 0 or binding.branch in {"main", binding.default_branch}:
        raise ValueError("An approved non-main issue branch is required")
    verify_location(binding, cwd, create=action == "worktree-create")
    if action not in GIT_ACTIONS:
        github.run(
            binding.repository, binding.branch, binding.issue, action, args
        )
        return
    if action not in {"stage", "commit", "lease"} and args:
        raise ValueError("This operation accepts no arguments")
    if action != "refs":
        github.check(binding.repository, binding.branch, binding.issue)
    operations: dict[str, Callable[[], object]] = {
        "refs": lambda: print(
            json.dumps(_remote_refs(binding, cwd), sort_keys=True)
        ),
        "fetch": lambda: _fetch(binding, cwd),
        "worktree-create": lambda: _create(binding, cwd),
        "stage": lambda: git(cwd, "add", "--", *_file_paths(cwd, args)),
        "commit": lambda: _commit(cwd, args),
        "sync": lambda: _sync(binding, cwd),
        "push": lambda: _push(binding, cwd),
        "lease": lambda: _lease(binding, cwd, args),
    }
    operations[action]()


def _protected(path: pathlib.Path) -> None:
    for part in (*reversed(path.parents), path):
        status = part.lstat()
        if (
            stat.S_ISLNK(status.st_mode)
            or status.st_uid != 0
            or status.st_mode & 0o022
        ):
            raise ValueError(
                f"Installation path must be host-protected: {part}"
            )


def _trusted_binding_path() -> pathlib.Path:
    source = pathlib.Path(__file__).absolute()
    if not sys.flags.isolated:
        raise ValueError("The installed helper requires isolated Python")
    binding_file = source.parent.parent / "binding.json"
    _protected(source)
    _protected(binding_file)
    _protected(source.parent / "__init__.py")
    _protected(source.parent / "scoped_github.py")
    # The approved installation tree is protected before import, including
    # any Python bytecode caches used by the interpreter.
    for entry in source.parent.rglob("*"):
        _protected(entry)
    return binding_file


def main() -> int:
    """Run from a separately installed, immutable host-approved helper.

    Returns:
        Zero on success or one for an invalid binding, input or failed command.
    """
    try:
        binding_file = _trusted_binding_path()
        if len(sys.argv) < 2:
            print("Specify an authorized action", file=sys.stderr)
            return 1
        sys.path.insert(0, str(binding_file.parent))
        # The protected installation holds permissions/ directly at its root.
        if TYPE_CHECKING:
            from scripts.permissions import scoped_github
        else:
            scoped_github = importlib.import_module("permissions.scoped_github")

        run(
            read_binding(binding_file),
            pathlib.Path.cwd(),
            sys.argv[1],
            sys.argv[2:],
            github=GitHub(check=scoped_github.check, run=scoped_github.run),
        )
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Scoped Git operation refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

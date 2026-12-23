"""Preview historical Git cleanup candidates without changing state."""

import argparse
from collections.abc import Sequence
import dataclasses
import os
import pathlib
import subprocess
import sys


def _git(repo: pathlib.Path, *args: str) -> bytes:
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("GIT_")
    }
    environment.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_TRACE2="0",
        GIT_TRACE2_EVENT="0",
        GIT_TRACE2_PERF="0",
    )
    result = subprocess.run(
        [
            "git",
            "--no-replace-objects",
            "--no-optional-locks",
            # A cached graph can hide missing commits.
            "-c",
            "core.commitGraph=false",
            *args,
        ],
        cwd=repo,
        env=environment,
        capture_output=True,
        check=False,
        timeout=20,
    )
    if result.returncode or result.stderr:
        problem = (
            f"failed (exit {result.returncode})"
            if result.returncode
            else "reported incomplete results"
        )
        message = " ".join(result.stderr.decode(errors="replace").split())
        raise ValueError(f"Git {args[0]} {problem}: {message}")
    return result.stdout


def _repository_root(repo: pathlib.Path) -> pathlib.Path:
    requested = repo.resolve(strict=True)
    bare = _git(requested, "rev-parse", "--is-bare-repository") == b"true\n"
    option = "--absolute-git-dir" if bare else "--show-toplevel"
    actual = pathlib.Path(
        os.fsdecode(_git(requested, "rev-parse", option).removesuffix(b"\n"))
    ).resolve(strict=True)
    if actual != requested:
        raise ValueError(
            f"Expected repository root {requested}, found {actual}"
        )
    return actual


@dataclasses.dataclass(frozen=True)
class _Ref:
    name: bytes
    oid: bytes
    target: bytes


def _refs(repo: pathlib.Path, *options: str) -> list[_Ref]:
    raw = _git(
        repo,
        "for-each-ref",
        "--format=%(refname)%00%(objectname)%00%(symref)",
        *options,
        "refs/heads",
        "refs/remotes",
    )
    return [
        _Ref(name, oid, target)
        for name, oid, target in (
            line.split(b"\0") for line in raw.splitlines()
        )
    ]


@dataclasses.dataclass(frozen=True)
class _Worktree:
    path: bytes
    head: bytes
    branch: bytes
    locked: bool
    prunable: bool


def _worktrees(repo: pathlib.Path) -> list[_Worktree]:
    worktrees = []
    raw = _git(repo, "worktree", "list", "--porcelain", "-z")
    for record in raw.split(b"\0\0"):
        if not record:
            continue
        fields = {
            key: value
            for key, _, value in (
                field.partition(b" ") for field in record.split(b"\0")
            )
        }
        worktrees.append(
            _Worktree(
                fields[b"worktree"],
                fields.get(b"HEAD", b""),
                fields.get(b"branch", b""),
                b"locked" in fields,
                b"prunable" in fields,
            )
        )
    return worktrees


def _altered_history(repo: pathlib.Path) -> str:
    """Find local state that changes the parents Git reports.

    Returns:
        The kind of altered history, or an empty string if none was found.
    """
    if _git(repo, "rev-parse", "--is-shallow-repository") != b"false\n":
        return "shallow"
    grafts = _git(repo, "rev-parse", "--git-path", "info/grafts")
    if os.path.lexists(repo / os.fsdecode(grafts.removesuffix(b"\n"))):
        return "grafted"
    return ""


def _default_branches(refs: list[_Ref]) -> set[bytes]:
    """Find main and the branch that each remote's cached HEAD points to.

    Returns:
        Names of the remote-tracking refs and matching local branches.
    """
    names = {b"refs/heads/main", b"refs/remotes/origin/main"}
    for ref in refs:
        remote = ref.name.removesuffix(b"HEAD")
        if (
            ref.name.startswith(b"refs/remotes/")
            and ref.name.endswith(b"/HEAD")
            and ref.target.startswith(remote)
        ):
            names.add(ref.target)
            names.add(b"refs/heads/" + ref.target.removeprefix(remote))
    return names


def _busy_branches(repo: pathlib.Path) -> set[bytes]:
    """Find branches being rebased or bisected, which Git lists as detached.

    Returns:
        Names of the local branches recorded by those operations.
    """
    raw = _git(repo, "rev-parse", "--git-common-dir").removesuffix(b"\n")
    common = repo / os.fsdecode(raw)
    branches: set[bytes] = set()
    for directory in (common, *common.glob("worktrees/*")):
        for state in (
            "rebase-merge/head-name",
            "rebase-merge/update-refs",
            "rebase-apply/head-name",
            "BISECT_START",
        ):
            try:
                lines = (directory / state).read_bytes().splitlines()
            except FileNotFoundError, NotADirectoryError:
                continue
            # Other lines, such as commit IDs, cannot match a listed branch.
            branches.update(
                b"refs/heads/" + line.removeprefix(b"refs/heads/")
                for line in lines
            )
    return branches


def _worktree_reason(
    tree: _Worktree,
    merged: dict[bytes, bytes],
    defaults: set[bytes],
    *,
    primary: bool,
) -> str:
    if primary or tree.branch in defaults:
        return "skipped (primary or default branch worktree)"
    if tree.locked:
        return "skipped (locked)"
    if tree.prunable:
        return "candidate registration (Git marks prunable; verify ownership)"
    if not tree.branch or merged.get(tree.branch) != tree.head:
        return "skipped (branch detached or not verified as merged)"
    return "candidate (cleanliness, liveness and ownership unverified)"


def _ref_reason(
    ref: _Ref,
    merged: dict[bytes, bytes],
    defaults: set[bytes],
    in_use: set[bytes],
) -> str:
    if ref.target or ref.name in defaults:
        return "skipped (symbolic ref or default branch)"
    if merged.get(ref.name) != ref.oid:
        return "skipped (integration unverified)"
    if ref.name in in_use:
        return "candidate (registered worktree must be resolved first)"
    return "candidate (PR, ownership and dependencies unverified)"


def _inventory(repo: pathlib.Path) -> None:
    repo = _repository_root(repo)
    refs = _refs(repo)
    trees = _worktrees(repo)
    print(f"Repository root: {str(repo)!a}.")
    names = {ref.name: ref for ref in refs if not ref.target}
    base = names.get(b"refs/remotes/origin/main") or names.get(
        b"refs/heads/main"
    )
    merged: dict[bytes, bytes] = {}
    altered = _altered_history(repo)
    if altered:
        print(f"Local history is {altered}; integration unverified.")
    elif base is not None:
        merged = {
            ref.name: ref.oid
            for ref in _refs(repo, f"--merged={base.oid.decode('ascii')}")
        }
        print(
            f"Local ancestry compared to {os.fsdecode(base.name)!a} "
            f"at {os.fsdecode(base.oid)!a}."
        )
    else:
        print("No local main or cached origin/main; integration unverified.")
    defaults = _default_branches(refs)
    print("Worktrees:")
    for index, tree in enumerate(trees):
        reason = _worktree_reason(tree, merged, defaults, primary=index == 0)
        print(
            f"  {os.fsdecode(tree.path)!a} "
            f"{os.fsdecode(tree.head)!a} "
            f"{os.fsdecode(tree.branch)!a} - {reason}"
        )
    print("Branches (local refs and cached remote-tracking refs):")
    in_use = {tree.branch for tree in trees} | _busy_branches(repo)
    for ref in refs:
        print(
            f"  {os.fsdecode(ref.name)!a} {os.fsdecode(ref.oid)!a} - "
            f"{_ref_reason(ref, merged, defaults, in_use)}"
        )
    print(
        "Incomplete eligibility: no network lookups or file status checks. "
        "Git may silently omit refs, including dangling symbolic refs. "
        "Current remote branches, PRs, protection, approvals, disposable "
        "files and ownership records are unverified. No changes applied."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print a read-only inventory of historical cleanup candidates.

    Returns:
        Zero for a completed local inventory or one for an inspection error.
    """
    parser = argparse.ArgumentParser(
        description="Preview historical Git cleanup candidates."
    )
    parser.add_argument(
        "--dry-run",
        required=True,
        action="store_true",
        help="Inspect local metadata without applying any cleanup.",
    )
    parser.add_argument(
        "--repo",
        type=pathlib.Path,
        default=pathlib.Path.cwd(),
        help="Repository root to inspect (defaults to current directory).",
    )
    args = parser.parse_args(argv)
    try:
        _inventory(args.repo)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(f"Inventory incomplete: {str(error)!a}", file=sys.stderr)
        return 1
    return 0

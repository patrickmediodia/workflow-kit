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
        raise ValueError(
            f"Git {args[0]} reported incomplete results "
            f"(exit {result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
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
    symbolic: bool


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
        _Ref(name, oid, bool(target))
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


def _worktree_reason(
    tree: _Worktree, merged: dict[bytes, bytes], *, primary: bool
) -> str:
    if primary or tree.branch == b"refs/heads/main":
        return "skipped (primary or main worktree)"
    if tree.locked:
        return "skipped (locked)"
    if tree.prunable:
        return "candidate registration (Git marks prunable; verify ownership)"
    if not tree.branch or merged.get(tree.branch) != tree.head:
        return "skipped (attached merged branch unverified)"
    return "candidate (cleanliness, liveness and ownership unverified)"


def _ref_reason(
    ref: _Ref, merged: dict[bytes, bytes], checked_out: set[bytes]
) -> str:
    if ref.symbolic or ref.name in (
        b"refs/heads/main",
        b"refs/remotes/origin/main",
    ):
        return "skipped (symbolic ref or main)"
    if merged.get(ref.name) != ref.oid:
        return "skipped (integration unverified)"
    if ref.name in checked_out:
        return "candidate (registered worktree must be resolved first)"
    return "candidate (PR, ownership and dependencies unverified)"


def _inventory(repo: pathlib.Path) -> None:
    repo = _repository_root(repo)
    refs = _refs(repo)
    trees = _worktrees(repo)
    print(f"Repository root: {str(repo)!a}.")
    names = {ref.name: ref for ref in refs if not ref.symbolic}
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
    print("Worktrees:")
    for index, tree in enumerate(trees):
        reason = _worktree_reason(tree, merged, primary=index == 0)
        print(
            f"  {os.fsdecode(tree.path)!a} "
            f"{os.fsdecode(tree.head)!a} "
            f"{os.fsdecode(tree.branch)!a} — {reason}"
        )
    print("Branches (local refs and cached remote-tracking refs):")
    checked_out = {tree.branch for tree in trees}
    for ref in refs:
        print(
            f"  {os.fsdecode(ref.name)!a} {os.fsdecode(ref.oid)!a} — "
            f"{_ref_reason(ref, merged, checked_out)}"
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

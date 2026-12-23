# Post-merge cleanup

After confirming the approved PR merged and intended issues closed, the host
attempts cleanup once deployment verification and workers have finished with
the resources. Run from outside the ticket worktree and meet the
[checks before each operation](#before-each-operation).

1. Verify the [PR and base](#pr-and-base).
2. Remove the ticket [worktree and disposable files](#worktrees-and-files).
3. Prune [missing registrations](#missing-registrations).
4. Fast-forward local [`main`](#local-main).
5. Delete the local and remote [feature branches](#feature-branches).

Record each result (changed, already absent/current, skipped or failed) with
its repository, PR, path/ref, SHA and reason. Keep local paths in the private
host record and post the rest under
[issue body and comments](publication.md#issue-body-and-comments). Cleanup
failures do not change merge status or hold up
[reflection](publication.md#reflection). Without Git or GitHub PRs, skip cleanup.

## Ownership records

From resource creation, record the repository, authoritative remote, feature
refs and creation history, worktree and registration paths, common Git
directory and disposable worker paths. Record filesystem paths as absolute,
with identities (device, inode and creation time if available). Add trusted
records of ref updates, transfers, removals and recreations, PR, base, approved
head, dependencies and owners as they become known.

## Before each operation

Skip the operation, with a reason, if any check fails or is uncertain.

- Confirm scoped authority, with explicit approval for irreversible actions,
  and exclusive use through mutation.
- Confirm recorded identity and, for ticket resources, trusted, uninterrupted
  ownership. Matching paths, identities, names or SHAs alone cannot prove
  continuity. Skip reuse.
- Inspect Git environment, configuration and hooks for unintended effects.
- Verify authority over, and preservation of prior commits and retained
  information in, every affected file, ref and Git metadata item, including
  existing `FETCH_HEAD` before fetch and `ORIG_HEAD` before fast-forward.
- Revalidate immediately before every attempt. Inspect results before retrying.
- Never force deletion, reset, stash, broadly clean or remove retained evidence.

## Ancestry

Every decision that a commit is preserved in, or an ancestor of, another
requires complete commit history without grafts or replacements. This covers
worktrees, registrations, branches, prior tips and local `main`. After
fetching, run this for each tip with Git 2.45 or later, in the affected
repository and the operation's Git environment. Use full recorded commit SHAs
for both values, because a branch or tag name can resolve to the wrong commit.

```sh
[ "$(git rev-parse --is-shallow-repository)" = false ] &&
  grafts=$(git rev-parse --git-path info/grafts) &&
  [ ! -e "$grafts" ] && [ ! -L "$grafts" ] &&
  replacements=$(git replace --list) && [ -z "$replacements" ] &&
  git --no-replace-objects --no-lazy-fetch -c core.commitGraph=false \
    rev-list --quiet <tip-sha> <base-sha> &&
  git --no-replace-objects --no-lazy-fetch -c core.commitGraph=false \
    merge-base --is-ancestor <tip-sha> <base-sha>
```

Skip unless it exits zero. Do not alter the repository to make it pass.

## PR and base

Confirm the recorded repository, merged PR, base, head ref, approved SHA, head
repository, default branch and issue closure. Check current tips, protection
rules and every page of open PR heads and bases. Skip protected, default or
advanced branch resources. For fork-owned, still-needed, ambiguous or uncertain
branches, skip the ticket worktree and all branch resources. Verify a single
authoritative fetch and push destination, then fetch only the base.

```text
git -c fetch.writeCommitGraph=false fetch --no-tags --no-prune \
  --no-prune-tags --no-auto-maintenance --no-recurse-submodules \
  --refmap= <remote> refs/heads/<base>
```

Record `<base-sha>` from `FETCH_HEAD`, which must contain only `<base>`. Before
deleting any worktree or branch resource, verify the [ancestry](#ancestry) of
the approved head.

## Worktrees and files

Verify checkout identity using `git worktree list --porcelain -z` and the
checkout itself. For ticket resources, match recorded paths, identities,
registration, branch and approved head. Never remove primary, `main` or bare
checkouts. Require unlocked, idle checkouts without submodules, sparse
checkout, uncertain mounts or active operations (merge, rebase, cherry-pick,
revert, bisect or sequencer).

- **Index.** Compare all stage-zero entries with HEAD (paths, OIDs and modes)
  using `git --no-replace-objects ls-files --stage -z` and
  `git --no-replace-objects ls-tree -r -z <head>`. Reject unmerged entries,
  gitlinks, assume-unchanged, skip-worktree and uncertain index flags.
- **Disposable files.** Remove only authorized, recorded worker files with
  verified identities and exclusive ownership. Skip shared, symlinked, changed
  or unrecognized paths and retained artifacts. Never recursively remove by
  name alone.
- **Files.** Inspect the filesystem without following symlinks. Require only
  tracked paths, expected directories and checkout metadata. Compare raw bytes
  to `git --no-replace-objects cat-file blob <oid>` (raw target for symlinks)
  and verify type and executable mode. Skip modified, transformed, unreadable
  or unexpected content, including empty directories. Stat caches, filters,
  normalized hashes and status cannot prove equality.
- **Status.** After confirming that configuration, filters and hooks allow safe
  inspection, require empty output from `git --no-optional-locks status
  --porcelain --untracked-files=all --ignored --ignore-submodules=none`.
- **Removal.** Verify the registration is disposable (index, operation state,
  private refs, reflogs and other metadata), with all staged content and
  commits preserved. Use `git worktree remove <path>`.

## Missing registrations

Preview with one absolute cutoff using `git worktree prune --dry-run --verbose
--expire=<cutoff>`. Require exclusive use of the common Git directory. Verify
the entire affected set is obsolete, belongs to this ticket and matches
recorded registration identity, continuous ownership and preserved head.

Inspect each registration directly, including its index against HEAD (using its
Git directory), operation state, private refs, reflogs and metadata. Retain
locks. Skip the entire prune for active operations, unavailable mounts, a
recorded worktree directory that still exists, inaccessible or uncertain
contents, or mixed ownership. Recheck the complete set, then run
`git worktree prune --expire=<cutoff>` with the same cutoff.

## Local `main`

Skip unless a checkout has `main` checked out. There, apply the identity, idle,
index, file and status [checks](#worktrees-and-files) against its own HEAD,
except that ignored files and folders, including empty directories inside them,
may remain because the merge refuses to overwrite ignored files. Verify the
remote's default branch, fetch `main` as in [PR and base](#pr-and-base) and
verify the [ancestry](#ancestry) of HEAD against the exact fetched SHA.

```text
git --no-replace-objects -c maintenance.auto=false -c branch.main.mergeOptions= \
  merge --ff-only --no-autostash --no-overwrite-ignore <fetched-sha>
```

## Feature branches

Require the approved tip and verified ticket ownership and authority for every
affected ref, including mapped remote-tracking refs. Check branch configuration,
old and new reflog tips and trusted lifecycle records of prior local and remote
tips. Verify the [ancestry](#ancestry) of every recorded commit against the
fetched base. Missing reflogs alone cannot prove absent prior tips.

- **Local.** Require no registered worktree using it, then use
  `git branch -d -- <branch>` from a surviving checkout and honor refusal.
- **Remote.** Use one refspec with an exact expected-value lease.

  ```text
  git push --no-mirror --no-follow-tags --no-prune --recurse-submodules=no \
    --force-with-lease=refs/heads/<branch>:<approved-sha> \
    <remote> :refs/heads/<branch>
  ```

  The lease cannot detect same-tip recreation, so ownership must be proven.
  Verify resulting refs and treat lookup failures as uncertainty.

## Historical inventory

From the verified Workflow Kit checkout or archive, preview older leftovers.
`--repo` must be the repository root. The command is read-only and reports what
it cannot verify. Cleaning them up requires its own scope and approval.

```sh
uv run --locked workflow-housekeeping --dry-run --repo /path/to/project
```

# Post-merge cleanup

The host attempts cleanup after confirming the approved PR merged and intended
issues closed, once deployment verification and workers have finished with the
resources. Without Git or GitHub PRs, skip cleanup.

Work from outside the ticket worktree. Make the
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
failures do not change merge status or delay
[reflection](publication.md#reflection).

## Ownership records

From resource creation, record:

- Repository, authoritative remote, feature refs and their creation history.
- Absolute worktree, registration, common Git directory and disposable worker
  paths, with identities (device, inode and creation time if available).
- Once known, trusted records of the PR, base, approved head, dependencies,
  owners, and ref updates, transfers, removals and recreations.

## Before each operation

Repeat all of this guide's checks for the operation, including those below,
immediately before every attempt. If any fails or is uncertain, skip the
operation and record why.

- **Authority.** You may do this operation and change every file, ref and Git
  metadata item it affects. Irreversible actions have explicit human
  approval.
- **Exclusive use.** Nothing else uses the resource until you finish.
- **Identity.** The resource matches its recorded identity.
- **Ownership.** For ticket resources, trusted records show uninterrupted
  ownership. Matching paths, identities, names or SHAs alone cannot prove it.
  Skip reused resources.
- **Git setup.** Git environment, configuration and hooks have no unintended
  effects.
- **Preservation.** Prior commits and retained information in every affected
  item stay preserved, including any existing `FETCH_HEAD` before fetch and
  `ORIG_HEAD` before fast-forward.

Inspect results before retrying. Never reset, stash, force a deletion, clean
broadly or remove retained evidence.

## Ancestry

Every decision that a commit is preserved in, or an ancestor of, another needs
this check. That covers worktrees, registrations, branches, prior tips and local
`main`. History must be complete, without grafts or replacements.

- After fetching, run it for each tip in the affected repository and the
  operation's Git environment, with Git 2.45 or later.
- Use full recorded commit SHAs, because a branch or tag name can resolve to the
  wrong commit.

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

Require exit zero. Do not alter the repository to make it pass.

## PR and base

1. Confirm the recorded repository, merged PR, base, head ref, approved SHA,
   head repository, default branch and issue closure.
2. Check current tips, protection rules and every page of open PR heads and
   bases.
   - If the feature branch, local or remote, is protected, is the default or
     exists at a different SHA than approved, skip all branch resources.
   - If it is fork-owned, still needed, ambiguous or uncertain, including after
     a failed lookup, skip all branch resources and the ticket worktree.
   - Record an absent branch as already absent. It does not stop cleanup of the
     other.
3. Verify a single authoritative fetch and push destination.
4. Fetch only the base:

```text
git -c fetch.writeCommitGraph=false fetch --no-tags --no-prune \
  --no-prune-tags --no-auto-maintenance --no-recurse-submodules \
  --refmap= <remote> refs/heads/<base>
```

`FETCH_HEAD` must contain only `<base>`. Record its SHA as `<base-sha>`. Before
deleting any worktree or branch resource, verify the [ancestry](#ancestry) of
the approved head. Remote-tracking refs may look stale until the next ordinary
fetch updates or prunes them.

## Worktrees and files

Never remove primary, `main` or bare checkouts. In order:

1. **Identity.** Verify the checkout using `git worktree list --porcelain -z`
   and the checkout itself. For the ticket worktree, match recorded
   paths, identities, registration, branch and approved head.
2. **Idle.** Require an unlocked, idle checkout without submodules, sparse
   checkout, uncertain mounts or active operations (merge, rebase, cherry-pick,
   revert, bisect or sequencer).
3. **Index.** Compare paths, OIDs and modes of all stage-zero entries with HEAD
   using `git --no-replace-objects ls-files --stage -z` and
   `git --no-replace-objects ls-tree -r -z <head>`. Reject unmerged entries,
   gitlinks, assume-unchanged, skip-worktree and uncertain index flags.
4. **Disposable files.** Remove only recorded worker files. Skip retained
   artifacts and shared, symlinked, changed or unrecognized paths. Never remove
   recursively by name alone.
5. **Files.** Inspect the filesystem without following symlinks.
   - Allow only tracked paths, expected directories and checkout metadata.
   - Compare raw bytes to `git --no-replace-objects cat-file blob <oid>` (raw
     target for symlinks). Verify type and executable mode.
   - Skip modified, transformed, unreadable or unexpected content, including
     empty directories.
   - Stat caches, filters, normalized hashes and status cannot prove equality.
6. **Status.** Confirm configuration, filters and hooks allow safe inspection.
   Then require empty output from `git --no-optional-locks status
   --porcelain --untracked-files=all --ignored --ignore-submodules=none`.
7. **Removal.** Verify the registration is disposable (index, operation state,
   private refs, reflogs and other metadata) and all staged content and commits
   are preserved. Use `git worktree remove <path>`.

## Missing registrations

1. Require exclusive use of the common Git directory.
2. Preview with one absolute cutoff time, using `git worktree prune --dry-run
   --verbose --expire=<cutoff>`.
3. Verify every affected registration is obsolete, belongs to this ticket and
   matches its recorded identity, continuous ownership and preserved head.
4. Inspect each directly: index against HEAD (using its Git directory),
   operation state, private refs, reflogs and metadata. Leave locks in place.
5. Skip the entire prune for active operations, unavailable mounts, a recorded
   worktree directory that still exists, inaccessible or uncertain contents, or
   mixed ownership.
6. Recheck the complete set, then run `git worktree prune --expire=<cutoff>`
   with the same cutoff.

## Local `main`

Skip unless a checkout has `main` checked out. There:

1. Apply the identity, idle, index, files and status
   [checks](#worktrees-and-files) against its own HEAD. Ignored files and
   folders, including empty directories inside them, may remain because the
   merge refuses to overwrite ignored files.
2. Confirm the remote's default branch is `main`, otherwise skip. Fetch `main`
   as in [PR and base](#pr-and-base).
3. Verify the [ancestry](#ancestry) of HEAD against the exact fetched SHA.
4. Fast-forward:

```text
git --no-replace-objects -c maintenance.auto=false -c branch.main.mergeOptions= \
  merge --ff-only --no-autostash --no-overwrite-ignore <fetched-sha>
```

## Feature branches

1. For every affected ref that exists, including mapped remote-tracking refs,
   require the approved tip and verified ticket ownership.
2. Check branch configuration, old and new reflog tips, and trusted lifecycle
   records of prior local and remote tips. Missing reflogs alone cannot prove
   there were none.
3. Verify the [ancestry](#ancestry) of every recorded commit against the
   fetched base.

Then delete:

- **Local.** Require no registered worktree using it. From a surviving checkout,
  use `git branch -d -- <branch>`. If Git refuses, leave the branch.
- **Remote.** Use one refspec with an exact expected-value lease.

  ```text
  git push --no-mirror --no-follow-tags --no-prune --recurse-submodules=no \
    --force-with-lease=refs/heads/<branch>:<approved-sha> \
    <remote> :refs/heads/<branch>
  ```

  The lease cannot detect recreation at the same tip, so ownership must be
  proven. Verify resulting refs and treat lookup failures as uncertainty.

## Historical inventory

Preview older leftovers from the verified Workflow Kit checkout or archive.
`--repo` must be the repository root. The command is read-only and reports what
it cannot verify. Cleaning them up requires its own scope and approval.

```sh
uv run --locked workflow-housekeeping --dry-run --repo /path/to/project
```

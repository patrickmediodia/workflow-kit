# Verification

## Check the change

See [Choosing tests](testing.md#where-to-start) when assessing evidence gaps.

Verify successful behavior and relevant failure cases and self-review every
AC and applicable INV against current evidence. Read the
[core review lenses](risk.md#select-review-lenses) for self-review.
Separate verification and recheck workers assess current evidence against the
agreed criteria and invariants, including relevant failure cases. Run
mandatory project checks and the checks required by the
[risk rules](risk.md#risk-levels). For remote
rechecks and status updates, follow the
[auto-merge safeguards](publication.md#auto-merge-safeguards).

## Renew evidence

Missing or stale evidence is unverified. The orchestrator preserves
previously accepted work and its evidence only when comparison of the assessed
and current revisions, including changes to the base, dependencies and other
conditions relevant to the evidence, establishes that it still applies. Record
the source evidence, its revision and the rationale for reuse in the work
record. Return accepted work with invalidated evidence, including affected
dependent work, to pending under the
[assignment coordination rules](delegation.md#coordinate-assignments).

Renew checks, reviews and approvals affected by edits. Confirm cumulative
coverage of all agreed criteria and applicable invariants at the current
revision. Mandatory checks and risk requirements continue to apply.
Route affected reviews to [review](review.md), reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) for the current revision.
Keep work pending until required evidence, checks, reviews, human decisions and
blocking findings are resolved. Report the blocker and resolution.

## Cleanup checks

### Cleanup ownership

Record the repository, authoritative remote, feature refs and creation
history, worktree and registration paths, common Git directory, and disposable
worker paths. For filesystem paths record absolute paths and identities
(device, inode and creation time if available). Retain trusted lifecycle
records of ref updates, transfers, removals and recreations, PR, base, approved
head, dependencies and owners as they become known.

### Before each operation

- Confirm scoped authority (including explicit approval for irreversible actions),
  exclusive use through mutation, recorded identity and trusted, uninterrupted
  ownership of ticket resources. Matching paths, identities, names or SHAs
  alone cannot prove continuity. Skip reuse and uncertainty.
- Inspect Git environment, configuration and hooks for unintended effects.
  Verify authority and preservation of prior commits and retained information
  for every affected file, ref and Git metadata item, including existing
  `FETCH_HEAD` before fetch and `ORIG_HEAD` before fast-forward. Skip any
  potential loss or uncertain disposability.
- Revalidate immediately before mutation. Inspect results before retrying and
  repeat the checks. Never force deletion, reset, stash, broadly clean or
  remove retained evidence. Include scoped cleanup in final approval where
  applicable.

### PR and base

Confirm the recorded repository, merged PR, base, head ref, approved SHA, head
repository, default branch and issue closure. Check current tips, protection
rules and every page of open PR heads and bases. Skip protected, fork-owned,
default, advanced, still-needed or ambiguous branch resources. Verify a single
authoritative fetch and push destination. Fetch only the base after checking
`FETCH_HEAD` as above.

```text
git -c fetch.writeCommitGraph=false fetch --no-tags --no-prune \
  --no-prune-tags --no-auto-maintenance --no-recurse-submodules \
  --refmap= <remote> refs/heads/<base>
```

Record the SHA from `FETCH_HEAD`. Require complete, ungrafted history and
`git --no-replace-objects merge-base --is-ancestor <head> <base-sha>`
before deleting worktree or branch resources. Squash or rebase ancestry may
fail this check.

### Worktrees and files

Verify checkout identity using `git worktree list --porcelain -z` and the
checkout itself. For ticket resources, match recorded paths, identities,
registration, branch and approved head. Exclude primary, `main` and bare
checkouts from removal. Require unlocked, idle checkouts without submodules,
sparse checkout, uncertain mounts or active operations (merge, rebase,
cherry-pick, revert, bisect or sequencer).

- Compare all stage-zero index entries with HEAD (paths, OIDs and modes) using
  `git --no-replace-objects ls-files --stage -z` and
  `git --no-replace-objects ls-tree -r -z <head>`. Reject unmerged entries,
  gitlinks, assume-unchanged, skip-worktree and uncertain index flags.
- Inspect the actual filesystem without following symlinks. Require only
  tracked paths, expected directories and checkout metadata. Compare
  raw bytes to `git --no-replace-objects cat-file blob <oid>` (raw target
  for symlinks) and verify type and executable mode. Skip modified, transformed,
  unreadable or unexpected content, including empty directories. Stat caches,
  filters, normalized hashes and status cannot prove equality. Then require
  empty output from
  `git --no-optional-locks status --porcelain --untracked-files=all --ignored
  --ignore-submodules=none` if configuration, filters and hooks allow safe
  inspection. Otherwise skip.
- For removal, also verify the registration is disposable (index, operation
  state, private refs, reflogs and other metadata), with all staged content
  and commits preserved. Use `git worktree remove <path>` without force.
  Remove only authorized, recorded disposable worker files with verified
  identities and exclusive ownership. Skip shared, symlinked, changed or
  unrecognized paths and retained artifacts. Never recursively remove by
  name alone.

### Missing registrations

Use one absolute cutoff with `git worktree prune --dry-run --verbose
--expire=<cutoff>`. Require exclusive use of the common Git directory and
verify the entire affected set is obsolete, belongs to this ticket and matches
recorded registration identity, continuous ownership and preserved head.
Inspect each registration directly (including its index against HEAD, using
its Git directory, and operation state, private refs, reflogs and metadata).
Retain locks and skip the entire prune for unavailable mounts, inaccessible
or uncertain contents, or mixed ownership. Recheck the complete set before
`git worktree prune --expire=<cutoff>` with the same cutoff.

### Branches and main

For branch deletion require the approved tip, preserved base ancestry and
verified ticket ownership and authority for every affected ref, including
mapped remote-tracking refs. Check branch configuration, old and new reflog
tips and trusted lifecycle records of prior local and remote tips. Require
all recorded commits reachable from the fetched base. Missing reflogs alone
cannot prove absent prior tips. Skip unique or uncertain recovery history.

- **Local branch.** Require no registered worktree using it, then use
  `git branch -d -- <branch>` from a surviving checkout and honor refusal.
- **Remote branch.** Use one refspec with an exact expected-value lease.

  ```text
  git push --no-mirror --no-follow-tags --no-prune --recurse-submodules=no \
    --force-with-lease=refs/heads/<branch>:<approved-sha> \
    <remote> :refs/heads/<branch>
  ```

  The lease cannot detect same-tip recreation. Require continuous ownership
  and exclusive use through deletion. Verify resulting refs and treat lookup
  failures as uncertainty.
- **Local `main`.** Apply the identity, idle and clean checkout checks against
  its own HEAD. Verify remote/default branch and scoped fetch of `main`,
  confirm ancestry to the exact fetched SHA, then run
  `git --no-replace-objects -c maintenance.auto=false merge --ff-only
  --no-autostash --no-overwrite-ignore <fetched-sha>`.
  Skip divergent, dirty, busy or unverified checkouts. If absent, skip.

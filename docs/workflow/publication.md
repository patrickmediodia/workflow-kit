# Publication

## Issue publication

Publish or update the issue (or existing work record without GitHub) and
confirm the recorded mandate and approval under the
[initial approval gate](approvals.md#initial-approval) before implementation.

## Pull requests

Link the plan and record changes, deviations, story-to-criterion mapping
and verification in the pull request or existing work record using
`.github/pull_request_template.md` when available.

Follow [work record requirements](artifacts.md#documentation-and-work-records).

Use issue references in non-default-branch PRs and reserve closing directives
for default-branch PRs. When merging into an integration branch, record the
completed child issues intended for eventual closure in the PR or work record.
Carry them forward into the final default-branch integration PR, together with
its own intended completed issues. Exclude partial, deferred and unrelated
work from the intended closing set.

## Auto-merge safeguards

Never enable or initiate auto-merge. When resuming an existing PR and before
any action that could satisfy merge requirements, confirm auto-merge is
disabled. This includes PR updates, branch pushes,
remote rechecks, status updates and merge actions. If auto-merge is enabled,
disable it within the approved authority before proceeding. Keep work pending
if its disabled state cannot be confirmed. Avoid merge commands that can enable
auto-merge implicitly, including `gh pr merge` on merge-queue branches if checks
are pending or become pending. Preserve repository merge requirements and keep
merge pending if no permitted path avoids auto-merge.

## Merge and closure

After confirming [final approval](approvals.md#final-approval) and meeting the
[auto-merge safeguards](#auto-merge-safeguards), follow these checks.

For GitHub pull requests, complete these checks before merging.

1. Compare the PR base with the repository's current default branch.
2. Determine the complete intended closing set from the completed work and
   its record, independently of closing directives already in the PR body.
   Include carried-forward completed child issues and the integration PR's
   own intended completed issues. Use an empty set when no closures are
   intended.
3. Reconcile the intended set with GitHub's recognized closing issues in both
   directions. Inspect GitHub's closing-issue links, for example with
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`. Matching
   keywords in the PR body alone is insufficient.
4. Report any unavailable required evidence, missing or unexpected closures,
   or intended closures on a non-default base. Keep merge pending until the
   problem is resolved and the checks pass on recheck.
5. Immediately before merge, confirm the current PR head matches the approved
   revision. Use a revision-matching guard when supported (for example, the
   `gh pr merge` flag `--match-head-commit <approved-sha>`). Keep merge
   pending if the match cannot be confirmed.

After merge, confirm each intended issue is closed on GitHub before reporting
completion. Report any open or unverifiable issue and keep completion pending
until resolved.

## Post-merge cleanup

The host automatically attempts ticket cleanup after confirming the approved
PR merged, all intended issues closed, and applicable deployment verification
and worker use of the resources have finished. Run from outside the target
worktree. Preserve the [reflection procedure](#reflection). Record verified
results and any skipped or failed cleanup separately from merge status.
For projects without Git or GitHub PRs, use the existing completion route.

Use the private work record from [worktree creation](implementation.md#worktrees-and-branches).
Keep this scoped to the merged ticket. Before any mutation, establish
authority, including any explicit human approval required for irreversible
actions, and exclusive use of the affected resources. Include scoped cleanup
authority in final approval when appropriate. For each ticket resource,
verify its recorded identity and establish uninterrupted ticket ownership
from creation through cleanup with independent, trusted lifecycle evidence.
Matching paths, filesystem identities, ref names, tips or PR metadata alone
cannot establish continuity. A resource may have been removed, recreated or
reassigned at the same path or commit. If ownership history is incomplete or
reuse is confirmed, skip the affected resource. Maintain exclusive use
through mutation and revalidate directly before each operation and on retry.
Skip affected actions when evidence is missing, ambiguous or changed. Never
force deletion, reset, stash, broadly clean or remove retained evidence.

1. **Confirm identity and dependencies.** Query the PR in its recorded
   repository and confirm `MERGED`, the recorded base, feature head ref name,
   head SHA and head repository. Confirm intended issue closure and
   current default branch.
   Inspect current local and remote tips, branch protections/rules and all
   pages of open PRs, including heads and bases. Skip cleanup of ambiguous,
   protected, fork-owned, default, advanced or still-needed branch resources.
   Verify a single authoritative fetch and push destination and inspect Git
   environment, configuration and hooks for unintended side effects. Fetch only the
   authoritative base with
   `git -c fetch.writeCommitGraph=false fetch --no-tags --no-prune
   --no-prune-tags --no-auto-maintenance --no-recurse-submodules
   --refmap= <remote> refs/heads/<base>`.
   Record the fetched SHA from `FETCH_HEAD`. Require complete, ungrafted
   history and confirm the approved head is an ancestor of that SHA using
   `git --no-replace-objects merge-base --is-ancestor <head> <base-sha>`.
   A squash or rebase merge may fail this check. Skip worktree and branch
   deletion if identity, ancestry or dependencies are unverified.
2. **Remove the worktree and disposable files.** Match the recorded absolute
   path, common Git directory, registration, branch and approved head against
   `git worktree list --porcelain -z` and the checkout itself, checking the
   recorded filesystem identities. Exclude main and bare checkouts. Verify
   absence of locks, active operations (merge, rebase, cherry-pick, revert,
   bisect or sequencer), other users or workers, and submodules (index
   gitlinks). Inspect the registration for retained or unrecognized metadata,
   including its index, operation state, private refs and reflogs. Verify
   all retained commits and staged content are preserved by the approved
   history and the registration is wholly disposable. Skip uncertain contents.
   Inspect index flags for assume-unchanged and skip-worktree entries, and
   compare the actual filesystem without following symlinks to tracked paths,
   expected directories and linked-worktree metadata. Git status alone misses
   empty directories and can hide modifications. Compare the full stage-zero
   index (paths, object IDs and modes) with the preserved HEAD tree using
   `git --no-replace-objects ls-files --stage -z` and
   `git --no-replace-objects ls-tree -r -z <head>`. Reject unmerged entries.
   Independently read each tracked file's raw bytes and compare them with
   the HEAD blob (`git --no-replace-objects cat-file blob <oid>`), including
   the file type and executable mode. For a tracked symlink compare the raw
   link target bytes and type without following it. Do not use Git's stat
   cache, filtered hashes, clean/smudge transformations or EOL normalization
   as proof of equality. Skip if raw contents or modes differ or cannot be
   verified, including a checkout with transformed or unreadable content.
   Skip unexpected content, sparse checkouts, uncertain flags, mounts or
   identity changes. After these checks, confirm empty output from
   `git --no-optional-locks status --porcelain --untracked-files=all
   --ignored --ignore-submodules=none` only when Git configuration, filters
   and hooks cannot cause unintended side effects. Otherwise skip cleanup.
   Remove the verified linked worktree using `git worktree remove <path>`
   without force. For recorded disposable
   worker files, verify current identity and exclusive ownership and ensure
   removal is authorized. Skip shared, symlinked, changed or unrecognized
   paths and retained artifacts. Never recursively remove a directory based
   on its name.
3. **Handle missing worktrees.** Choose one absolute expiry cutoff and use
   `git worktree prune --dry-run --verbose --expire=<cutoff>` to inspect the
   complete affected set. Confirm truly obsolete paths, including that
   mounts are not merely unavailable. Require exclusive use of the common
   Git directory and that every entry is authorized and matches the ticket
   record, original registration identity, continuous ownership and
   preserved head. Inspect each registration directly even when its checkout
   is absent. Compare its index with the preserved HEAD tree as in step 2,
   using the registration as the Git directory. Inspect operation state,
   private refs, reflogs and other metadata for unique or retained work.
   Require verified disposable registration contents, with no unrecognized
   metadata or active operations. Skip if the index or any required evidence
   is inaccessible. Recheck the complete affected set immediately before
   `git worktree prune --expire=<cutoff>` with the same absolute cutoff.
   Retain locks and skip the entire prune if any entry is unrelated or
   uncertain.
4. **Remove feature branches.** Confirm the current branch tip equals the
   approved head and the fetched base preserves that commit. Before each
   deletion, identify all affected refs, including local remote-tracking
   refs mapped by the remote's refspecs, and confirm each is authorized and
   belongs to this ticket. Inspect their reflogs, including old and new
   tips, and trusted lifecycle records of local and remote prior tips.
   Confirm all recorded commits are reachable from the fetched base.
   Check branch configuration and other metadata removed by the operation
   for retained information. Skip if any commits or information would be
   lost or if the affected refs, recovery history or disposability of
   metadata cannot be established. An absent reflog alone does not establish
   that no prior tips exist. Confirm no worktree uses the local branch.
   Use `git branch -d -- <branch>` from a surviving checkout and honor
   refusal. For the remote branch, use a single
   explicit refspec and expected-value lease, within existing authority:
   `git push --no-mirror --no-follow-tags --no-prune --recurse-submodules=no
   --force-with-lease=refs/heads/<branch>:<approved-sha>
   <remote> :refs/heads/<branch>`. The lease guards against a changed tip.
   It cannot distinguish a recreated remote ref at the same tip. Skip if
   continuous ownership and exclusive use through deletion cannot be
   established. Never use an unconditional deletion or a force override.
   Verify the resulting ref state and treat a failed lookup as uncertainty.
5. **Update local main.** If present, confirm a clean, idle `main` checkout
   using the same repository identity and file/operation checks, including
   raw content, type and mode comparison from step 2, against its local HEAD.
   Confirm remote and default branch and fetch authoritative `main` using
   the scoped fetch above. Require local tip ancestry against the exact
   fetched SHA. In that checkout, use
   `git --no-replace-objects -c maintenance.auto=false merge --ff-only
   --no-autostash --no-overwrite-ignore <fetched-sha>`.
   Skip divergent, dirty, busy or unverified checkouts. If absent, do not
   create one.

For each resource, record changed, already absent/current, skipped or failed,
with the repository, PR, relevant paths, names, SHA and reason. On a failed
operation inspect resulting state before retrying, and repeat eligibility
checks. Stop affected actions if required evidence, permissions or resource
identity cannot be re-established. Skipped housekeeping does not undo a
confirmed merge.

### Historical inventory

From the verified Workflow Kit checkout or archive, run

```sh
uv run --locked workflow-housekeeping --dry-run --repo /path/to/project
```

This previews local worktree registrations, local branches and cached
remote-tracking refs. It uses local commit ancestry against cached
`origin/main` (or local `main` if unavailable), marks locks and prunable
registrations, and identifies branches still registered in worktrees.
Select the exact repository root (a checkout or bare repository). The
inventory isolates inherited Git environment and system/global configuration,
reports the selected root, and reports Git diagnostics as incomplete
inventory. The command runs no network lookups or file status checks and
never applies cleanup. Remote state, protections, PRs, clean/idle status,
ownership and historical authorization remain unverified. A candidate is an item to
investigate. It provides no authorization to delete it. Historical deletion
requires its own scope and approval.

## Reflection

Once per ticket, after merge and any applicable deployment verification, the
host automatically gives brief consideration to novel, actionable, reusable
lessons with a natural existing destination. Skip reflection after individual
workers, stages and retries. Remain silent if no lesson qualifies.

Review the available conversation for this ticket. Look for user corrections,
mistaken assumptions, unnecessary questions or retries, workflow friction and
approaches worth repeating. When context is incomplete, consult relevant
available handoffs, review findings and ticket records. Use only supported
evidence. Check existing guidance and skip one-off details or lessons already
covered. Do not save transcripts for reflection.

Keep project-specific lessons in the current project. For lessons that apply
across projects, propose a separate Workflow Kit follow-up and explain why.
When unsure, keep the lesson local.

Batch qualifying lessons into one review. Choose the narrowest applicable
existing instruction, skill, agent definition or workflow document for each.
Include the reason, destination path and exact proposed diff, and request
explicit opt-in for each suggestion individually. An explicit "remember this"
request triggers the same review immediately. Omit lessons already proposed
for the ticket. Declined or unanswered suggestions and those without explicit
opt-in cause no persistent changes and do not block ticket completion.

Apply existing change controls to approved suggestions and use follow-up work
for closed tickets. Obtain any designated formal approvals separately.

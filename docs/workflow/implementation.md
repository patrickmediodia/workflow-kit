# Implementation

## Worktrees and branches

For Git repositories, use one dedicated worktree per group of related changes.
For numbered issues, name branches `<issue-id>-<issue-slug>` using the unpadded
numeric issue ID and a lowercase kebab-case slug, without a provider prefix
(for example, `12-document-cli-help`).

Inspect existing worktrees and their branches, and reuse the appropriate
worktree for the group if one exists. For a new group, confirm the branch name
and worktree path are unused. If a remote exists, identify the authoritative
remote, fetch its latest `main` and create the branch in a separate worktree
directly from that fetched revision (for example,
`git worktree add -b <branch> <path> origin/main` after fetching `main` from
`origin` and updating `origin/main`). If the repository is genuinely local-only,
confirm and use its local `main` revision. Keep work pending if remote authority
or the base cannot be confirmed, or if the required fetch fails. Use another
worktree for unrelated groups. If the starting checkout has unrelated staged,
modified or untracked files, leave them there. Resolve branch or path conflicts
within the project rules without forcing a checkout, resetting a branch or
transferring unrelated changes. Without Git, follow the established project
process and continue using the existing work record.

## Implement and update the plan

Preserve behavior outside scope. Follow [verification](verification.md) for
self-review. Return to [planning](planning.md) for material scope or risk
changes and apply the [initial approval gate](approvals.md#initial-approval)
when the change exceeds the approved mandate. Record material decisions in
the plan and follow the [pull request rules](publication.md#pull-requests)
for the handoff.

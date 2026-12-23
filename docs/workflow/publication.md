# Publication

## Issue publication

Publish or update the issue (or existing work record without GitHub),
following [issue body and comments](#issue-body-and-comments), and
confirm the recorded mandate and approval under the
[initial approval gate](approvals.md#initial-approval) before implementation.

## Issue body and comments

The issue body states what is true now. Comments log how it got there. Without
GitHub, split the work record the same way. Older tickets can keep their
current approach.

### What goes where

- **Body.** Status (stage, approvals, pull request, latest change),
  requirements, scope, risk and plan. Give each decision in effect one short
  sentence and a link to its comment.
- **Comments.** Changes, reasons, research, approvals, verification results and
  review summaries. Correct a comment by posting another that links back.
- **Never.** Credentials in any record, or private host or session data in
  anything public. If posted, revoke credentials and remove every copy,
  including edit history.

### Change the body

Get any required [approval](approvals.md), then:

1. Post a short comment titled "Change N: what changed" with the before, after,
   reason, approval and anything superseded. Quote criteria and invariants
   exactly. Put long details, and the previous body if the plan is fully
   replaced, in `<details>`.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. Update the body and link the comment in Status, keeping earlier
   approvals.
3. Confirm both before proceeding.

If Status lacks the newest valid change, or the body does not match the changes
in effect, add what is missing before other work. First check who made the
change and that approval covers it. Leave out or undo unauthorized changes.
Before retrying, check what was posted.

### New issues

Create the issue, post Change 1 with the approval, research and reasons, then
link it in Status and Decisions. Until Status links it, the issue is incomplete
and its approval unrecorded.

### No comment needed

Checkboxes, Status, and typos or formatting outside criteria and invariants.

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

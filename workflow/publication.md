# Publication

## Issue publication

After [initial approval](approvals.md#initial-approval), publish or update the
issue, following [issue body and comments](#issue-body-and-comments). Confirm
the recorded mandate and approval before implementation.

## Issue body and comments

The body states what is true now. Comments log how it got there. Without GitHub,
split the existing work record the same way. Older tickets can keep their
current approach.

### What goes where

- **Body.** Status (stage, approvals, pull request, latest change),
  requirements, scope, risk and plan. Give each decision in effect one short
  sentence and a link to its comment.
- **Comments.** Changes, reasons, research, approvals, verification results and
  review summaries. Correct a comment by posting another that links back.
- **Never.** Credentials in any record, or local paths or private host or
  session data in anything public. If posted, revoke credentials and remove
  every copy, including edit history.

### Change the body

Get any required [approval](approvals.md), then:

1. Post a short comment titled "Change N: what changed" with the before, after,
   reason, approval and anything superseded. Quote criteria and invariants
   exactly. Put long details, and any fully replaced plan's previous body, in
   `<details>`.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher worker instead stops and reports, and the correction comes
   in a new batch.
3. Update the body and link the comment in Status, keeping earlier approvals.
4. Confirm both before proceeding.

If Status lacks the newest valid change, or the body does not match the changes
in effect, repair it before other work:

1. Check who made the change and that approval covers it.
2. Leave out or undo unauthorized changes.
3. Add what is missing.

Before retrying any post, check what was already posted, to avoid duplicates.

### New issues

1. Create the issue.
2. Post Change 1 with the approval, research and reasons.
3. Link it in Status and Decisions. Until then, the issue is incomplete and its
   approval unrecorded.

### No comment needed

Checkboxes, Status, "Where to resume", and typos or formatting outside criteria
and invariants.

## Pull requests

- Link the plan. Record changes, deviations, story-to-criterion mapping and
  verification, using `.github/pull_request_template.md` when available. Without
  GitHub, use the work record.
- Follow the
  [work record requirements](artifacts.md#documentation-and-work-records).
- Use closing directives only in pull requests to the default branch. Elsewhere,
  use `Refs`, and keep closing keywords out of commit and merge messages.
- Never close partial, deferred or unrelated work.

## Feature branches

Use one when separate ticket pull requests must reach the default branch
together. Project rules may name another target, but not
waive default branch [final approval](approvals.md#final-approval).

After the parent's [initial approval](approvals.md#initial-approval), the
orchestrator creates `feature/<parent-id>-<slug>` from the latest remote default
branch. Ticket worktrees start from its latest remote revision; ticket pull
requests target it. Confirm current-head checks before each merge, protected or
not.

After the first ticket merges, open a draft final pull request to the default
branch for combined CI. It lists `Closes` for completed tickets and `Refs` for
the parent, and needs [review](review.md#review-scope). Before merging, the
designated human chooses to merge, retarget or close each open ticket pull
request.

Never rewrite the feature branch. Merge `main` into a new branch from it,
then merge that by pull request with a merge commit. Clean updates need CI;
conflict resolutions also need review.

To move a ticket pull request off `main`, change its base, swap `Closes` for
`Refs`, report closing keywords in commits, compare the diff with the approved
change and get new CI.

## Parent issues

A feature branch needs a parent issue; single tickets don't. Link tickets
as sub-issues. Otherwise list them in a tracker parent, issue or work record.

Its body states the goal, decisions in effect, approvals and coverage, order
of work with dependencies and unplanned steps, feature branch, final pull request
and "Where to resume": each active ticket's stage, branch, last pushed revision,
next step and what awaits people. Link, never copy, ticket plans, approval
status, evidence and reviews.

Update it on stage changes, dispatches, handoffs and decisions sought or made;
batch freely. Post finished plans as "Not approved" comments before seeking
approval. Once the final pull request merges and sub-issues are confirmed
closed, the orchestrator closes it.

## Auto-merge safeguards

Never enable or initiate auto-merge. Preserve repository merge requirements.

- **Check** that it is disabled when resuming a pull request and before any
  action that could satisfy merge requirements, including pull request updates,
  branch pushes, remote rechecks, status updates and merges. If you cannot
  confirm it, keep work pending.
- **If enabled,** disable it within the approved authority and confirm before
  proceeding.
- **When merging,** avoid commands that can enable it implicitly, including
  `gh pr merge` on merge-queue branches if checks are or become pending. If no
  permitted path avoids it, keep merge pending.

## Merge and closure

Record the [final approval](approvals.md#final-approval) on the pull request or
in the work record, confirm it and meet the
[auto-merge safeguards](#auto-merge-safeguards). On GitHub, complete these
checks before merging:

1. Compare the base with the current default branch, or a ticket's
   [feature branch](#feature-branches).
2. List every completed issue the merge should close, including carried-forward
   tickets. Use the completed work and its record, not the pull request body.
   The list may be empty. Expect none on a feature branch. A moved pull request
   may still list its old closing link. This alone does not hold its merge into
   a feature branch. Confirm after merging that the issue is still open.
3. Compare the list in both directions with GitHub's recognized closing issues,
   not body keywords, for example with
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`.
4. Report unavailable required evidence, missing or unexpected closures, or
   intended closures on a non-default base. Keep merge pending until resolved
   and rechecked.
5. Confirm immediately before merge that the head matches the approved revision,
   using a guard when supported, such as
   `gh pr merge --match-head-commit <approved-sha>`. If the match cannot be
   confirmed, keep merge pending.

After merge, confirm each intended issue is closed. Report any open or
unverifiable issue and keep completion pending until resolved.

## Reflection

Reflect once per ticket, after merge and any applicable deployment verification,
or immediately on an explicit "remember this" request.

1. Look for user corrections, mistaken assumptions, unnecessary questions or
   retries, friction and approaches worth repeating.
2. Keep only lessons that are novel, actionable, reusable and supported by
   evidence, with a natural existing destination. Skip one-off details and
   anything already covered or proposed. If none qualifies, say nothing.
3. Propose all lessons in one review, each with its reason, destination path and
   exact diff.
4. Request explicit opt-in for each. Without it, make no persistent changes and
   do not hold up the ticket.
5. Apply approved lessons under existing change controls, with follow-up work
   for closed tickets. Obtain formal approvals separately.

- Never save transcripts for reflection.
- Keep project-specific or uncertain lessons in this project.
- Propose cross-project lessons as a separate Workflow Kit follow-up, and
  explain why.

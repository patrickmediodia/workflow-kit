# Publication

## GitHub commands

In every `gh` command for the project, name its repository:
`-R <owner>/<repository>`, or the path in `gh api`, instead of `{owner}/{repo}`.
If the host is not github.com, name it too: first in `-R`, or with `--hostname`
in `gh api`. Otherwise, `gh` may use another repository, such as Workflow Kit's.

## Issue publication

After [initial approval](approvals.md#initial-approval), publish or update the
issue, following [issue body and comments](#issue-body-and-comments). Confirm
the recorded mandate and approval before implementation.

## Issue body and comments

The body states what is true now. Comments log how it got there. Without GitHub,
split the existing work record the same way. Older tickets can keep their
current approach.

### What goes where

- **Visible body.** Start with a summary: what the change gives and depends on,
  its risk level and main risk, its cost, any irreversible step and each
  decision the approver must make. Then give status (stage, approvals, pull
  request and latest change), requirements and scope. Give each current decision
  one short sentence, linked to its comment.
- **Folded body.** Put detailed risk and review, tasks, planned checks, and
  migration and rollback in `<details>`. Never nest folds in an issue or pull
  request body. Leave a blank line after `</summary>` and before `</details>`,
  so that Markdown works.
- **Change comment.** Detailed design, exact wording, research and reasons,
  linked from the body.
- **Other comments.** Verification results, review summaries and approvals.
  Correct a comment by posting another that links back.
- **Never.** Credentials in any record, or local paths or private host or
  session data in anything public. If posted, revoke credentials and remove
  every copy, including edit history.

Never fold away, or leave only in a comment, a decision, cost, risk or
irreversible step that the approver is approving. State it in the visible body
and link the detail.

### Change the body

Get any required [approval](approvals.md), then:

1. Post one comment titled "Change N: what changed". Start with a short account
   of the before, after, reason, approval and anything superseded, quoting
   criteria and invariants exactly. If the design changed, follow with the full
   current design. Put long details, and any fully replaced plan's previous
   body, in `<details>`.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher worker instead stops and reports, and the correction comes
   in a new batch.
3. Update the body, keeping earlier approvals. Link the comment in Status and
   from every decision whose design it gives.
4. Confirm both before proceeding.

If Status lacks the newest valid change, or the body does not match the current
changes, repair it before other work:

1. Check who made the change and that approval covers it.
2. Leave out or undo unauthorized changes.
3. Add what is missing.

Before retrying any post, check what was already posted, to avoid duplicates.

### New issues

1. Create the issue.
2. Post Change 1, a [change comment](#what-goes-where), exactly as the approver
   saw it. Then post the approval as a separate comment.
3. Link both in Status, and Change 1 in Decisions. Until then, the issue is
   incomplete and its approval unrecorded.

### No comment needed

Checkboxes, Status, "Where to resume", and typos or formatting outside criteria
and invariants.

## Pull requests

- Link the plan. Record changes, deviations, story-to-criterion mapping and
  verification, using `.github/pull_request_template.md` when available. Without
  GitHub, use the work record.
- Fold detail [as in an issue](#what-goes-where). Keep visible the linked
  issues, each criterion's result, open findings and decisions, and a summary:
  what changed, final risk, main risk and irreversible steps, deviations and
  what the approver decides.
- Follow the
  [work record requirements](artifacts.md#documentation-and-work-records).
- Use closing directives only in pull requests to the default branch. Elsewhere,
  use `Refs`, and keep closing keywords out of commit and merge messages.
- Never close partial, deferred or unrelated work.

## Feature branches

Use a feature branch when two or more tickets, each with its own pull request,
must reach the default branch together. Project rules may name another target
branch, but they cannot waive [final approval](approvals.md#final-approval) for
the default branch.

With [milestones](planning.md#split-large-work-into-milestones), use a separate
feature branch for each milestone whose tickets must land together. Merge it
into the default branch before starting the next milestone.

### Set up and merge tickets

1. After the parent issue's
   [initial approval](approvals.md#initial-approval), the orchestrator creates
   `feature/<parent-id>-<slug>` from the latest remote default branch. With
   milestones, create each branch when its milestone starts, and name the
   milestone in the slug.
2. Start each ticket worktree from the latest remote feature branch, and target
   its pull request there, following the
   [closing keyword rules](#pull-requests).
3. Before each merge, confirm the checks on the current head, even if the branch
   is protected.
4. When a ticket's last pull request has merged and nothing is left to do, label
   its issue `in-feature-branch` and keep it open. Create the label if needed.
   Remove it if that changes, for example if the work is reverted or dropped. If
   you cannot label, carry on.

   To see the work that is left, filter by `is:open -label:in-feature-branch`.

### Final pull request

After the first ticket merges, open a draft pull request from the feature branch
to the default branch, so that CI tests the combined code.

- It lists `Closes` for each completed ticket and `Refs` for the parent issue,
  and needs [review](review.md#review-scope).
- Before the final pull request merges, merge, retarget or close each
  still-open ticket pull request, as the designated human chooses, because
  deleting the feature branch retargets open ones. Restore `Closes` on any
  retargeted to the default branch.
- Closing keywords in its commits can close issues on merge, unseen in GitHub's
  list of closing issues. Before the merge, the orchestrator tells the approver
  which issues they would close. After it, the orchestrator reopens any that
  should have stayed open.
- After [confirming the closures](#merge-and-closure), remove the label from all
  closed issues (`is:closed label:in-feature-branch`).

### Update from `main`

Never rewrite the feature branch. To update it:

1. Branch from it and merge `main` into the new branch.
2. Open a pull request into the feature branch, and merge it with a merge
   commit.

A clean update needs CI. One with conflict resolutions also needs review.

### Move a ticket pull request off `main`

1. Change its base to the feature branch and replace `Closes` with `Refs`.
2. Report any closing keywords in its commits, to handle at the
   [final merge](#final-pull-request). Do not rewrite pushed history.
3. Compare the diff with the approved change.
4. Get new CI. Changing the base may not start it; closing and reopening the
   pull request does.

## Parent issues

A feature branch or a set of milestones needs a parent issue. A single ticket
does not. Link each ticket to the parent as a sub-issue, using `gh` 2.94.0+, the
website or the API (which takes the issue `id`). Without sub-issues, list the
tickets in a tracker parent item, issue or work record.

The parent issue's body states:

- the goal and current decisions
- the approvals and what they cover
- the order of work, with dependencies and unplanned steps
- the [milestones](planning.md#split-large-work-into-milestones), if any: what
  each makes possible, and its status
- each feature branch and its final pull request
- "Where to resume": each active ticket's stage, branch, last pushed revision,
  next step and what is waiting on people

Link to ticket plans, approval status, evidence and reviews. Never copy them.

- Update the body when a stage changes, a worker is dispatched or hands off, or
  a decision is requested or made. You may batch updates.
- Post each finished ticket plan as a comment marked "Not approved" before
  requesting its approval.
- The orchestrator closes the parent issue after the final pull request merges.
  With milestones, it waits until the last milestone's work is merged or the
  designated human stops. Every included ticket must first be confirmed closed.
  A deferred or dropped ticket is not included once unlinked from the parent or
  recorded there as such.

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

1. Compare the base with the current default branch or, for a ticket on a
   [feature branch](#feature-branches), with that branch.
2. List every completed issue the merge should close, including carried-forward
   tickets. Use the completed work and its record, not the pull request body.
   The list may be empty, and should be for a merge into a feature branch.
   A pull request moved there from `main` may still list its old closing link.
   That alone does not hold the merge, but afterwards confirm that the issue is
   still open.
3. Compare the list in both directions with GitHub's recognized closing issues,
   not body keywords, for example with
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`.
4. Report unavailable required evidence, missing or unexpected closures, or
   intended closures on a non-default base. Keep merge pending until resolved
   and rechecked.
5. Confirm immediately before merge that the head matches the approved revision,
   or a later one that an [early approval](approvals.md#final-approval) covers.
   Use a guard when supported, such as
   `gh pr merge --match-head-commit <approved-sha>`, with the SHA of that head.
   If the match cannot be confirmed, keep merge pending.

After merge, confirm each intended issue is closed. Report any open or
unverifiable issue and keep completion pending until resolved.

## Reflection

Reflect once per ticket, after merge and any applicable deployment verification,
or immediately on an explicit "remember this" request.

1. Look for user corrections, mistaken assumptions, unnecessary questions or
   retries, friction and approaches worth repeating.
2. Keep only lessons that are novel, actionable, reusable and supported by
   evidence, with a natural existing destination. Skip one-off details and
   anything already covered or proposed. A repeated mistake still qualifies. If
   none qualifies, say nothing.
3. Propose all lessons in one review, each with its reason, destination path and
   exact diff. For a repeated mistake, propose a
   [check](implementation.md#enforce-rules) before an instruction.
4. Request explicit opt-in for each. Without it, make no persistent changes and
   do not hold up the ticket.
5. Apply approved lessons under existing change controls, with follow-up work
   for closed tickets. Obtain formal approvals separately.

- Never save transcripts for reflection.
- Keep project-specific or uncertain lessons in this project.
- Propose cross-project lessons as a separate Workflow Kit follow-up, and
  explain why.

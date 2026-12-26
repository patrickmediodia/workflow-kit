# Publication

## GitHub commands

In every `gh` command for the project, name its repository:
`-R <owner>/<repository>`, or the path in `gh api`, instead of `{owner}/{repo}`.
If the host is not github.com, name it too: first in `-R`, or with `--hostname`
in `gh api`. Otherwise, `gh` may use another repository, such as Workflow Kit's.

## Issue publication

After [initial approval](approvals.md#initial-approval), publish or update the
issue under [issue body and comments](#issue-body-and-comments), and confirm the
recorded mandate and approval before implementation.

## Issue body and comments

The body states what is true now. Comments log how it got there. Without GitHub,
split the work record the same way.

### What goes where

- **Visible body.** A summary of what the change gives and depends on, its risk
  level and main risk, its cost, any irreversible step and each decision the
  approver must make. Then status (stage, approvals, pull request and latest
  change), requirements and scope. Give each current decision one short
  sentence, linked to its comment.
- **Folded body.** Detailed risk and review, tasks, planned checks, and
  migration and rollback go in `<details>`. Never nest folds in an issue or pull
  request. Leave a blank line after `</summary>` and before `</details>`, or
  Markdown breaks.
- **Change comment.** Detailed design, exact wording, research and reasons,
  linked from the body.
- **Other comments.** Verification results, review summaries and approvals.
  Correct a comment by posting another that links back.

Never fold away, or leave only in a comment, a decision, cost, risk or
irreversible step that the approver is approving. State it in the visible body
and link the detail.

Never post credentials, and in anything public no local paths or private host or
session data. If posted, revoke credentials and remove every copy, including
edit history.

Before you retry a post, check what was already posted.

### Change the body

Ticking checkboxes, updating Status or "Where to resume", and fixing typos or
formatting outside criteria and invariants need no comment. For anything else,
get any required [approval](approvals.md), then:

1. Post a comment titled "Change N: what changed". Start with the before, after,
   reason, approval and anything superseded, quoting criteria and invariants
   exactly. If the design changed, follow with the full current design. Fold
   long details, and the previous body of a fully replaced plan.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher worker stops and reports instead.
3. Update the body, keeping earlier approvals. Link the comment in Status and
   from each decision whose design it gives.
4. Confirm both before you proceed.

If Status lacks the newest valid change, or the body does not match the current
changes, repair that first. Check who made each change and that approval covers
it, undo or leave out unauthorized changes, and add what is missing.

### New issues

1. Create the issue.
2. Post Change 1, a [change comment](#what-goes-where), exactly as the approver
   saw it. Then post the approval as a separate comment.
3. Link both in Status, and Change 1 in Decisions. Until then, the issue is
   incomplete and its approval unrecorded.

## Pull requests

- Link the plan. Record changes, deviations, story-to-criterion mapping and
  verification, using `.github/pull_request_template.md` if available. Without
  GitHub, use the work record.
- Keep visible the linked issues, each criterion's result, open findings and
  decisions, and a summary: what changed, final risk, main risk and irreversible
  steps, deviations and what the approver decides. Fold the rest
  [as in an issue](#what-goes-where).
- Follow the
  [work record requirements](artifacts.md#documentation-and-work-records).
- Use closing keywords only in pull requests to the default branch. Elsewhere,
  use `Refs`, and keep closing keywords out of commit and merge messages.
- Never close partial, deferred or unrelated work.

## Feature branches

Use a feature branch when two or more tickets, each with its own pull request,
must reach the default branch together. Project rules may name another target
branch, but cannot waive [final approval](approvals.md#final-approval) for the
default branch.

With [milestones](planning.md#split-large-work-into-milestones), give each
milestone whose tickets must land together its own branch, and merge it before
you start the next milestone.

### Ticket merges

- After the parent issue's [initial approval](approvals.md#initial-approval),
  the orchestrator creates `feature/<parent-id>-<slug>` from the latest remote
  default branch. A milestone's branch is created when it starts and named for
  it.
- Start each ticket worktree from the latest remote feature branch and target
  its pull request there. Use `Refs`, and keep closing keywords out of commit
  and merge messages.
- Before each merge, confirm the checks on the current head, even if the branch
  is protected.
- When a ticket has nothing left to do after its last pull request merges, label
  its issue `in-feature-branch` and keep it open. Create the label if needed,
  and remove it if the work is reverted or dropped. If you cannot label, carry
  on. `is:open -label:in-feature-branch` lists the work that is left.

To move a ticket pull request from `main` to the feature branch, change its base
and replace `Closes` with `Refs`. Report any closing keywords in its commits, to
handle at
the [final merge](#final-pull-request). Compare the diff with the approved
change and get new CI (close and reopen the pull request if it does not start).

### Update from `main`

Never rewrite the feature branch or pushed history. Branch from the feature
branch, merge `main` into it, open a pull request into the feature branch and
merge that with a merge commit. A clean update needs CI. One with conflict
resolutions also needs review.

### Final pull request

After the first ticket merges, open a draft pull request from the feature branch
to the default branch, so that CI tests the combined code. It lists `Closes` for
each completed ticket and `Refs` for the parent issue, and needs
[review](review.md#review-scope).

Before it merges:

- Merge, retarget or close each open ticket pull request, as the designated
  human chooses, because deleting the feature branch retargets them. Restore
  `Closes` on any retargeted to the default branch.
- Tell the approver which issues closing keywords in its commits would close.
  GitHub's list of closing issues does not show them.

After it merges, reopen any issue that should have stayed open,
[confirm the closures](#merge-and-closure) and remove the label from closed
issues (`is:closed label:in-feature-branch`).

## Parent issues

A feature branch or a set of milestones needs a parent issue. A single ticket
does not. Link each ticket to it as a sub-issue, or list the tickets in it if
the tracker has none.

Its body holds what a new session needs to resume:

- the goal and current decisions
- the approvals and what they cover
- the order of work, with dependencies and unplanned steps
- each [milestone](planning.md#split-large-work-into-milestones): what it makes
  possible, and its status
- each feature branch and its final pull request
- "Where to resume": each active ticket's stage, branch, last pushed revision,
  next step and what is waiting on people

Link to ticket plans, approval status, evidence and reviews. Never copy them.

- Update the body when a stage changes, a worker is dispatched or hands off, or
  a decision is requested or made. You may batch updates.
- Before you request approval of a finished ticket plan, post it as a comment
  marked "Not approved".
- Close the parent issue after the final pull request merges, and with
  milestones, only after the last one's work is merged or the designated human
  stops. First confirm that every included ticket is closed. A deferred or
  dropped ticket stops being included once unlinked or recorded there as such.

## Auto-merge safeguards

Never enable or initiate auto-merge. Preserve repository merge requirements.

- **Check** that it is disabled when you resume a pull request and before any
  action that could satisfy merge requirements, including pull request updates,
  branch pushes, remote rechecks, status updates and merges. If you cannot
  confirm it, keep the work pending.
- **If it is enabled,** disable it within the approved authority and confirm
  before you proceed.
- **When merging,** avoid commands that can enable it implicitly, including
  `gh pr merge` on a merge-queue branch while checks are or may become pending.
  If no permitted path avoids it, keep the merge pending.

## Merge and closure

If a step fails or you cannot confirm it, hold the merge and report why.

1. Record the [final approval](approvals.md#final-approval) on the pull request
   or in the work record, and confirm it.
2. Meet the [auto-merge safeguards](#auto-merge-safeguards).
3. On GitHub, confirm that the base is the default branch, or the feature branch
   for its ticket, and that GitHub will close exactly the issues that this merge
   should close. Those are all completed issues, including carried-forward
   tickets, or none for a merge into a feature branch. Take them from the work
   record, not the pull request body or its keywords:
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`.
4. Right before you merge, confirm that the head is the approved revision, or a
   later one that an [early approval](approvals.md#final-approval) covers. Guard
   the merge where you can:
   `gh pr merge <pr> --match-head-commit <sha>`.
5. Confirm that each issue the merge should close is closed. Report any open or
   unverifiable one, and keep completion pending until it is resolved.

A pull request moved to a feature branch from `main` may still list its old
closing link. That alone does not hold the merge, but confirm afterwards that
the issue is still open.

## Reflection

Once per ticket, after merge and any deployment check, or at once when the user
says "remember this":

1. From corrections, wrong assumptions, needless questions or retries, friction
   and approaches worth repeating, keep lessons that are actionable, reusable,
   supported by evidence and have a natural home. Skip one-off details and
   anything already covered or proposed, unless it is a repeated mistake. If
   none qualifies, say nothing.
2. Propose them all in one review, each with its reason, destination and exact
   diff. For a repeated mistake, propose a
   [check](implementation.md#enforce-rules) before an instruction.
3. Change nothing without an explicit yes for each, and do not hold up the
   ticket for it.
4. Apply approved lessons under the usual change controls, as follow-up work if
   the ticket is closed. That yes is not a formal approval.

Never save transcripts for reflection. Keep project-specific or uncertain
lessons in this project, and propose cross-project ones as a separate Workflow
Kit follow-up with the reason.

# Publication

## Issue publication

After [initial approval](approvals.md#initial-approval), publish or update the
issue, following [issue body and comments](#issue-body-and-comments).

## Issue body and comments

The body states what is true now. Comments log how it got there. Without GitHub,
split the existing work record the same way.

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
   exactly. Put long details, and any fully replaced plan's previous body, in
   `<details>`.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher instead stops and reports, and the correction comes in a
   new batch.
3. Update the body and link the comment in Status, keeping earlier approvals.
4. Confirm both before proceeding.

If the body or its Status does not match the changes in effect, fix that before
other work. First check who made the change and that approval covers it. Leave
out or undo unauthorized changes. Before retrying, check what was posted.

### New issues

Create the issue, post Change 1 with the approval, research and reasons, then
link it in Status and Decisions. Until then, the issue is incomplete and its
approval unrecorded.

### No comment needed

Checkboxes, Status, and typos or formatting outside criteria and invariants.

## Pull requests

- Link the plan. Record changes, deviations, story-to-criterion mapping and
  verification, using `.github/pull_request_template.md` when available. Without
  GitHub, use the work record.
- Follow the
  [work record requirements](artifacts.md#documentation-and-work-records).
- Use closing directives only in pull requests to the default branch. Elsewhere,
  use issue references.
- When merging into an integration branch, record completed child issues. The
  final pull request to the default branch closes them with its own.
- Never close partial, deferred or unrelated work.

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

Confirm the recorded [final approval](approvals.md#final-approval) and meet the
[auto-merge safeguards](#auto-merge-safeguards). On GitHub, then:

1. Compare the base with the current default branch.
2. List every completed issue the merge should close, including carried-forward
   child issues. Use the completed work and its record, not the pull request
   body. The list may be empty.
3. Compare the list in both directions with GitHub's recognized closing issues,
   not body keywords, for example with
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`.
4. Report unavailable required evidence, missing or unexpected closures, or
   intended closures on a non-default base. Keep merge pending until resolved
   and rechecked.
5. Immediately before merge, confirm the head matches the approved revision,
   using a guard when supported, such as
   `gh pr merge --match-head-commit <approved-sha>`. If the match cannot be
   confirmed, keep merge pending.

After merge, confirm each intended issue is closed. Report any open or
unverifiable issue and keep completion pending until resolved.

## Reflection

- **Look for** corrections, mistaken assumptions, unnecessary questions or
  retries, friction and approaches worth repeating. Never save transcripts for
  this.
- **Keep** only lessons that are novel, actionable, reusable and supported by
  evidence, with a natural existing destination. Skip one-off details and
  anything already covered or proposed. If none qualifies, say nothing.
- **Propose** all lessons in one review, each with its reason, destination path
  and exact diff. Request explicit opt-in for each. Without it, make no
  persistent changes and do not hold up the ticket.
- **Apply** approved lessons under existing change controls, with follow-up work
  for closed tickets. Obtain formal approvals separately.
- **Scope.** Keep project-specific or uncertain lessons in this project. For
  cross-project ones, propose a separate Workflow Kit follow-up and explain why.

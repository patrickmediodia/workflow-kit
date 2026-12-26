# Approvals

## Initial approval

At every risk level, get the designated human's explicit approval of the issue
draft and plan before you create the issue. Approval covers the exact text that
the human was shown:

- Finish editing before you ask.
- It covers the folded parts and the linked current change comments. Give the
  human both, and say so in the request.
- Whoever publishes may fill only marked links, IDs and results copied from the
  named reports.
- After approval, changing the wording of a criterion, an invariant or the
  scope needs the human's agreement.

After approval, record the approver and approved mandate in the issue, and
confirm the published issue and approval before implementation. For an existing
issue, confirm that a recorded approval covers the current mandate, or get one
and confirm its record. Without GitHub, use the existing work record.

- **Several tickets.** Record one approval once, with its conditions and limits,
  on the [parent issue](publication.md#parent-issues), and link it from each
  ticket.
- **[Lightweight change](README.md#short-path-for-lightweight-changes).**
  Approve a short plan. There is no issue: the pull request or work record holds
  the plan and approvals.

## Changes after approval

Carry out or dispatch the remaining authorized in-scope steps without asking
again, such as updating the issue, work record and pull request,
implementation, verification, reviews, fixes, rechecks, pushes to the issue
branch and minor in-scope plan edits.

- Before you proceed, record plan changes under
  [issue body and comments](publication.md#issue-body-and-comments), and confirm
  them.
- For a material change beyond the approved mandate, return to
  [planning](planning.md), [risk assessment](risk.md) and initial approval. If
  only the risk rating differs, follow
  [reassess the reviewed change](risk.md#reassess-the-reviewed-change).
- Pause when scope or authority is unclear.
- If a required approval is missing, or a required record or publication fails
  or cannot be confirmed, keep the work pending and report the blocker.
- Irreversible actions need explicit human approval. Setup, releases and
  publication outside the approved change need their own approval.
- Host and managed restrictions and stronger project rules still apply.

## Final approval

After required checks and reviews pass, get the designated human's explicit
approval of the current reviewed revision. Initial approval, passing checks and
review verdicts do not substitute for it. Only a
[standing approval](#standing-approval-for-a-feature-branch) does.

Before you merge or accept the change, record the approver and covered revision
in the pull request or work record, and confirm the record.

If the revision changes, renew the affected checks and reviews and get fresh
final approval, unless an early approval covers the change.

**Early approval.** A human may approve a revision earlier, on condition that
its checks and reviews pass. It also covers later commits that only fix what
checks or reviews find, once checks and reviews pass on the new head. Any other
new commit cancels it, and so does:

- a fix that changes the scope, a criterion or an invariant, or raises the risk
  level
- a fix that removes, skips or weakens a test or check
- a finding that the request hid a decision, cost, risk or irreversible step

Apart from such an early approval, a message sent before the human saw the
request is not an answer to it.

## Approve several steps at once

One reply can approve several steps, such as "merge, tag and publish if the
checks pass". The request must name each step in order, with:

- its exact target
- any text to be published
- the checks that must pass before it

Record the request and reply before you start. A step that was not named is not
approved. Stop and ask again before the next step if:

- the approved head changed, or the merge added more than the approved diff
- a named check failed, was skipped or cannot be confirmed
- a target, version or text to be published changed, or a later commit made that
  text wrong
- an earlier step failed or its result cannot be confirmed

Commits that an [early approval](#final-approval) covers do not count as a
changed head or as more than the approved diff, and a check that failed before
them does not count once it passes on the new head. Every other reason to stop
still applies.

If a step or check fails after the merge, ask whether to revert or fix forward.
An early approval does not cover that fix or the steps after it.

A commit that the approved merge creates may be filled in as a result. At
Critical, approve each irreversible action separately.

## Standing approval for a feature branch

A designated human may explicitly approve several tickets' merges into a
[feature branch](publication.md#feature-branches) at once. It never covers a
merge into the default branch. Record the branch, the tickets and these
conditions, which each merge must meet:

- The ticket has an approved plan, and its pull request targets that branch.
- Required checks passed on the current head.
- Required review approved that head, with no blocking findings.
- The ticket is neither Critical nor rated above its approved level.
- The merge involves no deployment, publication or irreversible effect.

Only the approver can add tickets, and may withdraw the approval at any time.
Any other merge needs its own final approval, including a merge of updates from
`main`.

Link the approval and the head revision on each pull request that it covers.
When you request final approval of the final pull request, list those merges'
advisory findings.

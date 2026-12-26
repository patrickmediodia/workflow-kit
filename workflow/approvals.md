# Approvals

## Initial approval

At every risk level, get the designated human's explicit approval of the issue
draft and plan before you create the issue. It covers only the exact text that
the human was shown, including folded parts and linked current change comments:

- Give both, and say that approval covers them.
- Whoever publishes may fill only marked links, IDs and results copied from the
  named reports.
- Later changes to the wording of a criterion, an invariant or the scope need
  the human's agreement.

Then record the approver and approved mandate in the issue, or without GitHub in
the work record, and confirm the published issue and approval before
implementation. For an existing issue, confirm that a recorded approval covers
the current mandate, or get one and confirm its record.

- **Several tickets.** Record one approval once, with its conditions and limits,
  on the [parent issue](publication.md#parent-issues), and link it from each
  ticket.
- **[Lightweight change](README.md#short-path-for-lightweight-changes).**
  Approve a short plan. There is no issue: the pull request or work record holds
  the plan and approvals.

## Changes after approval

Finish the approved, in-scope work, including pushes to the issue branch and
minor plan edits, without asking again. Record
plan changes under
[issue body and comments](publication.md#issue-body-and-comments), and confirm
them before you proceed.

- For a material change beyond the approved mandate, return to
  [planning](planning.md), [risk assessment](risk.md) and initial approval. If
  only the risk rating differs, follow
  [reassess the reviewed change](risk.md#reassess-the-reviewed-change).
- Pause when scope or authority is unclear.
- If a required approval, record or publication is missing, fails or cannot be
  confirmed, keep the work pending and report the blocker.
- Irreversible actions need explicit human approval. Setup, releases and
  publication outside the approved change need their own.
- Host and managed restrictions and stronger project rules still apply.

## Final approval

After required checks and reviews pass, get the designated human's explicit
approval of the current reviewed revision. Initial approval, passing checks and
review verdicts do not substitute for it. Only a
[standing approval](#standing-approval-for-a-feature-branch) does.

- Before you merge or accept the change, record the approver and covered
  revision in the pull request or work record, and confirm the record.
- If the revision changes, renew the affected checks and reviews and get fresh
  final approval, unless an early approval covers the change.
- A message sent before the human saw the request is not an answer to it, except
  as an early approval.

**Early approval.** A human may approve a revision before its checks and reviews
have finished, on condition that they pass. It also covers later commits that
only fix what checks or reviews find, once checks and reviews pass on the new
head. Any other new commit cancels it, and so does:

- a fix that changes the scope, a criterion or an invariant, or raises the risk
  level
- a fix that removes, skips or weakens a test or check
- a finding that the request hid a decision, cost, risk or irreversible step

## Approve several steps at once

One reply can approve several steps, such as "merge, tag and publish if the
checks pass". The request must name each step in order, with its exact target,
any text to be published and the checks that must pass before it. Record the
request and reply before you start. A step that was not named is not approved.

Stop and ask again before the next step if:

- the approved head changed, or the merge added more than the approved diff
- a named check failed, was skipped or cannot be confirmed
- a target, version or text to be published changed, or a later commit made that
  text wrong
- an earlier step failed or its result cannot be confirmed

Commits that an [early approval](#final-approval) covers do not count as a
changed head or as more than the approved diff, and a check that failed before
them does not count once it passes on the new head. The other reasons still
apply.

If a step or check fails after the merge, ask whether to revert or fix forward.
An early approval does not cover that fix or the steps after it.

A commit that the approved merge creates may be filled in as a result. At
Critical, approve each irreversible action separately.

## Standing approval for a feature branch

A designated human may explicitly approve several tickets' merges into a
[feature branch](publication.md#feature-branches) at once, never a merge into
the default branch. Record the branch, the tickets and these conditions, which
each merge must meet:

- The ticket has an approved plan, and its pull request targets that branch.
- Required checks passed on the current head.
- Required review approved that head, with no blocking findings.
- The ticket is neither Critical nor rated above its approved level.
- The merge involves no deployment, publication or irreversible effect.

Only the approver can add tickets, and may withdraw the approval at any time.
Any other merge needs its own final approval, including a merge of updates from
`main`.

Link the approval and the head revision on each pull request that it covers.
When you ask for final approval of the final pull request, list those merges'
advisory findings.

# Workflow documentation

For the orchestrator only. Read [AGENTS.md](../AGENTS.md) first.

## Start or resume

Questions that request no change need no orchestrated run. For changes:

1. Read [delegation](workflow/delegation.md) and
   [artifacts](workflow/artifacts.md).
2. If resuming, reconcile pending state publication and confirm the saved state
   before dispatching or accepting work.
3. Follow [live reporting](workflow/delegation.md#live-reporting) before every
   dispatch, including the first planner and manual assignments.
4. Start a new change at Planning. For an existing pull request:
   1. Apply the
      [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards).
   2. Check the latest handoff, approved mandate, current revision and
      [evidence](workflow/verification.md#renew-evidence).
   3. Resume at the first unmet gate.

## Stages

- Follow the gates in order, and check each one yourself.
- Read a stage's guides before dispatching, deciding or advancing.
- Return to affected stages when requirements or evidence change.
- After initial approval, dispatch authorized work under
  [changes after approval](workflow/approvals.md#changes-after-approval).
- Apply the auto-merge safeguards before any action that could satisfy merge
  requirements.

| Stage | Who | Read | Gate |
| --- | --- | --- | --- |
| Planning | Planner | [Planning](workflow/planning.md), [risk levels](workflow/risk.md#risk-levels) | Complete researched plan, risk and mandate |
| Initial approval | Designated human | [Initial approval](workflow/approvals.md#initial-approval) | Explicit approval of the draft and plan |
| Issue publication | Publisher | [Issue publication](workflow/publication.md#issue-publication) | Published mandate and approval confirmed before implementation |
| Implementation | Implementer | [Implementation](workflow/implementation.md), [verification](workflow/verification.md#check-the-change) | In-scope, self-reviewed change |
| Risk rating, before review and when needed again | Classifier | [Reassessment](workflow/risk.md#reassess-the-reviewed-change) | Higher of approved and classified levels applied |
| Pull request, updated throughout | Publisher | [Pull requests](workflow/publication.md#pull-requests), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) | Work and evidence published within scope |
| Verification, when needed | [Verifier](workflow/delegation.md#when-to-use-each-worker) | [Verification](workflow/verification.md), [risk levels](workflow/risk.md#risk-levels) | Required checks and evidence current. Separate verifier at Elevated and Critical |
| Review | Reviewers, synthesizer | [Review](workflow/review.md), [risk levels](workflow/risk.md#risk-levels) | Required verdicts in, findings fixed and rechecked |
| Final approval | Designated human, artifact writer at Elevated and Critical | [Final approval](workflow/approvals.md#final-approval) | Explicit approval of the reviewed revision |
| Merge and closure | Publisher | [Merge and closure](workflow/publication.md#merge-and-closure), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) | Merged, intended issues confirmed closed |
| Reflection | Host | [Reflection](workflow/publication.md#reflection) | Lessons proposed for opt-in |

## Exceptions

| Situation | Follow |
| --- | --- |
| State not published or confirmed | [Live reporting](workflow/delegation.md#live-reporting) |
| Worker unavailable | [Worker unavailability](workflow/delegation.md#worker-unavailability) |
| Risk rating differs from the approved level | [Reassessment](workflow/risk.md#reassess-the-reviewed-change) |
| Plan edit, scope change, missing approval or unconfirmed publication | [Changes after approval](workflow/approvals.md#changes-after-approval) |
| Stale or missing evidence, or a changed revision | [Renew evidence](workflow/verification.md#renew-evidence), then the affected review, risk and approval gates |
| Merge requirements, base, closing issues or head not confirmed | [Merge and closure](workflow/publication.md#merge-and-closure) |
| Local-only repository or no Git | [Worktrees and branches](workflow/implementation.md#worktrees-and-branches) |
| No GitHub | [Work records](workflow/artifacts.md#documentation-and-work-records) and [approvals](workflow/approvals.md) |

## Ticket files

Follow [ticket files](workflow/artifacts.md#ticket-files) for IDs and
references.

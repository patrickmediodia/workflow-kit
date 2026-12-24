# Workflow documentation

For the orchestrator only. Read [AGENTS.md](../AGENTS.md) first.

## Start or resume

For a Lightweight change, take the
[short path](#short-path-for-lightweight-changes). For other changes:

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

## Short path for Lightweight changes

If the change is within the [Lightweight limits](workflow/risk.md#lightweight-limits),
do it yourself, without workers, a new issue or state publication. Read only the
guides linked below.

1. **Propose.** In a few lines, give the change, why it is Lightweight, the
   checks and the steps to approve. Get
   [initial approval](workflow/approvals.md#initial-approval).
2. **Edit.** Follow [implementation](workflow/implementation.md) in a separate
   worktree. Run lint and relevant tests, and self-review with the files for the
   core and any triggered [lenses](workflow/risk.md#select-review-lenses).
3. **Open the pull request** under the
   [publication rules](workflow/publication.md#pull-requests) and
   [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards).
   Include the plan and approval. Wait for
   [CI that counts](workflow/verification.md#rely-on-recorded-evidence).
4. **Ask for [final approval](workflow/approvals.md#final-approval).** Compare
   the final diff with the limits first. Give the diff, the CI result, and say
   that nobody independent has reviewed it.
5. **[Merge](workflow/publication.md#merge-and-closure)** and do any other
   approved steps.

If a limit is broken or you become unsure, stop. Follow the steps for other
changes above, with the work so far as input. The change then needs approval of
its new plan and an independent review.

## Stages

- Follow the gates in order, and check each one yourself.
- Read a stage's guides before dispatching, deciding or advancing.
- Return to affected stages when requirements or evidence change.
- After initial approval, carry out or dispatch authorized work under
  [changes after approval](workflow/approvals.md#changes-after-approval).
- Apply the auto-merge safeguards before any action that could satisfy merge
  requirements.

| Stage | Who | Read | Gate |
| --- | --- | --- | --- |
| Planning | Planner | [Planning](workflow/planning.md), [risk levels](workflow/risk.md#risk-levels) | Complete researched plan, risk and mandate |
| Initial approval | Designated human | [Initial approval](workflow/approvals.md#initial-approval) | Explicit approval of the draft and plan |
| Issue publication | Orchestrator | [Issue publication](workflow/publication.md#issue-publication) | Published mandate and approval confirmed before implementation |
| Implementation | Implementer | [Implementation](workflow/implementation.md), [verification](workflow/verification.md#check-the-change) | In-scope, self-reviewed change |
| Pull request, updated throughout | Orchestrator | [Pull requests](workflow/publication.md#pull-requests), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) | Work and evidence published within scope. CI finished before review starts |
| Verification | CI, plus a [verifier](workflow/delegation.md#when-to-use-each-worker) when needed | [Verification](workflow/verification.md), [risk levels](workflow/risk.md#risk-levels) | Required checks and evidence current. Separate verifier at Critical |
| Risk rating, before other review work and when needed again | Reviewer, or classifier at Critical | [Reassessment](workflow/risk.md#reassess-the-reviewed-change) | Higher of approved and rated levels applied |
| Review | Reviewer. At Critical, several reviewers and a synthesizer | [Review](workflow/review.md), [risk levels](workflow/risk.md#risk-levels) | Required verdicts in, findings fixed and rechecked |
| Final approval | Designated human, with an artifact writer at Critical | [Final approval](workflow/approvals.md#final-approval) | Explicit approval of the reviewed revision |
| Merge and closure | Orchestrator | [Merge and closure](workflow/publication.md#merge-and-closure), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) | Merged, intended issues confirmed closed |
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
| Upgrading Workflow Kit | [Workflow Kit upgrades](workflow/risk.md#workflow-kit-upgrades) |
| No GitHub | [Work records](workflow/artifacts.md#documentation-and-work-records) and [approvals](workflow/approvals.md) |

## Ticket files

Follow [ticket files](workflow/artifacts.md#ticket-files) for IDs and
references.

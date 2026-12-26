# Workflow documentation

For the orchestrator only. Read [AGENTS.md](../AGENTS.md) first.

## Start or resume

For a Lightweight change, take the
[short path](#short-path-for-lightweight-changes). For other changes:

1. Read [delegation](delegation.md), [artifacts](artifacts.md) and
   [GitHub commands](publication.md#github-commands).
2. If resuming, reconcile pending state publication and confirm the saved state
   before dispatching or accepting work.
3. Follow [live reporting](delegation.md#live-reporting) before every
   dispatch, including the first planner and manual assignments.
4. Start a new change at Planning. If the work needs several tickets, first
   consider [milestones](planning.md#split-large-work-into-milestones). If
   tickets with separate pull requests must reach the default branch together,
   read [Feature branches](publication.md#feature-branches). If you use
   milestones or a feature branch, read
   [Parent issues](publication.md#parent-issues), and publish the approved parent
   issue before asking for approval of any ticket plan.

   For an existing pull request:

   1. Apply the
      [auto-merge safeguards](publication.md#auto-merge-safeguards).
   2. Check the latest handoff, approved mandate, current revision and
      [evidence](verification.md#renew-evidence).
   3. Resume at the first unmet gate.

To resume from a [parent issue](publication.md#parent-issues), even without
saved state:

1. Have the user confirm that no other session is working on it.
2. Check it against current branches, pull requests, CI and evidence.
3. Find unpushed or interrupted work. Ask the user for work you cannot reach
   before redoing it.
4. Check out existing remote branches in new worktrees.
5. Correct the parent issue,
   [recover state](delegation.md#live-reporting) and continue. Do not repeat
   finished work.

## Short path for Lightweight changes

If the change is within the [Lightweight limits](risk.md#lightweight-limits),
do it yourself, without workers, a new issue or state publication. Read only the
guides linked below.

1. **Propose.** In a few lines, give the change, why it is Lightweight, the
   checks and the steps to approve. Get
   [initial approval](approvals.md#initial-approval).
2. **Edit.** Follow [implementation](implementation.md) in a separate
   worktree. Run lint and relevant tests, and self-review with the files for the
   core and any triggered [lenses](risk.md#select-review-lenses).
3. **Open the pull request** under the
   [publication rules](publication.md#pull-requests) and
   [auto-merge safeguards](publication.md#auto-merge-safeguards).
   Include the plan and approval. Wait for
   [CI that counts](verification.md#rely-on-recorded-evidence).
4. **Ask for [final approval](approvals.md#final-approval).** Compare
   the final diff with the limits first. Give the diff, the CI result, and say
   that nobody independent has reviewed it.
5. **[Merge](publication.md#merge-and-closure)** and do any other
   approved steps.

If a limit is broken or you become unsure, stop. Follow the steps for other
changes above, with the work so far as input. The change then needs approval of
its new plan and an independent review.

## Stages

- Follow the gates in order, and check each one yourself.
- Read a stage's guides before dispatching, deciding or advancing.
- Return to affected stages when requirements or evidence change.
- After initial approval, carry out or dispatch authorized work under
  [changes after approval](approvals.md#changes-after-approval).
- Apply the auto-merge safeguards before any action that could satisfy merge
  requirements.

| Stage | Who | Read | Gate |
| --- | --- | --- | --- |
| Planning | Planner | [Planning](planning.md), [risk levels](risk.md#risk-levels) | Complete researched plan, risk and mandate |
| Initial approval | Designated human | [Initial approval](approvals.md#initial-approval) | Explicit approval of the draft and plan |
| Issue publication | Orchestrator | [Issue publication](publication.md#issue-publication) | Published mandate and approval confirmed before implementation |
| Implementation | Implementer | [Implementation](implementation.md), [verification](verification.md#check-the-change) | In-scope, self-reviewed change |
| Pull request, updated throughout | Orchestrator | [Pull requests](publication.md#pull-requests), [auto-merge safeguards](publication.md#auto-merge-safeguards) | Work and evidence published within scope. CI finished before review starts |
| Verification | CI, plus a [verifier](delegation.md#when-to-use-each-worker) when needed | [Verification](verification.md), [risk levels](risk.md#risk-levels) | Required checks and evidence current. Separate verifier at Critical |
| Risk rating, before other review work and when needed again | Reviewer, or classifier at Critical | [Reassessment](risk.md#reassess-the-reviewed-change) | Higher of approved and rated levels applied |
| Review | Reviewer. At Critical, several reviewers and a synthesizer | [Review](review.md), [risk levels](risk.md#risk-levels) | Required verdicts in, findings fixed and rechecked |
| Final approval | Designated human, with an artifact writer at Critical | [Final](approvals.md#final-approval), [standing](approvals.md#standing-approval-for-a-feature-branch) | Explicit or standing approval of the reviewed revision |
| Merge and closure | Orchestrator | [Merge and closure](publication.md#merge-and-closure), [feature branches](publication.md#feature-branches), [auto-merge safeguards](publication.md#auto-merge-safeguards) | Merged, intended issues confirmed closed |
| Reflection | Host | [Reflection](publication.md#reflection) | Lessons proposed for opt-in |

## Exceptions

| Situation | Follow |
| --- | --- |
| State not published or confirmed | [Live reporting](delegation.md#live-reporting) |
| Worker unavailable | [Worker unavailability](delegation.md#worker-unavailability) |
| Risk rating differs from the approved level | [Reassessment](risk.md#reassess-the-reviewed-change) |
| Plan edit, scope change, missing approval or unconfirmed publication | [Changes after approval](approvals.md#changes-after-approval) |
| Stale or missing evidence, or a changed revision | [Renew evidence](verification.md#renew-evidence), then the affected review, risk and approval gates |
| Merge requirements, base, closing issues or head not confirmed | [Merge and closure](publication.md#merge-and-closure) |
| Feature branch | [Publication](publication.md#feature-branches) |
| Local-only repository or no Git | [Worktrees and branches](implementation.md#worktrees-and-branches) |
| Upgrading Workflow Kit | [Workflow Kit upgrades](risk.md#workflow-kit-upgrades) |
| No GitHub | [Work records](artifacts.md#documentation-and-work-records) and [approvals](approvals.md) |

## Ticket files

Follow [ticket files](artifacts.md#ticket-files) for IDs and
references.

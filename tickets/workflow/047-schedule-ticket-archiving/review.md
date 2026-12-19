# Review of #47 — Schedule resolved-ticket archiving

**Decision requested** — Product owner approval to merge the revision 4
scheduling change after the required hosted checks pass.

## What needs your attention

- **Blocker** — The pull request and hosted checks are pending. The publication
  worker must publish against `main`, verify the required checks on the PR head
  and record their results before merge.
- **Risk** — Ticket validation exits 1. The product owner authorized publication
  of this ticket with exactly the two missing revision 1 files below. Any other
  validation failure blocks publication. [Approved plan](plan.md) and
  [V-003](implement/attempt/1/verification.md#v-003--source-scope-evidence-and-locked-checks-pass-with-exception).

  ```text
  history/1/plan.md#: required file is missing
  history/1/plan/technical-plan.json#: required file is missing
  ```

- **Awareness** — M3-2.6 schedules future work. Archive implementation and
  cleanup require separate approval and assessment. No evidence was removed.

**Review outcome** — The [self-review](implement/attempt/1/self-review.json)
approves all eight acceptance criteria with no findings. The independent
[final classification](review/attempt/1/classification/1.json) confirms the
approved Lightweight self-review route.

**Recommendation** — Approve the scheduling change once the required hosted
checks pass and the publication worker confirms the current validation results
match the authorized exception. Human merge approval remains pending.

## Overview

Maintainers need a clear path to a shorter record for each resolved ticket,
with the ability to inspect raw attempts through Git. Reviewers also need
clear conditions for deciding whether a ticket can be archived safely.
The [roadmap](../../../docs/roadmap.md#m3-2-6-archive-resolved-tickets)
records completion of M3-2.5A and B and schedules M3-2.6. The
[backlog](../../../docs/backlog.md#archive-resolved-tickets) specifies manual
checks for legacy tickets followed by draft and closure validation for
structured tickets. It describes evidence retention, verification and the
conditions that would block a future cleanup. Existing runtime behavior and
approval authority are preserved.

## Acceptance criteria

The following results evaluate the proposed wording and its scope, including
walkthroughs of future failure cases. The detailed criterion-by-criterion
reproduction is in the [self-review](implement/attempt/1/self-review.json),
with [structured checks](implement/attempt/1/checks.json) and
[final classification](review/attempt/1/classification/1.json) for the same
source.

| Criterion and stories | Result | Verification |
| --- | --- | --- |
| AC-001 (US-001) Milestone status, placement, cross-links and dependencies | Pass | [V-001](implement/attempt/1/verification.md#v-001--roadmap-and-links-pass) |
| AC-002 (US-002) Active attempts and final records with immutable links | Pass | [V-002](implement/attempt/1/verification.md#v-002--eligibility-and-proposed-failure-cases-pass) |
| AC-003 (US-002, US-003) Summary, Git reachability and evidence failures block cleanup | Pass | V-002 |
| AC-004 (US-003) Verified merge or documented abandonment, separate cleanup PR | Pass | V-002 |
| AC-005 (US-003) Deployment evidence only where applicable | Pass | V-002 |
| AC-006 (US-003) Scheduling and evidence scope | Pass with authorized validator exception | V-003 |
| AC-007 (US-001, US-002) Legacy eligibility, unused draft outputs and final closure binding | Pass | V-002 |
| AC-008 (US-001, US-003) Grouped paths, historical references and existing move records | Pass | V-001, V-002 |

## Verify the reviewed revision

- Approved plan revision 4 and human decision records are in [plan.md](plan.md)
  and [ticket.json](ticket.json).
- Base `dfacf9aaf1981a9b60f8a08c6e988654e075376b`, reviewed source
  `318f0e97b693c017660bf22e0cb2431967ddd1d1`. Inspect `git diff
  dfacf9a..318f0e9 -- docs/roadmap.md docs/backlog.md` and the
  [implementation handoff](implement/attempt/1/summary.json).
- All six locked local checks passed on the reviewed source, including the
  wheel build and pytest (628 passed, one skipped). See the exact commands and
  results in [V-003](implement/attempt/1/verification.md#v-003--source-scope-evidence-and-locked-checks-pass-with-exception).
- Run `uv run --locked workflow validate
  tickets/workflow/047-schedule-ticket-archiving` from the repository root.
  Expect exit 1 with exactly the two authorized diagnostics above. Verify
  the reviewed source and evidence bindings against the PR diff before merge.

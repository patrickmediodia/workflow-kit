# Schedule resolved-ticket archiving as M3-2.6

**Draft revision 3 · Product owner plan approval pending.**

The product owner approved the [updated direction](plan/research.json).
[Revision 2](history/2/plan.md) predates the domain cutover.
[Revision 1](history/1/ticket.json) stopped before the technical plan and
rendered plan. Both missing files still block full ticket validation.
Keep this gap visible and resolve it before publication.

The roadmap still shows two merged validation milestones as open. The backlog
describes retention but leaves the timing and prerequisites for legacy and
structured archiving unclear.

Mark M3-2.5A and M3-2.5B complete. Schedule M3-2.6 between M3-2.5B and
completed M3-2.75. Start with eligible legacy tickets. Add archive-aware
validation before archiving structured tickets. Use the existing domain layout
and protect historical evidence.

Limit shared edits to docs/roadmap.md and docs/backlog.md. Leave local notes,
ticket evidence, workflows and code alone.

## User stories

**US-001** As a maintainer, I want to follow the backlog link to M3-2.6 and
see which tickets can be archived first so that I can distinguish completed
validation work from future archive support.

**US-002** As a ticket reviewer, I want to see how the proposed archive would
keep the plan, final review and verified summary in the working tree and
preserve every raw report at an immutable commit reachable from main so that I
can assess how reviewers would recover the evidence for completed or abandoned
work.

**US-003** As a maintainer, I want to see the approval, verification and
cleanup conditions for each ticket so that I can identify blockers without
waiting for unrelated milestones.

## Acceptance criteria

**AC-001** (US-001) Mark M3-2.5A and M3-2.5B complete with merged PRs #33 and
#39. Remove the stale open label. Link the backlog proposal and unchecked
M3-2.6 in both directions. Place it directly between M3-2.5B and checked
M3-2.75. Explain how A and B help without requiring M3-3 through M3-5 or M4.
Preserve all other statuses, order, scope and historical anchors.

**AC-002** (US-002) The proposal keeps the plan, final review and verified
summary.md in the working tree. It requires checking the summary against the
final verdict, findings and fixes for each attempt, approvals, verification
results, applicable deployment results and immutable commit links to every raw
report.

**AC-003** (US-002, US-003) For completed and abandoned tickets alike, the
proposal blocks cleanup if the summary is unverified, any raw report is
missing or unreachable from main at its linked commit, any pinned reference
fails to resolve or validation fails.

**AC-004** (US-003) The proposal blocks cleanup of work intended for merge
until it has merged and passed verification. It requires a recorded reason for
stopping work before cleanup of an abandoned ticket. It favors merge commits
and requires a separate reviewed cleanup pull request even after a squash
merge.

**AC-005** (US-003) Only merged work requiring deployment needs M9 evidence or
equivalent documented manual evidence of target, result and successful
verification. Missing, incomplete or failed verification blocks those tickets.
A verified merge with no deployment and documented abandonment each require no
M9 evidence.

**AC-006** (US-003) The roadmap and tracked backlog describe future work
requiring separate approval. Apart from this ticket’s planning records, the
scheduling change touches only docs/roadmap.md and docs/backlog.md. It leaves
existing ticket evidence, schemas and workflow behavior unchanged.

**AC-007** (US-001, US-002) The proposal schedules eligible legacy tickets
first without requiring v1 conversion. Structured archiving follows only when
archive-aware validation can replay preserved evidence and reject missing or
altered reports. A verified summary alone cannot bypass that gate.

**AC-008** (US-001, US-003) Use existing grouped ticket paths,
tickets/moves.json and the #42 rename companion. Preserve original commit
links and pins. Block cleanup on broken links, unresolved pins or changed
evidence. Leave completed M3-2.75 and its move map unchanged.

## Implementation and verification

After plan approval, open the issue and publish under
`tickets/workflow/<padded-number>-schedule-ticket-archiving/`.
Branch from main and use the [proposed wording](plan/technical-exploration.md).

**TASK-001** (AC-001, AC-006, AC-008) Correct the two checkboxes and PR
citations. Insert the linked M3-2.6 item and backlog backlink while preserving
M3-2.75.

**V-001** Verify #33 and #39 are merged and correctly linked. Follow both
proposal links and M9. Compare existing items and anchors including M8 against
main. Reject changes to M3-2.75 or dependencies on rendering or M4.

**TASK-002** (AC-002, AC-003, AC-004, AC-005, AC-007, AC-008) Explain
sequencing, evidence retention and cleanup conditions in the tracked backlog.

**V-002** Walk legacy and structured tickets with and without archive support.
Test merged, unmerged and abandoned cases, missing stop reason, no deployment,
manual and M9 success, failed or incomplete deployment, unverified summary,
squash-lost or altered reports, broken pins, failed validation and broken
historical links. Trace a grouped ticket and the #42 rename back to their
original trees. Compare outcomes to the criteria.

**TASK-003** (AC-006) Confirm scheduling preserves authority and existing
evidence.

**V-003** Inspect the diff for unrelated paths and cleanup authority. Run git
diff --check and all locked checks in AGENTS.md, priming the wheel cache
before pytest.

## Risk and approvals

Lightweight documentation for maintainers and ticket reviewers. Maintainers
could mistake scheduling for permission to remove evidence or assume current
paths also resolve in earlier commits.

Only M3-2.5A and B change status. Existing links, ticket evidence, schemas,
validation, workflow behavior and approval authority remain unchanged. Revert
the edits to docs/roadmap.md and docs/backlog.md. No evidence needs
restoration.

Like issue #19, this change schedules future work in two documents and has no
operational effect. Stop and reassess if the wording changes retention policy
or grants cleanup authority. Archiving needs separate approval and risk
assessment. Operational cleanup is at least Elevated because it could break
evidence replay. Irreversible evidence loss or severe impact requires Critical
safeguards, including explicit human approval before action and independent
verification.

Compare the two documents with the latest main, check links and walk the
failure cases in the technical plan. Verify worker assignments and all locked
checks, self-review, then obtain fresh independent final classification after
fixes.

No specialist or council is required for scheduling alone. Obtain human merge
approval before merging the pull request.

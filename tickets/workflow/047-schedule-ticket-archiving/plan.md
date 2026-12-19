# Schedule resolved-ticket archiving as M3-2.6

**Draft revision 4 · Product owner plan approval pending**

## Review overview

Keep attempts in Git while working. Once the ticket closes, readers get a
short summary and the final evidence. They can follow Git links to inspect
individual attempts.

[Revision 3](history/3/plan.md) was approved. This revision replaces ongoing
replay of intermediate reports with a check at closure and validation of the
final record. The [research direction](plan/research.json) is approved. This
proposal grants no cleanup authority.

The [revision 2 note](history/2/plan.md) confirms revision 1 stopped before
either final output existed. Current validation still reports those two
missing files.

The product owner authorized publication of this ticket only with missing
history/1/plan/technical-plan.json and history/1/plan.md. Report the failed
validation explicitly. Any other failure blocks publication. Leave the
original evidence intact.

Limit shared edits to docs/roadmap.md and docs/backlog.md. Leave local notes,
ticket evidence, workflows and code alone.

## User stories

**US-001** As a maintainer, I want to follow the backlog link to M3-2.6 and
see which tickets can be archived first so that I can distinguish completed
validation work from future archive support.

**US-002** As a ticket reviewer, I want to read one closure summary and follow
its Git links so that I can understand the decision and inspect individual
attempts when needed.

**US-003** As a maintainer, I want to see the approval, verification and
cleanup conditions for each ticket so that I can identify blockers without
waiting for unrelated milestones.

## Acceptance criteria

**AC-001** (US-001) Mark M3-2.5A and M3-2.5B complete with merged PRs #33 and
#39. Remove the stale open label. Link the backlog proposal and unchecked
M3-2.6 in both directions. Place it directly between M3-2.5B and checked
M3-2.75. Explain how A and B help without requiring M3-3 through M3-5 or M4.
Preserve all other statuses, order, scope and historical anchors.

**AC-002** (US-002) Track raw attempts in Git while active. At closure keep
the final plan, final review, approvals, verification and summary.md in the
ticket. Summarize the outcome, significant findings and fixes, remaining gaps
and applicable deployment results. Link to the raw reports by immutable commit
and path.

**AC-003** (US-002, US-003) Before removing raw attempts from the working
tree, check the summary against the actual evidence. Block cleanup for a
mismatch, failed validation, broken pin or any missing or altered report.
Verify every report at a commit reachable from main, including after squash or
abandonment.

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

**AC-007** (US-001, US-002) Start with manual checks for eligible legacy
tickets without conversion. Then simplify validation within M3-2.6. Allow both
unused final outputs to be absent together on superseded drafts. Keep complete
plans mandatory for active handoffs and any revision ever used by a plan
decision, issue, later gate or bound attempt. Structured tickets require full
validation before cleanup. After closure validate the verified summary against
the final decision, ticket, plan revision, reviewed source, approvals,
verification and immutable evidence references. Reject stale or broken
bindings without rerunning each intermediate review.

**AC-008** (US-001, US-003) Use existing grouped ticket paths,
tickets/moves.json and the #42 rename companion. Preserve original commit
links and pins. Block cleanup on broken links, unresolved pins or changed
evidence. Leave completed M3-2.75 and its move map unchanged.

## Implementation and verification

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
original trees. Compare outcomes to the criteria. Check that the proposal
allows a closed ticket to pass without local attempts and blocks a stale
summary, wrong source or missing final approval for merged work.

**TASK-003** (AC-006) Confirm scheduling preserves authority and existing
evidence.

**V-003** Run workflow validate before and after publication. Allow only the
two documented missing-file errors. Independently check the active plan index,
all retained records, links, approval pins including the newly approved plan
and unchanged historical bytes. Inspect the diff for unrelated paths and
cleanup authority. Run git diff --check and all locked checks in AGENTS.md,
priming the wheel cache before pytest.

## Risk and handoff

Lightweight · Maintainers could mistake scheduling for permission to remove
evidence or assume current paths also resolve in earlier commits.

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

After plan approval, publish the issue under
tickets/workflow/<padded-number>-schedule-ticket-archiving/ and branch from
main. Use the [proposed wording](plan/technical-exploration.md). Obtain human
merge approval.

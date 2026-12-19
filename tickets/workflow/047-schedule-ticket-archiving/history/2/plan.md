# Schedule resolved-ticket archiving as M3-2.6

**Draft revision 2 · Product owner plan approval pending.**

The owner approved the [research direction](plan/research.json). Revision 1
stopped before the technical plan and rendered plan. The [original
records](history/1/ticket.json) preserve that incomplete state.

Place M3-2.6 immediately after M3-2.5B. Schedule legacy archiving first,
followed by validation and archiving for structured tickets. Explain how to
protect evidence during domain migration and when deployment matters. Limit
implementation to the roadmap and tracked backlog.

Limit shared edits to docs/roadmap.md and docs/backlog.md. Leave local notes,
ticket evidence, workflows and code alone.

## User stories

**US-001** As a maintainer, I want to follow the backlog link to M3-2.6 and see
which tickets can be archived first so that I can schedule archiving around
validation work and domain migration.

**US-002** As a ticket reviewer, I want to see how the proposed archive would
keep the plan, final review and verified summary in the working tree and
preserve every raw report at an immutable commit reachable from main so that I
can assess how reviewers would recover the evidence for completed or abandoned
work.

**US-003** As a maintainer, I want to see the approval, verification and cleanup
conditions for each ticket so that I can identify blockers without waiting for
unrelated milestones.

## Acceptance criteria

**AC-001** (US-001) The backlog’s Archive resolved tickets link opens an
unchecked M3-2.6 directly after M3-2.5B and before M3-2.75. Its return link
opens the proposal. The text explains how M3-2.5A and B help and allows work
before M3-3 through M3-5 and M4. Existing order, scope, status and historical
anchors remain intact.

**AC-002** (US-002) The proposal keeps the plan, final review and verified
summary.md in the working tree. It requires checking the summary against the
final verdict, findings and fixes for each attempt, approvals, verification
results, applicable deployment results and immutable commit links to every raw
report.

**AC-003** (US-002, US-003) For completed and abandoned tickets alike, the
proposal blocks cleanup if the summary is unverified, any raw report is missing
or unreachable from main at its linked commit, any pinned reference fails to
resolve or validation fails.

**AC-004** (US-003) The proposal blocks cleanup of work intended for merge until
it has merged and passed verification. It requires a recorded reason for
stopping work before cleanup of an abandoned ticket. It favors merge commits and
requires a separate reviewed cleanup pull request even after a squash merge.

**AC-005** (US-003) Only merged work requiring deployment needs M9 evidence or
equivalent documented manual evidence of target, result and successful
verification. Missing, incomplete or failed verification blocks those tickets. A
verified merge with no deployment and documented abandonment each require no M9
evidence.

**AC-006** (US-003) The roadmap and tracked backlog describe future work
requiring separate approval. Apart from this ticket’s planning records, the
scheduling change touches only docs/roadmap.md and docs/backlog.md. It leaves
existing ticket evidence, schemas and workflow behavior unchanged.

**AC-007** (US-001, US-002) The proposal schedules eligible legacy tickets first
without requiring v1 conversion. Structured archiving follows only when
archive-aware validation can replay preserved evidence and reject missing or
altered reports. A verified summary alone cannot bypass that gate.

**AC-008** (US-001, US-003) The proposal serializes overlapping cleanup and
M3-2.75 moves. Whichever lands second must recheck paths, historical links and
pins against the merged tree. Broken references block cleanup. M3-2.75 retains
its existing scope and dependencies.

## Implementation and verification

Use the [proposed roadmap wording](plan/technical-exploration.md) after plan
approval and issue publication. Branch from main.

**TASK-001** (AC-001, AC-006, AC-008) Insert the linked M3-2.6 item and backlog
backlink. Coordinate with the M3-2.75 author before editing shared files.

**V-001** Follow both links and the M9 link. Compare existing items and anchors
including M8 against main. Reject edits to M3-2.75 or any new dependency on
rendering or M4.

**TASK-002** (AC-002, AC-003, AC-004, AC-005, AC-007, AC-008) Explain
sequencing, evidence retention and cleanup conditions in the tracked backlog.

**V-002** Walk legacy and structured tickets with and without archive support.
Test merged, unmerged and abandoned cases, missing stop reason, no deployment,
manual and M9 success, failed or incomplete deployment, unverified summary,
squash-lost or altered reports, broken pins, failed validation and moves in
either order. Compare outcomes to the criteria.

**TASK-003** (AC-006) Confirm scheduling preserves authority and existing
evidence.

**V-003** Inspect the diff for unrelated paths and cleanup authority. Run git
diff --check and all locked checks in AGENTS.md, priming the wheel cache before
pytest.

## Risk and approvals

Lightweight roadmap and backlog documentation for maintainers and ticket
reviewers. Maintainers could mistake scheduling for cleanup approval or lose
links if cleanup overlaps domain migration.

Existing milestones and links, ticket evidence, schemas, validation, workflow
behavior and approval authority remain unchanged. Revert the edits to
docs/roadmap.md and docs/backlog.md. No evidence needs restoration.

Like issue #19, this change schedules future work in two documents and has no
operational effect. Stop and reassess if the wording changes retention policy or
grants cleanup authority. Archiving needs separate approval and risk assessment.
Operational cleanup is at least Elevated because it could break evidence replay.
Irreversible evidence loss or severe impact requires Critical safeguards,
including explicit human approval before action and independent verification.

Compare the two documents with the latest main, check links and walk the failure
cases in the technical plan. Verify worker assignments and all locked checks,
self-review, then obtain fresh independent final classification after fixes.

No specialist or council is required for scheduling alone. Obtain human merge
approval before merging the pull request.

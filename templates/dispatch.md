# Dispatch

## Assignment

- Run ID:
- Parent ID and title:
- Parent outcome:
- Parent completion criteria:
- Task ID and title:
- Task objective:
- Assignment ID and revision:
- Owner:
- Role:
- Preferred model and reasoning effort (if specified):

## Context

- Inputs and links:
- Dependencies (confirmed met):
- Assigned worktree (for changes):

<!-- Define parents before children in the work record, record this current
attempt there and dispatch only when dependencies are met. Include the same
context in direct dispatch even without live reporting. For implementation,
supply the agreed plan and requirements. For review or verification, supply the
criteria and invariants, actual diff, revision and current verification evidence. For synthesis, supply the independent reports
and their evidence. Include the issue or existing work record for the
findings. -->

## Constraints

- Applicable scope and constraints:

<!-- Include applicable project rules, risk requirements, scope boundaries and
human decisions. Reviewers produce their assessments independently. For
publication, include the applicable approval record and scope. A merge dispatch
requires final human approval covering the current reviewed revision. -->

- Worker settings are best-effort. Use an available, permitted assignment if
  preferred settings are unavailable. Record only Preferred, Fallback or
  Unverified as the settings outcome in the handoff, following `AGENTS.md`.
  Settings alone do not block the step or require further verification,
  manual handoff or human approval.
- Planning only: Before proposing every plan, research best practices in
  relevant industry leaders' official documentation. Consult authoritative
  guidance for the versions in use, supplement official sources as needed and
  scale research to complexity, risk and uncertainty. One authoritative
  official source may suffice for routine changes. Follow project rules, host
  restrictions and human approval requirements.

## Live reporting (when adopted after combined cutover)

- Reporting guide (`docs/monitor.md` in the approved Workflow Kit checkout or
  verified extracted archive):
- State root:
- Last saved sequence (0 for a new attempt):
- Reporter (worker or host proxy):

<!-- Publish and verify the complete ordered manifest projection before dispatch
with every planned parent, child and current assignment. Keep dispatch pending
on publication failure and inspect durable state before retry. Require the
assigned reporter to publish start, progress, block, resume, handoff and
early-exit snapshots as applicable, even while the viewer is closed. Include full evidence, next steps, blockers and latest handoff in each
snapshot. Confirm each save. A read-only worker supplies these updates to the
host proxy for publishing; require a report identity and sequence in the reply.
If a save fails or a report is missing, report the blocker and keep acceptance
pending until the matching report and its evidence are verified. Supply the
guide location and apply the same instructions to direct dispatch. -->

## Task completion criteria and expected evidence

- [ ] ...
- [ ] Planning only: Provide a handoff with linked guidance, applicable
  versions, relevance, decisions and rationale. Distinguish documented
  findings, local evidence and recommendations. Compare viable alternatives
  for material decisions, explaining trade-offs, compatibility and why
  guidance was adopted, adapted or declined. If access is blocked or no
  applicable guidance is found, record attempted lookups, gaps and unverified
  assumptions. The orchestrator checks this evidence before implementation,
  returns incomplete plans to the planner and keeps implementation pending
  while required evidence or decisions remain unresolved.
- Expected evidence and output:

<!-- Require the full assignment context above in every reply. Compare all five
identity fields against the current attempt and keep acceptance pending on
missing, superseded or conflicting context or evidence. Request
templates/review.md for review or synthesis and templates/handoff.md for the
worker's reply, when available. Ask for the commit SHA and supporting evidence
links where applicable. For documentation changes,
include the check for stale snapshots, broken references and accessible evidence
before a historical report is removed. -->

# Record the Workflow Kit roadmap for review

[Issue #10](https://github.com/patrickmediodia/workflow-kit/issues/10) · Revision 1 approved by the product owner.

## Scope and research

The [design](../../docs/design.md) already explains managed vendoring and
structured tickets. The [workflow](../../docs/workflow.md) assigns human gates
and review responsibilities. Add the missing delivery sequence in
`docs/roadmap.md` and link it from the README. Keep implementation, pilot
changes and merge decisions separate.

## User stories

- **US-001** As a contributor, I want to find the proposed sequence from a fresh clone so that I can plan work without prior conversations.
- **US-002** As a maintainer, I want to see the limits of automated review so that I can evaluate the proposal and retain human control of merges.

## Acceptance criteria

- [ ] **AC-001 · US-001** A README link opens the proposed roadmap. The page distinguishes current capabilities from proposals and grants no authority to implement, pilot, merge or deploy.
- [ ] **AC-002 · US-001** The sequence covers ordinary Ruff, mypy and pytest CI before M3, M3 ticket validation, rendering and traceability, M3.5 pinned distribution and the proposed documents-generator pilot, M4 freshness and M5 shared context, skills and models. M3 begins with descriptive ticket directory names based on stable issue numbers and frozen slugs, with existing links to older ticket records continuing to resolve.
- [ ] **AC-003 · US-002** M5.5 names all review inputs, limits one read-only agent to trusted base instructions and excludes deployment secrets. Trusted CI validates JSON and posts a PR summary. Missing, invalid and stale reports fail the gate. Human merge approval remains required.
- [ ] **AC-004 · US-001, US-002** M6 through M9 cover risk routing, council review, synthesis and escalation, compatible upgrades, remediation and deployment. No single agent can waive a required review.

## Risk and compatibility

Lightweight documentation change. Ambiguous language could imply pilot consent
or authority to merge. Label proposals and review the permissions explicitly.
The runtime and consuming projects are outside this scope. Reverting the
page and link restores the prior docs.

## Implementation and verification

- **TASK-001** Add the roadmap and README entry after approval and issue creation. (AC-001, AC-002, AC-003, AC-004)
- **TASK-002** Resolve local links, inspect the rendered heading order and compare milestones and review inputs with the handoff. (AC-001, AC-002, AC-003, AC-004)
- **TASK-003** Walk through a PR changing its own instructions, malformed or outdated reports, missing human approval and an unapproved pilot. Self-review the diff and run git diff --check. (AC-001, AC-003, AC-004)

The ticket goes through a linked pull request and requires separate human
merge approval.

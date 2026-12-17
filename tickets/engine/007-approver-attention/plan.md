# Highlight what needs the human approver’s attention in review briefs

[Issue #7](https://github.com/patrickmediodia/workflow-kit/issues/7) · Revision 1 approved by the product owner.

## Scope and research

Update the review-artifact skill and Markdown template. Preserve historical briefs, human approval rules and CLI behavior.

[GitHub review guidance](https://docs.github.com/en/pull-requests/concepts/helping-others-review-your-changes) informed the plan. Identify where the reviewer should focus and what feedback is needed. Apply this guidance at the top of the existing review brief. [Ticket 005](../005-workflow-readiness/review.md) illustrates how publication can still be pending when the worker writes the brief.

## User stories

- **US-001** As a human approver, I want to see outstanding decisions, blockers and risks at the top of the review brief so that I can focus on what matters before merging.

## Acceptance criteria

- [ ] **AC-001 · US-001** The review brief places “What needs your attention” immediately after the requested decision and before the change overview.
- [ ] **AC-002 · US-001** Separate blockers, human decisions, risks and informational items. Lead with blockers and their owners and next actions. Pose specific questions for decisions. Link each item to evidence or identify missing evidence.
- [ ] **AC-003 · US-001** Keep dissent, material trade-offs, breaking changes, migrations, irreversible effects and verification gaps visible even with unanimous approval. A recommendation cannot override a blocker or grant human approval.
- [ ] **AC-004 · US-001** Use “Only the merge decision remains.” only when all required checks, including any publication criteria, have supporting evidence and there are no outstanding concerns. Omit empty categories.

## Risk and compatibility

A misleading summary could hide a blocker from an approver. Use the standard three-reviewer council for this low-risk edit. Require all three approvals and separate synthesis. No specialist is needed for this scope. Reverting the skill and template restores the old format.

## Implementation and verification

- **TASK-001** Place the attention section between the decision and overview. Include separate prompts for supported concerns. (AC-001, AC-002)
- **TASK-002** Define evidence, ordering, dissent, publication timing and clean-case rules in the skill. (AC-002, AC-003, AC-004)
- **TASK-003** Check links and render the opening. Walk through mixed, unanimous but incomplete, stale and clean reviews. Self-review the diff. (AC-001, AC-002, AC-003, AC-004)

After verified synthesis, use the updated skill to prepare this ticket’s brief. Publish a linked PR with evidence, gaps and dissent. Wait for separate human merge approval.

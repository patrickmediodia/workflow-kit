---
name: review-artifact
description: Prepare or refresh a human-facing ticket review.md at the prepare-review step after verified synthesis and before a merge decision.
---

# Prepare the human review

Use the approved plan, reviewed revision, implementation handoff, independent
reports and verified synthesis for the same ticket. If the synthesis is absent
or the reviewed inputs have changed, report the mismatch to the orchestrator
and wait for current evidence.

Adapt the [Markdown template](assets/review.md) to write
`tickets/<number>-<slug>/review.md` at the root of the ticket. Preserve any
existing human decisions and their revision history. Keep links relative to
the ticket directory where possible. Link attempt-specific evidence under
`<stage>/attempt/<N>/` using the actual attempt number.

## What needs your attention

Put this section immediately after the requested decision and before the
overview. Use short bullets in the order below. Omit empty categories. For
each item, link to the relevant evidence or name the evidence still missing.

- **Blocker** — Identify the unmet requirement, who owns it and what they
  must do next. Include failed or unverified criteria. Flag failed or missing
  required checks. If a criterion depends on publication, ask the publication
  worker to verify it and record the result in the PR.
- **Decision** — Ask the approver a specific question. Explain the options,
  material trade-offs and the consequence of the choice.
- **Risk** — Describe what could go wrong, who would be affected and any
  mitigation. Flag verification limits even when they do not block merging.
- **Awareness** — Highlight material context that requires no action.

Surface breaking changes, migrations, irreversible effects, material trade-offs
and reviewer disagreements under the appropriate category. Explain how
each disagreement was resolved or identify any remaining dissent. Give the
council’s verdict and a recommended next action. If a blocker remains,
recommend waiting for its resolution even when all reviewers
approve. Never treat a recommendation as human approval.

Use “Only the merge decision remains.” in place of the bullets only when
there is nothing else to flag and current evidence confirms every required
check and criterion passed, including any publication requirements.

## Complete the brief

- Summarize the change in the user's terms. Preserve the story and acceptance
  criterion IDs from the plan.
- Trace the actual component boundaries in the reviewed code. Replace the
  sample Mermaid diagrams with a short data flow and a typical request
  sequence. Label connections with the data or operation exchanged. Cover
  inputs, outputs and failure behavior at each changed interface.
- Report every criterion as pass, fail or unverified. Link evidence for each
  result and explain gaps, risks and dissent. Keep unverified results visible
  even when the council approves the implementation.
- Distinguish the recommendation from human approval. Leave the decision for
  the designated person. This step does not publish or merge anything.

Before handing off, reconcile the highlights with the detailed results and
synthesis. Check links, diagram syntax, revision identity and criterion
coverage. Replace all sample content. Return the review path and
any unresolved conditions to the orchestrator.

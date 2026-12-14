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
`tickets/<id>/review.md`. Preserve any existing human decisions and their
revision history. Keep links relative to the ticket directory where possible.

- Lead with the requested decision and summarize the change in the user's
  terms. Preserve the story and acceptance criterion IDs from the plan.
- Trace the actual component boundaries in the reviewed code. Replace the
  sample Mermaid diagrams with a short data flow and a typical request
  sequence. Label connections with the data or operation exchanged. Cover
  inputs, outputs and failure behavior at each changed interface.
- Report every criterion as pass, fail or unverified. Link evidence for each
  result and explain gaps, risks and dissent. Keep unverified results visible
  even when the council approves the implementation.
- Distinguish the recommendation from human approval. Leave the decision for
  the designated person. This step does not publish or merge anything.

Before handing off, check links, diagram syntax, revision identity and
criterion coverage. Replace all sample content. Return the review path and
any unresolved conditions to the orchestrator.

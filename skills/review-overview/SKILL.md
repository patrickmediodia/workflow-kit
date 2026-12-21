---
name: review-overview
description: Write a short introduction for a reviewer explaining why a change matters, what changes and where to focus. Invoke explicitly to orient a reviewer using the agreed requirements and current evidence.
---

# Give the reviewer the context

Use the agreed issue or existing work record, the plan, the assigned review
scope, the change and the evidence under review. Follow the project's
`AGENTS.md` and applicable review requirements. Identify the reviewed revision
(commit SHA where applicable, including relevant uncommitted changes).

Write a few sentences in plain language. Link to the agreed issue or work record,
the plan and current evidence for material claims. Keep detailed results in their
original reports.

- **Why this matters.** Name who has the problem, what gets in their way
  today and what that costs them.
- **What changes.** Explain how the proposed change helps. Use one concrete
  example if it makes the benefit clearer. Mention any behavior people
  depend on that the change must preserve.
- **What to review.** Name the most important question for this reviewer.
  Summarize relevant checks and flag material risks, advisories and evidence
  gaps within the assigned scope. Distinguish expected outcomes from verified
  results. Treat missing, stale, inconclusive or revision-mismatched evidence
  as unverified. Identify the gap when stating a result.

For an independent review, keep other reviewers' conclusions, findings and
synthesis private until the assigned reviewer has reached their own assessment.
Use the agreed requirements, diff and verification evidence to orient the
reviewer. Leave required reports and approval decisions to their assigned
roles.

Return the introduction within the assigned scope. The skill grants no
permission to modify work records, publish, approve or merge changes.

# Handoff

Return one JSON object as the final reply. Use the same format in direct
replies and template exchanges. Do not wrap it in a Markdown code fence
or repeat its contents as prose. The reply must fit within 64 KiB (65,536
bytes) of UTF-8 JSON, including JSON syntax. The host validates it and renders
the summary.

Examples of raw final replies:

- [Completed](../examples/handoffs/completed.json)
- [Blocked](../examples/handoffs/blocked.json)
- [Needs decision](../examples/handoffs/needs-decision.json)

Choose one status: Completed, Blocked or Needs decision. Include a meaningful
summary. Completed requires current evidence. Blocked requires a nonempty
`blockers` array explaining what prevents completion. For Needs decision,
describe the decision in the summary and optionally include recommendations.

Optional fields are `evidence` and `blockers` (arrays of meaningful strings),
and `details`, `findings`, `recommendations` and `next_steps` (Markdown strings).
Use `details` for free-form Markdown technical rationale and observations,
with no prescribed reasoning format. Keep required outcomes in their JSON
fields. Omit unused fields. Include material deviations and outstanding work.
Use JSON string escapes for multiline Markdown.

Planning evidence includes links to official guidance, applicable versions,
relevance, decisions, material alternatives and rationale. Distinguish
documented findings, local evidence and recommendations. Record attempted
lookups, gaps and unverified assumptions. For publication, link the confirmed
result and applicable approval record. Flag missing or stale evidence as
unverified.

For review assignments use [review.md](review.md), which adds a verdict and
criterion evidence to the same JSON contract. The host supplies assignment
identity, revision, provider, model, effort and reporting metadata.

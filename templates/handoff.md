# Handoff

Follow the assigned role procedure and [workflow index](../docs/workflow.md).

Return one JSON object as the final reply, conforming to the
[authoritative result schema](../schemas/handoff.schema.json). Use the same
format in direct replies and template exchanges. Do not wrap it in a Markdown
code fence or repeat its contents as prose. The reply must fit within 64 KiB
(65,536 bytes) of UTF-8 JSON, including JSON syntax. The host validates it and
renders the summary.

Examples of raw final replies:

- [Completed](../examples/handoffs/completed.json)
- [Blocked](../examples/handoffs/blocked.json)
- [Needs decision](../examples/handoffs/needs-decision.json)

Describe the outcome clearly and explain decisions and blockers when
applicable. Use the optional Markdown fields for free-form technical rationale
and observations. Keep required
outcomes in their JSON fields. Omit unused fields. Include material deviations
and outstanding work. Use JSON string escapes for multiline Markdown.

Planning evidence includes links to official guidance, applicable versions,
relevance, decisions, material alternatives and rationale. Distinguish
documented findings, local evidence and recommendations. Record attempted
lookups, gaps and unverified assumptions. For publication, link the confirmed
result and applicable approval record. Flag missing or stale evidence as
unverified.

For review assignments use the [review guidance](review.md). The host supplies assignment
identity, revision, provider, model, effort and reporting metadata.

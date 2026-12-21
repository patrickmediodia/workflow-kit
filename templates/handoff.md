# Handoff

Follow the [dispatch and handoff procedure](../docs/workflow/delegation.md#dispatch-and-handoff)
and return one raw JSON object under the
[worker result schema](../schemas/handoff.schema.json).

Use the example matching the outcome:

- [Completed](../examples/handoffs/completed.json)
- [Blocked](../examples/handoffs/blocked.json)
- [Needs decision](../examples/handoffs/needs-decision.json)
- [Review](review.md)

Include material deviations and outstanding work. Use JSON string escapes
for multiline Markdown. The assigned role procedure defines required evidence.

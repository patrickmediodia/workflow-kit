# Review

Follow the [review procedure](../docs/workflow/review.md) and the required
reading from the [workflow index](../docs/workflow.md).

Return a single JSON object conforming to the
[authoritative result schema](../schemas/handoff.schema.json), including
`verdict` and `criterion_evidence` for the assigned review. See the
[approved review](../examples/handoffs/review.json) and
[blocked review](../examples/handoffs/blocked-review.json) examples.

Cover every assigned AC and applicable INV by ID, once each, with supporting
evidence or the reason evidence is unavailable.
Use the optional evidence list for other evidence.

Review the actual diff independently. Check correctness, relevant edge cases
and failures, compatibility and regressions, simplicity, test coverage and
results, and security or operational impact where relevant. Apply the agreed
risk requirements and any additional requirements for the final risk. Include
risk rationale and changes in the summary or details. For documentation
changes check stale snapshots, broken references and accessibility of
historical evidence.

Use optional findings Markdown to identify blocking and advisory findings,
locations, evidence, impact, remedies and dispositions. Blocking findings
prevent approval. Advisory findings can be deferred within the agreed
requirements. For synthesis, link independent reports and reconcile
disagreements against evidence.

Explain blockers for Blocked, decisions for Needs decision, and outstanding
checks and required human decisions where applicable. Renew affected reviews,
evidence and approvals after edits. Missing or stale evidence is unverified.
The host manages correlation, reviewed revision and settings metadata.
A review verdict and final human approval are separate decisions.

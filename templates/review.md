# Review

Return a single JSON object using [the handoff contract](handoff.md) plus the
review verdict and criterion evidence. For example:

```json
{
  "status": "Completed",
  "summary": "The assigned review is complete. One criterion fails.",
  "verdict": "changes requested",
  "criterion_evidence": [
    {"id": "AC-1", "result": "fail", "evidence": "Explain the current failure."},
    {"id": "INV-1", "result": "pass", "evidence": "Identify current evidence."}
  ],
  "findings": "- Blocking: describe the impact, remedy and disposition."
}
```

Choose the status as for any handoff. Choose one verdict (approved, changes
requested, blocked or pending). A completed review may request changes.
Approval requires completed review work and passing criterion evidence.
Cover every assigned AC and applicable INV by ID, once each, with result
(pass, fail or unverified) and supporting evidence or reason evidence is
unavailable. Criterion evidence also satisfies the completion evidence
requirement. Use the optional evidence list for other evidence.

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

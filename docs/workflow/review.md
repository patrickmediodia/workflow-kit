# Review

## Independent and specialist review

Give reviewers the agreed criteria, actual diff, revision and evidence.
Independently assess the change in context for correctness, maintainability,
relevant failures and edge cases, compatibility, regressions, simplicity,
tests and applicable
security or operational risks. Follow the [artifact rules](artifacts.md) for
documentation changes. Use the
[worker result schema](../../schemas/handoff.schema.json) and
[review example](../../examples/handoffs/review.json). Every assigned review
requires `verdict` and `criterion_evidence`. Cover each assigned AC and
applicable INV with current criterion evidence. Include blocking and advisory
findings with evidence, remedies and dispositions in Markdown. Include risk
rationale and changes in the summary or details. Keep independent reviews
separate from implementer self-review.

## Synthesis and review disposition

Use a separate synthesis worker to reconcile findings when several reviewers
are required. Record dispositions with the review results, following the
[risk reassessment records](risk.md#reassess-the-reviewed-change).
Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence). Reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) when the required checks and
reviews pass.

# Review

## Independent and specialist review

Below Critical, rate the diff first, under the
[risk rules](risk.md#reassess-the-reviewed-change). Flag any sign that the risk
level is too low.

Challenge the actual change in context, using the assigned lenses as starting
points:

- Seek concrete counterexamples and assess their consequences.
- Investigate material findings outside your lenses too.
- For documentation changes, check for stale snapshots and broken references.
- Flag any removed report whose evidence is not accessible from the work record
  or whose guidance is still needed.
- Check changed documentation and the pull request text against
  [Writing](artifacts.md#writing). Report style-only problems together, as one
  advisory finding.

The Critical holistic review is assigned all selected lens files. It focuses on
their interactions and gaps between assessments.

During the review:

- Use [CI and recorded proof](verification.md#rely-on-recorded-evidence) instead
  of repeating them.
- At Elevated, run the most important check that CI cannot, in a throwaway copy.
- Checks a reviewer runs are part of the review.
- Ask for another reviewer or verifier only for a risk you cannot assess, and
  name it.
- Leave the working files unchanged.

A finding is blocking if any of these is true:

- It breaks a criterion or invariant.
- Required evidence is missing.
- The change introduces a defect, a false statement or a security or data risk.
- The change gives a code file several jobs, as defined in
  [one job per file](lenses/architecture.md#one-job-per-file).
- Text hides a decision, cost, risk or irreversible step from the approver.

Other findings are advisory.

Return:

- A verdict: approved, changes requested, blocked or pending. Do not approve
  while required evidence or blocking findings are unresolved
- Pass, fail or unverified, with current evidence, for each assigned AC and
  applicable INV
- For code, if you have the architecture lens, the
  [job of each listed file](lenses/architecture.md#one-job-per-file)
- Blocking and advisory findings with evidence, remedies and dispositions.
  Having none is valid if evidence supports a pass
- The risk rationale and any change to it
- What you ran, what you relied on and what remains unverified

Keep the review gate pending when required lens files, assignments or current
evidence are missing.

## Review scope

The initial review covers the entire proposed change across the required
assignments. For a [feature branch](publication.md#feature-branches)'s final
pull request, cover how the parts work together, updates from `main`, conflict
resolutions and any unreviewed changes. Reuse ticket reviews that still apply.

Follow-up reviews are incremental by default. Across the required
assignments, they cover, in context:

- All changes since the prior reviewed revision
- Outstanding findings and invalidated evidence
- Affected dependencies, criteria and invariants
- Potential regressions

Say whether any change does more than fix findings, because that cancels an
[early approval](approvals.md#final-approval).

Keep unaffected accepted work under the
[evidence renewal rules](verification.md#renew-evidence).

When the scope may need to grow:

- Reviewers explain any wider effect, finding or risk that justifies more scope
  or another lens.
- The orchestrator reassesses selection, expands the affected assignments and,
  at Critical, assigns fresh reviewers for newly required lenses.
- Review the initial scope relevant to a new lens unless accepted evidence
  already covers it under the same renewal rules.

Return to full review if the prior baseline is missing or unreliable, or the
impact cannot be bounded.

## Synthesis and review disposition

This section applies to whoever combines the reports, under
[when to use each worker](delegation.md#when-to-use-each-worker).

- Read the full reports and keep each finding's source.
- A synthesizer may dismiss or downgrade a blocking finding only with evidence
  that disproves it.
- Report unsettled disagreements and pass on every risk flag.
- Check that the reports together cover all required lens assignments. Identify
  gaps and interactions.
- Record dispositions with the review results. Link previous findings to their
  reports and track them through each review cycle.
- Close findings when fixes are verified. Reopen them only with new evidence.
- Address or escalate new blocking findings, even outside the assigned scope.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence).

Before the final approval request or merge, fix every advisory finding that is
worth fixing and within the approved scope, without asking. Fix them together
with any blocking ones, so that one recheck covers them all. Drop those not
worth fixing. After that recheck, fix only blocking findings and drop new
advisory ones.

In the final approval request, or in the report after a merge that was
[approved early](approvals.md#final-approval), list what was fixed and dropped,
with reasons.

If a finding is worth fixing but its fix changes the scope, a criterion or an
invariant, ask the human before fixing or dropping it, and do not merge until
they answer. Report unrelated defects to the human instead of fixing them.

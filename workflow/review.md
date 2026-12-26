# Review

## Independent and specialist review

Below Critical, first rate the diff under the
[risk rules](risk.md#reassess-the-reviewed-change), and flag any sign that the
level is too low.

Challenge the actual change in context, starting from your lenses:

- Look for concrete counterexamples and assess their consequences. Follow
  material findings outside your lenses too.
- Use [CI and recorded proof](verification.md#rely-on-recorded-evidence) instead
  of repeating them.
- Leave the working files unchanged.
- In documentation changes, check for stale snapshots and broken references.
- Flag any removed report whose evidence is not accessible from the work record
  or whose guidance is still needed.
- Check changed documentation and the pull request text against
  [Writing](artifacts.md#writing). Report style-only problems together, as one
  advisory finding.
- Ask for another reviewer or verifier only for a risk that you cannot assess,
  and name it.

At Critical, the holistic reviewer gets all selected lens files and looks for
interactions and gaps between the assessments.

A finding is blocking if:

- it breaks a criterion or invariant
- required evidence is missing
- the change introduces a defect, a false statement or a security or data risk
- the change gives a code file several jobs, as defined in
  [one job per file](lenses/architecture.md#one-job-per-file)
- text hides a decision, cost, risk or irreversible step from the approver

Other findings are advisory.

Return:

- A verdict: approved, changes requested, blocked or pending. Do not approve
  while required evidence or blocking findings are unresolved
- Pass, fail or unverified, with current evidence, for each assigned AC and
  applicable INV
- For code, if you have the architecture lens, the
  [job of each listed file](lenses/architecture.md#one-job-per-file)
- Blocking and advisory findings with evidence, remedies and dispositions
- The risk rationale and any change to it
- What you ran, what you relied on and what remains unverified

While required lens files, assignments or current evidence are missing, the
review is pending.

## Review scope

The initial review covers the whole change across the required assignments. For
a [feature branch](publication.md#feature-branches)'s final pull request, cover
how the parts work together, updates from `main`, conflict resolutions and
unreviewed changes, and reuse ticket reviews that still apply.

A follow-up review is incremental. In context, it covers:

- all changes since the prior reviewed revision
- open findings and invalidated evidence
- affected dependencies, criteria and invariants
- potential regressions

Say whether any change does more than fix findings, because that cancels an
[early approval](approvals.md#final-approval). Keep unaffected accepted work
under [renew evidence](verification.md#renew-evidence).

To widen the scope, a reviewer explains the effect, finding or risk that
justifies it or another lens. The orchestrator then expands the assignments,
with fresh reviewers for new lenses at Critical. A new lens also reviews the
relevant initial scope, unless accepted evidence covers it.

Return to a full review if the prior baseline is missing or unreliable, or the
impact cannot be bounded.

## Synthesis and review disposition

This section applies to whoever combines the reports.

- Read the full reports and keep each finding's source.
- A synthesizer may dismiss or downgrade a blocking finding only with evidence
  that disproves it. An orchestrator that combines reports cannot.
- Report unsettled disagreements and pass on every risk flag.
- Check that the reports cover every required lens, and identify gaps and
  interactions.
- Record dispositions with the results. Link earlier findings to their reports
  and track them through each cycle. Close a finding when its fix is verified,
  and reopen it only with new evidence.
- Address or escalate new blocking findings, even outside the assigned scope.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence).

Before the final approval request or merge, fix every advisory finding that is
worth fixing and within the approved scope, without asking. Fix them with any
blocking ones, so that one recheck covers all, and drop those not worth fixing.
After that
recheck, fix only blocking findings and drop new advisory ones. In the final
approval request, or in the report after a merge that was
[approved early](approvals.md#final-approval), list what was fixed and dropped,
with reasons.

If a finding is worth fixing but the fix changes the scope, a criterion or an
invariant, ask the human before you fix or drop it, and do not merge until they
answer. Report unrelated defects to the human instead of fixing them.

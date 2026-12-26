# Review

## Independent and specialist review

Challenge the actual change in context, starting from your lenses:

- Look for concrete counterexamples and their consequences, and follow material
  findings outside your lenses too.
- Leave the working files unchanged.
- In documentation changes, look for stale snapshots, broken references, and
  removed reports whose evidence or guidance is still needed.
- Check changed documentation and the pull request text against
  [Writing](artifacts.md#writing). Report style-only problems together, as one
  advisory finding.
- Ask for another reviewer or verifier only for a risk that you cannot assess,
  and name it.

At Critical, the holistic reviewer gets all selected lens files.

A finding is blocking if:

- it breaks a criterion or invariant
- required evidence is missing
- the change introduces a defect, a false statement or a security or data risk
- the change gives a code file
  [several jobs](lenses/architecture.md#one-job-per-file)
- text hides a decision, cost, risk or irreversible step from the approver

Other findings are advisory.

Return:

- A verdict: approved, changes requested, blocked or pending. It is pending
  while required lens files, assignments or current evidence are missing. Never
  approve with required evidence or blocking findings unresolved
- Pass, fail or unverified, with current evidence, for each assigned AC and
  applicable INV
- For code, with the architecture lens, the
  [job of each listed file](lenses/architecture.md#one-job-per-file)
- Blocking and advisory findings with evidence, remedies and dispositions
- The risk rationale and any change to it
- What you ran, what you relied on and what remains unverified

## Review scope

The initial review covers the whole change across the required assignments. For
a [feature branch](publication.md#feature-branches)'s final pull request, cover
how the parts work together, updates from `main`, conflict resolutions and
unreviewed changes, and reuse ticket reviews that still apply.

A follow-up review covers, in context, all changes since the prior reviewed
revision, open findings,
[invalidated evidence](verification.md#renew-evidence), affected dependencies,
criteria and invariants, and potential regressions. Say whether any change does
more than fix findings, because that cancels an
[early approval](approvals.md#final-approval). Do a full review instead if the
prior baseline is missing or unreliable, or the impact cannot be bounded.

To widen the scope, a reviewer explains the effect, finding or risk that
justifies it or another lens. The orchestrator then expands the assignments,
with fresh reviewers for new lenses at Critical. A new lens also reviews the
relevant initial scope, unless accepted evidence covers it.

## Synthesis and review disposition

For whoever combines the reports:

- Read the full reports and keep each finding's source.
- A synthesizer may dismiss or downgrade a blocking finding only with evidence
  that disproves it. An orchestrator that combines reports cannot.
- Report unsettled disagreements and pass on every risk flag.
- Check that the reports cover every required lens, and identify gaps and
  interactions.
- Record dispositions with the results, and link each earlier finding to its
  report. Close a finding when its fix is verified, and reopen it only with new
  evidence.
- Address or escalate new blocking findings, even outside the assigned scope.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence). For advisory findings:

- Before the final approval request or merge, fix every one that is worth fixing
  and within the approved scope, without asking. Fix them with any blocking
  ones, so that one recheck covers all, and drop the others.
- After that recheck, fix only blocking findings and drop new advisory ones.
- List what was fixed and dropped, with reasons, in the final approval request,
  or in the report after a merge that was
  [approved early](approvals.md#final-approval).
- If a finding is worth fixing but the fix changes the scope, a criterion or an
  invariant, ask the human before you fix or drop it, and do not merge until
  they answer.

Report unrelated defects to the human instead of fixing them.

# Verification

## Check the change

See [Choosing tests](testing.md#where-to-start) when assessing evidence gaps.

Check successful behavior and relevant failure cases for every AC and applicable
INV against current evidence. Run mandatory project checks and the checks in
your brief, which include those the risk level requires. If the change affects
something people or programs use, say whether you ran the real app, command or
API, and what you saw.

- **Implementers and fix workers.** Before handoff, run lint and unit tests,
  record [proof that new tests can fail](testing.md#show-that-a-test-can-fail),
  and run what CI cannot, such as the real app or a migration. Self-review with
  the lens files your role and brief name.
- **Verifiers and recheck workers.** Run the exact checks at the stated
  revision. Treat the implementer's evidence as claims to test. Report failures
  and gaps. Never fix them.

Leave remote rechecks and status updates to the orchestrator, who follows the
[auto-merge safeguards](publication.md#auto-merge-safeguards).

## Rely on recorded evidence

Passing CI is the evidence for the suites it runs. The implementer's record is
the evidence that [new tests can fail](testing.md#show-that-a-test-can-fail).

CI counts only if:

- **It ran for the current head.** GitHub pull request runs normally test the
  head merged with the base. If the base has moved since, decide whether the
  result still applies under [renew evidence](#renew-evidence).
- **Every job that runs a needed suite passed.** Skipped, neutral, cancelled,
  pending or missing jobs are not evidence, even where GitHub accepts them.
- **The checks were not weakened.** If the change edits CI or test selection,
  confirm that the expected tests ran.

If CI is absent or does not cover a suite, the implementer runs that suite on
the final commit and records the command and result. The reviewer then runs the
checks most likely to expose a serious failure.

Otherwise, repeat a suite or proof only if its evidence is missing, belongs to
another revision or looks wrong, such as a test that failed for the wrong reason
or changed after its proof. Repeat the smallest part that settles the doubt, and
record why. Missing proof without a reason is unverified. At Critical, the
separate verifier repeats both, using a throwaway copy for the proof.

## Renew evidence

Missing or stale evidence is unverified. The orchestrator preserves
previously accepted work and its evidence only when comparison of the assessed
and current revisions, including changes to the base, dependencies and other
conditions relevant to the evidence, establishes that it still applies. Record
the source evidence, its revision and the rationale for reuse in the work
record. Return accepted work with invalidated evidence, including affected
dependent work, to pending under the
[assignment coordination rules](delegation.md#coordinate-assignments).

Renew checks, reviews and approvals affected by edits. Below Critical, CI on the
new commit and one fresh recheck renew the evidence after a fix. Confirm
cumulative coverage of all agreed criteria and applicable invariants at the
current revision. Mandatory checks and risk requirements continue to apply.
Route affected reviews to [review](review.md), reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) for the current revision.
Keep work pending until required evidence, checks, reviews, human decisions and
blocking findings are resolved. Report the blocker and resolution.

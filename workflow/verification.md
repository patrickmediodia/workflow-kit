# Verification

## Check the change

For every change:

- Check successful behavior and relevant failure cases for every AC and
  applicable INV against current evidence.
- Run the mandatory project checks and the checks in your brief, including the
  risk level's, yourself or through [CI that counts](#rely-on-recorded-evidence).
  Run a check locally if the project or your brief says so.
- Use the project's configured tools and locked dependencies.
- If the change affects something that people or programs use, say whether you
  ran the real app, command or API, and what you saw.

Implementers and fix workers also do this before handoff:

- Run lint and the tests that cover your change. For shared code, add the tests
  of the users most likely to break.
- Record
  [proof that new tests can fail](testing.md#show-that-a-test-can-fail).
- Run what CI cannot, such as the real app, or a migration in a throwaway copy.
- Leave full suites to CI if it runs them. Run any other needed suite in full on
  your final commit, and record the command and result.
- Self-review with the lens files your role and brief name. For code, give the
  [job of each listed file](lenses/architecture.md#one-job-per-file).

Leave remote rechecks and status updates to the orchestrator.

## Rely on recorded evidence

Passing CI is the evidence for the suites it runs. The implementer's record is
the evidence that new tests can fail.

CI counts only if:

- it ran for the current head, and if the base has moved since, its result still
  applies under [renew evidence](#renew-evidence)
- every job that runs a needed suite passed: skipped, neutral, cancelled,
  pending or missing jobs are not evidence, even where GitHub accepts them
- the checks were not weakened: if the change edits CI or test selection, the
  expected tests ran

If a needed job was skipped or cancelled, run it in CI if you can. Otherwise, or
if CI is absent or does not cover a suite, whoever made the change runs that
suite on the final commit and records the command and result, and any reviewer
runs the checks most likely to expose a serious failure.

Otherwise, repeat a suite or proof only if its evidence is missing, belongs to
another revision or looks wrong, such as a test that failed for the wrong reason
or changed after its proof. Repeat the smallest part that settles the doubt, and
record why. Missing proof without a reason is unverified: return it to the
implementer before review.

At Critical, the separate verifier repeats both the suite and the proof, the
proof in a throwaway copy.

## Renew evidence

Missing or stale evidence is unverified. The orchestrator keeps accepted work
and its evidence only if comparing the assessed and current revisions, including
the base, dependencies and other relevant conditions, shows that it still
applies. Then record the source evidence, its revision and why it still applies.
Otherwise, reopen the [task](delegation.md#coordinate-assignments) and anything
that depends on it.

- Below Critical, CI on the new commit and one fresh recheck renew the evidence
  after a fix. Mandatory checks and risk requirements still apply.
- Keep the work pending until the evidence covers all criteria and applicable
  invariants at the current revision, and required checks, reviews, human
  decisions and blocking findings are resolved. Report each blocker and its
  resolution.

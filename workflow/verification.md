# Verification

## Check the change

For every change:

- Check successful behavior and relevant failure cases for every AC and
  applicable INV against current evidence.
- Run the mandatory project checks and the checks in your brief, which include
  those the risk level requires, yourself or through CI as set out below. If the
  project or your brief says to run a check locally, do so.
- Use the project's configured tools and locked dependencies.
- If the change affects something that people or programs use, say whether you
  ran the real app, command or API, and what you saw.

**Implementers and fix workers,** before handoff:

- Run lint and the tests that cover your change. For shared code, add the tests
  of the users most likely to break.
- Record
  [proof that new tests can fail](testing.md#show-that-a-test-can-fail).
- Run what CI cannot, such as the real app, or a migration in a throwaway copy.
- Leave full suites to CI if it runs them. Run any other needed suite in full on
  your final commit, and record the command and result.
- Self-review with the lens files your role and brief name. For code, give the
  [job of each listed file](lenses/architecture.md#one-job-per-file).

**Verifiers** run the exact checks at the stated revision, treat the
implementer's evidence as claims to test, report failures and gaps, and never
fix them.

Leave remote rechecks and status updates to the orchestrator.

## Rely on recorded evidence

Passing CI is the evidence for the suites it runs. The implementer's record is
the evidence that new tests can fail.

CI counts only if:

- **It ran for the current head.** GitHub pull request runs normally test the
  head merged with the base. If the base has moved since, decide whether the
  result still applies under [renew evidence](#renew-evidence).
- **Every job that runs a needed suite passed.** Skipped, neutral, cancelled,
  pending or missing jobs are not evidence, even where GitHub accepts them.
- **The checks were not weakened.** If the change edits CI or test selection,
  confirm that the expected tests ran.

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
applies:

- **If it does,** record the source evidence, its revision and why it still
  applies.
- **If it does not,** reopen the [task](delegation.md#coordinate-assignments)
  and anything that depends on it.

Also:

- Renew the checks, reviews and approvals that an edit affects.
- Below Critical, CI on the new commit and one fresh recheck renew the evidence
  after a fix. Mandatory checks and risk requirements still apply.
- Confirm that the evidence together covers all criteria and applicable
  invariants at the current revision.
- Keep the work pending until required evidence, checks, reviews, human
  decisions and blocking findings are resolved, and report each blocker and its
  resolution.

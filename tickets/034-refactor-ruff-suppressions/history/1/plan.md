# Remove temporary Ruff suppressions without changing behaviour

[Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
covers 41 TODOs and 51 suppressed findings in 11 files at `13d4374`.
The owner [approved the research direction](research-approval.md).
**Plan approval is pending.** Publish the approved scope on #34 before
implementation. Keep lint policy, unrelated exceptions, schemas, packaging
and workflow authority unchanged.

## User stories

- US1. As a Workflow Kit maintainer, I want to refactor the existing code tracked by the Ruff rollout’s targeted temporary suppressions so that the shared lint rules apply to that code and its behaviour stays predictable.

## Acceptance criteria

- [ ] AC1 (US1) Verification evidence accounts for all 41 line-specific
  #34 TODOs in the 11 source and test files at `13d4374`. For each original
  path and line, list every suppressed rule, what changed and the check or
  test that verifies the result. Include all 51 rule occurrences, counting
  each rule on a multi-rule line.
- [ ] AC2 (US1) All 41 TODOs and their associated suppressions are gone.
  The affected code, including extracted helpers, passes both locked Ruff
  lint commands below under the existing policy. Inspect the diff and
  remaining suppressions. A moved or replacement suppression, a broader
  ignore or a relaxed limit that masks an affected violation fails this
  criterion even if lint passes. Leave unrelated exceptions intact.
- [ ] AC3 (US1) Tests demonstrate that affected entry points preserve
  successful results and failure behaviour. Cover invalid inputs, including
  multiple simultaneous errors where ordering matters. Compare outcomes
  with the baseline, including diagnostic locations, text and order and
  CLI exit status where applicable. Preserve existing test assertions or
  equivalent coverage and add regression tests for uncovered affected
  paths. Record passing results for all four CI checks below.

Run both commands for the lint check. Prime the wheel cache before pytest.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

## Implementation and verification

1. **AC1, AC3.** Copy the [baseline inventory](plan/technical-exploration.md#baseline-inventory)
   into verification evidence. Capture test collection and run affected
   cases on the baseline first. Add characterization tests where coverage
   is missing. For each group below, update private callers together with
   their helpers, remove the corresponding exceptions and rerun those cases.
   Record each replacement and its checks against the original row.
2. **AC2, AC3.** In `ticket_context.py` and `ticket_approvals.py`, separate
   pin traversal, chronological replay and reuse checks. Resolve the
   exploration's open question in favour of compatibility. Preserve
   `TicketContext.check_pins` with omitted, fourth positional and keyword
   revision, including explicit `None`. If needed, use a narrowly typed
   adapter for the optional argument and a keyword-only implementation.
   Reject catch-all forwarding. Compare duplicate and extra argument errors,
   nested binding precedence, retained pins, revocations and reuse failures.
3. **AC2, AC3.** Split `attempts.py` checks for self-review, report selection,
   classification, synthesis and merge decisions. Name contextual arguments
   at call sites. Test retries, reused workers across attempts, missing or
   mixed evidence, unresolved blockers and rejected decisions. Compare
   accepted coverage as well as diagnostics.
4. **AC2, AC3.** Separate indexing from coverage in `ticket_planning.py`,
   normalization from parsing in `schema_registry.py` and step parsing from
   completion checks in `validation.py`. Compare both ticket validators
   and affected loader and CLI results for duplicate IDs and keys, missing
   links, numeric limits, invalid dependencies and multiple invalid steps.
   Preserve exact values, first failures and read-only inputs.
5. **AC1–AC3.** Use keyword-only test parameters and explicit helper calls
   across the five inventoried test modules. Skip non-JSON files early in
   the digest test. Compare collected cases and historical digest coverage.
   Reconcile all 41 rows and 51 findings against the diff, inspect remaining
   ignores including nesting annotations and run the full checks above.

## Risk, review and rollback

Use [Standard review](plan/risk-assessment.md). Changes to approval replay
or merge checks could accept invalid evidence or reject a valid ticket.
Require implementer self-review, one fresh independent review against all
criteria and separate fresh final classification of the complete change.
Resolve findings and refresh evidence before requesting human merge approval.

Stop and seek a revised approved plan if input or output behaviour, failure
ordering or call compatibility cannot be preserved within policy. Reassess
risk for any scope change. Breaking, operational or authority changes require
at least Elevated review. No migration is planned. To roll back, revert code
and associated tests together through review, rerun checks and compare
affected results with the baseline before relying on that evidence again.

The host verified separate OpenAI `gpt-6.3-astra` workers at medium effort
for [user stories](plan/user-stories.md), [exploration](plan/technical-exploration.md),
[acceptance criteria](plan/acceptance-criteria.md), risk assessment and this
technical plan. [Readiness](readiness.json) tracks planning manually.

# Remove all temporary Ruff suppressions in issue #34

**Proposed revision 2 for product owner review.** Revision 1 remains the
approved plan. Its [self-review](implement/attempt/1/self-review.md) is
blocked. The owner chose to fix the code without a Ruff exception. Approval
of the compatibility boundary below is still pending.

[Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
covers 41 TODOs and 51 suppressed findings in 11 files at `13d4374`.
Confirm the [research decision](research-approval.md) covers this revision
or renew it. Preserve revision 1 and its decisions and attempt evidence.
Obtain approval of this exact revision and update #34 before resuming.
Keep lint policy, unrelated exceptions, schemas, packaging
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
  paths. Record passing results for all four CI checks below. The only
  permitted differences are specified here for one Python method.

### AC3 compatibility boundary for TicketContext.check_pins

Keep every valid call, including positional, mixed and named arguments for
`origin`, `pointer` and `value`. Accept omitted, fourth positional and keyword
`revision`, including explicit `None`. Preserve results, state changes and
all validation failures, even for invalid ticket data. No CLI, schema,
approval, pin selection or diagnostic changes are permitted.

Every malformed argument list must still raise `TypeError` before inspecting
the payload, reading files or changing context state. Preserve baseline
messages for standalone errors apart from interpreter spelling suggestions.
Preserve the first error and exact message for these combined failures
with the three required arguments supplied once and no other faults.

- Excess positional revisions plus a keyword revision report a duplicate.
- A positional revision plus both `revision` and `unknown` keywords reports
  whichever keyword occurs first. With `revision=None, unknown=True` the
  duplicate wins, including when the positional revision is also `None`.
  Reversing the keywords reports the unexpected keyword.

For other calls with multiple argument binding faults, the first reported
fault and its corresponding message may differ, such as duplicate
`revision` plus duplicate `origin`, or missing `value` plus an unknown key.
Record observed differences. The reflected optional parameter may change
from `revision=None` to typed positional and keyword collectors. Tools
using `inspect.signature`, including its binding helpers, may consequently
describe or accept call shapes the method itself rejects. Keep the three
required parameters unchanged. Document the supported calls in the method
docstring. No other compatibility changes are approved by this proposal.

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
   reported binding failure with one typed positional revision collector
   and `Unpack` of a private `TypedDict` containing only optional
   `revision: int | None`. Check keyword names in arrival order before
   checking positional excess. Detect duplicates by presence, including
   explicit `None`. Pass a single resolved revision by name to traversal.
   Keep recursion and nested binding precedence intact. Avoid forwarding
   arbitrary arguments, simulated signatures, a general Python binder or
   new ignores. Stop for replanning if this needs a general binder.

   In `tests/test_ticket_validation.py`, retain existing exact assertions
   and add the reported call and reverse order against baseline and fix.
   Exercise an unexpected keyword alone, both other mixed faults above
   and a misspelling of revision. For permitted differences assert rejection
   and absence of side effects, then compare and record actual messages
   and signatures on the same Python version. Use a payload that would
   produce a diagnostic if visited. Call valid forms directly under strict
   typing. Limit dynamically typed calls to deliberate argument errors.
   Recheck retained pins, nested bindings, revocations and reuse failures.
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

Recommend **Standard** under the [workflow defaults](../../docs/workflow.md#risk-changes-which-steps-are-required).
The change is bounded and reversible. It preserves supported calls and
validation, operations and authority. No data migration is needed. Python
consumers that inspect this packaged method or parse binder messages may
need to adjust. A search of src, tests and docs found no reliance
on signature binding and only the retained tests assert exact errors. Treat a relied-on
contract change as breaking and stop for Elevated replanning. Making revision
keyword-only would immediately break valid fourth-positional calls. The
small adapter is justified to keep those callers working. Reimplementing
all interpreter error precedence and suggestions would add disproportionate
complexity for invalid calls.

Refresh the implementation handoff and self-review against the revised
criteria and actual code. Recheck the entire inventory and all locked checks.
Require one fresh independent reviewer to verify all criteria, including
the baseline comparison and the absence of changes to approval replay
and merge decisions. Resolve findings and refresh dependent evidence.
Use a separate fresh final classifier on the full base-to-head diff before
human merge approval. Follow AGENTS.md for worker verification and retries.

Any broader difference requires renewed owner approval. Breaking,
operational or authority changes require at least Elevated review with
full checks, three independent council reviewers, applicable specialists,
separate synthesis and migration and rollback assessment. To roll back,
revert code and tests together through review, rerun checks and compare
affected results with the baseline before relying on that evidence again.

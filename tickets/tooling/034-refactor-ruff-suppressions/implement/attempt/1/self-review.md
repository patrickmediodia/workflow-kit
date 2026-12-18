# Issue #34 self-review

**Blocked on AC3.** Implementation attempt 1 introduced a reproducible
change in the order of `TicketContext.check_pins` argument errors. The
self-review step remains pending.

Reviewed baseline `13d437420e981e6aefd4d11f3bdfc4ce4f48481b`, code commit
`bfc00c16ba1805cef3bf9b793462628b7131b355` and verification commit
`ef3e6cbc5439186101f5c44ce0da69d68f7bda53` against the [approved plan](../../../plan.md)
at `121e7a30099a2736e09d6573939b2ca517a31fa4` and the published
[issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34).
The host verified OpenAI `gpt-6.2-sol` at medium reasoning effort for
this separate self-review worker. Attempt elapsed time, token usage and
cost are unavailable.

## Criteria

- **AC1 passed.** Independently matched the verification table's baseline
  paths, TODO and annotation lines, and rule lists to the Git baseline.
  All 41 rows across 11 files cover 51 findings and identify refactors and
  verification. Running both Ruff checks with `--ignore-noqa` surfaced
  46 targeted stable findings and five targeted nesting findings at baseline.
- **AC2 passed.** The current diff removes the 41 TODOs and associated
  annotations. Both locked lint passes and the format check passed. With
  `--ignore-noqa`, current stable lint reported only the unchanged two
  `S603` and one `S607` exceptions, and the preview nesting check passed.
  The diff leaves the lint policy, lock and CI commands unchanged, with
  no new suppressions.
- **AC3 failed.** The supported invocation forms and standalone duplicate
  and excess revision errors match baseline. The simultaneous argument
  errors below differ. The four focused pytest modules ran 197 cases in
  the attached worktree and the installed-wheel case passed in a writable
  archive of the reviewed commit after the attached worktree setup hit
  filesystem restrictions. See [implementation verification](verification.md)
  for the implementer's full locked results, including 489 baseline tests
  and 494 implementation tests. Self-review did not repeat the complete
  suite, separate type-check command or hosted CI.

## Blocking argument error

Use Python 3.14.10 to import `TicketContext` in separate processes with
`PYTHONPATH` pointing to the Git archive of baseline `src` or to the
reviewed worktree's `src`. The call fails during argument handling before
any context state is accessed, so it needs no ticket fixture.

```python
from workflow_kit.ticket_context import TicketContext

TicketContext.check_pins(None, "", "", None, None, revision=None, unknown=True)
```

- Baseline raises `TypeError: TicketContext.check_pins() got multiple values for argument 'revision'`.
- Implementation raises `TypeError: TicketContext.check_pins() got an unexpected keyword argument 'unknown'`.

Step 2 of the approved plan requires comparing duplicate and extra argument
errors. AC3 requires checking diagnostic text and order with simultaneous
invalid inputs, and the plan explicitly requires stopping if failure
ordering or call compatibility cannot be preserved. The published issue
also calls for verifying argument errors. Although each call fails and the
approved valid invocation forms remain usable, the ordering change falls
within that verification scope.

The old named positional revision let Python detect the duplicate while
binding arguments. The adapter in `ticket_context.py` collects positional
revisions and checks duplicates in the method body. Python rejects the
unknown keyword before that body can run. `inspect.signature` also shows
the adapter's variadic positional parameter, keyword-only revision and
sentinel default in place of the original `revision=None` parameter.

Retry under the approved plan if a lint-compliant approach preserves the
argument behavior and avoids catch-all forwarding. Preserve the reported
case in the next baseline comparison. If those requirements cannot be
met together, obtain an approved plan revision before accepting any
difference in binding behavior or changing the lint scope.

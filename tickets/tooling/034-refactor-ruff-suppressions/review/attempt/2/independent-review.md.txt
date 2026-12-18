# Issue #34 independent review, attempt 2

**Changes requested. AC1 and AC2 passed. AC3 failed.** A valid
`TicketContext.check_pins` call can now raise where the baseline succeeds.
The first attempt's blocked self-review remains preserved.

Reviewed the approved Standard route against trusted base
`13d437420e981e6aefd4d11f3bdfc4ce4f48481b`, frozen source
`a5093956fa4f3c83e03dd396e7541502dbebf85d` and evidence HEAD
`79399a0b091274e3a5209adcef5c11bdcb282d98`. GitHub reported the same
base for remote `main`. The frozen source and evidence HEAD match for
source, tests, CI, project configuration, workflows, policy and skills.
The approved plan at `6cc08172d5d1fd3cd8b87b3aece36750a655055a`
hashes to `5fc7fb07da8add437f6b4e0ba44cefb51fff6fe0c843a50d0c370ca50e72e458`.
I read the published [issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
and matched its compatibility boundary with the approval.

The host verified OpenAI `gpt-6.2-sol` at high reasoning effort for this
fresh independent reviewer. Token usage and cost are unavailable.

## AC1 passed

I matched every row of the implementation verification inventory to the
frozen baseline by path, TODO line, annotation line and exact rule list.
Every row identifies its replacement and verification. The 41 TODOs in
11 files cover 51 occurrences. The stable lint pass with `--ignore-noqa`
reproduced 28 PLR0917, 10 C901, six PLR0912, one PLR0911 and one PLR0915
targeted diagnostic. The preview lint pass with `--ignore-noqa`
reproduced five PLR1702 diagnostics.

## AC2 passed

Both locked lint commands pass. Comparing both passes with
`--ignore-noqa` leaves exactly the unchanged `S603` at
`scripts/check_types.py:29`, and `S603` and `S607` at
`src/workflow_kit/ticket_git.py:47` and `:48`. The preview pass
reports zero diagnostics. I found no added or moved suppressions.
The base-to-source diff leaves Ruff policy, CI, the lockfile, packaging,
schemas, skills and workflow definitions unchanged. `git diff --check`
passes.

Reproduce with independent clean Git archives of both commits. Run
`uv run --locked ruff check --ignore-noqa --output-format json .` and
`uv run --locked ruff check --config lint.preview=true --select PLR1702 --ignore-noqa --output-format json .`
in each archive, compare by path, location and rule, and compare the
baseline findings with the inventory table.

## AC3 failed

### A valid call fails one level earlier

On CPython 3.14.10 with its default recursion limit of 1000, the
following top-level script completes on the base commit and raises
`RecursionError: maximum recursion depth exceeded` on the frozen source.
The method takes a regular nested list of ordinary Python values.
No files, typed subclasses or mocks are involved.

```python
from workflow_kit.ticket_context import TicketContext

ctx = object.__new__(TicketContext)
value = 0
for _ in range(998):
    value = [value]
ctx.check_pins("plan/example.json", "", value)
```

I ran the probe in fresh processes using each archive's locked Python.
Both complete at depth 997 and both raise from depth 999 onward. At depth
998 the transient `_pin_revision` call at
`src/workflow_kit/ticket_context.py:161` exhausts the remaining Python
frame. The selected optional argument is omitted throughout the entry
call. The expected outcome is the baseline's return without exception.
The approved reflection and malformed-binding differences do not cover
this change.

### Recursive overrides receive a different call form

At `src/workflow_kit/ticket_context.py:166–171` and `:192–194`, recursive
dispatch changes the optional revision from positional to named. A
subclass whose positional-only method delegates to the original base
method works against the baseline and raises with the frozen source.
The example uses a nested list. The dictionary branch has the same
dispatch change. The approval replay fallback also switched to named
dispatch at `src/workflow_kit/ticket_approvals.py:114`.

```python
from workflow_kit.ticket_context import TicketContext

class LoggingContext(TicketContext):
    def check_pins(self, origin, pointer, value, revision=None, /):
        return super().check_pins(origin, pointer, value, revision)

ctx = object.__new__(LoggingContext)
ctx.check_pins("record.json", "", [None])
```

The base returns normally. The frozen source raises
`TypeError: LoggingContext.check_pins() got some positional-only arguments passed as keyword arguments: 'revision'`.
Preserve positional recursive dispatch and verify the same result
against both sources.

### Compatibility and behavioral checks that passed

- The ordinary legacy calls work with positional, mixed and named
  required arguments, omitted revision, positional or named revision,
  explicit `None`, and retained revision. The regression tests exercise
  actual pin resolution, nested binding precedence, a digest mismatch
  with an escaped JSON Pointer and unchanged fixture bytes.
- I compared 15 malformed calls on the same CPython build using a
  context and payload that raise on access. All calls raised `TypeError`
  before either could be inspected. Standalone missing, duplicate,
  unexpected and excess errors matched. With positional revision
  `None` or `2`, both keyword orders matched exactly. Leading
  `revision` reported `got multiple values for argument 'revision'`;
  leading `unknown` reported
  `got an unexpected keyword argument 'unknown'`. Excess positional
  revisions plus keyword revision reported the duplicate on both.
- The permitted mixed-fault changes reproduced. Duplicate `revision`
  ahead of duplicate `origin` changes the reported duplicate to
  `origin`. Missing `value` plus unexpected `unknown` changes the
  first error to missing `value`. The misspelling `revison` lost the
  interpreter's suggestion. Reflection retains `self`, `origin`,
  `pointer` and `value`; the optional `revision=None` changed to
  `*positional_revision: int | None` and
  `**keywords: Unpack[_PinKeywords]`. The reflected binder accepts
  some revision arity and keyword failures that the method rejects.
- The baseline's 489 test IDs all remain in the original collection
  order. All 13 added cases pass on the frozen source and independently
  pass when their three changed test modules are overlaid onto the
  baseline. The real validators match exact paths, pointers, text and
  order for the six simultaneous planning diagnostics and five
  classification-retry diagnostics. The CLI emits the same planning
  stderr and exit status 1. Workflow and readiness loading retain their
  exact first-error messages for simultaneous invalid steps and
  completions.
- I compared refactored branches between the two revisions. Approval
  replay retains source and primary-pin checks, applicable-input
  revocation and chronological research snapshots. The reuse checks
  retain the shape, revision, digest and content order. Attempt checks
  keep identity, freshness, source, routes, pin association and
  resolution checks. Merge checks retain rejected decisions versus the
  additional gated checks for approval, and report missing or mixed
  evidence under unchanged rules. Passing suites cover those paths,
  strict JSON numeric limits and duplicate keys, dependency and cycle
  failures, installed schema resources and valid ticket outcomes.

## Local and hosted checks

Ran the locked local commands in clean Git archives with an isolated
copy of the offline uv cache. Tool versions were CPython 3.14.10,
uv 0.13.6, Ruff 0.17.7, mypy 2.4.1 and pytest 9.2.0.

| Local check | Result on frozen source |
| --- | --- |
| `uv run --locked ruff format --check .` | Passed, 120 files |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed, 27 source files |
| `uv build --wheel --python 3.14` | Passed before pytest on each archive, with isolated output directories |
| `uv run --locked pytest` | 502 passed in 39.77 seconds, including wheel installation |
| Baseline full pytest and new-case overlay | 489 passed in 39.83 seconds and 13 passed in 0.39 seconds |

Hosted CI is pending publication. GitHub returned no pull request for
the review branch at the time of review. The blocking Python behavior
requires remediation and fresh review before the Standard route can
advance.

Measured review elapsed time was 208 seconds, from the first review
command to writing this report.

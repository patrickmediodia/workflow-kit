# Issue #34 self-review

**Passed AC1–AC3 for plan revision 2 and implementation attempt 2.**

Reviewed baseline `13d437420e981e6aefd4d11f3bdfc4ce4f48481b`, code
`a5093956fa4f3c83e03dd396e7541502dbebf85d` and verification handoff
`bcb38be884d94eca6c0ec0308e874c68affaaf87` against the [approved plan](../../../plan.md)
and [product owner decision](../../../plan-approval.md). The plan's SHA-256
matches the revision 2 decision
(`5fc7fb07da8add437f6b4e0ba44cefb51fff6fe0c843a50d0c370ca50e72e458`).
The host verified OpenAI `gpt-6.2-sol` with medium reasoning effort for this
separate self-review worker. Review elapsed time, token usage and cost are
unavailable. The [blocked revision 1 self-review](../1/self-review.md)
remains in the attempt history.

## Criteria

- **AC1 passed.** Matched the [verification inventory](verification.md#ac1-and-ac2)
  against the original annotation lines and rule diagnostics. All 41 rows
  across 11 files identify the replacement and check, covering 46 stable
  findings and five preview nesting findings in the baseline.
- **AC2 passed.** Read the source and test diffs and compared both Ruff
  passes with `--ignore-noqa` before and after. Revision 2 removes the
  41 TODOs and their suppressions. The only remaining findings with
  ignores disabled are the existing `S603` in `scripts/check_types.py`
  and `S603` and `S607` in `src/workflow_kit/ticket_git.py`. The diff
  adds no suppression and changes no Ruff policy, dependencies, workflow
  definitions, schemas, packaging or CI configuration.
- **AC3 passed.** Reviewed approval replay, pin selection, review binding,
  and merge evidence and decision paths for preserved branch order and
  authority. The changed paths remain validation code. The baseline and
  reviewed tree share all 489 original pytest cases in original
  collection order. The 13 new cases passed both on the reviewed code
  and on baseline code with the changed test modules overlaid. They
  exercise the pin call forms and validation, planning diagnostics and
  CLI exit status, loader error precedence and classification retry
  diagnostics. The full suites also cover retained pins, revocations,
  reuse checks and retry and merge authority.

## Argument handling

Repeated the baseline and revision 2 probe on CPython 3.14.10. With
positional `None`, `revision=None, unknown=True` produces
`TicketContext.check_pins() got multiple values for argument 'revision'`
on both. Reversing the keywords produces
`TicketContext.check_pins() got an unexpected keyword argument 'unknown'`
on both. Extra positional revisions with a keyword revision also report
the duplicate on both. Standalone missing, duplicate, unexpected and
excess argument examples match.

The two permitted mixed faults choose a different first error as recorded
in [implementation verification](verification.md#ac3). The misspelled
revision keyword loses the spelling suggestion. Reflection keeps
`self`, `origin`, `pointer` and `value` unchanged and displays the
typed collectors for the revision. Their reflected binder accepts some
malformed call shapes while the method raises `TypeError` before
consulting the context or traversing the payload. The supported call
forms are documented and pass with the same pin selection and diagnostics.

## Locked checks

Re-ran from clean Git archives using CPython 3.14.10 and the existing
offline uv cache. Wheels built for both revisions before their full
pytest runs.

| Local command | Reviewed result |
| --- | --- |
| `uv run --locked ruff format --check .` | Passed, 121 files |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed, 27 source files |
| `uv build --wheel --python 3.14` | Passed with a scratch output directory |
| `uv run --locked pytest` | 502 passed, including the installed-wheel case |

Baseline pytest passed all 489 cases. Hosted CI is pending publication.
After recording self-review in readiness, the CLI reports
`dispatch-reviews` ready. The approved Standard route calls for a fresh
independent reviewer and a separate final classifier before human merge
approval.

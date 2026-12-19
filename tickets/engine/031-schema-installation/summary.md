# Issue #31 · Complete v1 schema installation

[Issue #31](https://github.com/patrickmediodia/workflow-kit/issues/31) closed
on 2026-12-17 through [PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33),
merge `13d437420e981e6aefd4d11f3bdfc4ce4f48481b`. Workflow Kit now packages
17 canonical schemas with setuptools, verifies the complete inventory before
ticket reads and resolves local Draft 2020-12 references offline. Healthy
validation and explicit-step readiness retain their prior behavior. All five
criteria passed on the final reviewed source. No deployment was required.

## Review and resolution

- [Attempt 1](review/attempt/1/synthesis.json) requested changes for missing
  package imports, ZIP decoding, schema keyword placement, exact decimal
  divisibility and static anchor resolution. Attempt 2 corrected these cases.
- [Attempt 2](review/attempt/2/synthesis.json) requested changes for lexical
  reference and annotation scope, dynamic overrides, additional ZIP errors,
  invalid Unicode pointers and non-HTTPS URI resolution. Attempt 3 fixed
  these reproductions.
- [Attempt 3](review/attempt/3/synthesis.json) found URI path aliasing,
  interrupted ZIP reads and unavailable resource directories. Automatic
  retries ended. The [owner initially deferred](review/attempt/3/owner-decision.md)
  these findings, then authorized manual rework. Attempt 4 corrected all three.
- [Attempt 4](review/attempt/4/synthesis.json) exposed mixed-case URI schemes
  and explicit empty file authorities. Attempt 5 corrected both.
- [Attempt 5](review/attempt/5/synthesis.json) exposed private resolver URNs
  in overlap diagnostics. Specialist approvals were pending. Attempt 6
  restored public URIs in `oneOf` and `not` diagnostics while preserving lookup
  and caller strings.
- [Attempt 6](review/attempt/6/synthesis.json) received all three council
  and both specialist approvals with no open finding or dissent. Final
  [classification](review/attempt/6/classification.json) was Elevated.

## Approvals, checks and limits

[Plan revision 1](plan.md) was [approved](plan-approval.md). The owner
separately authorized bounded rework for attempts
[4](implement/attempt/4/summary.json), [5](implement/attempt/5/authorization.md)
and [6](implement/attempt/6/authorization.md). The [final review](review.md)
left merge approval pending. GitHub confirms the merge and checks but a
separate original human merge approval is unavailable. The product owner
explicitly authorized the [current archive exception](../../workflow/051-archive-legacy-tickets/plan/legacy-approval.md).

Earlier locked suites passed 401, 423, 435, 450 and 478 tests respectively.
Clean-build guidance addressed the reused-build advisory. Final locked Ruff
format, lint, preview PLR1702, strict mypy, wheel build
and 489 tests passed. Hosted Ruff format, Ruff lint, mypy and pytest passed
on [frozen source](https://github.com/patrickmediodia/workflow-kit/actions/runs/50033773644)
and [final PR head](https://github.com/patrickmediodia/workflow-kit/actions/runs/50038993302).
Independent [V-005](review/attempt/6/v005-verification.md) passed editable,
direct-wheel and sdist-rebuilt-wheel tests, including nine staged overlays,
43 structural and 13 semantic faults, 11 supplemental cases, retained
history, damage and recovery.
Installed verification covered Fedora x86-64 only. Hosted Ubuntu checks
passed. An incidental untracked zero-byte log was preserved and all 382
tracked file bytes and modes reverified. A corrected private probe and
rerun with pinned uv succeeded. The raw V-005 bundle was retained locally and
[is absent from Git history](../../workflow/042-ticket-domains/implement/attempt/3/migration-links.md#older-broken-links).

## Early review evidence

The immutable report directories are [attempt 1](https://github.com/patrickmediodia/workflow-kit/tree/73042aef4675454368b4b972f93349673bcc8d3f/tickets/engine/031-schema-installation/review/attempt/1)
and [attempt 2](https://github.com/patrickmediodia/workflow-kit/tree/73042aef4675454368b4b972f93349673bcc8d3f/tickets/engine/031-schema-installation/review/attempt/2).
Each contains `council-a.json`, `council-b.json`, `council-c.json`,
`specialist-offline-validation.json` and `specialist-packaging.json`.
The retained syntheses record their hashes. Attempts 3–6 remain in the
checkout because escalation and review records link to and pin their reports.

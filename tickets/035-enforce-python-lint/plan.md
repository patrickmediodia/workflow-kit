# Enforce Python lint and coding standards in CI

Revision 2 for [issue #35](https://github.com/patrickmediodia/workflow-kit/issues/35)
and [draft PR #36](https://github.com/patrickmediodia/workflow-kit/pull/36).
The owner chose to narrow preview after [attempt 1](review/attempt/1/routing-decision.md).
Approval of this revised plan and the eventual merge are separate decisions.
Preserve [revision 1](history/1/plan.md) byte for byte and all prior attempts.

## User stories

- US1. As a Workflow Kit maintainer, I want the existing CI lint check to enforce shared Python rules so that contributions are checked consistently.
- US2. As a contributor, I want coding standards and handoff expectations in the repository so that I can make and verify changes consistently.
- US3. As a reviewer, I want the rollout to preserve existing behaviour and track temporary exceptions explicitly so that I can review the change independently of future refactors.

## Decision

[Attempt 1](review/attempt/1/independent.json) found that project-wide lint
preview enabled 45 incidental rules and changed F401 even with an explicit
rule list. In disposable tests with locked Ruff 0.17.7, CLI selection replaced
the project's extended selection while retaining its nesting limit. Run these
commands in order at the repository root, locally and within the existing
Ruff lint matrix entry in .github/workflows/checks.yml. Use a literal multiline
command with failure propagation so either command can fail the job.

```sh
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
```

Keep stable selection and all thresholds in pyproject.toml. Remove project
preview switches and the explicit preview code from extend-select. Set
`lint.external = ["PLR1702"]` with a rationale. Otherwise stable RUF100
rejects the five line-specific nesting suppressions. This exception tells
Ruff to preserve those annotations between passes. It cannot detect stale
nesting annotations, so check their locations separately at handoff.

## Acceptance criteria and verification

- [ ] **AC1 (US1)** Keep existing stable selections plus S, C90 and PLR.
  Ignore PLR0913, retain PLR0917 and set complexity, nesting and positional
  limits to 10, 3 and 3. Compare actual enabled sets from both commands
  with `--show-settings` against the frozen attempt 1 configuration at
  `6162388823a7cdd40e0f0e890031c05f79f7dc1e` with and without preview.
  Ordinary lint matches all 520 stable codes exactly with preview off.
  The second pass enables only PLR1702 with lint preview. Formatter preview
  stays off. All 45 incidental codes are absent. Run both passes and the
  unchanged locked format, strict mypy and pytest commands. Verify four
  green hosted checks named Ruff format, Ruff lint, mypy and pytest with
  both lint commands in one job. Preserve triggers, permissions, pins,
  environment setup, other commands and merge requirements.
- [ ] **AC2 (US1)** Only tests/** receives exemptions for S101, S603,
  S607, PLR2004, PLR0915 and C901. Mirror fixtures at tests/, tests/nested/,
  src/, src/tests/ and tests_reference/. Verify all six differences and
  that PLR0917 and PLR1702 still apply everywhere. No blanket suppression
  or broader ignores.
- [ ] **AC3 (US1)** Record disposable locked probes, commands, diagnostics
  and exits. Exercise both passes. Nesting 3 passes and 4 fails only in
  the nesting pass. Verify complexity 10/11, positional arguments 3/4,
  keyword-only controls, statements 50/51, assertions, literals versus
  named constants and subprocess arguments and paths. Repeat OBS1's
  ABC/Enum and urllib import probes. Confirm B024 and UP042 stay inactive
  and stable F401 accepts the imports that preview F401 flags. Isolate
  F401 from import sorting for that comparison. Check ordinary unused
  imports still fail and either lint failure propagates.
- [ ] **AC4 (US2)** Keep AGENTS.md guidance on named constants, environment
  configuration, DRY, KISS, dependency injection and handoff checks.
  Compare README.md and contributor instructions against CI for identical
  local coverage including both lint commands. Keep Ruff authoritative.
- [ ] **AC5 (US3)** Retain the named 4300-digit limit. Repeat the
  [precision and source comparisons](implement/attempt/1/verification.md)
  with both signs around the boundary and identical error details. Keep
  existing Git subprocess justifications and line-specific TODO(#34)
  annotations for other existing violations. Compare both passes with
  `--ignore-noqa` against actual suppressions by code and location,
  including all five nesting sites. Verify stable RUF100 still rejects
  a stale ordinary suppression. Account for every diagnostic and reason.
  No new unexplained exceptions, runtime or test logic changes, dependency
  updates, unrelated refactors or packaging work.

## Risk and handoff

Proposed **Standard** under [the trusted workflow](../../docs/workflow.md).
The revised change affects contributors and maintainers through the named
lint additions only. It adds a command to an existing check without changing
the checks required to merge, authority, infrastructure, deployment or
consumer interfaces. The wider enforcement behind attempt 1's Elevated
assessment is excluded by AC1 and AC3. No migration is needed. Revert the
rollout together, including CI, configuration, annotations and guidance.
Stop for reassessment if enforcement widens or operational scope changes.

After owner approval, align issue #35 before implementation. Use attempt 2
for implementation and review. Rerun all checks and probes, record
self-review, freeze the full change including CI and README, and obtain
one fresh independent review covering every criterion. Prior approvals
cover only their original inputs. Require fresh independent final
classification against trusted main, current hosted results and separate
human merge approval. Apply any stronger route required by classification
before proceeding. Preserve retry history and the workflow's three-attempt
limit. No deployment is planned.

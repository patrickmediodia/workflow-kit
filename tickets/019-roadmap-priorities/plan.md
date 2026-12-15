# Update the Workflow Kit roadmap

[Issue #19](https://github.com/patrickmediodia/workflow-kit/issues/19) ·
Revision 2 approved by the product owner for this documentation pull request.
Merge and the proposed milestones require separate decisions.

The [current workflow](../../docs/workflow.md) already describes risk profiles
and human gates. The roadmap can prioritize proportional reviews while the
host still applies those rules. A read-only terminal UI follows ticket
state tracking. Interactive dispatch follows the review and escalation
safeguards. Workflow Kit will exercise orchestration internally before
seeking separate approval for the first consuming-project pilot.

## User story

- **US-001** As a maintainer, I want to see completed work and the agreed
  order of upcoming milestones so that I can choose the next change.

## Acceptance criteria

All criteria cover US-001.

- [ ] **AC-001** Use actionable checklists. Link each completed outcome to
  its verified merged PR on `main`. Keep proposals and unfinished milestone
  work unchecked, including the remaining M3 steps.
- [ ] **AC-002** Number milestones in delivery order. Show completed work
  in M1 and M2, followed by risk classification and proportional review
  in M2.5, remaining M3 validation and rendering, and M4 state tracking.
  Put the read-only terminal UI at M4.5, worker context at M5, automated
  CI review at M5.5, engine risk enforcement at M6 and council review
  and escalation at M7. Put interactive dispatch, concurrent workflows
  and designated human approvals at M7.5. Follow with M8 distribution
  and the separately approved pilot after internal use, M8.5 safe
  upgrades and migrations, and M9 remediation and deployment.
- [ ] **AC-003** Preserve existing safeguards and authorization boundaries.
  Limit edits to roadmap documentation. A checked foundation or roadmap
  approval cannot authorize policy, runtime, pilot, merge or deployment work.

## Risk and verification

Lightweight documentation change. This edit is reversible and carries no
runtime or compatibility impact. Check the approval language and partial
milestones because either could imply more than the owner approved.

1. **TASK-001 · AC-001, AC-002** Verify the eight merged PRs against `main`
   and update the roadmap checklists for revision 2.
2. **TASK-002 · AC-001–003** Self-review the diff, resolve links and check
   completion states, milestone order, the terminal UI's read-only scope
   in M4.5, and authorization language. Run `git diff --check` and record
   the results for the pull request. CI runs the full suite.

## Implementation handoff

Revision 2 updates the [roadmap](../../docs/roadmap.md) and this plan.
Self-review checked milestone order and scope, partial M3 status, review
and approval safeguards, local Markdown links and anchors, and the eight
completed items against the first-parent history of `origin/main`.
`git diff --check` passed.

Revision 1 self-review confirmed its milestone order, authorization limits,
partial M3 status, local Markdown links and the eight merged PRs on the
first-parent history of `main`. Ruff formatting and linting, strict mypy
and `git diff --check` passed for that revision.

# Update the Workflow Kit roadmap

[Issue #19](https://github.com/patrickmediodia/workflow-kit/issues/19) ·
Revision 1 approved by the product owner for this documentation pull request.
Merge and the proposed milestones require separate decisions.

The [current workflow](../../docs/workflow.md) already describes risk profiles
and human gates. The roadmap can prioritize proportional reviews while the
host still applies those rules. Put the pilot after ticket state and
orchestration so a consuming project can try both.

## User story

- **US-001** As a maintainer, I want to see completed work and the agreed
  order of upcoming milestones so that I can choose the next change.

## Acceptance criteria

All criteria cover US-001.

- [ ] **AC-001** Use actionable checklists. Link each completed outcome to
  its verified merged PR on `main`. Keep proposals and unfinished milestone
  work unchecked, including the remaining M3 steps.
- [ ] **AC-002** Show proportional review next, then remaining M3 work, M4
  state and graph, M4.5 multi-workflow orchestration and TUI, M3.5
  distribution, and M5 through M9. Preserve existing milestone IDs and
  explain the pilot's position.
- [ ] **AC-003** Preserve existing safeguards and authorization boundaries.
  Limit edits to roadmap documentation. A checked foundation or roadmap
  approval cannot authorize policy, runtime, pilot, merge or deployment work.

## Risk and verification

Lightweight documentation change. This edit is reversible and carries no
runtime or compatibility impact. Check the approval language and partial
milestones because either could imply more than the owner approved.

1. **TASK-001 · AC-001, AC-002** Verify the eight merged PRs against `main`
   and write the roadmap checklists in the agreed order.
2. **TASK-002 · AC-001–003** Self-review the diff, resolve links and check
   completion states, milestone order, authorization language and
   `git diff --check`. Record the results for the pull request.

## Implementation handoff

Updated the [roadmap](../../docs/roadmap.md) and this plan. Self-review
confirmed the milestone order, authorization limits, partial M3 status,
local Markdown links and the eight merged PRs on the first-parent history
of `main`. Ruff formatting and linting, strict mypy and
`git diff --check` passed.

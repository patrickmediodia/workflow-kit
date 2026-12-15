# Check Workflow Kit pull requests in CI

[Issue #13](https://github.com/patrickmediodia/workflow-kit/issues/13) · Revision 3 approved by the product owner on 2026-12-15, in advance and within the scope below.

## Scope and research

[The workflow](../../.github/workflows/checks.yml) runs the project's four
checks: formatting, linting, type checking and tests. A
[GitHub rule](../../.github/rulesets/main.json) on `main` blocks merging unless
all four pass. Both are in place from revisions 1 and 2, and the
[research](plan/research.json) compares the alternatives.

Review attempt 2 approved revision 2. Before merge, the product owner asked for
two changes:

- **Wording:** call these the project's checks. The [README](../../README.md#check-a-change) only documents how to run them.
- **README:** say how to update an existing rule, and what the rule does not stop.

The workflow, ruleset file and live rule stay unchanged. If the work needs more
than this, stop and report to the product owner.

## User stories

- **US-001** As a reviewer, I want to see a separate, named result for each check on a pull request so that I can tell what passed or failed without rerunning the checks.
- **US-002** As a contributor, I want CI to run the project's checks in the locked environment so that I can reproduce a CI failure on my machine.
- **US-003** As a maintainer, I want every push to `main` to be checked so that I can find problems that appear only after a merge.
- **US-004** As a maintainer, I want the checks to run with read-only access and pinned tools so that code in a pull request cannot use CI to change the repository.
- **US-005** As a maintainer, I want GitHub to refuse a merge into `main` unless all four checks pass so that nobody can merge a failing change by mistake.

## Acceptance criteria

Revision 3 rewords AC-003 and adds the new README content to AC-008.

- [ ] **AC-001 · US-001** Opening, reopening or pushing to a PR starts four separate checks named `Ruff format`, `Ruff lint`, `mypy` and `pytest`. All four pass on this ticket's PR.
- [ ] **AC-002 · US-001** A defect that only one check detects fails that check by name, and the other three still pass. This is shown for each check.
- [ ] **AC-003 · US-002** Each check runs `uv sync --locked --python 3.14` and then the same command contributors run locally.
- [ ] **AC-004 · US-001, US-002** If `pyproject.toml` no longer matches `uv.lock`, all four checks fail at the sync step and no check command runs.
- [ ] **AC-005 · US-001** A new commit to a PR cancels that PR's run in progress and gets all four results. Other PRs and `main` use different concurrency groups.
- [ ] **AC-006 · US-003** Each push to `main` starts its own run, which a later push does not cancel or replace. The first `main` run is confirmed after merge and is not a condition for merging.
- [ ] **AC-007 · US-004** The workflow has only `contents: read`, no secrets or persisted credentials, and no `pull_request_target` or `workflow_run` trigger. Actions use full commit SHAs with version comments, uv has an exact version and required checksum, and a run log shows a read-only token.
- [ ] **AC-008 · US-001, US-002, US-005** The README says when the four named checks run, that a failed, cancelled, unfinished or missing check blocks merging into `main`, and that a PR can change its own checks. It shows where the rule is kept and how to view, create and update it. It also says that an administrator can turn the rule off or change it, that a commit that already passed can be pushed straight to `main`, and that force pushes are not blocked.
- [ ] **AC-009 · US-005** If any one of the four checks fails, GitHub refuses the merge, including for the owner. It also refuses a direct push of a commit with a failing check.
- [ ] **AC-010 · US-005** GitHub refuses the merge while a required check is unfinished, missing or cancelled. A passing status with the same name from a source other than GitHub Actions does not count.
- [ ] **AC-011 · US-005** When all four checks pass and there is no merge conflict, GitHub allows the merge.
- [ ] **AC-012 · US-005** The active rule on `main` requires exactly the four checks from GitHub Actions, has no bypass and matches `.github/rulesets/main.json`. Anyone who can read the repository can see the required checks.

## Implementation and verification

The [technical plan](plan/technical-plan.json) has the exact README note, file
digests and commands.

TASK-001 to TASK-012 are complete. Their evidence still holds for
AC-002, AC-004, AC-005, AC-006, AC-007, AC-009, AC-010, AC-011
while the workflow digest, ruleset file and live rule are unchanged. Do not
repeat the defect probes, merge probes or rule creation. Repeat
AC-001, AC-003, AC-008, AC-012.

Evidence: [CI](implement/ci-evidence.json), [merge rule](implement/gate-evidence.json),
[attempt 1 synthesis](review/attempt/1/synthesis.json) and
[attempt 2 synthesis](review/attempt/2/synthesis.json). The syntheses correct
the earlier files.

- **TASK-013** Replace the README note with the exact text in the technical plan. (AC-008)
- **TASK-014** Change the wording in the three evidence and handoff files named in this plan. Change no fact or result. (AC-003)
- **TASK-015** Run the project's four checks and `git diff --check`. Compare names and commands across the README, workflow and ruleset file. Confirm both file digests, compare the live rule with its file and self-review. (AC-003, AC-008, AC-012)
- **TASK-016** Push, then update issue #13 and the PR #14 description with the new wording, stories and criteria. Keep the PR in draft. Confirm four passes and read the commands in the run log. (AC-001, AC-003, AC-008)
- **TASK-017** Record the repeated evidence and the handoff in `implement/attempt/3/summary.json`, including the corrections from the attempt 2 synthesis. (AC-001, AC-003, AC-008, AC-012)

### Files that get the new wording

- [Attempt 1 implementation summary](implement/attempt/1/summary.json): the AC-003 result and the check that compares commands.
- [ci-evidence.json](implement/ci-evidence.json): the AC-003 evidence.
- [Attempt 2 implementation summary](implement/attempt/2/summary.json): the AC-003 result.

Reviewer reports, both syntheses and existing `ticket.json` entries stay as
written, because [the workflow](../../docs/workflow.md#review-and-test) requires
originals to be preserved. `review.md` is replaced after attempt 3.

### Order

1. Commit this plan and mark attempt 2 stale.
2. Complete TASK-013 to TASK-017 in order.
3. Freeze the revision with four passing checks and run review attempt 3. Replace `review.md`, update the PR and mark it ready.
4. Merge after separate human approval. Keep skip markers such as `[skip ci]` out of the merge message. GitHub needs passes from the last seven days, so rerun the checks if the merge waits longer.
5. Confirm the first `main` run and the live rule, and record both on issue #13. Report a failure to the product owner.

## Risk and compatibility

Standard profile, low risk. CI runs third-party actions and PR code in a public repository, and the rule can stop all merges. No CLI, package, dependency or ticket format changes. PRs cannot merge into `main` until all four checks pass, including for the owner.

Remaining limits:

- A PR can make its own checks pass by editing the workflow, skipping a job, reporting the same name from another workflow or weakening the tests. Review these changes.
- An edited workflow can cancel another PR's run, which blocks that PR until a rerun.
- Two PRs can pass separately and break `main` together. The `main` run shows this after the merge.
- A commit that has already passed can be pushed straight to `main`, and force pushes back to one are possible.
- An administrator can change the live rule without changing its file.
- The checks run PR code with network access, and pinned tools need manual updates.

Recovery:

- **Outage:** wait and rerun. For an urgent merge, the product owner approves pausing the rule. Record why on the issue, run the checks locally, merge and resume the rule.
- **Renamed check:** once that PR is approved, update the live rule to match its file, then merge. Other open PRs need the new workflow.
- **Rollback:** delete the rule before reverting the files, or if PR #14 is abandoned.

Not verified: the README's update command follows GitHub's documentation but is not run, because the live rule must not change.

## Review

Attempt 3 is the last allowed attempt. Three fresh reviewers and a security
specialist get the same frozen commit, criteria, evidence from all attempts and
these limits. Each reads the live rule, works separately and does not change
GitHub. Security also confirms that the workflow and rule are unchanged and that
the README does not overstate the rule.

A separate worker reconciles the reports. All four approvals are required. If
attempt 3 does not approve, stop and escalate to the product owner with the open
findings and options.

# Check Workflow Kit pull requests in CI

[Issue #13](https://github.com/patrickmediodia/workflow-kit/issues/13) · Revision 2 approved by the product owner on 2026-12-15.

## Scope and research

[The workflow](../../.github/workflows/checks.yml) from revision 1 runs the four
[README checks](../../README.md#check-a-change), but GitHub still allows a merge
when one fails. At the merge gate on 2026-12-14 the product owner required:
“A failing check must block merging.” The method below is approved.

Add a GitHub ruleset that requires the four checks on `main`. The
[research](plan/research.json) compares the alternatives.

- Accept results only from GitHub Actions.
- Let no one bypass the rule, including the owner. An administrator can still turn it off.
- Do not require PRs to be up to date with `main`, since updating changes an already reviewed commit.
- Add no other merge rules.
- Commit the settings as `.github/rulesets/main.json` so they can be reviewed and recreated.

## User stories

- **US-001** As a reviewer, I want to see a separate, named result for each check on a pull request so that I can tell what passed or failed without rerunning the checks.
- **US-002** As a contributor, I want CI to run the README commands in the locked environment so that I can reproduce a CI failure on my machine.
- **US-003** As a maintainer, I want every push to `main` to be checked so that I can find problems that appear only after a merge.
- **US-004** As a maintainer, I want the checks to run with read-only access and pinned tools so that code in a pull request cannot use CI to change the repository.
- **US-005** As a maintainer, I want GitHub to refuse a merge into `main` unless all four checks pass so that nobody can merge a failing change by mistake.

## Acceptance criteria

AC-008 changes in revision 2. AC-009 to AC-012 are new.

- [ ] **AC-001 · US-001** Opening, reopening or pushing to a PR starts four separate checks named `Ruff format`, `Ruff lint`, `mypy` and `pytest`. All four pass on this ticket's PR.
- [ ] **AC-002 · US-001** A defect that only one check detects fails that check by name, and the other three still pass. This is shown for each check.
- [ ] **AC-003 · US-002** Each check runs `uv sync --locked --python 3.14` and then its README command, unchanged.
- [ ] **AC-004 · US-001, US-002** If `pyproject.toml` no longer matches `uv.lock`, all four checks fail at the sync step and no check command runs.
- [ ] **AC-005 · US-001** A new commit to a PR cancels that PR's run in progress and gets all four results. Other PRs and `main` use different concurrency groups.
- [ ] **AC-006 · US-003** Each push to `main` starts its own run, which a later push does not cancel or replace. The first `main` run is confirmed after merge and is not a condition for merging.
- [ ] **AC-007 · US-004** The workflow has only `contents: read`, no secrets or persisted credentials, and no `pull_request_target` or `workflow_run` trigger. Actions use full commit SHAs with version comments, uv has an exact version and required checksum, and a run log shows a read-only token.
- [ ] **AC-008 · US-001, US-002, US-005** The README says when the four named checks run, that a failed, cancelled, unfinished or missing check blocks merging into `main`, and that a PR can change its own checks. It shows where the rule is kept and how to view and apply it.
- [ ] **AC-009 · US-005** If any one of the four checks fails, GitHub refuses the merge, including for the owner. It also refuses a direct push of a commit with a failing check.
- [ ] **AC-010 · US-005** GitHub refuses the merge while a required check is unfinished, missing or cancelled. A passing status with the same name from a source other than GitHub Actions does not count.
- [ ] **AC-011 · US-005** When all four checks pass and there is no merge conflict, GitHub allows the merge.
- [ ] **AC-012 · US-005** The active rule on `main` requires exactly the four checks from GitHub Actions, has no bypass and matches `.github/rulesets/main.json`. Anyone who can read the repository can see the required checks.

## Implementation and verification

The [technical plan](plan/technical-plan.json) has the exact ruleset, README note,
commands and probe steps. The workflow stays unchanged because its job names
already match and it runs on every PR.

TASK-001 to TASK-006 are complete. Their [evidence](implement/ci-evidence.json),
with the corrections in the [synthesis](review/attempt-1/synthesis.json), still
holds for AC-002, AC-004, AC-005, AC-006, AC-007. Repeat AC-001, AC-003, AC-008.

- **TASK-007** Add the ruleset file and replace the README note. Leave the workflow and check commands unchanged. (AC-008, AC-012)
- **TASK-008** Run the README checks and `git diff --check`, compare names and commands across the three files, confirm the workflow digest and self-review. (AC-003, AC-008, AC-012)
- **TASK-009** Push, return PR #14 to draft and update its description. Confirm four passes. (AC-001, AC-008)
- **TASK-010** Run the merge probes, then remove the temporary rule and branches. **Changes repository settings.** (AC-009, AC-010, AC-011)
- **TASK-011** If every probe gives the expected result, create the rule on `main` from the file and compare them. **Changes repository settings.** (AC-012)
- **TASK-012** Record evidence in `implement/gate-evidence.json` and the handoff in `implement/attempt-2.json`. (AC-001, AC-003, AC-008, AC-009, AC-010, AC-011, AC-012)

### Merge probes

On a temporary base branch with a copy of the rule, try real merges as the
owner. GitHub must refuse each of the four failing checks, missing checks,
passing results from another source, a cancelled check, unfinished checks and a
direct push of a failing commit. It must then merge once all four pass.

No defect PR targets `main`. The evidence there is that the live rule matches
the one tested. A fork PR awaiting approval is not tried, but it also has no
results. If any probe differs, stop, clean up, do not add the rule to `main` and
report to the product owner.

### Order

1. Approve revision 2 and, explicitly, the settings changes in TASK-010 and TASK-011. Then mark attempt 1 stale, update issue #13 and commit the plan.
2. Complete TASK-007 to TASK-012 in order. The rule can be active before PR #14 merges because that PR already reports all four checks.
3. Freeze the revision with four passing checks and run review attempt 2. Replace `review.md`, update the PR and mark it ready.
4. Merge after separate human approval. Keep skip markers such as `[skip ci]` out of the merge message.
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

Not yet verified: GitHub has not accepted the ruleset file. Its documentation
does not state what happens with a cancelled check or a same-name result from
another source. G6 and G7 test these.

## Review

Attempt 1 covers revision 1, and its files stay unchanged. For attempt 2, three
fresh reviewers and a security specialist get the same frozen commit, criteria,
evidence from both attempts and these limits. Each reads the live rule, works
separately and does not change GitHub. Security also rechecks the workflow and
confirms that the rule matches its file, applies to the owner, accepts only
GitHub Actions and left no temporary rule behind.

A separate worker reconciles the reports. All four approvals are required. After
a third failed attempt, escalate to the product owner.

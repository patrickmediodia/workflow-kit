# Check Workflow Kit pull requests in CI

[Issue #13](https://github.com/patrickmediodia/workflow-kit/issues/13) · Revision 1 approved by the product owner on 2026-12-14.

## Scope and research

Contributors run the [README checks](../../README.md#check-a-change) by hand, so
a pull request does not show whether they pass. Add one GitHub Actions workflow
that runs them on pull requests and pushes to `main`, as four separate checks.
The [roadmap](../../docs/roadmap.md) places this before M3 and asks only for
pull requests. The product owner approved the push trigger as an addition.

The product owner approved the [research direction](plan/research.json) on
2026-12-14. Required checks on `main`, a separate diagram check, `actions.lock`,
model calls, ticket automation and CI templates for other projects are out of
scope.

## User stories

- **US-001** As a reviewer, I want to see a separate, named result for each check on a pull request so that I can tell what passed or failed without rerunning the checks.
- **US-002** As a contributor, I want CI to run the README commands in the locked environment so that I can reproduce a CI failure on my machine.
- **US-003** As a maintainer, I want every push to `main` to be checked so that I can find problems that appear only after a merge.
- **US-004** As a maintainer, I want the checks to run with read-only access and pinned tools so that code in a pull request cannot use CI to change the repository.

## Acceptance criteria

- [ ] **AC-001 · US-001** Opening or reopening a pull request, or pushing a commit to it, starts four checks named `Ruff format`, `Ruff lint`, `mypy` and `pytest`. Each shows its own result on the PR. All four pass on this ticket's PR.
- [ ] **AC-002 · US-001** Given a PR with a defect that only one check detects, that check fails by name on the PR and the other three still run and pass. This is shown once for each of the four checks.
- [ ] **AC-003 · US-002** Each check runs `uv sync --locked --python 3.14` and then its command from the README, unchanged.
- [ ] **AC-004 · US-001, US-002** Given a `pyproject.toml` that no longer matches `uv.lock`, all four checks fail at the sync step. No check command runs against an unlocked environment.
- [ ] **AC-005 · US-001** Given a PR run in progress, a new commit to the same PR cancels that run and the new commit gets all four results. Runs for other PRs and for `main` are in different concurrency groups.
- [ ] **AC-006 · US-003** Each push to `main` starts its own run of the four checks. A later push does not cancel it or replace it while it is pending. Before merge, this is shown with two quick pushes to the temporary branch. The first run on `main` is confirmed after merge as a follow-up, not a condition for merging.
- [ ] **AC-007 · US-004** The workflow file shows `contents: read` as the only permission, no secrets, no persisted checkout credentials and no `pull_request_target` or `workflow_run` trigger. Both actions are pinned to full commit SHAs with version comments. The uv version is exact and its checksum is required. A run log shows a token limited to reading contents and metadata.
- [ ] **AC-008 · US-001, US-002** The README says when CI runs the checks, names all four, and states that a failure does not block merging and that a PR can change its own checks.

## What the checks do not protect against

- A failing check does not block merging. The person merging must look at the results.
- A PR can edit the workflow and make its own checks pass without testing anything. Review every change under `.github/`.
- A PR can also weaken the tests or the Ruff and mypy settings. Passing checks do not replace review.
- No result is not a pass. Checks do not start when a PR has a merge conflict or its latest commit message contains a marker such as `[skip ci]`. Runs from first-time contributors' forks wait for approval.
- The checks run PR code on a temporary runner with network access. Read-only access protects the repository, but does not stop that code from using the runner or network.
- Pins do not update themselves. Someone must update the actions and uv, including for security fixes.

## Technical plan

Add one GitHub Actions workflow and a short README note. Application code, dependencies and repository settings stay unchanged.

`.github/workflows/checks.yml`:

```yaml
name: Checks

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

# A new commit to a PR replaces that PR's earlier run. Each push to main
# gets its own group, so its run is never cancelled or replaced.
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}
  cancel-in-progress: true

jobs:
  check:
    name: ${{ matrix.name }}
    runs-on: ubuntu-26.04
    timeout-minutes: 10
    strategy:
      fail-fast: false
      matrix:
        include:
          - name: Ruff format
            command: uv run --locked ruff format --check .
          - name: Ruff lint
            command: uv run --locked ruff check .
          - name: mypy
            command: uv run --locked mypy src tests
          - name: pytest
            command: uv run --locked pytest
    steps:
      - name: Check out the repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Install uv
        uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: "0.13.12"
          require-checksums: true
          enable-cache: false
      - name: Install the locked environment
        run: uv sync --locked --python 3.14
      - name: Run the check
        run: ${{ matrix.command }}
```

- Use uv 0.13.12, the newest version with a checksum built into the pinned setup-uv release. uv 0.13.15 is newer but would need a checksum maintained by hand. `require-checksums` makes the install fail if the download does not match.
- Group PR runs by PR number, because branch names can repeat across forks. Group every other run by its unique run ID. A shared `main` group would not be enough, since GitHub replaces a pending run in the same group by default.
- Set a 10-minute job timeout. GitHub's default is six hours.
- Use no path filters, so every PR gets all four results.

The pinned uv archive is `uv-x86_64-unknown-linux-gnu.tar.gz` with SHA-256
`0bc2e0afabc7791518b20545e54bc5dec8c401b4063ce4b5060133a73210f8ee`.

### Tasks

- **TASK-001** Add `.github/workflows/checks.yml` as shown in this plan. Re-check both SHAs against their release tags first. (AC-001, AC-002, AC-003, AC-004, AC-005, AC-006, AC-007)
- **TASK-002** Add a short note under “Check a change” in the README covering when CI runs, the four names, that failures do not block merging, and that a PR can change its own checks. Leave the commands as they are. (AC-008)
- **TASK-003** Run the README commands locally, check the workflow with actionlint 1.7.12 as a one-off, compare its commands with the README, run `git diff --check` and self-review. Do not add actionlint to the project. (AC-003, AC-007, AC-008)
- **TASK-004** A publication worker pushes the branch and opens the draft PR. Confirm the four names and passes, then read one job log for the token permissions, uv version and commands. (AC-001, AC-003, AC-007)
- **TASK-005** A publication worker runs the temporary defect PR as described below, closes it unmerged and deletes its branch. (AC-002, AC-004, AC-005, AC-006)
- **TASK-006** Record run URLs, commit SHAs, check results and the workflow file digest in `implement/ci-evidence.json`. Record changes, deviations and gaps in `implement/implementation-summary.json`. (AC-001, AC-002, AC-003, AC-004, AC-005, AC-006, AC-007, AC-008)

### Verification

| Criterion | Method |
| --- | --- |
| AC-001 | List the checks on the PR's current commit with `gh pr checks`. |
| AC-002 | Probes P1 to P4. |
| AC-003 | Compare the workflow with the README and confirm the commands in a run log. |
| AC-004 | Probe P5. Confirm from the log that the check step was skipped. |
| AC-005 | Probe P6 for cancellation. Inspect the group expression for separation between PRs and `main`. |
| AC-006 | Probe P6 for push runs, and inspect the trigger and group expression. After merge, confirm the first `main` run. |
| AC-007 | Inspect the workflow, resolve both tags with `gh api`, and read the token permissions in a run log. The security specialist repeats this. |
| AC-008 | Read the rendered README and compare it with the workflow and PR results. |

### Temporary defect PR

1. Branch from the implementation commit and open a draft PR to `main` after the checks pass on the main PR. State in the description that it will be closed unmerged.
2. Push P1 to P5 one at a time. Wait for each run to finish, or the next push will cancel it. Then run P6. Its temporary trigger tests the push behaviour without making extra pushes to `main`.
3. Record each commit, run URL, check result and failed step. For P6, read each run separately with `gh run view`, since PR and push results appear on the same commit. Save the results as text because GitHub does not keep logs forever.
4. Close the PR unmerged, delete the branch, and confirm that the PR shows as closed and `main` is unchanged.

The branch is `013-ci-probe`. Exact probe file contents are in the
[technical plan](plan/technical-plan.json).

| Probe | Target | Change | Expected result |
| --- | --- | --- | --- |
| P1 | Ruff format | Add `tests/test_ci_probe.py`. | Ruff format fails. The other three pass. |
| P2 | Ruff lint | Replace the probe file. | Ruff lint fails. The other three pass. |
| P3 | mypy | Replace the probe file. | mypy fails. The other three pass. |
| P4 | pytest | Replace the probe file. | pytest fails. The other three pass. |
| P5 | outdated lockfile | Delete the probe file. Change `typer>=0.20` to `typer>=0.21` in `pyproject.toml` without updating `uv.lock`. | All four fail at the sync step and skip the check command. |
| P6 | superseded run | Restore `pyproject.toml`. On this branch only, add `013-ci-probe` to the push trigger and push. As soon as both runs start, push an empty commit. | The first PR run is cancelled and the second reports four passes. Both push runs finish with four passes. |

If a result differs from the table, keep the task incomplete, fix the workflow on the implementation branch and repeat the affected probes. If the workflow file changes later, earlier probe evidence is stale and the affected probes must run again.

### Publication order

1. After plan approval, confirm that the next GitHub number is still 13. Create the issue, record its URL and commit the plan. If the number differs, rename the ticket directory first.
2. Complete TASK-001 to TASK-003 and commit.
3. Push the branch and open a draft PR to `main` with `Closes #13` (TASK-004).
4. Run and close the defect PR (TASK-005).
5. Commit the evidence and handoff (TASK-006), then freeze the revision. The four checks must pass on that commit. Reviewers read those results on the PR, since a commit cannot record its own run.
6. Run the council and security review, then synthesis. Prepare `review.md`, update the PR with checks, gaps and dissent, and mark it ready.
7. Merge through the PR after separate human approval. Keep skip markers out of commit messages and the PR title and description, because they can end up in the merge commit and stop the `main` run.
8. Confirm the four results on the resulting `main` run and record the run URL in a comment on the issue. If it fails, report it to the product owner and fix it through a new PR.

## Risk and compatibility

Standard profile, low risk. CI runs third-party actions and code from pull requests, including forks, in a public repository. No CLI, package, dependency or ticket format changes. Pull requests gain four visible checks. Merge rules stay unchanged. Removing the workflow file stops the checks. If they are later made required, remove that setting first or PRs will wait for checks that never run.

| Risk | Mitigation |
| --- | --- |
| PR code gains write access or secrets. | Use `pull_request`, `contents: read`, no secrets and no persisted credentials. |
| A third-party action or uv download is replaced. | Pin actions by commit SHA and require the uv checksum. |
| A check passes without testing anything, or one failure hides another. | Turn off matrix fail-fast and prove each failure separately on the defect PR. |
| People trust a pass too much or merge despite a failure. | State the limits in the README and review brief. Decide on required checks separately. |
| The defect PR is merged by mistake. | Keep it a draft with a “do not merge” title, then close it and delete the branch. |
| A GitHub, PyPI or runner outage fails the checks. | Rerun the failed jobs. Failures do not block merging. |

Not yet verified:

- The workflow has not run on GitHub or been checked with a workflow linter. TASK-003 to TASK-005 cover this.
- Python 3.14 setup and run time on the `ubuntu-26.04` runner are unconfirmed. uv chooses the 3.14 patch version, so it can differ from a contributor's.

## Review

Give all three reviewers and the security specialist the same frozen commit, plan revision, criteria, handoff, evidence file, PR links and limits. Reviewers check every criterion, open the linked runs themselves and report pass, fail or unverified with evidence. They work separately and make no GitHub changes.

The security specialist examines:

- Triggers: fork code never runs with a write token or secrets, and `pull_request_target` and `workflow_run` are absent.
- Token: permissions in the file match those in a run log, and checkout leaves no credentials for later steps.
- Supply chain: both SHAs belong to the named releases in the official repositories, and the uv checksum matches the published one and is enforced.
- Injection: no PR title, branch name or other contributor-controlled text reaches a shell command. The matrix commands are fixed text in the workflow file.
- Isolation: caching is off and nothing passes from a PR run to a `main` run.
- Concurrency: a normal PR cannot cancel another PR's run or a `main` run.
- Limits: the README and review brief state that a PR can change its own checks and that failures do not block merging.

A separate worker reconciles the reports. Three council approvals and the security approval are required. After three failed attempts, escalate to the product owner.

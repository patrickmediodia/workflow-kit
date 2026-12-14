# Review of 013 — Run the Workflow Kit checks in CI

**Decision requested** — Decide whether to merge the CI checks for [issue #13](https://github.com/patrickmediodia/workflow-kit/issues/13) through [PR #14](https://github.com/patrickmediodia/workflow-kit/pull/14), reviewed at `db9ca7a5435302d6afad8cd5aa132d7a40fd7aa4` against approved plan revision 1 and base `855a28258e19eb4d56a9d9042464ad31caf87c0a`.

## What needs your attention

- **Blocker** — Publication is not part of the reviewed revision and must be complete before you approve. The publication worker must push the commits made after `db9ca7a`, replace the wrong triggers in the PR #14 description (finding S-07), and show four passing checks on the final PR commit. Confirm each in [PR #14](https://github.com/patrickmediodia/workflow-kit/pull/14). The reviews cover `db9ca7a` only; later commits that change the workflow or README make them stale. [Synthesis](review/attempt-1/synthesis.json)
- **Decision** — A PR that edits the workflow can cancel runs outside that PR (finding S-02). Concurrency groups apply across the repository, so an edited workflow could name the group of a running `main` run or of another PR's run and cancel it. The run ID is public. The committed workflow cannot do this. It gives no write access, and a cancelled run does not show as a pass and can be rerun. This was confirmed from GitHub documentation and not tried. The [README](../../README.md#check-a-change) and the [plan](plan.md) limits mention only a PR's own checks, so this wider effect is not stated there. Question for you: accept it as a limit of CI that PR code can edit? Merging accepts it. The product owner decides on any later README change or stricter approval for outside contributors; any change is a later ticket. [Security report](review/attempt-1/security.json)
- **Risk** — A failing check does not block merging. `main` has no branch protection or rulesets, so you must look at the results before merging. [AC-008](#acceptance-criteria)
- **Risk** — No result is not a pass. Checks do not start when a PR has a merge conflict or when its latest commit message carries a skip marker. Runs from first-time contributors' forks wait for approval. The README does not say this; the product owner decides on any later change (S-08). [Plan limits](plan.md)
- **Risk** — The evidence for AC-005 is thin. One PR run was cancelled at run level by a newer commit and the new commit got four passing checks. No check was seen interrupted, because every step had finished before the new run was created, and two PRs were not run at the same time. The separation between PRs and other runs rests on the group expression in [the workflow](../../.github/workflows/checks.yml). [Synthesis](review/attempt-1/synthesis.json)
- **Risk** — Some paths were confirmed from source or documentation, not exercised: a missing or mismatched uv checksum, reopening a PR, and a real fork PR. The first run on `main` has not happened yet. [Synthesis gaps](review/attempt-1/synthesis.json)
- **Awareness** — The handoff files record AC-005 as a gap, AC-006 as partial, the wrong base commit and the wrong timing for the cancelled run. They stay unchanged because editing them would make the reviews stale. The synthesis holds the corrections and takes precedence, and this brief follows it. [Implementation summary](implement/implementation-summary.json)
- **Awareness** — After merge, a publication worker must confirm the first run on `main`, record its URL in a comment on issue #13 and report any failure to the product owner. Keep skip markers out of the merge commit message, the PR title and the PR description. [Plan](plan.md)

**Review outcome** — All three council reviewers and the security specialist approved at attempt 1, with no blocking findings. No reviewer dissented on a verdict or criterion. They differed over AC-005: the handoff called it a gap, council B disagreed with that label, council C called it met, and security called the missing midway interruption an evidence gap with no effect on its verdict. The synthesis resolved this as a pass with the limits above. Human merge approval is a separate, pending gate.

**Recommended action** — Wait for publication to finish the items in the first bullet. Then decide on the S-02 question and whether to merge. This is a recommendation, not approval.

## Overview

A new GitHub Actions workflow, [`checks.yml`](../../.github/workflows/checks.yml), runs the four README checks on every pull request and every push to `main`, as `Ruff format`, `Ruff lint`, `mypy` and `pytest`. Each runs in its own job, so a reviewer sees a named result for each. Each job first runs `uv sync --locked --python 3.14`, then its README command. The workflow has read-only access and pinned tools. A short README paragraph describes this. Making checks required, adding checks, and updating pins automatically stay out of scope.

## User stories

- **US-001** As a reviewer, I want to see a separate, named result for each check on a pull request so that I can tell what passed or failed without rerunning the checks.
- **US-002** As a contributor, I want CI to run the README commands in the locked environment so that I can reproduce a CI failure on my machine.
- **US-003** As a maintainer, I want every push to `main` to be checked so that I can find problems that appear only after a merge.
- **US-004** As a maintainer, I want the checks to run with read-only access and pinned tools so that code in a pull request cannot use CI to change the repository.

## How the components interact

A pull request event or a push to `main` starts the workflow. The concurrency group separates PR runs by PR number and gives every other run its own run ID. Four matrix jobs each check out the code without keeping credentials, install a pinned uv with a required checksum, sync the locked environment and run one README command.

```mermaid
flowchart LR
    Event[PR event or push to main] -->|Trigger| Workflow[checks.yml]
    Workflow -->|Group by PR number or run ID| Concurrency[Concurrency group]
    Workflow -->|Four matrix jobs| Job[Check job]
    Job -->|Pinned checkout, read-only token| Repo[Repository files]
    Job -->|Pinned uv, checksum required| Uv["uv sync --locked"]
    Uv -->|Locked environment| Cmd[README command]
    Cmd -->|Pass or fail| Result[Named check on the PR or commit]
    README[README] -.->|Describes behaviour| Workflow
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| Workflow trigger | `pull_request` to any base branch, and pushes to `main` | One run of four named jobs | No run starts for a PR with a merge conflict or a skip marker in its latest commit message. First-time fork contributors wait for approval. |
| Concurrency group | PR number, or run ID for other runs | A new commit to a PR cancels that PR's earlier run. Other runs are never replaced. | An edited workflow in a PR can name another group and cancel that run (S-02). |
| uv install | uv `0.13.12` with `require-checksums: true` | The pinned uv tool | A missing or mismatched checksum should stop the job. Confirmed from source only. |
| Environment sync | `uv sync --locked --python 3.14` | The locked environment | A `pyproject.toml` that no longer matches `uv.lock` fails the job at this step, and the check command does not run. |
| Check command | One README command | A pass or fail for that named job | A failure shows only on that job. The other three still run (`fail-fast: false`). A job stops after 10 minutes. |

## Typical interaction

```mermaid
sequenceDiagram
    participant D as Developer
    participant G as GitHub
    participant J as Check job
    participant P as PR page
    D->>G: Push a commit to the PR
    G->>G: Cancel the earlier run for this PR
    G->>J: Start four jobs with a read-only token
    J->>J: Check out, install pinned uv, sync locked environment
    J->>J: Run the README command
    J-->>G: Pass or fail for this check
    G-->>P: Show four named results
    P-->>D: Read results before merging
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC-001 | Opening or reopening a PR, or pushing to it, starts four named checks. All four pass on this ticket's PR. | Pass | Run 49324015253 on the reviewed revision shows the four checks passing, as do runs for earlier pushes ([CI evidence](implement/ci-evidence.json), [synthesis](review/attempt-1/synthesis.json)). Gap: reopening was not run. GitHub documents it as a default `pull_request` activity type. |
| AC-002 | A defect only one check detects fails that check by name and the other three still pass, shown for each of the four. | Pass | Runs 49320982772, 49321236812, 49321514572 and 49321702534 each failed only the targeted check, at the check step ([CI evidence](implement/ci-evidence.json)). |
| AC-003 | Each check runs the locked sync and then its unchanged README command. | Pass | The reviewed run log shows the sync and each README command. The workflow equals the YAML in the [plan](plan.md). |
| AC-004 | A `pyproject.toml` that no longer matches `uv.lock` fails all four checks at the sync step, and no check command runs. | Pass | Run 49321910646 failed all four jobs at the sync step and skipped the check step in each ([CI evidence](implement/ci-evidence.json)). |
| AC-005 | A new commit cancels the PR's run in progress and gets four results. PRs and `main` are in different concurrency groups. | Pass, thin evidence | Run 49322177786 had not concluded when run 49322232173 was created for the next commit. It ended cancelled and the new run passed all four. Gap: no check was interrupted, no log line names the cause, and two PRs were not run together. Separation rests on the group expression. The handoff's "gap" label is superseded ([synthesis S-01](review/attempt-1/synthesis.json)). |
| AC-006 | Each push to `main` starts its own run that a later push cannot cancel or replace. The first `main` run is a post-merge follow-up. | Pass for pre-merge scope | Push runs 49322171898 and 49322217400 overlapped on the temporary branch and both passed all four. Gap: the first `main` run has not happened, and replacement of a pending run was ruled out from the group expression only. |
| AC-007 | Read-only permission, no secrets, no persisted credentials, no `pull_request_target` or `workflow_run`, pinned SHAs, exact uv version with checksum required, and a read-only token in a run log. | Pass | Both SHAs match their release tags. The run log shows `Contents: read` and `Metadata: read`, uv `0.13.12` and `require-checksums: true` ([security report](review/attempt-1/security.json)). Gap: a checksum failure was confirmed from the pinned source and not run. |
| AC-008 | The README says when checks run, names all four, and says a failure does not block merging and a PR can change its own checks. | Pass | [README paragraph](../../README.md#check-a-change) matches the workflow. `main` has no branch protection or rulesets. The paragraph does not cover the wider effect in S-02 or the cases where no checks run. |

## Risks and recommendation

The four reviewers confirmed the workflow against the plan. The synthesis re-read the PR #14 and probe runs, matched report digests and ran the README sync and four checks locally: lint and mypy clean and 115 tests passed. It did not repeat the uv archive download or the source reading of the two actions. Reviewers could not verify their own effort level; the main session verified it from the host log and recorded it in the [ticket history](ticket.json).

Remaining items, none blocking: the S-02 decision above, thin AC-005 evidence, paths confirmed from source only, and the post-merge `main` run. Optional hardening and manual pin updates are left to the product owner for later ([S-09, S-10](review/attempt-1/synthesis.json)).

Recommendation: do not approve until publication has pushed the final commits, corrected the PR #14 description and shown four passing checks on the final commit, as recorded in the PR. Then merge if you accept the S-02 limit. The human merge decision remains with you.

[Approved plan](plan.md) · [Implementation summary](implement/implementation-summary.json) · [CI evidence](implement/ci-evidence.json) · [Synthesis](review/attempt-1/synthesis.json) · [Council A](review/attempt-1/council-a.json) · [Council B](review/attempt-1/council-b.json) · [Council C](review/attempt-1/council-c.json) · [Security](review/attempt-1/security.json)

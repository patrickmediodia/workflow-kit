# Review of 013 — Run the Workflow Kit checks in CI

**Decision requested** — Decide whether to merge the CI checks and the `main` merge rule for [issue #13](https://github.com/patrickmediodia/workflow-kit/issues/13) through [PR #14](https://github.com/patrickmediodia/workflow-kit/pull/14), reviewed at `d4c7d397cdab9173294b5cdf91533ea78120e588` against approved plan revision 3 and base `855a28258e19eb4d56a9d9042464ad31caf87c0a`.

## What needs your attention

- **Decision** — Confirm plan revision 3. The product owner approved it in advance, before the rendered plan existed ([S-04](review/attempt/3/synthesis.json)). Merging also accepts the rule's remaining limits: a PR can change its own checks, a skipped job counts as a pass, and an administrator can turn the rule off. [Plan](plan.md)
- **Blocker** — The commits made after the reviewed revision must be pushed, and PR #14 must show four passing checks on its latest commit. The publication worker owns this. Confirm it on [PR #14](https://github.com/patrickmediodia/workflow-kit/pull/14).
- **Awareness** — After merge, confirm the first `main` run and the live rule, and record both on issue #13. [Synthesis](review/attempt/3/synthesis.json)

**Review outcome** — Attempt 3 was approved by all three council reviewers and the security specialist, with no dissent. Attempts 1 and 2 covered earlier revisions. Human merge approval is a separate, pending gate.

**Recommended action** — Wait for the publication item, then decide. This is a recommendation, not approval.

## Overview

A [workflow](../../.github/workflows/checks.yml) runs the project's checks (formatting, linting, type checking, tests) as four named jobs on every PR and every push to `main`. A [rule on `main`](../../.github/rulesets/main.json) refuses a merge unless all four pass. The [README](../../README.md#check-a-change) explains both, and how to update the rule. Automatic pin updates and further checks are out of scope.

## User stories

- **US-001** As a reviewer, I want a separate, named result for each check on a PR.
- **US-002** As a contributor, I want CI to run the project's checks in the locked environment so that I can reproduce a failure locally.
- **US-003** As a maintainer, I want every push to `main` checked.
- **US-004** As a maintainer, I want read-only access and pinned tools so that PR code cannot use CI to change the repository.
- **US-005** As a maintainer, I want GitHub to refuse a merge into `main` unless all four checks pass.

## How the components interact

```mermaid
flowchart LR
    T["PR opened or updated, or push to main"] -->|Starts| W[checks.yml]
    W --> C1[Ruff format]
    W --> C2[Ruff lint]
    W --> C3[mypy]
    W --> C4[pytest]
    C1 -->|Result| R[Rule on main]
    C2 -->|Result| R
    C3 -->|Result| R
    C4 -->|Result| R
    R -->|Allows or refuses| M[Merge into main]
    H[Human approval] -.->|Separate gate, not checked by GitHub| M
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| Workflow | PR event or push to `main` | Four named results | A lockfile mismatch fails all four at the sync step. |
| Rule on `main` | The four results from GitHub Actions | Merge allowed or refused | A failed, cancelled, unfinished or missing check refuses the merge. Same-named statuses from other sources do not count. |

## Typical interaction

```mermaid
sequenceDiagram
    participant A as Author
    participant G as GitHub
    participant H as Approver
    A->>G: Open PR
    G-->>A: Four checks run, one fails
    A->>G: Try to merge
    G-->>A: Refused by the rule
    A->>G: Push a fix
    G-->>A: Four checks pass
    H->>A: Approve the merge (a separate gate the rule does not check)
    A->>G: Merge
    G-->>A: Allowed by the rule
```

## Acceptance criteria

All twelve pass. Evidence is the [attempt 3 synthesis](review/attempt/3/synthesis.json) plus the file named.

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | Four named checks start on a PR and pass on this one | Pass | [Run 49342934293](review/attempt/3/synthesis.json) |
| AC-002 | A defect fails only its own check | Pass | [CI probes P1 to P4](implement/ci-evidence.json) |
| AC-003 | Each check syncs the locked environment, then runs the contributor command | Pass | [CI run logs](implement/ci-evidence.json) |
| AC-004 | A lockfile mismatch fails all four at sync | Pass | [Probe P5](implement/ci-evidence.json) |
| AC-005 | A new commit cancels that PR's run; other runs use other groups | Pass | [Probe P6](implement/ci-evidence.json) |
| AC-006 | Each push to `main` gets its own run | Pass | [CI evidence](implement/ci-evidence.json) |
| AC-007 | Read-only token, no secrets, pinned actions and uv | Pass | [CI evidence](implement/ci-evidence.json) |
| AC-008 | The README states when checks run, what blocks, how to view, create and update the rule, and its limits | Pass | [README](../../README.md#check-a-change) |
| AC-009 | A failing check refuses the merge and a direct push, including for the owner | Pass | [Merge probes G1 to G4](implement/gate-evidence.json) |
| AC-010 | An unfinished, missing or cancelled check, or a same-named status from elsewhere, refuses the merge | Pass | [Probes G5 and G6](implement/gate-evidence.json) |
| AC-011 | Four passes and no conflict allow the merge | Pass | [Gate evidence](implement/gate-evidence.json) |
| AC-012 | The live rule requires exactly the four checks, has no bypass and equals its file | Pass | [Synthesis](review/attempt/3/synthesis.json) |

## Risks and recommendation

Documented but not tested:

- A push of an already-passed commit, and a force push. GitHub's documentation supports the README's wording. One exception is documented: a local merge of an up-to-date, passing PR can be pushed without checks on the merge commit ([S-01](review/attempt/3/synthesis.json)).
- The README's update command was not run, so the live rule stayed unchanged.

Not tried:

- Merge tests used a throwaway branch, not `main`.
- No job was seen interrupted.
- Reopening a PR, a fork PR and a uv checksum failure were not tried.

Other limits:

- A PR with a merge conflict gets no run. It cannot merge.
- Checks must have passed within seven days. Rerun them if the merge waits longer.

Deferred hardening, such as blocking force pushes and requiring pinned actions, is for a later ticket ([S-06](review/attempt/3/synthesis.json)). The synthesis corrects two earlier records, which stay as written: the implementation summary describes the revision 1 README, and the implementation handoff cites an earlier run.

[Approved plan](plan.md) · [Implementation handoff](implement/attempt/3/summary.json) · [Synthesis](review/attempt/3/synthesis.json) · [Reviewer A](review/attempt/3/council-a.json) · [Reviewer B](review/attempt/3/council-b.json) · [Reviewer C](review/attempt/3/council-c.json) · [Security](review/attempt/3/security.json)

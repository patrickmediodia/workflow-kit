# Review of #35 Enforce Python lint and coding standards in CI

**Decision requested** — Decide whether to merge [PR #36](https://github.com/patrickmediodia/workflow-kit/pull/36) with the implementation reviewed at `b8c1c81fcafc11cefa6d2f406b3717e97bc9c66d` once the published head has current passing checks.

## What needs your attention

- **Blocker** — All four hosted checks passed on the frozen implementation. Publishing this evidence advances the PR head. Before merge, the publication worker must confirm the append only adds review records, verify the four current hosted checks and both commands in the lint job, and record the result in the PR. [Frozen run](https://github.com/patrickmediodia/workflow-kit/actions/runs/49949108094) · [Evidence handoff](review/attempt/2/synthesis.json)
- **Risk** — Stable Ruff recognizes the external `PLR1702` code and cannot flag a stale nesting annotation. The reviewer checked all five existing nesting exceptions against the dedicated pass and confirmed that stable Ruff still rejects a stale ordinary annotation. [Independent review](review/attempt/2/independent-review.md)
- **Awareness** — Attempt 1 reproduced broader lint preview behavior and assessed it as Elevated. For revision 2, the owner directed narrowing, merging #36 and #33, and then sweeping #34. The review and fresh classification of the narrowed implementation support Standard. [Attempt 1 decision](review/attempt/1/routing-decision.md) · [Owner direction and plan approval](plan-approval.md) · [Final classification](review/attempt/2/final-classification.json)

**Review outcome** — The independent reviewer approved the frozen implementation with no findings. AC1–AC5 passed on the reviewed revision, including hosted execution for AC1. There was no dissent. [Evidence handoff](review/attempt/2/synthesis.json)

**Recommended action** — Merge after verifying the published head and recording the owner's merge decision for the reviewed change.

## Overview

The existing Ruff lint job runs ordinary stable checks and a dedicated nesting check. It stops at the first failing command. Contributors run the same locked commands locally and can follow the repository's standards and handoff guidance. Line-specific exceptions identify cleanup work for #34 or explain the required Git subprocess behavior.

## User stories

- **US1** As a Workflow Kit maintainer, I want the existing CI lint check to enforce shared Python rules so that contributions are checked consistently.
- **US2** As a contributor, I want coding standards and handoff expectations in the repository so that I can make and verify changes consistently.
- **US3** As a reviewer, I want the rollout to preserve existing behaviour and track temporary exceptions explicitly so that I can review the change independently of future refactors.

## How the components interact

```mermaid
flowchart LR
    Checks["CI lint job or local shell"] -->|"Locked uv command"| Stable["Stable Ruff pass"]
    Config["pyproject.toml and Python files"] -->|"Rule selection, limits and annotations"| Stable
    Stable -->|"Exit 0"| Nesting["PLR1702 preview pass"]
    Config -->|"Nesting limit, Python files and annotations"| Nesting
    Stable -->|"Diagnostics and nonzero exit"| Failure["Fail lint"]
    Nesting -->|"Diagnostics and nonzero exit"| Failure
    Nesting -->|"Exit 0"| Success["Pass lint"]
```

| Interface | Inputs | Outputs | Failure behavior |
| --- | --- | --- | --- |
| Stable Ruff pass | Locked Ruff, repository Python paths and stable settings | Checks 520 stable rules, applies the six test-only exemptions and honors line-specific annotations | Reports diagnostics and exits nonzero. CI stops before the nesting pass. |
| Nesting pass | Same paths and lock, CLI selection of `PLR1702`, configured limit of three | Checks nesting across the repository, including tests | Reports unsuppressed nesting violations and exits nonzero. |
| CI check result | Both process exit codes in the existing lint job | One Ruff lint result alongside Ruff format, mypy and pytest | Either lint failure makes the existing job fail. |

## Typical interaction

```mermaid
sequenceDiagram
    participant CI as CI lint step
    participant Stable as Stable Ruff
    participant Nesting as Nesting Ruff
    CI->>Stable: Run the locked stable check
    alt Stable violation
        Stable-->>CI: Diagnostics and exit 1
        Note over CI: Stop and fail the lint job
    else Stable check succeeds
        Stable-->>CI: Exit 0
        CI->>Nesting: Run the locked PLR1702 check
        alt Nesting violation
            Nesting-->>CI: Diagnostics and exit 1
            Note over CI: Fail the lint job
        else Nesting check succeeds
            Nesting-->>CI: Exit 0
            Note over CI: Pass the lint job
        end
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC1 | Enforce the approved rule sets and thresholds, keep formatter preview off, and run both lint passes in the existing job | Pass at the reviewed head | Ordinary Ruff selected exactly 520 stable codes, including all 457 trusted-base codes. The second pass selected only `PLR1702`. Local checks passed, including all 370 tests. All four hosted checks passed, and the lint log shows both commands and two success messages. Refresh hosted evidence after publishing this append. [Independent review](review/attempt/2/independent-review.md) · [Hosted lint job](https://github.com/patrickmediodia/workflow-kit/actions/runs/49949108094/job/153956195051) |
| AC2 | Limit the six exemptions to `tests/**` and retain positional and nesting checks across paths | Pass | Mirrored files at five test and source paths reproduced the exact exemptions and continued enforcement of `PLR0917` and `PLR1702`. [Independent review](review/attempt/2/independent-review.md) |
| AC3 | Reproduce threshold, preview scope and job failure cases | Pass | Locked probes checked each boundary, the ABC/Enum and isolated F401 cases, and all four clean or failing combinations of the Bash job command. [Verification](implement/attempt/2/verification.md) · [Independent review](review/attempt/2/independent-review.md) |
| AC4 | Document the standards and commands contributors need | Pass | The README and AGENTS command lists match CI. The guidance covers named constants, environment configuration, duplication, simplicity, dependency injection and verification before handoff. [Independent review](review/attempt/2/independent-review.md) |
| AC5 | Preserve Python behavior and account for each temporary exception | Pass | AST and signed JSON precision comparisons preserved behavior. The independent reviewer matched all 48 ordinary and five nesting diagnostics to their line annotations and checked stale ordinary suppression handling. [Independent review](review/attempt/2/independent-review.md) |

## Risks and recommendation

The narrower selection resolves attempt 1's broader preview behavior. Contributors can now see approved lint diagnostics on new changes. The implementation keeps temporary exceptions tied to existing lines, and one revert can restore the prior lint behavior.

The owner directed the merge while choosing the narrower approach. The [plan approval](plan-approval.md) records that direction and the workflow's separate merge gate. This brief records the checked revision and the remaining publication verification. [Approved plan](plan.md) · [Implementation handoff](implement/attempt/2/summary.json) · [Frozen brief](review/attempt/2/brief.json) · [Evidence handoff](review/attempt/2/synthesis.json)

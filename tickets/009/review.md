# Review of 009 — Version the worker role assignments for Workflow Kit

**Decision requested** — Decide whether to merge the [issue #9](https://github.com/patrickmediodia/workflow-kit/issues/9) changes reviewed at `2ec763a7234a7a41d234b53ae782cb189fd62f0a` after the publication worker confirms the pull request details.

## What needs your attention

- **Blocker** — Publication confirmation is pending. The publication worker must link this brief in the pull request, include `Closes #9` and confirm the reviewed revision, checks and gaps there. [Approved plan](plan.md)
- **Risk** — The council used documentation walkthroughs for dispatch and fallback. Live host behavior and effective settings remain unverified by these checks. If a host cannot verify either setting in future work, the orchestrator must keep that step pending until a verified manual handoff or a recorded human exception is available. [Synthesis](review/attempt-1/synthesis.json) · [Contributor guidance](../../AGENTS.md#worker-role-assignments)

**Review outcome** — All three council reviewers approved all four criteria on attempt 1. The plan required no specialist review. The synthesis recorded no dissent.

**Recommended action** — Wait for publication confirmation. If it matches the reviewed evidence, I recommend merging after the designated human approves.

## Overview

Maintainers can find the six authoritative worker model and effort assignments in [AGENTS.md](../../AGENTS.md#worker-role-assignments) from a fresh clone. The guidance explains how the orchestrator dispatches separate workers, verifies host settings and handles settings the host cannot confirm. The policy applies to work on Workflow Kit. The reusable engine and CLI stay host and model agnostic, and runtime assignments are deferred to M5.

## User stories

- **US-001** As a Workflow Kit maintainer, I want consistent worker dispatch across clones so that each session can apply the repository’s role assignments without relying on personal memory.

## How the components interact

The table supplies the model and effort for each workflow role. The orchestrator checks both settings with the host before assigning a separate worker. A designated human retains approval authority.

```mermaid
flowchart LR
    G[Contributor guidance] -->|Role, model and effort| O[Orchestrator]
    W[Workflow stage] -->|Required role| O
    O -->|Model and effort check| H[Agent host]
    H -->|Verified settings or specific gap| O
    O -->|Verified assignment and task inputs| S[Separate worker session]
    O -->|Pending step and settings gap| M[Manual handoff or human exception]
    M -->|Verified settings or recorded exception| O
    O -->|Workflow approval request| A[Designated human]
```

| Interface | Inputs | Outputs | Failure handling |
| --- | --- | --- | --- |
| Resolve an assignment | Workflow role and `AGENTS.md` | Assigned model and reasoning effort | Confirm the role against the authoritative table before dispatch. |
| Dispatch a worker | Assigned settings, host capability and task inputs | A separate worker session with the verified settings | Report the affected role and setting if the host cannot select or verify either setting. Keep the step pending. |
| Resolve a settings gap | Pending step and reported limitation | Separate handoff with both settings verified, or a recorded exception with the approver and authorized settings | Keep the step pending while both paths are unavailable. Report only settings that the host or manual handoff can verify. |
| Request approval | Stage artifacts or reviewed revision | Decision from the designated human | Leave the approval gate pending until the designated human decides. |

## Typical interaction

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant G as Contributor guidance
    participant H as Agent host
    participant W as Separate worker
    participant A as Designated human
    O->>G: Look up the required role
    G-->>O: Return assigned model and effort
    O->>H: Check selection and verification of both settings
    alt Both settings are verified
        H-->>O: Confirm model and effort
        O->>H: Dispatch with task inputs and verified settings
        H->>W: Start separate worker session
        W-->>O: Return handoff evidence
        O->>A: Request the applicable human approval
    else A required setting cannot be selected or verified
        H-->>O: Return the affected setting
        O->>O: Report the gap and keep the step pending
        Note over O,A: Resume after a verified separate handoff or a recorded human exception
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC-001 | A fresh clone exposes all six authoritative model and effort assignments in `AGENTS.md`. | Pass | [Rendered table and anchor verified from a clean archive](review/attempt-1/council-a.json) |
| AC-002 | The orchestrator uses the assignments for separate sessions. Designated humans retain approval. | Pass | [Separate-session and approval walkthrough](review/attempt-1/council-b.json) |
| AC-003 | Unsupported or unverifiable settings are reported. The step stays pending until a verified manual handoff or recorded human exception. Dispatch claims require verified settings. | Pass | [Unsupported and unverifiable settings walkthrough](review/attempt-1/council-c.json) |
| AC-004 | The policy applies to this repository, keeps the engine and CLI host and model agnostic, and defers runtime assignments to M5. | Pass | [Scope and frozen diff inspection](review/attempt-1/synthesis.json) |

## Risks and recommendation

All reviewers reported passing `git diff --check`, link, JSON and traceability checks, Ruff formatting and lint, strict mypy and all 115 pytest tests. The council assessed separate dispatch and fallback through walkthroughs, so host support can still delay a step in practice. The plan identifies no consumer migration or deployment. The remaining gates are publication confirmation and a separate human merge decision. [Approved plan](plan.md) · [Implementation handoff](implement/implementation-summary.json) · [Synthesis](review/attempt-1/synthesis.json) · [Reviewer A](review/attempt-1/council-a.json) · [Reviewer B](review/attempt-1/council-b.json) · [Reviewer C](review/attempt-1/council-c.json)

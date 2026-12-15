# Review of 009 — Version the worker role assignments for Workflow Kit

**Decision requested** — Decide whether to merge the [issue #9](https://github.com/patrickmediodia/workflow-kit/issues/9) changes reviewed at `1f7c2e637cbaa8887645882953bf255269a72df8` for approved plan revision 2, once the pull request has been updated.

## What needs your attention

- **Blocker** — The publication worker must update the existing pull request to cite the current brief and revision, summarize the attempt 2 checks and gaps, and confirm that it still includes `Closes #9`. [Approved plan](plan.md) · [Synthesis](review/attempt/2/synthesis.json)
- **Risk** — Reviewers walked through provider selection, overrides and fallback. Live Claude availability and forced host fallback remain untested. The host reported accepting OpenAI `gpt-6.2-sol` at high effort for all three council dispatches. Independent backend telemetry was unavailable to confirm the effective settings. The approved documentation checks require a walkthrough. [Synthesis](review/attempt/2/synthesis.json)

**Review outcome** — All three council reviewers approved all four criteria on attempt 2. The plan required no specialist review. The synthesis recorded no dissent.

**Recommended action** — Wait for the pull request update. Once it reflects attempt 2, I recommend merging after the designated human approves the current revision.

## Overview

Maintainers can look up the models and shared reasoning effort for all six roles from a fresh clone. OpenAI is the default and keeps its original assignments. Explicitly selecting Claude uses Opus 5.5 for planning and synthesis, and Sonnet 5.5 for the other roles. Each council attempt uses one provider and separate review sessions. The assignments govern work on Workflow Kit. Runtime provider profiles and role assignment support are deferred to M5. [Role table, including Claude](../../AGENTS.md#worker-role-assignments)

## User stories

- **US-001** As a Workflow Kit maintainer, I want consistent worker assignments across clones for the selected provider so that each session can dispatch workers without relying on personal memory.

## How the components interact

The orchestrator resolves the selected provider and role assignment, then verifies the provider, model and effort the worker actually uses. Each council attempt retains its provider even when an exception is authorized. Synthesis runs in a separate session.

```mermaid
flowchart LR
    R[Workflow step] -->|Role and explicit provider choice if any| O[Orchestrator]
    G[Contributor guidance] -->|Provider defaults and role assignments| O
    O -->|Requested provider, model and effort| H[Agent host]
    H -->|Effective settings or verification gap| O
    H -->|Task inputs and assigned settings| W[Separate worker session]
    W -->|Handoff or independent report| O
    O -->|Pending step and settings gap| M[Manual handoff or human exception]
    M -->|Verified settings or recorded exception| O
    O -->|Current review evidence and decision request| A[Designated human]
    A -->|Approval decision| O
```

| Interface | Inputs | Outputs | Failure handling |
| --- | --- | --- | --- |
| Resolve an assignment | Workflow role and explicit provider choice, if supplied | OpenAI by default or explicitly selected Claude, with the role's model and effort | Report any unavailable selection and keep the affected step pending. |
| Dispatch and verify | Assigned provider, model, effort and task inputs | Separate session and verified effective settings | Report unavailable, unverifiable or different settings. Keep the affected step pending and report only verified settings as used. |
| Coordinate a council attempt | One selected provider and frozen review inputs | Three independent reports and a separate synthesis | A reviewer assignment must preserve the attempt's provider, including under a human exception. |
| Resolve a settings gap | Affected role, setting and host evidence | Verified separate handoff or a recorded human exception with the approver and authorized settings | Keep the step pending until one path is available. |
| Request approval | Current artifacts and reviewed revision | Decision from the designated human | Leave the approval gate pending until the designated human decides. |

## Typical interaction

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant G as Contributor guidance
    participant H as Agent host
    participant W as Separate worker sessions
    participant A as Designated human
    O->>G: Resolve the role and selected provider
    G-->>O: Return the provider, model and effort
    loop Each independent reviewer on the council provider
        O->>H: Request a separate reviewer with the frozen inputs
        alt Effective settings confirmed
            H-->>O: Confirm provider, model and effort
            H->>W: Supply the assigned review inputs
            W-->>O: Return the independent report
        else A setting is unavailable, unverifiable or different
            H-->>O: Report the affected setting
            O->>O: Keep the affected review pending and report the gap
            Note over O,A: Resume after a verified separate handoff or recorded exception that preserves the council provider
        end
    end
    opt All required independent reviews are complete
        O->>H: Assign synthesis to a separate worker
        H->>W: Supply the completed reports and frozen inputs
        W-->>O: Return the verified synthesis
        O->>A: Present the current brief for the merge decision
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC-001 | A fresh clone exposes all six assignments. OpenAI stays the default with the same settings. Claude requires explicit selection. | Pass | [Provider columns, shared effort and OpenAI parity](review/attempt/2/council-a.json) · [Role table](../../AGENTS.md#worker-role-assignments) |
| AC-002 | Dispatch separate workers, use one provider per council attempt, assign synthesis separately and reserve approval for designated humans. | Pass | [Separate-session, single-provider and approval walkthrough](review/attempt/2/council-b.json) |
| AC-003 | Report unavailable, unverifiable or different settings. Keep the step pending until a verified separate handoff or documented human exception and report only verified settings as used. | Pass | [Settings and exception walkthroughs](review/attempt/2/council-c.json) · [Live verification limits](review/attempt/2/synthesis.json) |
| AC-004 | Apply the policy to Workflow Kit contributor guidance, keep the engine and CLI host and provider agnostic, and defer runtime profiles and assignments to M5. | Pass | [Scope and frozen diff inspection](review/attempt/2/synthesis.json) |

## Risks and recommendation

The council checked both model columns, OpenAI parity, dispatch scenarios, links, traceability and diff scope. Ruff formatting and lint, strict mypy and all 115 pytest tests passed. The plan requires no consumer migration or deployment. Update the pull request with the current evidence and the live verification limits before the designated human decides whether to merge. [Approved plan](plan.md) · [Implementation handoff](implement/attempt/2/summary.json) · [Synthesis](review/attempt/2/synthesis.json) · [Reviewer A](review/attempt/2/council-a.json) · [Reviewer B](review/attempt/2/council-b.json) · [Reviewer C](review/attempt/2/council-c.json)

Plan revision 2 superseded the first review. The original brief remains in its preparation commit, and the attempt 1 reports and synthesis remain in the ticket. [Attempt 1 brief](https://github.com/patrickmediodia/workflow-kit/blob/c0cdbd450a7ebe3935fdcf2f127b9171dab58573/tickets/009/review.md) · [Attempt 1 synthesis](review/attempt/1/synthesis.json)

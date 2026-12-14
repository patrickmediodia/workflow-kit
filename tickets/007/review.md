# Review of 007 — Highlight what needs the human approver’s attention

**Decision requested** — Decide whether to merge the [issue #7](https://github.com/patrickmediodia/workflow-kit/issues/7) changes reviewed at `3c34175` once the publication worker confirms the PR details.

## What needs your attention

- **Blocker** — At preparation time, [publication](plan.md) is pending. The publication worker must link this brief and issue #7 in the PR, then confirm the checks, gaps and council outcome there.
- **Risk** — A future worker could omit a concern. The [manual walkthroughs](implement/implementation-summary.json) test the guidance, but the CLI does not enforce it. Compare the highlights with the [synthesis](review/attempt-1/synthesis.json) before merging.

**Review outcome** — All three reviewers approved all four criteria. No dissent.

**Recommended action** — Wait for publication confirmation in the PR. If it matches this brief, I recommend merging.

## Overview

The [skill](../../skills/review-artifact/SKILL.md) tells the worker how to identify issues that warrant attention. The [template](../../skills/review-artifact/assets/review.md) puts them before the overview so an approver can see who needs to act and why. The CLI, previous briefs and human approval rules are unchanged.

## User stories

- **US-001** As a human approver, I want to see outstanding decisions, blockers and risks at the top of the review brief so that I can focus on what matters before merging.

## How the components interact

The worker compares the evidence with the reviewed revision, selects the relevant prompts and writes a brief for the approver.

```mermaid
flowchart LR
    S[Skill] -->|Selection rules| W[Brief worker]
    T[Template] -->|Section order| W
    E[Ticket evidence] -->|Plan, handoff and reviews| W
    W -->|Verified highlights| B[Review brief]
    W -->|Missing synthesis or stale inputs| O[Orchestrator]
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| Apply the skill | Plan, revision, handoff, reports and synthesis | Evidence for each concern and a recommendation | Pause and report missing synthesis or stale inputs. Flag missing required checks as blockers. |
| Fill the template | Supported concerns, verdict and evidence | A review brief with links and the human decision left open | Correct any mismatch with the detailed results before handoff. Omit empty categories. |

## Typical interaction

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant W as Brief worker
    participant P as Publication worker
    participant H as Human approver
    O->>W: Supply reviewed inputs, skill and template
    W->>W: Verify revision and reconcile highlights
    W-->>O: Return brief and pending publication check
    O->>P: Request a linked pull request
    P->>H: Provide brief and verification in the pull request
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC-001 | Attention follows the requested decision and precedes the overview. | Pass | [Rendered heading order](review/attempt-1/council-a.json) |
| AC-002 | Lead with blockers, owners and actions. Distinguish questions, risks and context. Cite evidence or name gaps. | Pass | [Mixed example](implement/implementation-summary.json) |
| AC-003 | Preserve dissent, trade-offs, breaking changes, migration effects and gaps. Approval cannot override a blocker. | Pass | [Migration and missing evidence walkthroughs](review/attempt-1/council-b.json) |
| AC-004 | Omit empty categories. Reserve the clean summary for fully evidenced checks, including publication, with no remaining concerns. | Pass | [Complete and incomplete examples](review/attempt-1/council-c.json) |

## Risks and recommendation

The council assessed the instructions and template. The CLI test suite was outside this documentation change and was not run. Publication is a separate workflow step. Once the PR confirms it, the designated human can decide whether to merge.

[Approved plan](plan.md) · [Implementation handoff](implement/implementation-summary.json) · [Synthesis](review/attempt-1/synthesis.json) · [Reviewer A](review/attempt-1/council-a.json) · [Reviewer B](review/attempt-1/council-b.json) · [Reviewer C](review/attempt-1/council-c.json)

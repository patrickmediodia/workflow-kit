# Review of #21 — Apply proportional review to Workflow Kit host decisions

**Decision requested** — Decide whether to merge the host review guidance after
publication checks pass. Attempt 1 reviewed implementation
`7a4d750bfd1e2f60d01806a1218c074a536e73cc` against approved plan revision 1.
[Issue #21](https://github.com/patrickmediodia/workflow-kit/issues/21) · [Approved plan](plan.md) · [Frozen brief](review/attempt/1/brief.json)

## What needs your attention

- **Blocker** — The publication worker must open the linked pull request, link
  this brief and record passing Ruff format, Ruff lint, mypy and pytest checks
  on the current PR head. [Required checks](../../.github/rulesets/main.json)
- **Decision** — After the checks pass, approve the host defaults or request a
  revision to the routing rules. Approval adopts proportionate minimum review
  steps and retains stronger explicit requirements and designated human gates.
  [Workflow guidance](../../docs/workflow.md#risk-changes-which-steps-are-required)
- **Risk** — A host that underestimates impact can assign too little review.
  The guidance requires investigating unknowns and reassessing changed scope.
  Verification used manual walkthroughs. Runtime enforcement is outside the
  approved scope. [Governance review](review/attempt/1/governance.json)

**Review outcome** — All three council reviewers and the governance specialist
approved attempt 1. Verified synthesis found all four criteria passed, with no
findings or dissent. Human merge approval is pending.
[Council A](review/attempt/1/council-a.json) · [Council B](review/attempt/1/council-b.json) · [Council C](review/attempt/1/council-c.json) · [Governance](review/attempt/1/governance.json) · [Synthesis](review/attempt/1/synthesis.json)

**Recommended action** — Wait for required PR checks, then seek the designated
human's merge approval for the current revision.

## Overview

Maintainers use the highest matching profile to select checks, reviewers and
human gates. Existing handoffs document why checks were repeated and what
review time, token usage and cost were recorded. The guidance changes host
review authority, so this ticket used Elevated review. Reverting the guidance
restores the prior practice. [Host instructions](../../AGENTS.md) · [Implementation handoff](implement/attempt/1/summary.json)

## User stories

- **US-001** As a maintainer, I want review effort to match the impact of each change so that routine work stays quick and high-impact changes receive independent scrutiny.
- **US-002** As a project owner, I want to see what each review cost and why checks were repeated so that I can tune future reviews.

## How the components interact

```mermaid
flowchart LR
    A["AGENTS.md"] -->|Directs the host to risk defaults| G["Workflow guide"]
    P["Approved plan"] -->|Change facts and explicit requirements| H["Host"]
    G -->|Profile minimums and evidence rules| H
    H -->|Checks and review assignments| W["Workers"]
    W -->|Results and reported measurements| E["Handoff and review records"]
    E -->|Current evidence for the decision| D["Designated human"]
```

| Interface | Inputs | Outputs | Failure behavior |
| --- | --- | --- | --- |
| Host routing | Risk facts, plan and workflow defaults | Highest matching profile plus stronger requirements | Investigate unknowns and reassess changed scope before proceeding. |
| Evidence handoff | Covered inputs, check results, approvals and attempt measurements | Eligible evidence for reuse, rerun reasons and metrics | Missing approvals, failed checks and stale required evidence block progress. Mark missing metrics individually. |
| Human review | Verified synthesis where required, current checks and approvals | Evidence for a separate human decision | Renew affected evidence and approvals when reviewed inputs change. |

## Typical interaction

```mermaid
sequenceDiagram
    participant H as Host
    participant G as Workflow guide
    participant W as Workers
    participant D as Designated human
    H->>G: Evaluate a bounded compatible optional field
    G-->>H: Standard calls for relevant tests and one fresh reviewer
    H->>W: Assign implementation, checks and independent review
    W-->>H: Return the handoff and independent report for the current inputs
    H->>D: Present current evidence for the merge decision
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | Record risk inputs and route to the highest matching profile | Pass | All four routes, unknown compatibility and scope escalation were walked through. [Risk defaults](../../docs/workflow.md#risk-changes-which-steps-are-required) |
| AC-002 | Preserve mandatory gates and use the required review record | Pass | Both roadmap edits fit Lightweight. #10 required a council, and #19 used self-review. Missing approvals, failed checks and stale evidence block progress. [#10 plan](../010-roadmap/plan.md) · [#19 plan](../019-roadmap-priorities/plan.md) · [Synthesis](review/attempt/1/synthesis.json) |
| AC-003 | Reuse eligible passing evidence, justify reruns and retain prior attempts | Pass | Verified unchanged-input reuse, affected reruns and escalation with approvals pending. [Evidence and retries](../../docs/workflow.md#evidence-and-retries) |
| AC-004 | Record attempt, elapsed time, tokens and cost in existing handoffs | Pass | Partial reporting marks each missing value unavailable. Attempt 1 records measured reviewer elapsed time and reported tokens. [Synthesis](review/attempt/1/synthesis.json) |

## Review effort and verification

Attempt 1 took **224.069 seconds** from first reviewer start to last final
report, including waits across the three council reviewers and governance
specialist. The host reported **1,259,665 input tokens** including **1,161,074
cached**, and **15,469 output tokens**. Review cost was unavailable. These
figures cover the four reviewers and exclude synthesis and brief preparation.
[Synthesis](review/attempt/1/synthesis.json)

The reviewers reused passing locked Ruff format and lint, strict mypy and 115
pytest results because the covered inputs and CI definitions matched. Local
links, anchors and diff whitespace passed. Inherited external URLs were
unverified. Hosted CI remains pending. [Implementation handoff](implement/attempt/1/summary.json) · [Synthesis](review/attempt/1/synthesis.json)

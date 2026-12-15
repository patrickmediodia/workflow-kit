# Review of #23 — Check the final change against its required review before merge

**Decision requested** — Decide whether to merge the host guidance once
publication checks pass. Attempt 1 reviewed
`648420a24ab2a8cbe96b22b3286a8c75fc160823` against
`257c3f365e4dc68f5dc42074573c018391f83d47` under approved plan revision 1.
[Issue #23](https://github.com/patrickmediodia/workflow-kit/issues/23) ·
[Approved plan](plan.md) · [Frozen brief](review/attempt/1/brief.json)

## What needs your attention

- **Blocker** — The publication worker must open the linked pull request,
  include this brief and record passing Ruff format, Ruff lint, mypy and
  pytest checks on the current PR head. [Required checks](../../.github/rulesets/main.json)
- **Decision** — After CI passes, approve the final coverage check or request
  a revision. Approval adds a fresh worker dispatch after every routed review
  and requires the host to close any newly discovered gaps before seeking
  merge approval. [Classification guidance](../../docs/workflow.md#classify-the-reviewed-change)
- **Risk** — The host applies the guidance and verifies the worker settings
  and evidence. A missed dispatch can leave coverage incomplete. The
  reviewers walked through the proposed classifier under the policy on merged
  main. Engine enforcement is planned for M6. [Synthesis](review/attempt/1/synthesis.json) ·
  [Roadmap](../../docs/roadmap.md#m6--enforce-project-risk-profiles-in-the-engine)

**Review outcome** — The three council reviewers and the governance specialist
approved. Verified synthesis confirmed all five criteria passed in the
walkthroughs, with no findings or dissent. The separate human merge decision
is pending. [Council A](review/attempt/1/council-a.json) ·
[Council B](review/attempt/1/council-b.json) · [Council C](review/attempt/1/council-c.json) ·
[Governance](review/attempt/1/governance.json) · [Synthesis](review/attempt/1/synthesis.json)

**Recommended action** — Wait for the required PR checks, confirm the evidence
still covers the current change and seek the designated human's merge approval.

## Overview

Maintainers plan the initial review route using the highest matching risk
profile. After routed review and fixes, a fresh classifier examines the
final change and records any missing coverage. The host completes required
work and reassesses before presenting current evidence for a human decision.
This ticket used Elevated review because the guidance changes when hosts
stop and dispatch work. [Host instructions](../../AGENTS.md) ·
[Implementation handoff](implement/attempt/1/summary.json)

## User stories

- **US-01** As a maintainer, I want to know which checks and reviews to arrange before implementation so that work starts with the right safeguards.
- **US-02** As a merge approver, I want independent confirmation that the final changes received all required scrutiny so that I can decide with current evidence.

## How the components interact

```mermaid
flowchart LR
    P["Approved plan and trusted policy"] -->|Initial route and required gates| H["Host"]
    W["Routed reviewers"] -->|Findings and remediation evidence| H
    H -->|Final diff, risk, criteria and review evidence| C["Independent classifier"]
    C -->|Assessed profile, rationale and gaps| H
    H -->|Missing checks, review and synthesis| W
    H -->|Assessment and current coverage| E["Ticket handoff"]
    E -->|Verified evidence and remaining gaps| D["Designated human"]
```

| Interface | Inputs | Outputs | Failure behavior |
| --- | --- | --- | --- |
| Initial routing | Impact, compatibility, affected consumers and reversibility | Profile, rationale and required work in the approved plan | Investigate unknown compatibility. Stop for material scope changes or new authority. |
| Final dispatch | Final base and head, full diff, approved risk, criteria, findings, remediation and trusted policy | Verified independent assessment tied to its inputs | Missing inputs or unverifiable settings leave classification pending. Record uncertainty and retry with a fresh worker at medium effort. Escalate unresolved gaps under the retry rules. |
| Coverage and handoff | Approved and assessed profiles, findings and current evidence | Required checks, review and gates, with rationale and gaps recorded | Retain stronger requirements, renew stale evidence and approvals, and escalate a missed prior gate or exhausted attempts. |
| Merge decision | Current coverage, verified synthesis where required and passing checks | Separate human approval | Failed checks, open blocking findings, stale results or missing approvals block merge. |

## Typical interaction

```mermaid
sequenceDiagram
    participant H as Host
    participant R as Review workers
    participant C as Independent classifier
    participant D as Designated human
    H->>R: Dispatch Standard checks and review for a compatible optional field
    R-->>H: Return checks and findings after routed review
    H->>C: Send final diff, approved risk, policy and current evidence
    C-->>H: Flag a breaking removal and assess Elevated
    H->>R: Dispatch missing checks, council, applicable specialists and synthesis
    R-->>H: Return current results and verdicts
    H->>C: Request reassessment with current evidence
    C-->>H: Report coverage for the final change
    H->>D: Present complete coverage and request merge approval
```

If the assessment drops below the approved route, the host keeps the approved
checks and any stronger requirements, including a mandatory council. An
unchanged typo needs self-review and classification, with further review
required only where stronger rules apply. [Classification guidance](../../docs/workflow.md#classify-the-reviewed-change)

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-01 | Record risk and the highest applicable route before approval. Stop for changed scope or new authority. | Pass | Walkthroughs covered a typo, a compatible optional field, unknown compatibility and a material change during implementation. [Planning and implementation](../../docs/workflow.md#plan) |
| AC-02 | Verify a fresh independent classifier after routed review and fixes. Record and escalate unresolved inputs, settings or uncertainty. | Pass | Walkthroughs covered self-review alone, OpenAI `gpt-6.2-sol`, explicit Claude `claude-sonnet-5-5`, low effort and a fresh medium retry. [Worker assignments](../../AGENTS.md#worker-role-assignments) |
| AC-03 | Record inputs, both profiles, rationale, obligations, evidence and gaps. Keep stronger requirements and approval gates. | Pass | Walkthroughs covered an unchanged typo and a lower assessment that retained a mandated council. [Classification guidance](../../docs/workflow.md#classify-the-reviewed-change) |
| AC-04 | Fill coverage gaps and reassess. Tie reuses and reruns to the inputs and escalate at the retry limit. | Pass | Walkthroughs covered a breaking removal, a later fix, an evidence-only append, a substantive new finding and exhausted attempts. [Evidence and retries](../../docs/workflow.md#evidence-and-retries) |
| AC-05 | Enforce Critical pre-action gates and complete current coverage before separate merge approval. | Pass | Walkthroughs covered an irreversible migration, missed prior approval and merge blockers. Live PR checks and the actual human decision are pending. [Human review](../../docs/workflow.md#prepare-the-human-review) |

## Review effort and verification

Attempt 1 took **222.576 seconds** from first reviewer start to last final
report, including waits. The host reported **1,135,930 input tokens** including
**1,030,792 cached**, and **17,380 output tokens**. Cost was unavailable.
These figures cover three council reviewers and one governance specialist and
exclude synthesis and brief preparation. [Synthesis](review/attempt/1/synthesis.json)

Synthesis confirmed the diff scope, whitespace, links and anchors. It reused
passing locked Ruff format and lint, strict mypy and 115 pytest results
because the covered source, tests, dependencies and CI definitions matched.
Council C could not refresh GitHub listings. The handoff and Councils A and B
independently confirmed issue #23 was the only open issue and there were no
open pull requests at review. Required GitHub CI remains pending.
[Implementation handoff](implement/attempt/1/summary.json) ·
[Synthesis](review/attempt/1/synthesis.json)

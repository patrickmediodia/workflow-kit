# Review of 010 — Record the Workflow Kit roadmap for review

**Decision requested** — Decide whether to merge the roadmap for [issue #10](https://github.com/patrickmediodia/workflow-kit/issues/10), reviewed at `5ccf0636488423cd3aa824f462a04b99a7c4e525` against approved plan revision 2.

## What needs your attention

- **Blocker** — The publication worker must update the issue branch and linked PR with this brief and the current checks, council outcome and verification limits. [PR #12](https://github.com/patrickmediodia/workflow-kit/pull/12) · [Plan](plan.md)
- **Risk** — Moving tickets can break repository links if references are missed. M3 includes updating those references during migration. The council evaluated the migration, rendering, approval freshness and CI gates through documentation walkthroughs. [Synthesis](review/attempt/2/synthesis.json)
- **Awareness** — The proposed documents-generator pilot requires separate agreement. [M3.5](../../docs/roadmap.md#m35--try-distribution-in-a-consuming-project)

**Review outcome** — All three council reviewers approved all four criteria in attempt 2. The synthesis records no dissent. This ticket requires no specialist review.

**Recommended action** — Wait for PR #12 to include the refreshed review evidence. Then decide whether to merge the roadmap proposal.

## Overview

The [README](../../README.md) links to a version-controlled [roadmap](../../docs/roadmap.md). Contributors can find the proposed delivery order from a fresh clone, and maintainers can review how the proposed CI reviewer would fit into the approval process. Each milestone and the pilot requires separate scope and approval.

## User stories

- **US-001** As a contributor, I want to find the proposed sequence from a fresh clone so that I can plan work without prior conversations.
- **US-002** As a maintainer, I want to see the limits of automated review so that I can evaluate the proposal and retain human control of merges.

## How the components interact

The change adds a documentation path from the README to the proposal and its references to current capabilities and contributor guidance.

```mermaid
flowchart LR
    R[README] -->|Proposed roadmap link| M[Roadmap]
    M -->|Current CLI example link| E[CLI example]
    M -->|Engine and project boundaries link| D[Design]
    M -->|Review and human decision process link| W[Workflow]
    M -->|Local check commands anchor| R
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| README roadmap link | Relative `docs/roadmap.md` path | Proposed milestones, approval scope and links to current guidance | A missing or incorrect path prevents discovery. The council resolved the link from the frozen checkout. |
| Roadmap reference links | Relative paths and the README check anchor | CLI example, design, workflow and local check commands | A renamed target or missing anchor breaks navigation. The council checked the target paths and anchor in the frozen checkout. |

## Typical interaction

```mermaid
sequenceDiagram
    participant C as Contributor
    participant R as README
    participant M as Roadmap
    participant E as CLI example
    C->>R: Open documentation from a fresh clone
    R-->>C: Show proposed roadmap link
    C->>M: Follow the relative Markdown link
    M-->>C: Show the milestone order and approval scope
    C->>E: Follow the current CLI example link
    E-->>C: Show how to inspect readiness and generate diagrams
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| AC-001 | The README opens the proposal. Current capabilities are identifiable and the proposal grants no authority to implement, pilot, merge or deploy. | Pass | [README](../../README.md), [roadmap introduction](../../docs/roadmap.md) and [approval walkthrough](review/attempt/2/council-a.json). |
| AC-002 | Ordinary Ruff, mypy and pytest CI precedes M3. M3 moves all tickets to canonical issue-number and fixed-slug paths, updates repository references, numbers retry directories, validates schemas, renders deterministic Markdown from validated JSON and checks traceability. M3.5 covers pinned distribution and the proposed pilot. M4 stops counting stale checks and approvals and identifies required reruns and renewals. M5 covers shared context, skills and models. | Pass | [Milestone order](../../docs/roadmap.md#before-m3--check-workflow-kit-in-ci), [M3 migration and rendering](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown), [M4 freshness](../../docs/roadmap.md#m4--track-state-and-approval-freshness) and [milestone walkthroughs](review/attempt/2/council-b.json). |
| AC-003 | M5.5 names all review inputs. One read-only agent uses trusted base-branch instructions and receives no deployment secrets. Trusted CI validates the JSON report and posts a PR summary. Missing, invalid or stale reports fail the check, and merging requires human approval. | Pass | [M5.5](../../docs/roadmap.md#m55--review-a-pull-request-with-one-ci-agent) and [instruction changes and report failure walkthroughs](review/attempt/2/council-c.json). |
| AC-004 | M6 through M9 cover risk routing, independent council reviews, synthesis and escalation, compatible upgrades, remediation and deployment. A single agent cannot waive required reviews. | Pass | [M6 through M9](../../docs/roadmap.md#m6--route-work-by-risk) and [specialist review and escalation walkthroughs](review/attempt/2/council-a.json). |

## Checks and recommendation

The council checked the revision 2 and cumulative diffs, rendered headings, local links and anchors, ticket JSON and traceability. Ruff formatting and lint, strict mypy and all 115 pytest tests passed. The walkthroughs covered a ticket move, edited generated Markdown, a changed approval input, an unapproved pilot, proposed edits to reviewer instructions, report failures and outstanding human or specialist approvals. Running the proposed migration, renderer and CI gates is future milestone work.

The designated human can decide whether to merge once the updated PR records the attempt 2 evidence. The ticket history marks attempt 1 stale following plan revision 2.

[Approved plan](plan.md) · [Implementation handoff](implement/attempt/2/summary.json) · [Synthesis](review/attempt/2/synthesis.json) · [Reviewer A](review/attempt/2/council-a.json) · [Reviewer B](review/attempt/2/council-b.json) · [Reviewer C](review/attempt/2/council-c.json)

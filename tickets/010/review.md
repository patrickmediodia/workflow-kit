# Review of 010 — Record the Workflow Kit roadmap for review

**Decision requested** — Decide whether to merge the roadmap for [issue #10](https://github.com/patrickmediodia/workflow-kit/issues/10), reviewed at `d87d5e05ab03555437cb13dc9d45ed7e6a48ca3b` against approved plan revision 1.

## What needs your attention

- **Blocker** — Publication is pending. The publication worker must open the linked PR against `main`, link this brief and record the checks, council outcome and verification limits. [Plan](plan.md)
- **Risk** — The council verified the proposed CI gates with documentation walkthroughs. Evaluating a live reviewer, the pilot or deployment requires separate evidence when that work is proposed. [Synthesis](review/attempt-1/synthesis.json)
- **Awareness** — The first M3 task proposes stable issue numbers with frozen descriptive slugs and continued access through existing ticket links. The proposed documents-generator pilot requires separate agreement. [M3 and M3.5](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown)

**Review outcome** — All three council reviewers approved all four criteria in attempt 1. The synthesis records no dissent and no required specialist review.

**Recommended action** — Wait for PR publication and confirmation of its review evidence. Then decide whether to merge the roadmap proposal.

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
| AC-001 | The README opens the proposal. Current capabilities are identifiable and the proposal grants no authority to implement, pilot, merge or deploy. | Pass | [README](../../README.md), [roadmap introduction](../../docs/roadmap.md) and [approval walkthrough](review/attempt-1/council-a.json). |
| AC-002 | Ordinary Ruff, mypy and pytest CI precedes M3. M3 starts with stable issue numbers and frozen slugs, preserves older links and covers schemas, deterministic Markdown and traceability. M3.5 covers pinned distribution and the proposed pilot. M4 and M5 cover freshness, shared context, skills and models. | Pass | [Milestone order](../../docs/roadmap.md#before-m3--check-workflow-kit-in-ci), [legacy ticket link](../007/plan.md) and [navigation and milestone checks](review/attempt-1/council-b.json). |
| AC-003 | M5.5 names all review inputs. One read-only agent uses trusted base-branch instructions and receives no deployment secrets. Trusted CI validates the JSON report and posts a PR summary. Missing, invalid or stale reports fail the check, and merging requires human approval. | Pass | [M5.5](../../docs/roadmap.md#m55--review-a-pull-request-with-one-ci-agent) and [instruction changes and report failure walkthroughs](review/attempt-1/council-c.json). |
| AC-004 | M6 through M9 cover risk routing, independent council reviews, synthesis and escalation, compatible upgrades, remediation and deployment. A single agent cannot waive required reviews. | Pass | [M6 through M9](../../docs/roadmap.md#m6--route-work-by-risk) and [specialist review and escalation walkthroughs](review/attempt-1/council-a.json). |

## Checks and recommendation

The council checked the frozen diff, rendered headings, local links and anchors, ticket JSON and traceability. Ruff formatting and lint, strict mypy and all 115 pytest tests passed. The reviewers walked through an unapproved pilot, proposed edits to reviewer instructions, missing, invalid or stale reports and outstanding human or specialist approvals. Live operation of the proposed gates remains a future milestone check.

Once the PR records its linkage and evidence, the designated human can decide whether to merge the roadmap. The council verdict covers the reviewed revision and plan only.

[Approved plan](plan.md) · [Implementation handoff](implement/implementation-summary.json) · [Synthesis](review/attempt-1/synthesis.json) · [Reviewer A](review/attempt-1/council-a.json) · [Reviewer B](review/attempt-1/council-b.json) · [Reviewer C](review/attempt-1/council-c.json)

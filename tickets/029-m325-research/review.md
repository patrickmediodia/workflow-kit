# Review of #29 · Publish the M3-2.5 research and update the roadmap

**Decision requested** — Approve the documentation in draft PR #30 for merge
once hosted checks pass on the final revision. The frozen source under
review is [`b5df756266e1b5b7b387bd17c69432b077e6f76b`](https://github.com/patrickmediodia/workflow-kit/commit/b5df756266e1b5b7b387bd17c69432b077e6f76b)
against main `82f0cf937a2ac2a4412e68013cdd0acbdcd9430f`.

## What needs your attention

- **Blocker** — Hosted checks started on the frozen source and were still in
  progress when observed. The publication worker must verify fresh checks
  on the final PR head with the review records and record the results and
  the brief link in the PR. [Hosted run](https://github.com/patrickmediodia/workflow-kit/actions/runs/50026857485) ·
  [Draft PR #30](https://github.com/patrickmediodia/workflow-kit/pull/30)
- **Decision** — Once the hosted checks pass, should this documentation
  merge with M3-2.5A open while PR #33 is still in review? If PR #33 merges
  first, verify its merge and refresh the roadmap, backlog and affected
  review evidence before making the decision. [PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
- **Awareness** — M3-2.75 schedules ticket grouping, discovery and the
  migration of all existing tickets. Its implementation requires its own
  plan and approval. [M3 roadmap](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown)

**Review outcome** — Self-review and final classification passed for the
frozen source. The verified independent classifier confirmed the
Lightweight route. [Implementation handoff](plan.md#implementation-handoff) ·
[Classification report](review/attempt/1/classification.md)

## Overview

Contributors can trace completed M3 milestones, find the original research
and see the order of the remaining work. Packaging is M3-2.5A, validation
ownership and shared file and Git operations are M3-2.5B, and domain-based
ticket directories are M3-2.75 before Markdown rendering. The backlog keeps
model cost and quality comparison and resolved-ticket archiving unscheduled.
[Research](research.md) · [Roadmap](../../docs/roadmap.md) ·
[Backlog](../../docs/backlog.md)

## User stories

- **US-001** As a product owner, I want to review the M3-2.5 research on
  GitHub so that I can decide which proposals should proceed to planning.
- **US-002** As a Workflow Kit contributor, I want the roadmap to show what
  has merged and what still needs a decision so that I can follow the
  remaining M3 work.
- **US-003** As a Workflow Kit contributor, I want the roadmap and backlog
  to show approved sequencing and unscheduled ideas so that I can see what
  to work on next and where to find the supporting evidence.

## How the documents connect

```mermaid
flowchart LR
    Roadmap -->|Original findings| Research
    Research -->|Subsequent decisions| Roadmap
    Roadmap -->|Unscheduled ideas| Backlog
```

A contributor opens M3 on the roadmap, follows the research link for the
original findings, then returns to the roadmap for the later decisions.
The roadmap links to the backlog for unscheduled ideas. GitHub renders the
links and anchors. The local verification fails on a missing link target or
anchor.

## Acceptance criteria

| ID | Result | Evidence |
| --- | --- | --- |
| AC-001 | Pass | The research body matches the original after removing the added historical pointer. [Research](research.md) · [Classification](review/attempt/1/classification.md#scope-and-evidence) |
| AC-002 | Pass | The roadmap links verified first-parent merges for ticket paths and attempts, M3-1 and M3-2 through PRs #18, #26 and #28. [Classification](review/attempt/1/classification.md#scope-and-evidence) |
| AC-003 | Pass for the observed PR #33 state | The roadmap splits M3-2.5 and links open PR #33. M3-2.5A, M3-2.5B and the Markdown milestones remain open. Verify a merge before marking A complete. [M3 roadmap](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown) |
| AC-004 | Pass | The brief preserves the original technical questions. The roadmap identifies the later scheduling decisions and future approval boundaries. [Research](research.md) · [Roadmap](../../docs/roadmap.md) |
| AC-005 | Pass | M3-2.75 follows A and B and precedes rendering. It specifies one primary domain, stable paths, issue-number lookup across both layouts, missing and ambiguous errors, and migration of all tickets with links, frozen evidence and old commits preserved. [M3 roadmap](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown) |
| AC-006 | Pass for the observed PR #33 state | The unscheduled ideas match the owner's backlog and the three promoted ideas are consolidated in M3-2.75. The three original URI and ZIP fixes remain in review. Record them as resolved with links to #31 and #33 after verifying the merge. [Backlog](../../docs/backlog.md) · [Classification](review/attempt/1/classification.md#scope-and-evidence) |
| AC-007 | Pass | The checker resolved 13 local links and both the M4 and M8 legacy anchors, including the link to the historical path map. Deliberately missing targets and anchors failed. [Implementation handoff](plan.md#self-review-and-verification) · [Classification](review/attempt/1/classification.md#scope-and-evidence) |
| AC-008 | Pass | The frozen diff covers the roadmap, backlog, research and plan handoff. Git whitespace checks passed. The scope preserves current runtime, packaging, schema, discovery and migration behavior. [Classification](review/attempt/1/classification.md#scope-and-evidence) |

## Verification and recommendation

On the frozen source, locked Ruff formatting, lint and nesting, strict mypy,
all 370 pytest tests and `git diff --check` passed. The Markdown checker
covered changed local links and affected anchors. The GitHub merge evidence
for the completed milestones was checked separately. [Implementation handoff](plan.md#self-review-and-verification) ·
[Classification report](review/attempt/1/classification.md)

Wait for hosted checks on the final PR head. Then present the current evidence
to the product owner for a separate merge decision. If PR #33 merges before
publication, refresh AC-003 and AC-006 and the evidence affected by those
content changes. The owner's update and merge direction is recorded in the
plan. [Plan](plan.md)

The host verified the review-artifact worker as OpenAI `gpt-6.2-sol` at
medium effort in session `01a28374-28f7-7bc0-8468-a040640b2c1d`.

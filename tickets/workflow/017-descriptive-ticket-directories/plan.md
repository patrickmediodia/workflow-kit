# Give tickets descriptive names and group attempts by stage

Revision 2 · Approved by the product owner for issue creation and implementation

The owner chose option A for the first M3 change. Rename directories and move
attempts together so contributors update links once. Keep the issue number as
the stable ID. The stage comes first, so all work for a stage stays together.

## User stories

- **US-001** As a contributor, I want to find a ticket by number and subject so that I can resume work from a checkout.
- **US-002** As a reviewer, I want to find each stage’s attempts in order so that I can trace changes across retries.
- **US-003** As a maintainer, I want to follow current links and recover historical evidence so that I can verify earlier decisions.

## Acceptance criteria

- [ ] **AC-001 · US-001** Each issue has one directory named `tickets/<number>-<slug>/` and no aliases. Pad to at least three digits (7 → 007, 1000 → 1000). Choose a short lowercase hyphenated slug once and keep it through title changes. Preserve ticket IDs. Use `017-descriptive-ticket-directories` for this issue.
- [ ] **AC-002 · US-002** Apply the migration tables below. For new attempt-specific work in any stage, including plan, implement, review and deploy, use `<stage>/attempt/<N>/` from the first attempt. Use positive, unpadded integers starting at 1 within each stage. Preserve previous attempts. A plan revision alone does not create an attempt. Keep shared artifacts directly under their stage and ticket-level documents at the root.
- [ ] **AC-003 · US-001, US-002, US-003** Update contributor guidance, skill instructions, examples, live Markdown links and metadata paths. Every live reference resolves to its intended target. Verification rejects duplicate IDs, path collisions, malformed attempt numbers, missing targets and stale live references.
- [ ] **AC-004 · US-003** Account for every original file exactly once. Preserve frozen reports, recorded evidence, historical commands and quoted paths byte-for-byte. Publish both maps in the workflow guide with a commit-pinned link to the pre-move tree. Explain how to apply both maps to locate a file today and how to use the recorded revision to inspect it as reviewed.

## Directory map

| Old directory under `tickets/` | New directory |
| --- | --- |
| 001 | 001-document-workflow |
| 003 | 003-cli-foundation |
| 005 | 005-workflow-readiness |
| 007 | 007-approver-attention |
| 009 | 009-worker-role-assignments |
| 010 | 010-roadmap |
| 013 | 013-ci-checks |

## Paths within each renamed ticket

The [inspected tree](https://github.com/patrickmediodia/workflow-kit/tree/de3f63e5310e15964b0a4f17b80501ff142dd623/tickets)
contains seven tickets and 128 files. The following rules move 11 implementation
summaries and 50 review files in 11 review directories. The other 67 paths
stay unchanged within their renamed ticket.

| Tickets | Historical path | Destination |
| --- | --- | --- |
| 005, 007, 009, 010, 013 | `implement/implementation-summary.json` | `implement/attempt/1/summary.json` |
| 005 and 013 (2–3), 009 and 010 (2) | `implement/attempt-N.json` | `implement/attempt/N/summary.json` |
| 005 and 013 (1–3), 007 (1), 009 and 010 (1–2) | `review/attempt-N/` | `review/attempt/N/` with every original filename |
| 001 and 003 | `implement/implementation-summary.json` and standalone `review/documentation-review.json` (001) or `review/cli-review.json` (003) | Retain these historical paths |
| 013 | `implement/ci-evidence.json`, `implement/gate-evidence.json` | Retain as shared evidence |
| All where present | `ticket.json`, `plan.md`, `review.md`, `plan/*.json` | Retain root documents and shared planning files |

Four summaries explicitly record attempt 1. For 005 the handoff precedes the
first review and the next summary records attempt 2. Treat that handoff as
attempt 1 without editing its contents.

## Tasks and verification

1. **TASK-001 · AC-001, AC-002, AC-004** After approval, publish the issue and branch from refreshed main. Recheck the baseline inventory, record hashes and preflight every destination for collisions. Resolve unexpected paths before moving files. Apply both maps together.
2. **TASK-002 · AC-002–004** Update live references and publish the maps and recovery instructions. Inspect each residual legacy path and every content edit. Compare inventories and evidence hashes, including the reports referenced by 005’s second synthesis. Parse JSON and resolve live links and metadata paths from their proper bases.
3. **TASK-003 · AC-001–004** In temporary copies test a four-digit ID, duplicate ID, destination collision, attempt 0 or 01, missing file, stale live path and modified evidence. Confirm historical quotations remain intact. Run locked Ruff formatting and lint checks, strict mypy, pytest and `git diff --check`. Record results and self-review. Obtain independent migration review before requesting human merge approval.

## Risk and scope

**Elevated compatibility risk.** External bookmarks and scripts may break.
The maps and pinned tree support recovery. Revert moves and reference edits
together if needed. Defer ticket tooling, schema validation, rendering, TUI
work and CLI behavior changes.

Merge requires separate human approval.

# Publish the M3-2.5 research and update the roadmap

[Issue #29](https://github.com/patrickmediodia/workflow-kit/issues/29) ·
[Draft PR #30](https://github.com/patrickmediodia/workflow-kit/pull/30)

The product owner requested, “Can't we also merge in #30? Make sure that it's updated”
and “Also, lets update the roadmap with our current backlog items”.
The [research brief](research.md) records the prior recommendation and
technical decisions pending at the time. The requested documentation scope
includes scheduling the separately scoped domain work in the roadmap.

## User stories

- **US-001** As a product owner, I want to review the M3-2.5 research on
  GitHub so that I can decide which proposals should proceed to planning.
- **US-002** As a Workflow Kit contributor, I want the roadmap to show what
  has merged and what still needs a decision so that I can follow the
  remaining M3 work.
- **US-003** As a Workflow Kit contributor, I want the roadmap and backlog
  to show approved sequencing and unscheduled ideas so that I can see what
  to work on next and where to find the supporting evidence.

## Acceptance criteria

- **AC-001 · US-001** Preserve the research's recommendations, findings,
  verification limits and decision context. Add a historical pointer to
  subsequent roadmap decisions and keep the original research intact.
- **AC-002 · US-002** Keep completed ticket paths and attempts, M3-1 and M3-2
  linked to verified merged PRs #18, #26 and #28.
- **AC-003 · US-002** Split M3-2.5 into A for schema packaging and B for
  validation ownership and shared file and Git operations. Verify that PR
  #33 merged before checking A and linking its merge evidence. Keep B and
  the Markdown work open.
- **AC-004 · US-001, US-002** Keep publication, original technical questions,
  later scheduling decisions and future implementation gates distinguishable.
- **AC-005 · US-003** Schedule M3-2.75 after A and B and before rendering.
  Record one primary domain per ticket, globally unique issue-number lookup
  across flat and grouped layouts, explicit missing and ambiguous errors,
  and stable paths through title and label changes. Plan to move every
  ticket, including legacy tickets, with links, frozen evidence and old
  commit references preserved.
- **AC-006 · US-003** Publish the model comparison and ticket archiving ideas
  as unscheduled backlog entries. Consolidate the three promoted ideas under
  M3-2.75. Verify the merge before recording the resolved URI and ZIP
  findings with links to issue #31 and PR #33.
- **AC-007 · US-001, US-002, US-003** Resolve changed Markdown links and
  affected anchors, including the historical path map and existing M4 alias.
  Treat any broken local link or anchor as a failed check.
- **AC-008 · US-001, US-002, US-003** Limit this change to the roadmap, backlog,
  research and ticket records. Leave runtime, packaging, schema, ticket
  discovery, policy and historical migration to their own approvals.

## Risk and verification

Lightweight. This reversible documentation change preserves current runtime
behavior, compatibility and approval authority. Consumers are maintainers
and contributors reading the published research, roadmap or backlog.
Separate changes carry the risks of implementation, migration and deployment.

1. Verify the merged PR links against the first-parent history on main.
   Check the backlog copy against the owner's source, including its archival
   evidence requirements, and keep the source file intact. Covers AC-002 and
   AC-006.
2. Self-review the full base-to-head diff. Compare the research body to the
   draft, check all local links and affected anchors, verify roadmap ordering,
   status and approval boundaries, and run `git diff --check`. Covers
   AC-001 and AC-003 through AC-008.
3. Verify the hosted checks for the final PR revision. Dispatch fresh final
   classification and human review preparation after self-review and
   complete applicable human gates before publication or merge.

## Implementation handoff

Planning worker verified as OpenAI `gpt-6.3-astra` at medium effort,
session `01a28300-6962-7531-b310-cb4538fdcd82`.
Implementation preparation worker verified as OpenAI `gpt-6.2-sol` at medium
effort, session `01a28304-2a38-7851-8d0f-2db9b1421bf4`.

PR #33 is open. The roadmap leaves M3-2.5A open and the backlog records
the three original URI and ZIP fixes as in review. Checking M3-2.5A and
recording those fixes as resolved require verifying the merge.

### Self-review and verification

Reviewed the documentation diff from main
`82f0cf937a2ac2a4412e68013cdd0acbdcd9430f` to implementation
`f10d32f0910e778c8b620aa178b1c882a15c148c`.
The first-parent history confirms PRs #18, #26 and #28 merged. GitHub showed
PR #33 open with no merge commit. The checked M3 outcomes retain their merge
links, and the roadmap keeps M3-2.5A, M3-2.5B and the subsequent M3 work open.

The check resolved 13 local Markdown links and the M4 and M8 legacy anchors,
and rejected a deliberately broken link and a deliberately broken anchor.
Self-review confirmed the original research text, the owner's unscheduled
backlog entries, M3 ordering, the full legacy migration scope, the separate
M8 pilot approval and the four-file documentation diff.

Locked Ruff formatting, Ruff lint and the nesting check, strict mypy and all
370 pytest tests passed on CPython 3.14.10 using uv 0.13.12.
`git diff --check` passed. Independent classification, human review
preparation and hosted checks on the published revision remain pending.

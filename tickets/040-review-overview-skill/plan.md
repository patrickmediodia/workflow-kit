# Give reviewers a short explanation of why a ticket matters

Revision 2 · Standard · Issue #40 · PR #41

A reviewer can see a diff and green checks yet still have to search reports
to learn who needs the change and what deserves attention. The host can
supply [review-overview](plan/SKILL-preview.md) directly to the author of
a short introduction, even before independent review. The existing
`review-artifact` skill continues to guide the full brief after verified
synthesis.

The research direction is unchanged. Revision 2 makes the existing V-003
requirement explicit in the [proposed preview](plan/SKILL-preview.md)
and the skill. A passing result from an earlier revision can hide a gap
in the evidence for the current one. The author must flag stale results
as well as missing evidence.

## User stories

- **US-001** As a reviewer, I want to understand who faces the problem,
  how the change helps and what to check so I can focus on the most
  important question for those affected.
- **US-002** As an independent reviewer, I want links to the approved plan
  and revision evidence with gaps called out so I can reach my own
  conclusion and leave approval to the designated human.

## Acceptance criteria

- [ ] **AC-001** (US-001) The guide at `skills/review-overview/SKILL.md`
  passes skill validation, explains when to use it and leaves
  `review-artifact` intact.
- [ ] **AC-002** (US-001) A few plain sentences identify who faces the
  problem, its cost, how the change helps and what must be preserved.
  The introduction asks one focused review question.
- [ ] **AC-003** (US-002) Links lead to the approved plan and evidence for
  the reviewed revision. The author flags material risks, advisories,
  missing checks and stale results. The author distinguishes expected
  outcomes from verified results.
- [ ] **AC-004** (US-002) Independent reviewers reach their own conclusions
  before seeing other verdicts. Assigned reviewers produce required reports.
  Designated humans retain approvals.

## Implementation and verification

1. **TASK-001 · AC-001.** Copy the preview to the new skill path.
   **V-001** Compare bytes, validate the front matter, name, description
   and Markdown, and confirm the new guide is the only change outside
   ticket records.
2. **TASK-002 · AC-002–004.** Record a sample introduction and failure
   cases for a pinned ticket in the implementation handoff.
   **V-002** Check the wording against AC-002, follow each evidence link
   and check for missing risks. **V-003** Omit one check, supply a stale
   result and give the author a prior verdict. Both gaps must be visible.
   Check that neither text nor links reveal the verdict and that report
   and approval responsibilities stay with their owners.
3. **TASK-003 · All criteria.** Self-review, obtain one fresh independent
   review and dispatch a separate fresh classifier after any fixes.
   **V-004** Validate the ticket, run `git diff --check` and the
   locked checks in `AGENTS.md` in order, including
   the wheel build before pytest. Verify hosted checks on the current PR head.

## Risk and handoff

**Standard.** How authors frame evidence can bias a reviewer. The optional
guide preserves operations and authority. Reassess at least as Elevated if
either changes. Satisfy any stronger review route before merge approval.
To roll back, stop supplying the guide and revert its file.

After product-owner approval of this plan and its exact preview, update
the existing issue branch. Preserve the original decisions and attempts.
Update draft PR #41 against `main` with `Closes #40`, hosted check links,
the checked head commit and any gaps. Obtain the designated human’s
separate merge approval for the reviewed source before merging through the PR.

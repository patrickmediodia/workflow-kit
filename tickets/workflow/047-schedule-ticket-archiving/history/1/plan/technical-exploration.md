# M3.5 technical exploration

Draft revision 1 · Baseline `5474d50749cb1cc1e7695b69e0c3b5baa01b2245`

The [approved research](research.json) supports scheduling resolved-ticket
archiving in two documents. Both should say the feature needs separate
approval. This proposal gives nobody permission to remove evidence.

## Where the proposal fits

- **Roadmap (AC-001, AC-005, AC-006).** Insert an unchecked milestone headed
  `## M3.5 — Archive resolved tickets` after M3-5 and before the named
  [M4 anchor](../../../docs/roadmap.md#m4--track-state-and-approval-freshness).
  M3-5 checks generated plans and reviews for freshness. Once those checks
  exist, archiving can proceed alongside M4. Leave M3-2.5B validation
  refactoring and every existing milestone, status and anchor intact.
  Link to the [proposal](../../../docs/backlog.md#archive-resolved-tickets)
  for safeguards and to [M9](../../../docs/roadmap.md#m9--coordinate-remediation-and-deployment)
  for deployment evidence. Waiting for M9 across the board would delay
  tickets that need no deployment.
- **Tracked backlog (AC-001–006).** Keep the heading and link to
  `roadmap.md#m35--archive-resolved-tickets` beneath it. The historical
  [distribution link](../../../docs/roadmap.md#m35--try-distribution-in-a-consuming-project)
  still belongs to M8. Keep the detailed conditions in this one section so
  the two documents cannot drift on individual checks. The local backlog
  duplicates the current proposal and is untracked. Leave it alone.

## Conditions to make explicit in the backlog

Keep the plan, final review and verified `summary.md` in the working tree.
Refer to the plan by purpose until M3-3 settles the filename. The archive
summary preserves the outcome across attempts. M7 synthesis still reconciles
independent reviews and preserves their original reports.

- For work intended to merge, retain all evidence until merge and successful
  verification. If deployment is required, also require M9's target, result
  and successful verification evidence. Failed or incomplete verification
  blocks cleanup. For abandoned work, require a recorded reason for stopping.
- In either case, check the summary against the final verdict, findings and
  fixes for every attempt, approvals, check results, applicable deployment
  results and immutable commit links to every raw report. Block cleanup if
  the summary is unverified, any linked commit is unreachable from `main`,
  any report is missing there, any pin fails to resolve or validation fails.
- Prefer merge commits. Require a separate reviewed cleanup pull request
  even after a squash merge. Branch-only reports can disappear after squash
  or abandonment. A future implementation must prove the reports survive
  and that pins and validation still work on the proposed cleanup tree.
  A passing validator alone cannot establish successful checks or deployment.

## Risk and verification handoff

**Preliminary profile — Lightweight.** As in [issue #19](../../019-roadmap-priorities/plan.md),
maintainers and reviewers get a reversible scheduling change with no effect
on compatibility, authority or runtime behavior. If wording changes current
retention policy, stop and reassess. Actual cleanup would need separate
operational risk assessment, evidence recovery tests and review of Git and
validation behavior. Apply at least Elevated for operational changes and
Critical safeguards before any irreversible action.

For the next risk assessment and technical plan, consider these checks.

1. Follow both directions of the proposed link and check M4, M8 and M9
   destinations. Compare the roadmap without the inserted section to the
   baseline to catch displaced anchors or changes to existing priorities.
2. Walk the [criteria](acceptance-criteria.json) against merged tickets with
   and without deployment and abandoned tickets. Check each blocking case,
   including a squash that loses a report and a missing abandonment reason.
3. Inspect the diff for authorization language and scope. Apart from this
   ticket's planning records, only the two tracked documents should change.
   Run `git diff --check` and the mandatory locked checks.

The owner must approve the plan before issue publication and implementation.
Retain self-review, fresh final classification and human merge approval.
No council or specialist appears necessary for scheduling alone unless
stronger requirements apply.

# TASK-004 · Move published tickets by primary domain

The [move map](../../../../../moves.json) freezes the pre-move source at
`11dd0d857e425dcab5728bd1c3b644c1b55719e3`. The cutover commit is
`dbbb759210d9562d3a82b75fe2ace44940f42967`.

## V-007 · Inventory and provenance

The [ledger](migration-ledger.json) captures 363 tracked files in 19 flat
roots, ten root metadata records and 146 artifact citations in ticket JSON.
The clean source had no grouped roots, draft files, ignored ticket files or
destination collisions. The map takes each numbered root to the approved
primary domain. The only affected repository SHA-256 pin without a commit
was #38's merge approval overview.

Before moving, compared tracked Git modes and bytes to a complete physical
ticket scan. Disposable trials for a deletion, collision, local edit,
extra file and executable bit drift were rejected. After moving, keyed
both inventories by each ledger destination and compared mode and SHA-256
in both directions. All 363 paths were exact renames, including every
approved plan, decision and evidence file. Ran `workflow find` on all 19
issue numbers and compared each exact path. Both v1 tickets validated
against local history.

The cutover added the map, ledger and link companion. Its live link and
publication-guidance edits were in `AGENTS.md`, `README.md`,
`docs/design.md`, `docs/roadmap.md`, `docs/workflow.md`, the default workflow
README and the v1 schema README. The implementation records added after
cutover are tracked separately in the [verification handoff](verification.md).

## V-008 · Links and historical replay

Parsed Markdown links and headings for all 120 tracked Markdown documents
before the move and 121 at cutover. Compared local relative paths and
Markdown anchors against the tracked file inventory. Rechecked inbound,
cross-ticket and outbound destinations. An injected missing URL failed
resolution. The audit found no broken live link.

The [link companion](migration-links.md) records 98 affected links from
byte-preserved files, with current targets and original commit views.
It includes the approved brief's workflow anchor and ten older defects
already present in frozen records. The evidence archive cited in #31 is
absent from the inspected Git history. Its companion points to the tracked
verification report.

Followed the old numeric directory map, attempt map and new domain map
from `tickets/005/implement/attempt-2.json` to the [current summary](../../../../../engine/005-workflow-readiness/implement/attempt/2/summary.json).
The original commit path at
`18b357bfaae07b7376e1d00ce89dcf6214721e91` returned blob
`20c299483c61c060d1e8e5f8c0e2c5ece011e2ed` before cutover, after cutover
and after reversal.

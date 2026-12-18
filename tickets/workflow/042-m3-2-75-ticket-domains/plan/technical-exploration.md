# M3-2.75 technical exploration · revision 3

The host verified main at `602fbf74b5473132da468b89ccc28b386724b750`.
Its 20 flat tickets include #40 and #44. With #42 on this branch, plan for
21 published roots. The earlier cutover covered 20 roots including #42
and omitted the later #44. Reconcile the candidate with current main and
rebuild a clean flat baseline including #42 and #44, preserving all later
work. Refresh the source commit, ledger, pin inventory, map, permalinks,
link audit, rollback and retention proof. Recheck for new roots before
merge and renew affected evidence and approvals on drift.

The host's comparison from `2558e06` adds `skills/README.md` and three
files under `tickets/044-skills-readme/` to the earlier main inventory.

- `plan.md`
- `implement/attempt/1/summary.md`
- `review/attempt/1/final-classification.md`

Plan a workflow home for #44 alongside #40's skill guidance. Include
the new skills guide in the link audit. Verify the actual files during
cutover. The [prior exploration](../history/2/plan/technical-exploration.md)
records the original design and initial sample.

[Review attempt 2](../review/attempt/2/synthesis.json) identified two
AC-007 defects. Recheck [the fixes](../remediation.md) with malformed
legacy URI escapes and failed domain scans after a hit, including Windows.
Validate all current v1 tickets on both layouts. For AC-016, v1 requires
passing evidence before merge. Simulate the selected method and check
all approved original pins in isolation. Only a subsequent clone of the
actual published result can establish completion.

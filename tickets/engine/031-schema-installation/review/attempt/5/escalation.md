# Issue #31 paused after manual attempt 5

**Owner decision needed.** Keep draft PR #33 open. [Council A](council-a.json),
[Council B](council-b.json) and [Council C](council-c.json) all requested
changes on `698ff340bdb7154d9f1f204b1f7ab2fdc301a2e4`. The
[verified synthesis](synthesis.json) confirms one AC-003 blocker with no dissent.
The other four criteria passed review. Both current specialist verdicts remain
pending. Prior approvals apply only to their reviewed inputs.

The [URI correction](../../../implement/attempt/5/integration.md) fixed
mixed-case schemes and explicit empty file authorities. All 43 focused cases
passed. When two `oneOf` branches match, the registry correctly rejects the
instance but prints an internal `urn:workflow-kit:` key. Independent comparison
with `9fdb761` reproduced the change for both reference keywords before and
after integration. No regression was shown in the shipped v1 ticket output.

The [plan](../../../plan.md) stopped automatic retries at attempt 3. The
[manual authorization](../../../implement/attempt/5/authorization.md) covered
one correction. Rework and reclassification remain paused.

The owner can authorize a bounded diagnostic fix, return to planning or defer.
For a bounded fix, preserve resource lookup and render a useful overlap
explanation without internal keys. Test referenced overlaps and controls for
both keywords while preserving #27 output. Refresh checks and affected reviews.

Independent V-005, four current hosted Ubuntu 26.04 cold-cache checks,
fresh final risk classification, the human review artifact and designated
human merge approval are still required. Hosted results are tracked separately.

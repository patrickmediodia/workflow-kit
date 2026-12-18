# Targeted review dispatch handoff · Revision 4, attempt 4

All five reviewers use [brief.json](brief.json), SHA-256
`4b4bc521f44ca9f2a48dd32518f0cad4110d7ad48aef60914dc5446531da170e`.
Review [PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
for [issue #42](https://github.com/patrickmediodia/workflow-kit/issues/42)
on the exact source `ceaa457f616c4815fee70047b7f0a32ae9c9d592`
against trusted canonical main `602fbf74b5473132da468b89ccc28b386724b750`.
The source is an ordinary child of the revision 4 approval
`eab03c6f75d4a398b4cfc901fec50d748de05546`. The fully reviewed revision 3
implementation `e6ba1dae6edcca4cbee669ecaf2dd9e31bc46b8a` remains in
its ancestry. The original flat migration commit is
`99dba52a95ed27e10c46e6d3038a7f7010fbaeba`.

The host verified OpenAI `gpt-6.2-sol` at medium effort for review brief
session `01a286f9-0a55-7441-88a3-f01d7c3663b8`. The host confirmed
self-review evidence commit `b019b4fd6bf27098a4898f818831721765891056`,
all 16 self-review criteria and 12 checks passed, v1 validation passed
and `dispatch-reviews` was the sole ready step before freezing the brief.
The host confirmed issue #42 synchronization before implementation as
recorded in the verification. Merge approval remains pending.

## Frozen inputs

| Record | SHA-256 |
| --- | --- |
| [Approved rendered plan](../../../plan.md) | `ae2b76db4b4346f6f15574462704db5fa66887625c84f5b7436ff3a2ef930c40` |
| [Owner approval and additional attempt authorization](../../../plan-approval-4.md) | `04b6a88f16da39bf9507d4d3281e26250fe8cd2ddc9f89417c4926ca25bbcce0` |
| [Acceptance criteria AC-001–AC-015 and AC-017](../../../plan/acceptance-criteria.json) | `b4f41de3cda9837350737a7ee61629b67ee3a6a2a2d482c0d3bf15d02633209c` |
| [Technical plan, including V-001–V-011 and V-013](../../../plan/technical-plan.json) | `b03366f2da201332f9011c0470f5cb46d56a683d508d75b31f5636b1439b2cb8` |
| [Elevated risk assessment](../../../plan/risk-assessment.json) | `1707b9a6e36aee0f05b0e305bd67c86f7e63727eeb3ecd75ff8c8a91825f8295` |
| [Issue binding preserving revision 2](../../../plan/issue-binding.md) | `7cd5e812f88d37bba11dc0b56145e0e1dc37f9271c2bd6800cc0c9b44a49e59f` |
| [Implementation summary](../../../implement/attempt/4/summary.json) | `421bcc36d131a750e9c1b71d0a17842b52494c59d6eaddfb4a61cd3eef7105ef` |
| [Implementation self-review](../../../implement/attempt/4/self-review.json) | `9f4a9f7cc98dd0ebb30e867c1930eb120eabfef2346f84b8fefec630820c7ca6` |
| [Required check results V-001–V-011 and V-013](../../../implement/attempt/4/checks.json) | `acfedc16eb8a401638e99ef0cbe1f185099bdc4bb1453a5f7caaff0bdc1e6cac` |
| [Current verification](../../../implement/attempt/4/verification.md) | `b6852cbf5c4179202395068377b134eba3b02fb69dc2c4fd84238f5ca96d5aa8` |
| [Current hosted checks](../../../implement/attempt/4/hosted-ci.md) | `eeffaa7967e16943c6c01bdf3c6f2459305020d71779838f32cc508f2a410e47` |
| [Rename and archive navigation](../../../implement/attempt/4/rename-links.md) | `ef7a2d38c53f411c8c1c90cce32a7c43d32bfecb20d0d50565711f2543169046` |
| [Retained revision 3 plan](../../../history/3/plan.md) | `c55e7e63a19926eb37e0bafacc0ef7fe0dbf573c8f1df52a53e423681b91fd4e` |
| [Prior attempt 3 review brief](../../../review/attempt/3/brief.json) | `de26feec75c86ad83dc4d8d6ead2f4e1e84a33196824aba5852029cbe6d9148d` |
| [Prior attempt 3 synthesis](../../../review/attempt/3/synthesis.json) | `92408361eaeca5b57bb86aac9b2efd0b0df071b3f020d0b1bce602cd74f0a34f` |
| [Prior attempt 3 review overview](../../../review/attempt/3/synthesis.md) | `631e3b51d2fa2e580d2dad50ea78c2690dfe40236f48b38a0e87e28cfe020597` |
| [Prior attempt 3 required checks](../../../implement/attempt/3/checks.json) | `1c1ea50214400d8eeeba4902b0bd52da7952e729590f69c5b14025c98a182d1f` |
| [Prior attempt 3 verification](../../../implement/attempt/3/verification.md) | `8bbb84c0e1683ad106ab87f2147fdef6232d150e78f6c8fdaf1be4158a3a8874` |
| [Original migration ledger](../../../implement/attempt/3/migration-ledger.json) | `df5f556b2d76351d5f02ad42f55d219736152f38a67b00550e35f26a789f6e70` |
| [Original inventory delta](../../../implement/attempt/3/inventory-delta.txt) | `2680da0c592e49f71a411cbe6d871a6434cb6f14c853dc34fbbfc644e3081450` |
| [Original migration links](../../../implement/attempt/3/migration-links.md) | `189771b5432b27e5f3651cd8fdfb69a8b57bcce2db683be8b2fdf43989c15cbd` |
| [AC-007 remediation](../../../remediation.md) | `3cd2da73c2a52a25ea20ddda3749ce32fe6ddccf9bbfc367bd623b77d946ffd0` |

## Current scope and evidence reuse

The owner approved revision 4 and exactly one additional targeted council
attempt following all five approvals on revision 3. The new criterion
AC-017 and check V-013 cover only the one-time #42 basename change.
The previous 15 criteria and 11 check definitions are byte-equivalent as
structured entries. All earlier review attempts remain archived. Assess
the new candidate independently using the prior approval as evidence of
unchanged behavior, corroborated by the current diff and checks.
The new reviewed source contains only planning and review record evolution,
the ordinary rename of #42, its two live metadata substitutions, the
rename companion and current workflow documentation edits relative to
the prior approved implementation. There are no parser, Python, test,
schema, CI, packaging or map changes after that implementation.
Inspect the delta from the prior approved implementation and the actual
rename diff against its approved parent.

The three council reviewers each produce fresh per-criterion outcomes
for the complete brief (16 criteria), with reproduction details and
pinned evidence. Use the current [check results](../../../implement/attempt/4/checks.json)
and [verification](../../../implement/attempt/4/verification.md) in every
criterion's assessment. The unchanged checks are supported by their
original attempt 3 records and explanations in the current verification.
Focus independent inspection and reproduction on these affected criteria.

| Criteria | Current work to assess |
| --- | --- |
| AC-001, AC-002 | Confirm the owner-authorized basename exception and unchanged ordinary slug rule, the 21 assignments, exact sole #42 root and padded and unpadded current lookup. See V-001, V-007, V-010, V-011 and V-013. |
| AC-009 | Reconcile the complete historical 21-root and 407-path inventory at original cutover with its exact source and destination. Then compare the 100 moved #42 paths by mode and digest, 99 unchanged blobs, the metadata diff and intentional live edits and additions. See V-007, V-011 and V-013. |
| AC-010, AC-011 | Inspect inbound and onward history links, frozen revision 3 archive companion including all 12 entries, old companions, live anchors and #005 replay. Confirm identical map, exact flat source and ancestry and both original repository pin digests. See V-008, V-011 and V-013. |
| AC-012, AC-015 | Verify stable #42 ID, all four decisions, five decision inputs, earlier publication binding and literal old and new commit paths. Inspect unchanged #38 and #40 validations and pin digests. See V-006, V-007, V-009, V-011 and V-013. |
| AC-017 | Assess the complete new acceptance criterion and negative cases, including duplicates, stale or broken links, changed snapshots, binding mismatches, retained history and inverse rename followed by original cutover reversal. See V-013. |

For AC-003, AC-004, AC-005, AC-006, AC-007 and AC-008, review the
unchanged lookup, diagnostics and explicit command behavior against
attempt 3 evidence and current V-002–V-004 and V-010. Current installed
wheel lookup and direct validation exercise the new #42 path. The
duplicate and invalid metadata regressions on the renamed root are current
evidence for AC-006 and AC-007 as well as AC-017. Retain the unchanged
native Windows and full legacy URI evidence, and verify no changes
invalidate it. For AC-013 and AC-014, review the unchanged literal-first
and authorized map fallback against attempt 3 evidence and current
V-005, V-009 and V-010. The original pins and grouped-target corruption
negative checks were rerun on the new source. The prior reproduction
records and current locked CI support evidence reuse; each current
reviewer must make an independent assessment and flag any stale or
missing coverage. The required checks include V-001–V-011 and V-013.

The attempt 4 implementation ran the six required locked checks in order
against the exact reviewed source (628 pytest passes and one native
Windows check skipped on Linux). The installed wheel was exercised
offline outside the source tree. All five hosted jobs passed on this
same source, including native Windows Server 2025 NTFS. See
[Checks run 50208773547](https://github.com/patrickmediodia/workflow-kit/actions/runs/50208773547)
and [native Windows job](https://github.com/patrickmediodia/workflow-kit/actions/runs/50208773547/job/154847778591).
Use these exact current results and the reproducible evidence above.

## Specialist assignments

- Migration integrity covers the original map and ledger at the exact
  reviewed cutover, the later #42 onward move, the entire current
  inventory, mode and digest preservation, intentional edits and additions,
  no aliases or duplicate roots, all frozen inputs and archives, live
  and historical links and anchors, old and new #42 metadata and issue
  binding, and both inverse rehearsals. Confirm V-008 pre-merge retention:
  exact map source commit is an ancestor of the new candidate and each
  approved original flat file matches its pinned SHA-256. Reconcile prior
  source evidence with the renamed ticket, including #005, #38, #40 and
  the documented existing #31 and #40 link exceptions.
- Security covers the #42 rename's effect on trusted evidence and ticket
  identity: verify the stable ID and original decisions and issue binding,
  metadata consistency and uniqueness, exact old and new literal Git
  paths and digest resolution, compatibility map scope and unchanged
  authorization and containment. Check that no new aliases, map rows,
  chain interpretation, parser changes or widened fallback occurred.
  Reuse the unchanged specialist-approved evidence for native POSIX and
  Windows no-follow reads, scan and metadata failure diagnostics and
  full legacy URL grammar, literal-first resolution and pin semantics,
  after checking source equivalence and the current negative and CI
  results. Flag any new or stale security concern requiring investigation.

The original map remains SHA-256
`cc4ff2584838e5a69bb045fc1c82d24f638381a94f9037391632639b191f3cd7`.
It authorizes exactly #38's and #40's original flat SHA-256 pins,
whose original digests are in current verification. #42 has no mapped
pins. The map and migration ledger remain historical evidence of the
original cutover. The approved current workflow guide records #42's
subsequent ordinary rename. Read the original link companion and the
new explicitly recorded navigation together.

All five reviewers require fresh approvals bound to the common brief,
new source and revision 4 plan. Use independently verified OpenAI
`gpt-6.2-sol` at high effort for each reviewer. Keep independent council
reports private until all three are final; retain the original reports
and use a separate synthesis worker. Unresolved failures or missing
required evidence block approval. Any further rework after this single
additional authorized attempt must be escalated to the owner.

## Remaining publication gate

After synthesis, require fresh independent final review classification
and a separate human review brief before merge approval. Reconfirm main
and inventory, and stop on drift of affected evidence. Confirm that the
GitHub strategy permits a merge commit for PR #43. AC-011 and V-008 are
pre-merge retention checks. Upon separate human approval and actual merge,
the publication worker must perform the
[approved canonical fresh-clone verification](../../../plan.md#verify-the-published-history-after-merge)
and record canonical remote, merge commit, main tip, exact source ID,
ancestry and both original approved flat path SHA-256 values. Keep ticket
completion pending until verified. Escalate missing or failed evidence
to the maintainer and repeat after repair.

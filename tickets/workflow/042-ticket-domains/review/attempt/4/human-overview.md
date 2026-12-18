# Review overview for PR #43 · Revision 4

## Why this matters

Contributors need a predictable place to find past tickets and reviewers
need to verify past approval evidence even after paths move. Grouping
21 tickets by their primary domain makes browsing easier. Looking up an
issue number also avoids memorizing directory names.

## What changes

Run `workflow find 42` or `workflow find 042` to get
`tickets/workflow/042-ticket-domains` offline. This is the shorter #42
basename the owner requested after the original grouping. All 100 #42
paths moved with identical modes and 99 identical blobs. Only its live
slug and issue directory fields changed for the rename. Its stable ID,
approval binding and archived plan remain verifiable. Existing explicit
path commands still work. The exact original map and pre-move snapshots
survive both moves. [Approved plan](../../../plan.md) ·
[Identity and verification](../../../implement/attempt/4/verification.md) ·
[Historical navigation](../../../implement/attempt/4/rename-links.md)

## What to review

Does the grouped structure and shorter name make tickets easier to find
while preserving earlier approvals? All three independent council reviewers
passed all 16 criteria. Both specialists approved, all 12 checks passed
and classification confirmed Elevated with sufficient council coverage.
The fourth attempt focused on the rename and reused approved evidence
for unchanged behavior. The Linux suite passed 628 tests with one
native Windows test skipped on Linux. All five hosted jobs passed,
including native Windows, on reviewed source `ceaa457f616c4815fee70047b7f0a32ae9c9d592`.
[Synthesis](synthesis.md) · [Final classification](classification/1.json) ·
[Hosted run 50208773547](https://github.com/patrickmediodia/workflow-kit/actions/runs/50208773547)

The #31 historical evidence archive remains unavailable and four older
#40 link destinations were already unavailable before grouping. Companion
links explain them and the frozen revision 3 archive exceptions. The
rename introduced no new broken link pair. Both inverse migrations were
rehearsed in isolation. Future reversal must preserve later frozen work.
[Original companion](../../../implement/attempt/3/migration-links.md) ·
[Rename companion](../../../implement/attempt/4/rename-links.md)

## Merge decision

Recommendation: approve merging [PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
with a merge commit once the publication worker confirms published
artifact links, current PR head CI, canonical main and inventory, and that
the reviewed source is unchanged. Separate human merge approval is pending.

After the actual merge, a fresh full canonical clone must prove the original
flat source `99dba52a95ed27e10c46e6d3038a7f7010fbaeba` remains an ancestor
of main and both approved flat-path digests for #38 and #40 match.
Pre-merge evidence passed. Keep completion pending until this mandatory
post-merge verification passes.
[Detailed review](../../../review.md) ·
[Post-merge procedure](../../../plan.md#verify-the-published-history-after-merge)

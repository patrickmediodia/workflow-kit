# Review dispatch handoff · Revision 3, attempt 3

All five reviewers use [brief.json](brief.json), SHA-256
`de26feec75c86ad83dc4d8d6ead2f4e1e84a33196824aba5852029cbe6d9148d`.
Review [PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
for [issue #42](https://github.com/patrickmediodia/workflow-kit/issues/42)
at `e6ba1dae6edcca4cbee669ecaf2dd9e31bc46b8a` against the trusted canonical
`main` at `602fbf74b5473132da468b89ccc28b386724b750`.
The refreshed exact flat migration source is
`99dba52a95ed27e10c46e6d3038a7f7010fbaeba`, retained in candidate
history. The move map SHA-256 is
`cc4ff2584838e5a69bb045fc1c82d24f638381a94f9037391632639b191f3cd7`.

The host verified OpenAI `gpt-6.2-sol` at medium reasoning effort for
review brief session `01a286d0-e269-7e92-88fd-e8c212b8b995`.
Implementation attempt 3 and approved self-review are at evidence
commit `9df2290d6371d5fec76542d7effce02e604069af`. The host confirmed all
self-review outcomes passed, v1 validation succeeded and
`dispatch-reviews` was the sole ready step. The reviewed implementation
is the PR candidate above.

| Record | SHA-256 |
| --- | --- |
| [Approved rendered plan](../../../plan.md) | `c55e7e63a19926eb37e0bafacc0ef7fe0dbf573c8f1df52a53e423681b91fd4e` |
| [Acceptance criteria AC-001 through AC-015](../../../plan/acceptance-criteria.json) | `68d181c6e37df0df54971d9a7e9346552dbef17881a36f95e85128f952a23189` |
| [Technical plan, including V-001 through V-011 definitions](../../../plan/technical-plan.json) | `284c1be8acc509195fc5384c4f80abc07e45141b688c2cc5db99b7742417d086` |
| [Elevated risk assessment](../../../plan/risk-assessment.json) | `9bca3fcda2819f053cd334a6de9a14eb29522b194610161c1374c8fd953e6389` |
| [Issue binding and revision 3 synchronization](../../../plan/issue-binding.md) | `7cd5e812f88d37bba11dc0b56145e0e1dc37f9271c2bd6800cc0c9b44a49e59f` |
| [Implementation summary](../../../implement/attempt/3/summary.json) | `bc53bcf5c376165eb16bb1b0456c1f16aa36835beee9846a4572a0ead48ce715` |
| [Implementation self-review](../../../implement/attempt/3/self-review.json) | `c70a483cd6e7f96454afdb2a1462d5ed8e972e0028ecb63e0d34f5b590048efb` |
| [Required check results V-001 through V-011](../../../implement/attempt/3/checks.json) | `1c1ea50214400d8eeeba4902b0bd52da7952e729590f69c5b14025c98a182d1f` |
| [Verification](../../../implement/attempt/3/verification.md) | `8bbb84c0e1683ad106ab87f2147fdef6232d150e78f6c8fdaf1be4158a3a8874` |
| [Hosted checks](../../../implement/attempt/3/hosted-ci.md) | `dc66ec9c687697213b7821cfcf1b754e9dd09104c4f0c5443858bd1af16f2a29` |
| [Migration ledger](../../../implement/attempt/3/migration-ledger.json) | `df5f556b2d76351d5f02ad42f55d219736152f38a67b00550e35f26a789f6e70` |
| [Inventory delta](../../../implement/attempt/3/inventory-delta.txt) | `2680da0c592e49f71a411cbe6d871a6434cb6f14c853dc34fbbfc644e3081450` |
| [Migration links](../../../implement/attempt/3/migration-links.md) | `189771b5432b27e5f3651cd8fdfb69a8b57bcce2db683be8b2fdf43989c15cbd` |
| [AC-007 remediation](../../../remediation.md) | `3cd2da73c2a52a25ea20ddda3749ce32fe6ddccf9bbfc367bd623b77d946ffd0` |
| [Prior attempt 1 synthesis](../../../review/attempt/1/synthesis.json) | `5011a03374f7434143a79775795c6e3aafd9e63c70b93471695b07628d6ac7d8` |
| [Prior attempt 2 synthesis](../../../review/attempt/2/synthesis.json) | `2c84558ea0d96760e00074b1efc28c1f40f06c0c7453ba17b66d1744e528695e` |

## Why review was renewed

The two prior council attempts requested changes and remain archived.
[Attempt 1 synthesis](../1/synthesis.json) required native Windows
filesystem safety, complete legacy URL validation and correct historical
link anchors. The implemented changes introduced native no-follow
operations and corrected legacy URL authority and ports, control
characters and the companion links. [Attempt 2 synthesis](../2/synthesis.json)
identified residual malformed URL escapes, omitted scan paths on Windows
failures and a blocking v1 merge-approval conflict with former AC-016.
The [remediation](../../../remediation.md) documents the first two fixes.
The revised implementation verifies the complete URI grammar, preserves
the affected scan path even after a candidate was located, and adds
regressions including native Windows diagnostics. Verify AC-007 afresh.

The approved revision 3 plan moves the pre-merge retention proof into
AC-011 and V-008, with the actual post-merge canonical fresh-clone
procedure mandatory as a separate operational step. Former AC-016 and
V-012 are superseded by that approved revision, leaving 15 criteria
and 11 required checks. The original revision 2 issue binding and all
earlier evidence remain. The publication worker synchronized the open
issue before implementation.

Canonical main added #44. The refreshed exact flat source contains
21 roots and 407 files, including all 404 prior paths and the three
metadata-free #44 files. Verify the workflow domain assignment, retained
skills README, the entire map and both inventory directions. The map
still authorizes exactly the two original flat repository SHA-256 pins
from #38 and #40. Confirm the approved revision 3 evidence distinguishes
the 12 evolved #42 files, preserves earlier decisions and archived
planning inputs, and accounts for intentional additions and live edits.
The #31 missing archive and four missing legacy #40 destinations were
pre-existing and documented in the migration links companion.
Verify historical #005 anchors and the new revision 2 archival links,
and examine the isolated inverse migration and the treatment of later
frozen records.

The six required locked local checks passed in order against the exact
reviewed candidate, with 628 pytest passes and one native Windows test
skipped on Linux. The isolated wheel was installed and exercised outside
the source tree. All five hosted jobs passed on the exact reviewed source,
including the native Windows Server 2025 NTFS and installed-wheel job.
[Hosted Checks run 50202667339](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339)
· [Native Windows job 154827538960](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827538960)

## Reviewer scope

- Three fresh council reviewers independently assess AC-001 through AC-015
  against [revision 3](../../../plan.md) and V-001 through V-011.
  Each reports per-criterion outcomes and reproduction evidence and keeps
  their report private until all three are final.
- The migration-integrity specialist assesses the 21-root, 407-file
  one-to-one map, both inventory directions, modes, frozen digests,
  live and historical link destinations and anchors, #44 additions,
  #42 approved revision evolution, the inverse migration and V-008
  retention evidence. Verify the map's exact source commit is an
  ancestor of the reviewed head and each approved flat repository pin
  exists at that commit with its original SHA-256, including #38 and #40.
- The security specialist assesses contained filesystem reads on POSIX
  and native Windows, untrusted directory and metadata inputs including
  full legacy URI and scan failures, literal read precedence, exact
  digest authorization, map destination containment and literal commit
  semantics. Verify the new AC-007 regressions.

All five require fresh approvals tied to the same brief, plan revision
and reviewed source. Use one verified provider across the council and
specialists. Keep original reports unchanged and reconcile their findings
through a separate synthesis worker. A missing required check or
confirmed defect blocks approval. Review rework or reclassification
reaching the three-attempt limit requires escalation to the designated
human.

AC-011 and V-008 contain the pre-merge retention gate. The host confirmed
the selected GitHub strategy permits a merge commit. Reconfirm main and
the strategy before separate human approval and merge. After the actual
merge the publication worker must perform the
[approved canonical fresh-clone verification](../../../plan.md#verify-the-published-history-after-merge).
Record the canonical remote, merge commit, main tip, exact source ID,
ancestry and the original SHA-256 values at both approved flat paths.
Keep completion pending until recorded verification passes. On missing
or failed evidence, escalate to the maintainer and repeat after repair.

# Review of #51 · Archive ten early review reports from #31

**Decision requested** — Product owner approval to merge the separate cleanup
PR after required hosted Linux and Windows checks pass. Reviewed source
`c0a8e0576464d1312676f02304bb27a75de968c3`, approved plan revision 1.

## What needs your attention

- **Blocker** — The publication worker must open the cleanup PR targeting
  main and verify the required hosted checks on its head. Cleanup merge
  approval remains pending.
- **Decision** — Approve removal of the ten early reports from the checkout
  with on-demand recovery from Git history, or retain them in the checkout.
- **Risk** — Recovery relies on the reachable
  [main revision](https://github.com/patrickmediodia/workflow-kit/tree/73042aef4675454368b4b972f93349673bcc8d3f/tickets/engine/031-schema-installation/review/attempt).
  All ten reports were restored and checked against the retained synthesis hashes.
- **Awareness** — #31's original separate human merge approval is
  unavailable. The [product owner's archive-only exception](plan/legacy-approval.md)
  covers this historical gap under AC-001. The raw V-005 bundle was already
  [absent from history](../../workflow/042-ticket-domains/implement/attempt/3/migration-links.md#older-broken-links).
  [Retained V-005 evidence](../../engine/031-schema-installation/review/attempt/6/v005-verification.md)
  records passing required outcomes and Fedora x86-64 installed verification.

**Review outcome** — All three council reviewers and the evidence integrity
specialist approved, with no open findings or dissent.
[Verified synthesis](review/attempt/1/synthesis.json) recommends merge.
[Final classification](review/attempt/1/classification/1.json) confirms Elevated.

**Recommended action** — Wait for the hosted checks, then approve the cleanup
merge.

## Overview

The maintainer can read [#31's outcome](../../engine/031-schema-installation/summary.md)
without carrying every review report in the checkout. The cleanup removes
exactly ten reports totaling 126,620 raw bytes from attempts 1 and 2,
preserves the other 60 original #31 files, and adds the summary. The two
syntheses retain their findings, decisions and hashes. Recovery uses either
pinned report directory linked by the summary and the corresponding
synthesis SHA-256. All ten files have been recovered byte-for-byte. There
are no changes to runtime components or data flows.

## User stories

- **US-001** As a maintainer, I want to read the outcome of #31 and recover
  earlier feedback on demand so that I can review the decision without keeping
  every report in my checkout.

## Acceptance criteria

All four criteria passed source review. Publication and merge gates remain
pending.

| ID | Result | Evidence |
| --- | --- | --- |
| AC-001 | Pass | [#31 closed](https://github.com/patrickmediodia/workflow-kit/issues/31), [PR #33 merged](https://github.com/patrickmediodia/workflow-kit/pull/33), all four hosted checks passed, no deployment applied, and the missing historical approval is covered by the [archive exception](plan/legacy-approval.md). |
| AC-002 | Pass | [Summary](../../engine/031-schema-installation/summary.md) independently compared with all six attempts and verification [before removal](implement/attempt/1/pre-removal-verification.md). |
| AC-003 | Pass | [Pre-removal checks](implement/attempt/1/pre-removal-verification.md) confirmed all ten reports against main, the pinned tree and retained synthesis hashes. [Scratch checks](implement/attempt/1/verification.md) rejected altered bytes, missing reports, a wrong pin and stale summary. |
| AC-004 | Pass | [Reviewed source verification](implement/attempt/1/verification.md) confirms the exact deletion set, all other original #31 files preserved, and temporary-directory recovery of all 126,620 bytes. Separate hosted cleanup PR verification remains pending. |

## Checks and review evidence

All locked local checks passed, including the wheel build and pytest
(628 passed, one Windows-only skip). Council A independently reran them.
See the [verification log](implement/attempt/1/verification.md) and
[implementation handoff](implement/attempt/1/summary.json).

[Approved plan](plan.md) · [Council A](review/attempt/1/council-a.json) ·
[Council B](review/attempt/1/council-b.json) ·
[Council C](review/attempt/1/council-c.json) ·
[Evidence integrity specialist](review/attempt/1/specialist-evidence-integrity.json)

**Human merge decision** — Pending.

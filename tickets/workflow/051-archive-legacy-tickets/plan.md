# Archive ten early review reports from #31

**Draft revision 1 · Product owner plan approval pending**

## Review overview

Start with #31. [PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
merged with four passing checks. Remove 126,620 bytes of early feedback from
the checkout after verification. Keep both syntheses for their decisions
and hashes. Later escalations link directly to reports and are themselves
pinned. Leave attempts 3–6 intact.

Under `tickets/engine/031-schema-installation/review/attempt/`, select
[1](https://github.com/patrickmediodia/workflow-kit/tree/73042aef4675454368b4b972f93349673bcc8d3f/tickets/engine/031-schema-installation/review/attempt/1)
and
[2](https://github.com/patrickmediodia/workflow-kit/tree/73042aef4675454368b4b972f93349673bcc8d3f/tickets/engine/031-schema-installation/review/attempt/2)
only.
Each contributes `council-a.json`, `council-b.json`, `council-c.json`,
`specialist-offline-validation.json` and `specialist-packaging.json`.

Only #31 summary.md, the ten listed reports and this ticket’s own records. No
conversion, tooling, workflow changes or deployment.

## User stories

**US-001** As a maintainer, I want to read the outcome of #31 and recover
earlier feedback on demand so that I can review the decision without keeping
every report in my checkout.

## Acceptance criteria

**AC-001** (US-001) Confirm #31 closed, PR #33 merged and checks passed.
Verify approvals and deployment applicability. Stop on missing required
evidence, failed verification or unresolved deployment. Distinguish the
pending decision in review.md from the actual merge.

**AC-002** (US-001) Add summary.md to #31 covering the outcome, significant
findings and fixes, gaps, approvals, verification and applicable deployment.
Link the two pinned directories and name all five files in each. Require
independent comparison with the full evidence before removal.

**AC-003** (US-001) Require all ten files to match main, the reachable pinned
tree and their synthesis hashes. A stale summary, broken link, unresolved pin,
missing or altered file or failed validation blocks cleanup.

**AC-004** (US-001) Only a separate reviewed cleanup PR may remove those ten
files. Keep every other existing file unchanged, including syntheses, checks,
approvals, plan, final review and move records. Restore the ten files from the
pin and verify identical bytes in a temporary directory.

## Implementation and verification

**TASK-001** (AC-001, AC-002) Check closure and write the summary with raw
files present.

**V-001** Compare #31, PR #33 and all six attempts with the summary. Check
approval and verification records. Reject missing evidence, incorrect outcomes
and unmet deployment requirements.

**TASK-002** (AC-002, AC-003, AC-004) Independently verify the summary and
recover the reports. Prepare the exact deletion diff for separate review only
after verification.

**V-002** Check ancestry, restore each blob with git show, compare bytes and
SHA-256 against the retained syntheses, and follow links. Test changed bytes,
missing file, wrong pin and stale summary in scratch copies. Check the exact
diff, validate this ticket and run all locked checks before merge.

## Risk and handoff

Elevated because recovery depends on Git history. No migration. Revert the
cleanup or restore the ten files from the pinned tree. Verify the synthesis
hashes again.

Run self-review, all locked checks with wheel build before pytest, three
independent council reviews, evidence integrity specialist review, separate
synthesis and fresh final classification after fixes.

The product owner approved the simple legacy-first direction only. After plan
approval, publish a workflow issue before implementation. Keep raw files on
main through cleanup review. Require human merge approval.

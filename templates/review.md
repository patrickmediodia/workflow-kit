# Review

- Reviewer / role:
- Requested/configured and actual execution settings evidence (see handoff):
- Mode (full / recheck) and reason:
- Current comparison base (commit SHA where applicable):
- Reviewed revision (commit SHA where applicable):
- Actual diff endpoints:
- For rechecks, previous verified report, scope and exact base/head:
- For rechecks, verification of unchanged base, requirements and scope,
  and ancestry from previous head to current head:
- Inputs (requirements, diff, verification evidence):
- Risk and rationale (including changes):
- Verdict: approved / changes requested / blocked / pending

<!-- Assess the actual diff independently. Check correctness, relevant edge
cases and failures, compatibility and regressions, simplicity, coverage and
results of tests, and security or operational impact where relevant. Apply the
agreed risk requirements and any additional requirements for the final risk.
Each reviewer gives a verdict on the assigned assessment. Use pending, blocked
or changes requested while its required evidence or blocking findings remain
unresolved. Human approval remains a separate decision. -->

<!-- Initial review uses the full proposed diff for the assigned scope. Use a
recheck only under the baseline conditions in AGENTS.md. Missing, ambiguous,
incomplete or stale baseline evidence, base changes, rewritten history or
uncertain impact require full review. Keep the assessment pending if the
required full diff is unavailable. For rechecks, inspect the complete
intervening diff and affected context, regression risks and open findings.
Assess whole-change risk. -->

## Evidence

<!-- Cover every AC and applicable INV by ID. Cite current evidence and its
result. Missing or stale evidence is unverified. Record other required checks
and their results. For documentation changes, check for stale snapshots and
broken references. Flag proposed report removals when evidence is inaccessible
from the work record, needed guidance would be lost or affected links would
remain broken. -->

<!-- For any reused result, cite the prior evidence and explain why it remains
valid at the current head. Account for every AC and applicable INV. -->

| ID | Result (pass / fail / unverified) | Evidence |
| --- | --- | --- |
| AC-1 | | |
| INV-1 | | |

## Findings

<!-- Blocking findings are defects, unmet requirements or required evidence gaps
that prevent approval. Resolve them before approval. Advisory findings can be
deferred within the agreed requirements. Record their disposition. -->

<!-- Carry forward unresolved findings from the baseline, with current evidence
and disposition. Fixing one finding leaves unrelated blockers open. -->

| Severity (blocking / advisory) | Location and evidence | Impact | Proposed remedy | Disposition |
| --- | --- | --- | --- | --- |
| | | | | |

## Gaps and follow-up

<!-- List outstanding checks, unverified items, unresolved findings, required
reviews and human decisions. Give the next step for each. Renew affected
reviews, evidence and approvals after edits. -->

<!-- For synthesis, link the independent reports and reconcile disagreements
against the evidence, recording the resulting risk, findings and verdict. The
overall review remains pending until all required reviews are complete and
blocking findings and required evidence gaps are resolved. -->

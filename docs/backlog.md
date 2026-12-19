# Backlog

Ideas to revisit when a project needs them. Scheduled work lives in the
[roadmap](roadmap.md).

## Compare model cost and quality

When we have comparable tickets, look at each role by provider, model and
reasoning effort. Include retries, elapsed time, verified findings and
escaped defects. Did higher effort reduce the total cost of finishing a
ticket? Keep reported costs, estimates and quota usage separate. Leave
unknown costs blank.

## Archive resolved tickets

Detailed proposal for [M3-2.6](roadmap.md#m3-2-6-archive-resolved-tickets).
This future work requires separate approval. Start with eligible legacy
tickets, using manual evidence checks without converting them to v1. Then
simplify draft validation and support closure validation for structured
tickets. Both phases must satisfy the following eligibility conditions.

Commit raw attempts alongside active work. At closure, keep the final plan
(`plan.md` or its successor), final review (`review.md`) where produced,
approvals, verification and `summary.md` in the ticket. Summarize the outcome, significant findings and fixes, remaining
gaps and applicable deployment results. Use immutable commit and path links
to raw reports in Git. A single commit and directory can cover several
reports if each report can be identified and verified.

Work intended for merge must have merged and passed verification before
cleanup. For abandonment, record why work stopped and which steps were never
reached. Only merged work requiring deployment needs [M9](roadmap.md#m9--coordinate-remediation-and-deployment)
evidence or equivalent documented manual evidence of the deployment target,
result and successful verification. Missing, incomplete or failed deployment
verification blocks cleanup of that work. A verified merge with no deployment
and a documented abandonment need no M9 evidence.

Verify the summary against the full actual evidence before removing any raw
reports. Check that every original report is reachable from `main` at the
cited commit and path, including after squash merges or abandonment, and that
the bytes match. A missing or altered report, mismatched or unverified summary,
failed validation, broken link or unresolved pin blocks cleanup. Prefer merge
commits to preserve evidence. Keep raw files until a separate cleanup pull
request has passed review, including when the original work was squash-merged.
The aim is a clean working tree and readable history. Git storage is acceptable.

After the legacy phase, simplify validation of superseded drafts. Allow an
unused `plan/technical-plan.json` and rendered `plan.md` to be absent only
together and only if neither output was pinned or used. Keep the pre-render
boundary and validate the five earlier records, identities, links, coverage,
approval replay and research reuse. Never return a partial plan index. Active
handoffs and any revision used by a plan decision (including rejection or
withdrawal), issue, later gate or bound attempt require the complete plan.
Single-file losses also fail validation. Loss of both unused, unpinned
outputs is indistinguishable from never creating them. Git preserves prior
versions.

Keep structured tickets intact until validation supports closure evidence.
Before archiving a structured ticket, verify the complete active evidence
with full validation. Before merging cleanup, validate the proposed closed
ticket with the verified summary bound to the final decision, ticket, plan
revision, reviewed source, required approvals, verification and immutable
evidence references. Resolve those references in Git. Reject stale summaries,
wrong source revisions, missing final approval for merged work or broken
bindings. Support closed tickets without local raw attempts without rerunning
every intermediate review. Intermediate reports remain available for
inspection on demand.

Use the existing grouped ticket paths, the [domain move map](../tickets/moves.json)
and the [#42 rename companion](../tickets/workflow/042-ticket-domains/implement/attempt/4/rename-links.md).
Check historical links and commit pins in their original cited Git trees.
Preserve frozen references. A missing flat repository SHA-256 pin can use a
grouped file only for an exact mapped path and digest match. Unresolved pins,
broken historical links and changed evidence block cleanup.

## Harden local schema resolution and ZIP recovery

The fixes for these three regressions from [issue #31](https://github.com/patrickmediodia/workflow-kit/issues/31)
are in review in [PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33). Record them as resolved after verifying the merge.

- Preserve empty URI path segments during schema reference resolution. Use
  distinct local schemas for paths that differ only by an empty segment and
  verify that each reference selects its intended schema.
- Handle an interrupted ZIP member read with an error that names the schema
  and says that the read failed.
- Report an unavailable ZIP archive during initial resource lookup with a
  package-relative error before reading any ticket.

Include URI conformance tests and installed-package checks for both ZIP
cases in the verification evidence. Confirm that validation succeeds
again after restoring the archive.

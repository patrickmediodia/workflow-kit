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

Keep all raw evidence until the ticket is merged and verified, including
deployment where applicable. For abandoned tickets, record why work stopped.
Before archiving any ticket, verify that every raw report is reachable from
`main`, including reports for abandoned tickets.

Keep `plan.md` and the final `review.md`. Write and verify `summary.md` before
removing any raw reports from the working tree. The summary should include the
final verdict, each attempt's findings and fixes, approvals, verification and
deployment results where applicable, and immutable commit links to the raw
reports.

Prefer merge commits for preserving the evidence, followed by a separate
cleanup pull request. Never remove raw reports in the same pull request that
squash-merges the evidence. Before cleanup, verify that pinned references still
resolve and that validation passes. The aim is a clean working tree and
readable history. Git storage is acceptable.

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

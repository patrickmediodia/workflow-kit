# M3-2.6 scheduling

Revision 4 uses [main at dfacf9a](https://github.com/patrickmediodia/workflow-kit/tree/dfacf9aaf1981a9b60f8a08c6e988654e075376b).
The owner approved refreshing the two validation milestones and scheduling
legacy archiving before structured support. See the [research](research.json)
for the merged PRs. Roadmap order groups related work. M3-2.75 already shipped.

## Proposed roadmap changes

Check M3-2.5A and replace “open PR #33” with “PR #33”. Check M3-2.5B
and append [PR #39](https://github.com/patrickmediodia/workflow-kit/pull/39).
Preserve the research link. Insert this item before M3-2.75.

```markdown
- [ ] <a name="m3-2-6-archive-resolved-tickets"></a>M3-2.6 · [Archive resolved tickets](backlog.md#archive-resolved-tickets).
  First, archive eligible legacy tickets after manual evidence checks.
  Then simplify draft validation and check closure evidence before archiving
  structured tickets. M3-2.5A supplies packaged schemas and M3-2.5B
  separates validation policy and shared Git operations. Neither phase
  needs to wait for M3-3 through M3-5 or M4.
  Require separate approval and a reviewed cleanup PR. For required
  deployments, use [M9](#m9--coordinate-remediation-and-deployment)
  evidence or equivalent documented manual verification.
```

## Tracked backlog proposal

Keep the Archive resolved tickets heading and link to
`roadmap.md#m3-2-6-archive-resolved-tickets`. Identify this section as
the detailed proposal for scheduled work. Preserve the historical M8
anchor `m35--try-distribution-in-a-consuming-project` on the roadmap.

Apply the [eligibility tests](acceptance-criteria.json) to both phases.
Keep the current plan even if its filename changes. Legacy tickets can
use manual evidence review without conversion to v1. While active, commit attempts
alongside the work. At closure check the summary against the full ticket
and link the exact reports in Git. A single commit and directory can cover
several reports. Keep raw files until the separate cleanup review passes.

After legacy cleanup, simplify draft validation within M3-2.6. Only allow
the missing pair for superseded drafts with neither output pinned or used.
Even rejected or withdrawn plan decisions require full evidence. Validate
the five earlier records, identities, links, coverage, approval replay and
research reuse. Never return a partial plan index. Keep full validation
strict for single-file losses and bound implementation or review attempts.
Keep the pre-render boundary. Losing both unused, unpinned outputs is
indistinguishable from never creating them. Git preserves prior versions.

For structured tickets, verify the complete active evidence first. Check
the proposed closed ticket before merging cleanup. It must still bind the
summary to the final disposition, plan, reviewed source, approvals and
checks. Resolve immutable references in Git. Inspect intermediate reports
on demand. An abandoned ticket records why it stopped and which steps
were never reached.

Use the existing grouped directory and the [domain map and rename
companions](https://github.com/patrickmediodia/workflow-kit/blob/dfacf9aaf1981a9b60f8a08c6e988654e075376b/docs/workflow.md#domain-directory-map).
For example, the original map predates the rename to
`tickets/workflow/042-ticket-domains/`. Check historical links in the
cited Git trees. Never rewrite frozen evidence to use current paths.
A missing flat repository SHA-256 pin can use a grouped file only for
an exact mapped path and digest match. Broken references block cleanup.

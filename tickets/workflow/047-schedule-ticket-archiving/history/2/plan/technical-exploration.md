# M3-2.6 scheduling

Revision 2 supersedes the M3.5 proposal. The product owner approved the
[research direction](research.json) in conversation. The [first draft](../history/1/ticket.json)
stopped before the technical plan and rendered plan. Its original records
remain unchanged. The validator expects both missing files even for an
incomplete historical revision.

## Proposed insertion in docs/roadmap.md

Insert this item immediately after M3-2.5B, before the existing M3-2.75 item.

```markdown
- [ ] <a name="m3-2-6-archive-resolved-tickets"></a>M3-2.6 · [Archive resolved tickets](backlog.md#archive-resolved-tickets).
  Start with eligible legacy tickets. Then teach validation to resolve
  archived evidence before archiving structured tickets. M3-2.5A and
  M3-2.5B simplify this work. It can proceed before M3-3 through M3-5
  and M4. Coordinate with M3-2.75 so cleanup and domain moves never
  overlap on the same files. Preserve historical links.
  Require separate approval and a reviewed cleanup PR. For required
  deployments, use [M9](#m9--coordinate-remediation-and-deployment)
  evidence or equivalent documented manual verification.
```

## Backlog and migration

Under [Archive resolved tickets](../../../docs/backlog.md#archive-resolved-tickets),
link back to `roadmap.md#m3-2-6-archive-resolved-tickets`. Keep the detailed
[eligibility tests](acceptance-criteria.json) there. Distinguish the
current plan by purpose so a future filename change cannot narrow retention.
Keep the [historical M8 link](../../../docs/roadmap.md#m35--try-distribution-in-a-consuming-project)
intact.

A legacy ticket can use manual evidence review without conversion to v1.
For structured tickets, prove validation can replay the archived evidence
and reject missing or changed bytes before removing local reports. For any
overlap with domain migration, finish one change first, refresh the other
against the merged tree and recheck paths, original commit links and pins.
Neither initiative controls the other's scope or approval.

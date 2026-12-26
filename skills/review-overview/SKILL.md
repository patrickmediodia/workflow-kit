---
name: review-overview
description: Write a short introduction for a reviewer explaining why a change matters, what changes and where to focus. Invoke explicitly to orient a reviewer using the agreed requirements and current evidence.
disable-model-invocation: true
---

# Give the reviewer the context

Tell a reviewer why the change matters, what changes and where to look.

## Prepare

1. Gather the agreed issue or work record, the plan, the assigned review scope,
   the change and its evidence. Follow `AGENTS.md` and the project's review
   rules. A worker reads what its brief names. Otherwise, follow
   `workflow/README.md`.
2. Note the revision under review: the commit SHA and any uncommitted changes.
3. Read the whole work record, including every page of comments or equivalent
   records.

To settle what was agreed:

- If the issue body is kept current, start from it, and check that it holds
  every approved change still in effect. Use the comments for history and
  approvals, and do not reapply older changes.
- Otherwise, combine the original scope with the approved amendments, keep what
  they do not change and cite them.
- Leave a missing, conflicting, inaccessible or unapproved change unresolved,
  and flag it to the orchestrator, or to the user if there is no orchestrator.
- Keep evidence about the current diff apart from results for earlier revisions
  and from requests for more scope.

## Write

By default, give a high-level overview. The whole introduction is just a few
sentences, with no headings, tables or lists. It covers these two parts.

- **Why this matters.** Start with one sentence in everyday words: who benefits
  and what gets easier. Give the problem and its cost in the reader's terms.
- **Overview.** Say how the change helps, what it must keep working for the
  people who depend on it, and where this reviewer should focus. Fold in the
  relevant checks, and any material risks, advisories and evidence gaps within
  the scope.

When the person asks for more depth, give either of these, within the scope. Use
headings, tables and lists only then, with descriptive headings.

- **How the components interact:** responsibilities, changed interfaces, data
  exchanged, side effects, failure behavior and recovery.
- **End-to-end walkthrough:** one concrete action, step by step, to a result
  that can be seen, including a meaningful failure and the recovery where
  applicable.

At every depth:

- Link the issue or record, the plan and current evidence for each material
  claim, as far as scope and confidentiality allow. Keep detailed results in
  their reports.
- Keep expected results apart from verified ones. Missing, stale or inconclusive
  evidence, or evidence for another revision, is unverified. Name the gap.
- Describe only what exists or is explicitly proposed.
- Make each part add something new. Skip what a simple change does not need.

## For an independent review

- Do not show this reviewer other reviewers' conclusions, findings or synthesis
  until they have made their own assessment.
- Give neutral facts about the agreed change and its revision, from the
  permitted requirements, diff and verification evidence. Include no link or
  reference that exposes a peer's conclusion.
- If a controlling amendment or another source would expose one, do not just
  leave it out. Ask the orchestrator, or the user if there is none, for a safe
  reference or excerpt, and flag the citation gap privately.

Leave required reports and approval decisions to their assigned roles. This
skill gives no permission to change work records, publish, approve or merge.

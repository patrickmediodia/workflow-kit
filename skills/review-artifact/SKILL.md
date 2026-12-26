---
name: review-artifact
description: Prepare or refresh a human-facing decision brief for a reviewed revision using the agreed requirements, implementation and review evidence. Invoke explicitly when preparing a human decision.
disable-model-invocation: true
---

# Prepare the human review

## Prepare

1. Gather the agreed issue or work record, the plan, the reviewed revision, the
   implementation handoff, the required checks and the required review reports.
2. Follow `AGENTS.md` and the risk, verification, review and approval rules. A
   worker reads what its brief names. Otherwise, follow `workflow/README.md`.
3. Note the reviewed revision: the commit SHA and any uncommitted changes.
4. Read the whole work record, including every page of comments or equivalent
   records.

If a user started this skill and there is no orchestrator, act as the
orchestrator wherever this file names one, and give the brief in this
conversation. Do not write to the pull request or work record, even where a step
says to record something there, unless the user asks you to.

To settle what was agreed:

- If the issue body is kept current, start from it, and check that it holds
  every approved change still in effect. Use the comments for history and
  approvals, and do not reapply older changes.
- Otherwise, combine the original scope with the approved amendments, keep what
  they do not change and cite them.
- Flag a missing, conflicting, inaccessible or unapproved change as unresolved.
  If it leaves a mandatory requirement or its evidence uncertain, that is a
  blocker. Report it to the orchestrator.
- Keep evidence about the current diff apart from results for earlier revisions
  and from requests for more scope.

To use the reviews:

- One independent review is enough when the rules require only one.
- Several reports need a combined result. Below Critical, the orchestrator
  combines them, or a synthesizer if they conflict. At Critical, a synthesizer
  does. "Synthesis and review disposition" in `workflow/review.md` says how.
- If a required review or combined result is missing or is for another revision,
  report that to the orchestrator. The brief stays pending until it is fixed.

## Write the brief

Adapt the [template](assets/review.md), and link to the actual records and
reviewed revisions with durable links. Replace all sample content, and leave out
sections that do not apply. If a file is requested, use the authorized
destination.

Start with the decision requested and its revision, then what needs attention,
the review outcome, readiness and the recommended action.

### What needs your attention

Use short bullets in this order, and leave out empty categories. Link evidence
for each item, or name what is missing.

- **Blocker.** Give the owner, remedy and evidence or gap for each of these:
  - every failed or unverified mandatory criterion (AC) and applicable invariant
    (INV), by ID, including those that need a human's judgment
  - unresolved blocking findings
  - missing required reviews or combined result
  - failed or missing required checks
  - stale, inconclusive or mismatched required evidence

  An unverified criterion that the agreed plan or issue assigns to a later pull
  request, or to a check after deployment, is not mandatory for this decision.
  List it under Risk, with its ID and where it will be checked.

  Ask the orchestrator to verify the publication requirements for this decision,
  and to record the result in the pull request or work record.
- **Decision.** Ask the designated human a specific question, with the options,
  material trade-offs and consequence of each choice. Put a judgment that would
  clear a blocker in that blocker.
- **Risk.** Say what could go wrong, for whom, and any mitigation. Name the
  limits of verification, even if they do not block the merge.
- **Awareness.** Material context that needs no action.

Put breaking changes, migrations, irreversible effects, material trade-offs and
reviewer disagreements in these categories. Say how each disagreement was
settled, or what dissent remains and what was done about it. Do not discuss these
items again elsewhere in the brief. The results table still gives each ID and
result, and the review outcome and decision readiness may name a blocker by its
ID, without explaining it again.

Write "Only the merge decision remains." instead of the bullets only if all of
these are true:

- Merge is the requested decision.
- There is nothing else to flag.
- Current evidence shows that every required check, review, publication
  requirement, criterion and applicable invariant passed. Reviewers' verdicts
  alone do not show this.

### Outcome, readiness and recommendation

- Give readiness for the requested decision separately from the reviewers'
  verdicts. If a blocker remains, mark readiness pending and recommend waiting,
  even if all reviewers approve.
- Keep these short.

### Explanation

Then explain the change in layers, so that the reader can stop early:

- **Why this matters:** one sentence in everyday words on who benefits and what
  gets easier.
- **Overview:** the approach, key design choices, behavior that is kept and
  where to focus.
- **How the components interact:** responsibilities and boundaries, changed
  interfaces, inputs, outputs, data exchanged, side effects, failure behavior
  and recovery.
- **End-to-end walkthrough:** one concrete action from trigger to a result that
  can be seen, including a meaningful failure and the recovery where applicable.

Make each layer add something, and scale it to the change. Where diagrams help,
draw this change's data flow and interactions, and label each connection with
the data or operation. Describe only what exists or is explicitly proposed. Keep
intended behavior apart from verified results, and name evidence gaps.

If the human asks for more component or walkthrough detail, give it within the
review scope, and keep the brief's decision information and evidence intact. At
every depth, leave out what independent review keeps confidential, in excerpts
too.

### Results and records

- Keep the agreed IDs and wording of user stories, criteria and invariants. Say
  which invariants you leave out as not applicable, and why.
- Report every criterion and applicable invariant as pass, fail or unverified.
  Pass needs current evidence of the result, and fail is current evidence that
  it is not met. Anything else is unverified, including a pass that is only
  claimed. A waiver alone is not a pass.
- Link the evidence or name the gap for each result. Keep failures and
  unverified results visible, even if the reviewers approve.
- Link the issue or record, amendments, plan, implementation handoff, required
  checks (including publication checks), review reports and combined result.
  Record check results and gaps. Keep detailed evidence and dispositions.
- When you refresh a brief, keep all earlier human decisions with their
  revisions and evidence. Record a new decision only when the designated human
  makes it, separately from your recommendation.

## Finish

Check that the summary, results and review evidence agree. Check links, diagram
syntax, the revision, that every criterion, invariant and check is covered, that
every unresolved mandatory ID is among the blockers, and that no earlier
decision is lost.

Return the brief, or the path of an authorized file, and any unresolved
conditions to the orchestrator. This skill gives no permission to change work
records, publish, approve or merge. A worker other than a publisher does not
change work records, publish or merge, and no worker approves, even if its brief
says to. Say in your reply what you left undone.

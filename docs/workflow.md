# Software development workflow

This is the intended default workflow. The [CLI example](../examples/README.md)
shows how to inspect readiness and generate diagrams. The host handles risk
profiles, dispatch, approvals and ticket updates.

Ticket directories use the GitHub issue number padded to at least three digits.
Pull requests share that sequence. [PR #2](https://github.com/patrickmediodia/workflow-kit/pull/2)
closed issue #1, so the next issue has directory `tickets/003/`.

**Bootstrap exception.** [Ticket 001](../tickets/001/plan.md) is a manual
documentation example. Its planning handoff has no recorded formal approval.
Future tickets must follow the approval gates below.

## Who does the work?

The **main session only orchestrates**. It identifies ready steps, dispatches
workers, collects their summaries and presents decisions to people. Workers
execute every stage or step, persist ticket updates, run verification and
publish issues and pull requests through GitHub. Humans retain approval authority.
The host provides the agents. Workflow Kit defines what each worker needs and
what counts as completion.

- **Dispatch** a separate worker session per stage or step. Give it the ticket
  and revision, assigned step, relevant instructions and skills, prerequisite
  artifacts, allowed scope, expected outputs and completion checks. If a
  configured skill is missing, report the path and pause the affected work.
- **Work independently** when dependencies permit. For example, after research
  approval, one worker can draft user stories while another explores the
  technical approach. Assign separate output files to avoid conflicting edits.
- **Return** artifact paths, changes, decisions, check results, unresolved
  questions and the next decision needed. Persist the handoff in the ticket
  directory so a new session can resume without chat history.
- **Respect host limits.** If the host cannot spawn workers, hand off to a
  separate session manually. A required independent review stays pending until
  a fresh reviewer is available. Only a designated human can grant human approval.

## Plan

1. Inspect the existing system. Establish the problem, intended users, desired
   outcome and scope. Identify assumptions and assess risk early.
2. Research reuse, existing solutions, standards and trade-offs in proportion
   to the change. Present findings, sources and a recommendation to the product
   owner **before drafting requirements**. Record the agreed direction.
3. Resolve questions that affect scope or behaviour. Give each story a stable
   ID and use “As a [role], I want [goal] so that [benefit].” Review stories
   for independence, negotiability, value, estimability, size and testability.
4. Link each acceptance criterion to its stories. Specify observable rules or
   Given/When/Then examples, including relevant boundary and failure cases.
   Map implementation tasks and verification methods to the criteria.
5. Reassess risk against the proposed solution. Resolve blocking questions,
   present the rendered plan and obtain product owner approval. Publish the
   agreed ticket as a GitHub issue before implementation.

### Risk changes which steps are required

Record change type, compatibility, affected consumers, reversibility, impact
and rationale. A documentation edit can still affect critical operations.
Investigate unknown compatibility before assuming a change is safe.

The following mappings illustrate the design. Projects define their own
profile membership and approval rules.

| Profile | Example change | Example work required |
| --- | --- | --- |
| Lightweight | Fix a README typo | Check the text and links, then self-review |
| Standard | Add an optional field | Run compatibility tests and independent review |
| Elevated | Remove a public field | Assess migration, plan rollback and review affected consumers |
| Critical | Irreversible data migration | Add specialist review and explicit deployment approval |

Steps without profile restrictions apply to every ticket. Select the applicable
steps and check their dependencies before dispatch. Report missing prerequisites
or cycles instead of silently skipping work. If scope expands, reassess the
profile and add newly required steps before proceeding.

## Implement

Work on the issue branch from the approved plan. Record changed files, decisions,
deviations and check results in the implementation handoff. The implementer
self-reviews the actual changes. A failed required check keeps the step incomplete.
Return a material requirements change to planning for a decision.

## Review and test

When the plan requires a review council, the host coordinates these steps.
Keep evidence under `tickets/<id>/review/` so a fresh session can verify it.

1. **Freeze the inputs.** After self-review, identify the implementation by
   commit or file digest. Record the plan revision, acceptance criteria,
   implementation handoff and required checks in a shared brief.
2. **Run independent reviews.** Give three fresh reviewers the same brief,
   revision and checks. Each evaluates every criterion. Keep reports private
   until all three are final, then preserve each original JSON report unchanged.
   Record reviewer identity, attempt, revision and verdict. For each criterion
   record pass, fail or unverified, with evidence, reproduction steps and gaps.
3. **Obtain specialist verdicts.** For risks identified in planning, dispatch
   separate specialists against the same revision. They may work concurrently
   with the council. Record each scope, verdict and evidence separately.
   [Ticket 005](../tickets/005/plan.md) requires security review of untrusted
   inputs, Mermaid injection and document updates.
4. **Reconcile findings.** A separate worker verifies revision and coverage,
   groups matching findings and reproduces disputed cases. A concern raised
   once still needs investigation. Record the evidence, disposition and any
   dissent in a synthesis report. A confirmed defect or missing required
   evidence blocks approval regardless of how many reviewers flagged it.
5. **Check the decision.** Require three current council approvals and every
   required specialist approval.
6. **Prepare the human review.** Assign a worker to write the
   [review brief](#prepare-the-human-review) from the verified synthesis.
   Link it from the pull request and include checks, gaps and disagreements
   there. Obtain human merge approval separately.

Each verdict applies only to its reviewed inputs.

- **Approved** satisfies that review. Other required checks still apply.
- **Changes requested** sends findings to the implementer for revision.
- **Blocked** identifies the missing prerequisite or decision.

When an input changes, mark dependent reviews and approvals stale and repeat
affected checks. Preserve earlier findings and attempts. At the configured
`maxAttempts` limit (three attempts for the council process here), stop
automatic rework and escalate to the designated human
with outstanding findings, attempted fixes, disagreements and next options.
Exhausting the limit never grants approval.

### Prepare the human review

At `prepare-review`, the host assigns a worker agent to write
`tickets/<id>/review.md` for the person deciding whether to merge. Start with
the decision requested, the reviewed revision and the user stories it serves.
Link to the plan, the verified synthesis and the original review reports.

- **How it works.** Explain how the changed components interact. Include a
  short Mermaid flowchart showing the components and the data they exchange.
  For each changed interface, describe the inputs, outputs and error behavior.
- **Typical interaction.** Use a Mermaid sequence diagram to trace one
  representative request from the caller through those components to the
  response. Name the actual operations and messages.
- **Verification.** For every acceptance criterion, report pass, fail or
  unverified and link the supporting checks or evidence. Explain any risks,
  unresolved findings, reviewer disagreements and gaps in coverage.
- **Decision.** Give the recommendation and any remaining conditions. Keep
  human approval pending until the designated person decides. Refresh the
  brief if the reviewed revision or evidence changes.

## Deploy

When deployment applies, confirm the required reviews, checks and human gates
for the revision being released. Record the version, target environment,
deployment result and verification evidence. If verification fails, keep the
step incomplete and follow the agreed recovery or escalation plan.

# Software development workflow

This is the intended default workflow. The CLI shows help and version only,
so people and agents coordinate these steps manually.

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

Reviews are ordinary steps. Independent reviewers examine the implementation
and criteria with fresh context after self-review. Code and specialist reviews
can run concurrently. Record evidence against each criterion and preserve
untested cases in the linked pull request.

Each reviewer records a verdict and actionable findings against the reviewed
revision. An approval applies only to those inputs.

- **Approved** satisfies that review. Other required checks still apply.
- **Changes requested** sends findings to the implementer for revision.
- **Blocked** identifies the missing prerequisite or decision.

When an input changes, mark dependent reviews and approvals stale and repeat
affected checks. Preserve earlier findings and attempts. At the configured
`maxAttempts` limit, stop automatic rework and escalate to the designated human
with outstanding findings, attempted fixes, disagreements and next options.
Exhausting the limit never grants approval.

## Deploy

When deployment applies, confirm the required reviews, checks and human gates
for the revision being released. Record the version, target environment,
deployment result and verification evidence. If verification fails, keep the
step incomplete and follow the agreed recovery or escalation plan.

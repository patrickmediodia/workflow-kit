# Risk

## Risk levels

Assess impact and reversibility, and take the highest level that applies.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change within the [Lightweight limits](#lightweight-limits) | CI, and self-review covering the core and any triggered lenses. No workers |
| Standard | Bounded, compatible behavior change or substantial refactor | CI, and one fresh independent reviewer covering the core and every triggered lens |
| Elevated | Breaking change, operational impact or change in authority | As Standard. The reviewer also assesses migration and rollback, and runs the most important check that CI cannot, usually a rollback rehearsal, in a throwaway copy |
| Critical | Irreversible change or severe impact | A separate classifier. A separate verifier who runs the full check suite, repeats the proof that new tests can fail, and rehearses migration and rollback. A separate fresh reviewer for each core and triggered lens, one of them assigned migration and rollback, and a fresh holistic reviewer for interactions across lenses. A synthesizer and a decision brief. Explicit human approval immediately before each irreversible action |

Self-review, mandatory project checks and stronger project requirements apply at
every level.

At Standard and Elevated, add a reviewer or verifier only for a specific risk
that one reviewer cannot assess well, or a check they cannot run. The
orchestrator decides and records why, including when it declines a reviewer's
request. Let one added reviewer cover related lenses.

## Lightweight limits

A change is not Lightweight if it:

- changes behavior, a public contract, stored data or a third-party dependency
- changes permissions, credentials, security settings, CI, or rules that agents
  or approvers follow
- removes or weakens a test or check
- cannot be fully undone by a revert
- leaves you unsure

Version bumps, typos and corrections to outdated text usually qualify. Rate a
release edit on its diff.

## Select review lenses

Select from this list and table without opening the lens files. Every change
gets the three core lenses:

- [Requirements and correctness](lenses/correctness.md)
- [Architecture and maintainability](lenses/architecture.md)
- [Testing and verification](lenses/testing.md)

Add each specialist lens whose trigger applies to the change or its affected
dependencies.

| Specialist lens | Trigger: changes affecting |
| --- | --- |
| [Security and authority](lenses/security.md) | Permissions, credentials, trust boundaries, handling of untrusted inputs or approval gates |
| [Reliability and resilience](lenses/reliability.md) | Persistence, asynchronous operations, interruptions, retries or concurrency |
| [Compatibility and regression](lenses/compatibility.md) | Existing consumers of APIs, schemas, configuration or other shared contracts |
| [Performance and scalability](lenses/performance.md) | Critical paths or workloads whose resource consumption or latency could grow materially |
| [User experience and usability](lenses/usability.md) | How people use interfaces, CLIs, APIs, documentation or developer workflows |

Record the selected and excluded lenses with reasons in the plan. If a trigger
shows higher impact, reassess the risk level.

## Reassess the reviewed change

Rate the actual diff before final approval, and again if a later change does
more than fix review findings.

| Level or case | Who rates |
| --- | --- |
| Lightweight | The orchestrator, against the [limits](#lightweight-limits) |
| Standard and Elevated | The reviewer, first, treating the planned level as a claim to test |
| Critical, or a disputed rating | A separate classifier |

A rating gives the level, why the next level up does not apply, triggered lenses
with reasons, and what could not be determined. A reviewer or orchestrator who
disagrees with a rating sends it to a classifier.

Use the higher of the approved and rated levels. Only the designated human can
go below it.

- If the change is rated higher, apply the stricter checks and reviews without
  asking, and [renew affected evidence](verification.md#renew-evidence). Return
  to [initial approval](approvals.md#initial-approval) only if the change
  exceeds the approved mandate or is now Critical.
- Cover each newly triggered lens, even if the level is unchanged.
- Rate a [feature branch](publication.md#feature-branches)'s final pull request
  no lower than its highest-rated ticket.
- Later changes to these rules do not reduce what a ticket already agreed,
  unless the designated human says so.

Record the rating and why, lens changes, and required and completed reviews
against the reviewed revision in the
[work record](artifacts.md#documentation-and-work-records).

## Workflow Kit upgrades

Moving a managed installation to another release is Elevated, but needs no
planner: the orchestrator writes the short plan. After
[initial approval](approvals.md#initial-approval), one implementer and one
reviewer are enough if:

- the project already uses the manager, and `workflow-kit status` is clean
  before and after (agree with the human how to resolve edited files first)
- the only other edits update project text or copied skills to match the release
- CI passes

The implementer records a rollback rehearsal in a throwaway clone, showing that
a revert restores the base exactly. The reviewer relies on that record and
checks that:

- the recorded commit is the release's approved commit
- previewing the same release again reports nothing to change
- project-owned edits are correct
- any new authority or approval rule in the release is named for the approver

Use the normal route if a condition fails, if the upgrade replaces copied
guidance for the first time, or if it changes application code, dependencies,
CI, permissions or the format of saved workflow state.

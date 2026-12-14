# Workflow Kit roadmap

This proposal records the order of future work. Each change needs its own
scope and approval. Accepting this roadmap authorizes no implementation,
pilot, merge or deployment.

For what works today, see the [CLI example](../examples/README.md). The
[design](design.md) describes the engine and project boundaries. The
[workflow](workflow.md) describes work that hosts and people coordinate,
including reviews and human decisions.

## Before M3 — Check Workflow Kit in CI

Run the [local checks](../README.md#check-a-change) on Workflow Kit pull
requests using the locked environment. Report Ruff formatting and linting,
strict mypy and pytest results. A failing check must be visible on the PR.
These checks can run without a model or ticket automation.

## M3 — Validate tickets and render Markdown

Make descriptive ticket directory names the first M3 task. Use the stable
issue number and a descriptive slug fixed when the ticket is created, such as
`tickets/007-approver-attention/`. Move all existing tickets into this single
canonical layout and update repository references to point to the new paths.
Store review retries in numbered directories such as `review/attempt/1/` and
`review/attempt/2/`.

Validate structured ticket artifacts against schemas. Render `ticket.md`
locally from validated ticket and plan JSON using a versioned template. The
same inputs and template version must produce byte-identical Markdown.
Provide a read-only check that fails for missing, edited or stale output.
Trace stories to acceptance criteria, tasks and verification evidence.
Report dangling references and missing coverage so reviewers can locate
the gap.

## M3.5 — Try distribution in a consuming project

Publish versioned GitHub Releases. Let projects use `init` to vendor a
pinned snapshot under `.workflow/core/`, recording the release, source
commit and checksum. Include CI templates so a fresh clone can run the
same ticket checks locally and in CI. Keep project configuration, custom
skills and tickets outside the managed snapshot.

Propose `documents-generator` as the first pilot. Seek separate agreement
before changing that repository. Use the pilot to learn where installation
or CI setup needs work before expanding adoption.

## M4 — Track state and approval freshness

Record ticket transitions, revisions, check results and approval state.
When an input changes, mark affected checks and approvals stale and stop
counting them toward readiness. Show which checks need to run again and
which approvals need to be renewed before work can proceed.

## M5 — Build the same worker context locally and in CI

Resolve skills and model choices for each step. Use a shared context builder
to assemble the same inputs for a given revision and configuration locally
and in CI. Identify missing required skills or inputs before dispatch.
The host runs the model. The engine can build the context without one.

## M5.5 — Review a pull request with one CI agent

Give one read-only reviewer the ticket, user stories, acceptance criteria,
plan, diff, project rules, relevant skills, risk assessment, tests and their
results, and the expected output schema. Load trusted instructions, including
project rules and skills, from the base branch. Treat proposed changes,
including edits to instructions, as material to inspect. Give the reviewer no
deployment secrets or write access.

Have a separate trusted CI step validate the JSON report against the schema,
check the reviewed revision and criterion coverage, then post a PR summary
with findings and evidence gaps. Missing, invalid or stale reports and
unresolved blockers must prevent a passing review check. Require a passing
check and separate human approval to merge. Any required council or
specialist review must also pass.

## M6 — Route work by risk

Use project risk profiles to select required checks, reviews and approvals.
Explain why each applies. Reassess when scope changes and surface missing
dependencies before dispatch.

## M7 — Coordinate independent reviews and escalation

Give independent council members the same frozen inputs. Preserve original
reports and request specialist reviews where required. Have a separate worker
synthesize findings, investigate dissent and record unresolved gaps. Escalate
to a designated human at the attempt limit. A retry limit cannot grant approval.

## M8 — Upgrade projects safely

Check compatibility across kit versions, project configuration and existing
tickets. Show a reviewable diff for explicit upgrades, preserve project-owned
files and flag required migrations before replacing managed files.

## M9 — Coordinate remediation and deployment

Route confirmed findings to remediation and rerun affected checks. Deploy
only the reviewed revision after required human gates. Record the target,
result and verification evidence. On failure, keep the step incomplete and
follow the agreed recovery or escalation plan.

# Workflow Kit roadmap

Each proposed change needs its own scope and approval. Accepting this roadmap
authorizes no implementation, pilot, merge or deployment.

The [CLI example](../examples/README.md) shows what runs today. The
[design](design.md) defines engine and project boundaries, and the
[workflow](workflow.md) defines the steps that hosts and people coordinate.
See the [backlog](backlog.md) for unscheduled ideas.

## M1 — Establish the design and workflow

- [x] Document the design and show how to resume work from versioned ticket
  artifacts and handoffs.
  [PR #2](https://github.com/patrickmediodia/workflow-kit/pull/2)
- [x] Bring blockers and decisions to the top of human review briefs.
  [PR #8](https://github.com/patrickmediodia/workflow-kit/pull/8)
- [x] Record the project's worker roles and model assignments in version
  control.
  [PR #11](https://github.com/patrickmediodia/workflow-kit/pull/11)
- [x] Publish the initial roadmap.
  [PR #12](https://github.com/patrickmediodia/workflow-kit/pull/12)

<a name="before-m3--check-workflow-kit-in-ci"></a>

## M2 — Run the CLI, render dependency graphs and check changes in CI

- [x] Run the CLI from a fresh clone using the locked environment.
  [PR #4](https://github.com/patrickmediodia/workflow-kit/pull/4)
- [x] Inspect ticket readiness and render Mermaid dependency diagrams.
  [PR #6](https://github.com/patrickmediodia/workflow-kit/pull/6)
- [x] Run the [locked Ruff, strict mypy and pytest checks](../README.md#check-a-change)
  on pull requests and require passing checks to merge.
  [PR #14](https://github.com/patrickmediodia/workflow-kit/pull/14)

## M2.5 — Classify change risk and make reviews proportional

The remaining work in M3 is next.

- [x] Define when to use each [risk profile](workflow.md#risk-changes-which-steps-are-required)
  and record the required checks, reviewers and human gates in each plan.
  A typo can use a link check and self-review. An optional field can need
  compatibility tests and independent review. A breaking public change
  can need migration and rollback review. An irreversible data migration
  can need specialist review and explicit deployment approval.
- [x] Track review attempts, elapsed time, and token usage and cost when
  reported. Use the evidence to tune review effort. Honor any required
  council, specialist and human gates. Plan for engine enforcement in M6.

## M3 — Validate tickets and render Markdown

- [x] Give tickets stable issue-number-and-slug directories and group numbered
  attempts by stage. Publish [maps for historical paths](workflow.md#find-files-from-before-the-directory-move).
  [PR #18](https://github.com/patrickmediodia/workflow-kit/pull/18)
- [x] M3-1 · Define opt-in v1 ticket contracts and fixtures.
  [PR #26](https://github.com/patrickmediodia/workflow-kit/pull/26)
- [x] M3-2 · Validate structured tickets offline and report invalid records,
  dangling references and traceability gaps.
  [PR #28](https://github.com/patrickmediodia/workflow-kit/pull/28)
- [x] M3-2.5A · Package the workflow-owned schemas from their canonical
  source paths without tracked symlinks, including offline validation from
  the installed package. See [issue #31](https://github.com/patrickmediodia/workflow-kit/issues/31) and the
  [PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33).
- [x] M3-2.5B · Separate reusable validation from workflow-owned validation
  policy and extract shared file and Git operations. Keep the public validation
  entry points stable. See the [original M3-2.5 research](../tickets/workflow/029-m325-research/research.md)
  for the evidence and questions at the time of research.
  [PR #39](https://github.com/patrickmediodia/workflow-kit/pull/39)
- [ ] <a name="m3-2-6-archive-resolved-tickets"></a>M3-2.6 · [Archive resolved tickets](backlog.md#archive-resolved-tickets).
  First, archive eligible legacy tickets after manual evidence checks.
  Then simplify draft validation and check closure evidence before archiving
  structured tickets. M3-2.5A supplies packaged schemas and M3-2.5B
  separates validation policy and shared Git operations. Neither phase
  needs to wait for M3-3 through M3-5 or M4.
  Require separate approval and a reviewed cleanup PR. For required
  deployments, use [M9](#m9--coordinate-remediation-and-deployment)
  evidence or equivalent documented manual verification.
- [x] M3-2.75 · Group tickets by domain after M3-2.5A and M3-2.5B.
  Assign each ticket one project-defined primary domain and store it at
  `tickets/<primary-domain>/<padded-number>-<stable-slug>/`. Keep paths
  stable through title and label changes. Record ticket type and secondary
  domains in metadata or labels.
  Use the globally unique issue number as the lookup key. Let the CLI find
  tickets across flat and grouped layouts without requiring the domain,
  including legacy tickets without metadata. Report missing or ambiguous
  matches explicitly.
  Migrate every existing ticket, including legacy tickets. Audit links,
  verify frozen evidence and preserve references to old commits. Use
  the [domain move map](../tickets/moves.json) to recover moved links.
  [PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
- [ ] M3-3 · Generate byte-identical `ticket.md` from identical validated
  ticket and plan JSON using a versioned template. Resolve v1 `plan.md` and
  approval pins before cutover.
- [ ] M3-4 · Generate `review.md` from verified evidence. Coordinate retirement
  of the manual writer with workflow and skill changes.
- [ ] M3-5 · Check generated Markdown read-only and report missing, edited or
  stale output.

<a name="m4--track-state-and-approval-freshness"></a>

## M4 — Track ticket state and approval freshness

- [ ] Define and record legal transitions, revisions, attempts, check results
  and approvals. Persist enough state to resume after an interruption and
  explain the next valid action.
- [ ] Retry failed work within its attempt limit, preserve previous attempts
  and escalate at the limit. When inputs change, invalidate affected checks
  and approvals. Exclude stale evidence from readiness and show which checks
  to rerun and which approvals to renew.
- [ ] Render a per-ticket dependency graph that highlights current state and
  identifies ready, running, blocked, stale and completed work.

## M4.5 — Inspect workflows in a read-only terminal UI

- [ ] Browse milestones and tickets by stage and dispatch readiness. Open a
  ticket's dependency graph and inspect worker activity, progress, blocker
  reasons and pending approvals.
- [ ] Open review findings and ticket artifacts. Show token usage by ticket
  and stage, including retries. Identify missing usage data and show cost
  when available.

## M5 — Build the same worker context locally and in CI

- [ ] Resolve skills and model choices for each step. Build the same worker
  context from a given revision and configuration locally and in CI. Report
  missing required skills or inputs before dispatch. Keep model execution
  with the host and context building independent of model availability.

## M5.5 — Review a pull request with one CI agent

- [ ] Give one read-only reviewer the ticket, user stories, acceptance
  criteria, plan, diff, project rules, relevant skills, risk assessment,
  tests and results, and the expected output schema. Load trusted
  instructions and skills from the base branch. Inspect proposed changes
  to instructions as part of the diff. Give the reviewer zero write access
  and keep deployment secrets out of its context.
- [ ] Use a separate trusted CI step to validate the JSON report against the
  schema, verify the reviewed revision and criterion coverage, and post a
  PR summary of findings and evidence gaps. Fail the check for missing,
  invalid or stale reports and unresolved blockers.
- [ ] Require the passing check and separate human merge approval. Require
  any applicable council and specialist reviews to pass as well.

<a name="m6--route-work-by-risk"></a>

## M6 — Enforce project risk profiles in the engine

- [ ] Use project risk profiles to select required checks, reviews and
  approvals and explain why each applies. Reassess when scope changes and
  surface missing dependencies before dispatch.

## M7 — Coordinate independent reviews and escalation

- [ ] Give independent council members the same frozen inputs. Preserve
  original reports and obtain required specialist verdicts.
- [ ] Have a separate worker synthesize findings, investigate dissent and
  record unresolved gaps. Escalate to a designated human at the attempt
  limit. Keep outstanding approvals pending.

## M7.5 — Dispatch and manage concurrent workflows in the terminal UI

- [ ] Start independent workflows from the terminal UI and pause, resume,
  cancel or retry them.
- [ ] Run ready work within concurrency and resource budgets. Hold work
  with unmet dependencies or pending human gates and keep workers under
  host coordination.
- [ ] Route approval requests to designated humans and record their
  decisions before proceeding.

<a name="m35--try-distribution-in-a-consuming-project"></a>

## M8 — Distribute Workflow Kit and try it in a consuming project

- [ ] Publish versioned GitHub Releases. Use `init` to vendor a pinned
  snapshot under `.workflow/core/` and record the release, source commit and
  checksum. Keep project configuration, custom skills and tickets outside
  the managed snapshot.
- [ ] Include CI templates so a fresh clone can run the same ticket checks
  locally and in CI.
- [ ] Exercise orchestration in Workflow Kit before seeking separate
  approval to pilot it in `documents-generator`, the proposed first
  consuming project. Use the pilot to identify installation and CI setup
  gaps before expanding adoption.

## M8.5 — Upgrade projects and migrate tickets safely

- [ ] Check compatibility across kit versions, project configuration and
  existing tickets. Show a reviewable diff for explicit upgrades, preserve
  project-owned files and flag required migrations before replacing managed
  files.
- [ ] Apply required ticket migrations explicitly and retain ticket history.

## M9 — Coordinate remediation and deployment

- [ ] Route confirmed findings to remediation and rerun affected checks.
- [ ] Deploy only the reviewed revision after required human gates. Record
  the target, result and verification evidence. On failure, keep the step
  incomplete and follow the agreed recovery or escalation plan.

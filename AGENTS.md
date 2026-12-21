# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates. Delegate planning, implementation,
verification, each review, fixes, rechecks, synthesis and publication to
separate fresh workers. Workers perform only their assigned step. The orchestrator
checks gates and presents decisions to designated humans for approval. If
sub-agents are unavailable, arrange manual separate-worker handoffs or keep the
step pending.

Use concise Markdown. Dispatch with `templates/dispatch.md` or specify the role,
task, inputs, constraints and completion criteria. Use `templates/handoff.md`
for replies or require status (Completed, Blocked or Needs decision), results,
current evidence and outstanding items. Include the worker settings outcome
in every handoff, including reviews.

Treat preferred worker models and reasoning efforts as best-effort. If a
preference is unavailable, use an available, permitted assignment. Where no
preference is specified, prefer the permitted host defaults. Based on available
evidence, record just one settings outcome: Preferred for a verified preferred
assignment, Fallback for a verified alternative or Unverified when the actual
settings cannot be verified. A settings mismatch, unavailable preference or
unverifiable setting alone requires no additional report, verification step,
manual handoff or human approval and does not block work. Follow host and
managed restrictions, project rules and applicable one-provider review council
requirements.

## Engineering principles

Apply these principles in design, implementation and review, balancing them
against the actual requirements and established project conventions.

- **DRY (Don't Repeat Yourself).** Centralize repeated knowledge and business
  rules. Extract shared behavior when genuine uses have the same semantics.
- **KISS (Keep It Simple, Stupid).** Prefer direct control flow, clear names
  and the simplest design that meets the requirements and handles failures.
- **Dependency injection.** Supply required clients, configuration, clocks
  and other external dependencies through explicit parameters. Assemble them
  at entry points so callers and tests can choose suitable implementations.
- **YAGNI (You Aren't Gonna Need It).** Introduce abstractions, extension
  points and infrastructure when present requirements justify them.
- **Single source of truth.** Give each shared rule, value or state one
  authoritative definition. Derive other representations from it.
- **Separation of concerns.** Keep responsibilities such as domain rules,
  persistence and presentation at clear boundaries with explicit contracts.
- **SOLID.** Apply these design principles at appropriate boundaries.
  - **Single responsibility.** Give each function, module or class a cohesive
    responsibility and a clear reason to change.
  - **Open/closed.** Where an extension point is justified, allow new
    behavior through its stable contract while preserving existing behavior.
  - **Liskov substitution.** Ensure interchangeable implementations honor
    the promised inputs, outputs, invariants and failure behavior.
  - **Interface segregation.** Give callers focused interfaces containing
    only the operations they need.
  - **Dependency inversion.** Have high-level policy depend on contracts
    independent of infrastructure. Keep concrete choices at entry points.
- **Fail fast.** Validate required inputs, configuration and preconditions
  before side effects. Give actionable errors and preserve consistent state.
- **Principle of least astonishment.** Follow established conventions and
  make interface names, defaults and failure behavior predictable to callers.
- **Composition over inheritance.** Build behavior from cooperating
  functions and objects. Use inheritance when a genuine substitutable type
  relationship justifies it.
- **Boy Scout rule.** Leave the code you touch easier to understand and
  maintain. Make small, relevant cleanups within the approved scope, preserve
  behavior and propose wider cleanup separately.

## Language standards and checks

For each programming or scripting language used in the project, including
embedded scripts and new languages introduced later, document a named and
linked style guide, an aligned linter, and a formatter where available. Choose
and configure tools according to the guide and project conventions. Record
compatible tool versions or lock their dependencies, document reproducible
local check commands and run the same checks as blocking CI jobs. Set up
these standards and checks when introducing a language. Record any formatter
availability gaps and how they are covered in review.

Run required checks before handoff. Include human review of compliance with
rules the tools cannot enforce. Review any exceptions and explain targeted
suppressions. Preserve stricter project requirements and use the project's
configured tools and locked dependencies where available. When contributing
to Workflow Kit itself, use the development checks in
`docs/RELEASING.md`.

## Python coding conventions

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Manually review
aliases, permitted exceptions and ambiguous or unresolved imports even when
lint passes. Check that aliases aid readability and exemptions for `typing`,
`typing_extensions` and `collections.abc` serve type checking. Maintain strict
typing, validate unvalidated JSON shapes and values before use and explain
targeted lint and type suppressions.

Run formatting, lint, type and test checks. Workflow Kit uses Ruff for
formatting and lint, Pylint to check imports, strict mypy and pytest, with
contributor dependencies locked through uv.

## Shell coding conventions

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
Use two-space indentation, descriptive names, quoted expansions and explicit
error handling. Use [ShellCheck](https://www.shellcheck.net/) for lint and
[shfmt](https://github.com/mvdan/sh) for formatting. Check formatting with
`shfmt -d -i 2 -ci -bn` to report differences without rewriting files. Review
shell semantics, quoting, failure handling and guide requirements beyond
what tooling can enforce. Check tracked shell scripts and Bash snippets in
CI workflows using the same local and CI gates.

## Documentation and work records

Keep current project instructions, constraints and reusable guidance in the
repository, including useful architecture decision records, migration guides,
changelogs and explicitly requested deliverables. By default, keep task-specific
audit reports, test snapshots and review summaries out of the working tree.

Record research findings, decisions and rationale, audit results, verification
outcomes and review summaries on the corresponding GitHub issue, including the
reviewed commit SHA and links to supporting evidence where applicable. An issue
comment is sufficient. Cross-link the issue and pull request. Keep native
reviews and approvals on the pull request and link them from the issue. Without
GitHub, use the existing work record.

Review changed documentation for stale snapshots and broken references. Before
removing a historical report, verify that its evidence is accessible from the
work record, preserve any guidance still needed and update affected links.
Flag the proposed removal and keep it pending if the evidence is inaccessible.

## Plan

Whether using the dispatch template or dispatching directly, explicitly instruct
every planning sub-agent to research best practices in relevant industry leaders'
official documentation before proposing every plan. Choose sources with
authority over the technology or practice, such as maintainers or standards
bodies, and consult guidance for the versions in use. Supplement official
sources as needed. Scale research depth to complexity, risk and uncertainty.
A focused check of one authoritative official source may suffice for routine
changes.

Require the planning handoff and work record to link consulted guidance,
identify applicable versions where relevant, explain how findings apply to the
project and record decisions and rationale. Distinguish documented findings,
local evidence (if any) and recommendations. For material decisions, compare
viable alternatives, explain trade-offs and compatibility constraints, and
explain why guidance was adopted, adapted or declined, including guidance for
incompatible versions. If research is blocked or no relevant guidance is found,
record attempted lookups and gaps and flag unsupported assumptions as
unverified. Project rules, host restrictions and human approval requirements
still apply.

Draft the issue and plan using `.github/ISSUE_TEMPLATE/task.md` when
available. Include scope, stories (US), testable criteria (AC), relevant failure
cases, applicable invariants (INV), stable IDs, risk rationale, steps, checks,
reviews and human decisions.

The orchestrator checks the research evidence and decisions before seeking
approval, returns incomplete plans to the planner and keeps work pending while
required evidence or decisions remain unresolved. Reporting a gap leaves
unsupported claims unverified.

Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change preserving behavior and authority | Targeted checks and self-review |
| Standard | Bounded, compatible behavior change or substantial refactor | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking change, operational impact or change in authority | Full check suite, one fresh independent reviewer plus relevant specialists, migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements, independent verification and explicit human approval before action |

Self-review, mandatory project checks and stronger project requirements apply
at every level.

At every risk level, obtain explicit designated human approval of the issue
draft and plan before creating the issue. Record the approver and approved
mandate in the issue and confirm the published issue, including the approval,
before implementation. For existing issues, confirm that a recorded approval
covers the current mandate or obtain approval and confirm its recording before
proceeding. Without GitHub, apply the same approval and confirmation
requirements when recording the plan in the existing work record.

After initial approval, automatically dispatch issue creation and the remaining
authorized in-scope steps, including implementation, verification, reviews,
fixes, rechecks, issue and work record updates, issue-branch pushes, and pull
request creation and updates. No further routine approval is required for
these steps, including minor in-scope plan edits. Record plan changes in the
issue or existing work record and confirm them before proceeding. Return to
the initial approval gate for material changes beyond the approved mandate.
Pause when scope or authority is unclear. If required approval is missing
or a required recording or publication fails or cannot be confirmed, keep
work pending and report the blocker.

Follow host and managed restrictions and stronger consumer project rules.
Obtain explicit human approval for irreversible actions. Setup, releases and
publication outside the approved change remain subject to their existing
approval requirements.

## Implement

For Git repositories, use one dedicated worktree per group of related changes.
For numbered issues, name branches `<issue-id>-<issue-slug>` using the unpadded
numeric issue ID and a lowercase kebab-case slug, without a provider prefix
(for example, `12-document-cli-help`).

Inspect existing worktrees and their branches, and reuse the appropriate
worktree for the group if one exists. For a new group, confirm the branch name
and worktree path are unused. If a remote exists, identify the authoritative
remote, fetch its latest `main` and create the branch in a separate worktree
directly from that fetched revision (for example,
`git worktree add -b <branch> <path> origin/main` after fetching `main` from
`origin` and updating `origin/main`). If the repository is genuinely local-only,
confirm and use its local `main` revision. Keep work pending if remote authority
or the base cannot be confirmed, or if the required fetch fails. Use another
worktree for unrelated groups. If the starting checkout has unrelated staged,
modified or untracked files, leave them there. Resolve branch or path conflicts
within the project rules without forcing a checkout, resetting a branch or
transferring unrelated changes. Without Git, follow the established project
process and continue using the existing work record.

Preserve behavior outside scope. Verify successful behavior and relevant failure
cases and self-review every AC and applicable INV against current evidence.
Return to planning for material scope or risk changes and apply the initial
approval gate when the change exceeds the approved mandate. Link the plan and
record changes, deviations, story-to-criterion mapping and verification in the
pull request or existing work record using `.github/pull_request_template.md`
when available. Record material decisions in the plan.

## Review and handoff

Give reviewers the agreed criteria, actual diff, revision and evidence. Use
`templates/review.md` or report the reviewed revision, verdict, current
AC/INV evidence (pass, fail or unverified), blocking and advisory findings
with remedies and dispositions. Keep independent reviews separate from
implementer self-review and use a separate synthesis worker to reconcile
findings when several reviewers are required.

Reassess risk from the final diff. Record risk and rationale changes, required
and completed reviews, verdicts, findings, gaps, decisions and approvals against
the reviewed revision in the work record. Retain the agreed minimum checks and
reviews, meet new risk requirements and renew checks, reviews and approvals
affected by edits. Missing or stale evidence is unverified. Keep work pending
until required evidence, checks, reviews, human decisions and blocking findings
are resolved. Report the blocker and resolution.

After required checks and reviews pass, obtain explicit designated human final
approval for the current reviewed revision. Record the approver and covered
revision and confirm the approval in the pull request or existing work record
before merging or accepting the final change through the established process.
Initial approval, passing checks and review verdicts cannot substitute for final
approval. If the revision changes, renew affected checks and reviews and obtain
fresh final approval. Never enable or initiate auto-merge. When resuming an
existing PR and before any action that could satisfy merge requirements,
confirm auto-merge is disabled. This includes PR updates, branch pushes,
remote rechecks, status updates and merge actions. If auto-merge is enabled,
disable it within the approved authority before proceeding. Keep work pending
if its disabled state cannot be confirmed. Avoid merge commands that can enable
auto-merge implicitly, including `gh pr merge` on merge-queue branches if checks
are pending or become pending. Preserve repository merge requirements and keep
merge pending if no permitted path avoids auto-merge.

For GitHub pull requests, before merge compare the PR base with the repository's
current default branch. Check GitHub's recognized closing issues against the
intended set, including an empty set when the PR only references issues. Inspect
GitHub's closing-issue links, for example with
`gh pr view <pr> --json baseRefName,closingIssuesReferences`. Matching keywords
in the PR body alone is insufficient. If required evidence is unavailable,
closures are missing or unexpected, or closures are intended on a non-default
base, report the problem. Keep merge pending until it is resolved and the checks
pass on recheck. Confirm the current PR head matches the approved revision
immediately before merge and use a revision-matching guard when supported
(for example, the `gh pr merge` flag `--match-head-commit <approved-sha>`).
Keep merge pending if the match cannot be confirmed.

After merge, confirm each intended issue is closed on GitHub before reporting
completion. Report any open or unverifiable issue and keep completion pending.

## Reflect at ticket completion

Once per ticket, after merge and any applicable deployment verification, the
host automatically gives brief consideration to novel, actionable, reusable
lessons with a natural existing destination. Skip reflection after individual
workers, stages and retries. Remain silent if no lesson qualifies.

Batch qualifying lessons into one review. Choose the narrowest applicable
existing instruction, skill, agent definition or workflow document for each.
Include the reason, destination path and exact proposed diff, and request
explicit opt-in for each suggestion individually. An explicit "remember this"
request triggers the same review immediately. Omit lessons already proposed
for the ticket. Declined or unanswered suggestions and those without explicit
opt-in cause no persistent changes and do not block ticket completion.

Apply existing change controls to approved suggestions and use follow-up work
for closed tickets. Obtain any designated formal approvals separately.

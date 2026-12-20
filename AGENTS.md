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
current evidence and outstanding items.

## Live reporting

When adopting local reporting, follow `docs/monitor.md` in the approved
Workflow Kit checkout or verified extracted archive. Record the guide location
for the adopting project and give it to reporters. The orchestrator publishes
the run manifest with every planned task and current assignment before dispatch.
Keep existing tasks in manifest updates and use a fresh assignment ID and
increased revision for retries. Only the orchestrator assigns work.

For both direct dispatch and `templates/dispatch.md`, give the worker the state
root, run ID, task ID, assignment ID, assignment revision and saved sequence.
Require durable start, progress, block, resume, handoff and early-exit reports as
applicable, with complete current evidence, next steps, blockers and handoff.
Report even when the viewer is closed. Use a host proxy for workers that cannot
write to the state root. Coordinate one writer per attempt and require the worker
or proxy to confirm each save, reporting failures in the handoff.

Require the matching report identity and sequence in the handoff. Verify that
report and independently inspect its evidence against the current work and
revision. Keep acceptance pending for missing, invalid, superseded or mismatched
reports, failed saves or unavailable evidence. A progress state, elapsed time or
handoff outcome cannot authorize acceptance, review, publication or approval.

## Python coding conventions

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Manually review
aliases, permitted exceptions and ambiguous or unresolved imports even when
lint passes. Check that aliases aid readability and exemptions for `typing`,
`typing_extensions` and `collections.abc` serve type checking. Maintain strict
typing, treat unvalidated JSON as `object` and validate its shape and values
before use. Explain nonobvious behavior and targeted lint and type suppressions.
Recheck affected behavior after edits.

Before handoff, run the project's required formatting, lint, type and test
checks with its configured tools and locked dependencies where available.
When contributing to Workflow Kit itself, use Python 3.14, uv, the committed
lockfile and the development checks in `docs/RELEASING.md`. Keep
`disallow_any_explicit` and `ignore-without-code` enabled.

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
GitHub, use the existing work record. Existing human approval requirements
apply to publication.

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

Before implementation, record a plan in the remote GitHub issue or, without
GitHub, the existing work record. Use `.github/ISSUE_TEMPLATE/task.md` when
available. Include scope, stories (US), testable criteria (AC), relevant failure
cases, applicable invariants (INV), stable IDs, risk rationale, steps, checks,
reviews and human decisions.

The orchestrator checks the research evidence and decisions before implementation,
returns incomplete plans to the planner and keeps implementation pending while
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
at every level. Obtain human approval of the direction and plan before
breaking, high-impact or hard-to-reverse changes. Pause for a human decision
when scope or authority is unclear or materially changes.

For every agreed change to the plan, scope, user stories or acceptance criteria,
including minor edits, obtain explicit human publication approval and update the
existing remote GitHub issue before proceeding. If approval is missing or the
update fails or cannot be confirmed, keep work pending and report the blocker.
A local draft or pull request alone leaves this gate pending. Without GitHub,
update the existing work record before proceeding.

## Implement

Name issue branches `<issue-id>-<issue-slug>` using the unpadded numeric issue
ID and a lowercase kebab-case slug, without a provider prefix (for example,
`12-document-cli-help`).

Preserve behavior outside scope. Verify successful behavior and relevant failure
cases and self-review every AC and applicable INV against current evidence.
Return to planning for material scope or risk changes. Link the plan and record
changes, deviations, story-to-criterion mapping and verification in the pull
request or existing work record using `.github/pull_request_template.md` when
available. Record material decisions in the plan.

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

Obtain explicit human approval before irreversible actions or publication.
Merge through the established process after required checks and reviews pass
and a human explicitly approves the current reviewed revision.

For GitHub pull requests, before merge compare the PR base with the repository's
current default branch. Check GitHub's recognized closing issues against the
intended set, including an empty set when the PR only references issues. Inspect
GitHub's closing-issue links, for example with
`gh pr view <pr> --json baseRefName,closingIssuesReferences`. Matching keywords
in the PR body alone is insufficient. If required evidence is unavailable,
closures are missing or unexpected, or closures are intended on a non-default
base, report the problem. Keep merge pending until it is resolved and the checks
pass on recheck.

After merge, confirm each intended issue is closed on GitHub before reporting
completion. Report any open or unverifiable issue and keep completion pending.

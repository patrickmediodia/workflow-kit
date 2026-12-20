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

Before dispatching or asking about a worker assignment, read the applicable
project role guidance, permitted host settings and relevant decisions in the
work record.
Reuse settled choices within their recorded scope. Ask designated humans only
about unresolved choices. If a required setting or role is missing, conflicting
or unavailable, use a fallback only when the project and host permit it.
Otherwise arrange a separate manual worker handoff or keep the step pending.

Use concise Markdown. Dispatch with `templates/dispatch.md` or specify the role,
task, inputs, constraints and completion criteria. Use `templates/handoff.md`
for replies or require status (Completed, Blocked or Needs decision), results,
current evidence and outstanding items.

For each dispatch, record the requested or configured provider, model and
reasoning effort, as applicable, together with their sources and scope. In the
handoff, record the actual settings separately, with reliable execution evidence
identifying the specific worker and step. Verify them against the required
settings. A role file, configuration value or spawn request alone establishes
only intended settings.
Record missing or conflicting execution evidence as unverified. If verification
is unavailable or actual settings do not satisfy required settings, resolve
the assignment through an allowed fallback or separate manual handoff. Keep
the required step pending until the gap is resolved.

## Python coding conventions

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Manually review
aliases, permitted exceptions and ambiguous or unresolved imports even when
lint passes. Check that aliases aid readability and exemptions for `typing`,
`typing_extensions` and `collections.abc` serve type checking. Maintain strict
typing, validate unvalidated JSON shapes and values before use and explain
targeted lint and type suppressions.

Before handoff, run the project's required formatting, lint, type and test
checks with its configured tools and locked dependencies where available.
When contributing to Workflow Kit itself, use the development checks in
`docs/RELEASING.md`.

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
every planning worker to research best practices in relevant industry leaders'
official documentation before proposing every plan, including revised proposals.
Choose sources with authority over the technology or practice, such as
maintainers or standards bodies, and consult guidance for the versions in use.
Supplement official sources as needed. Scale research depth to complexity,
risk and uncertainty.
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
reviews and human decisions. Map every story to at least one criterion and each
criterion and applicable invariant to at least one planned check.
Keep the plan concise by stating each requirement once, referencing its ID and
retaining rationale, relevant failure cases and source links.
Prefer GitHub issue comments for subsequent evidence and outcomes. Without
GitHub, use the existing work record.

The orchestrator checks the dispatch, research evidence, complete mappings and
decisions before implementation. Return a plan to a fresh planning worker if the
dispatch omitted the research requirement or the plan is incomplete. Keep
implementation pending while required evidence or decisions remain unresolved.
Reporting a gap leaves unsupported claims unverified.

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

Initial review covers the full proposed change for the assigned scope. For a
recheck, use the last verified review for that same scope as a baseline only
when its exact comparison base and reviewed head are established, the base,
requirements and scope are unchanged, and the prior head is an ancestor of
the current head. Include the prior report and evidence. For Git, verify the
ancestry with `git merge-base --is-ancestor <prior-head> <current-head>` and
inspect the complete diff with `git diff <prior-head> <current-head>`. Record
the review mode (full or recheck), current comparison base and head, actual
diff endpoints, baseline evidence, verification and reason. Use a full review
if the baseline is missing, ambiguous, incomplete or stale, the base changed,
history was rewritten or the impact of changes is uncertain. Keep review
pending if the required full diff is unavailable.

In a recheck, assess the entire intervening diff, affected context, regression
risks and all unresolved findings. Account for every criterion and applicable
invariant at the current head. For any reused result, cite its earlier evidence
and explain why it still applies. Reassess whole-change risk and renew affected
checks, reviews and approvals. Keep unrelated blockers open when a finding is
fixed.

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

### Gate examples

- A planning dispatch omitted research or its plan lacks a criterion-to-check
  mapping. Return it to planning and leave implementation pending.
- A configured model has no execution attestation. Mark its actual use
  unverified and resolve the required assignment before advancement.
- A recheck has a changed base or stale baseline evidence. Review the full
  change, or keep review pending until the full diff is available.
- A new patch fixes one finding while another remains unresolved. Recheck the
  fix and keep the remaining blocker open.
- The merge approval covers an older revision. Obtain approval for the
  current reviewed revision before merging.

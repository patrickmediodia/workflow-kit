# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates. Delegate each step to a separate fresh
sub-agent, including planning, implementation, verification, each required review,
fixes, rechecks, synthesis when several reviews apply, and publication.
Workers perform only their assigned step. The orchestrator coordinates
handoffs, checks completion gates and presents decisions to designated humans
for approval. If sub-agents are unavailable, arrange manual handoffs to
separate workers or keep the affected step pending.

Use concise Markdown messages. For each dispatch, use `templates/dispatch.md`
when present. Otherwise state the assigned role and task, inputs, constraints
and completion criteria, including the expected output.

For each worker reply, use `templates/handoff.md` when present. Otherwise
report status (Completed, Blocked or Needs decision), summary, evidence for the
current revision and any outstanding issues or decisions. Omit inapplicable
details.

## Plan

Establish user stories, scope, testable acceptance criteria, relevant failure
cases and any invariants. Assess impact, affected consumers, compatibility and
reversibility. Select the highest applicable risk level and record its rationale,
implementation steps, required checks, reviews and human decisions.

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

Record the plan in the issue before implementation, with stable IDs for stories
(US), acceptance criteria (AC) and applicable invariants (INV). If the project
has no issue tracker, use its existing work record. Use
`.github/ISSUE_TEMPLATE/task.md` for the plan when available.

## Implement

Preserve behavior outside scope. Verify successful behavior and relevant failure
cases. The implementer self-reviews the change against every acceptance
criterion and invariant. Record changes, deviations and verification results.
Return to planning if scope or risk changes materially.

For a pull request, reference the issue or equivalent work record and its IDs,
map stories to criteria and report verification evidence for each criterion
and invariant. Use `.github/pull_request_template.md` when available. Keep
material scope changes and decisions in the plan.

## Review and handoff

Give fresh independent reviewers the agreed criteria, actual diff, revision and
verification evidence. When several reviewers are required, obtain their
assessments independently and reconcile findings against the evidence.

Record each criterion and invariant as pass, fail or unverified with current
evidence. Treat missing or stale evidence as unverified. Classify findings with
evidence, impact and proposed remedy.

- **Blocking** — A defect, unmet requirement or required evidence gap that
  prevents approval. Resolve before approval.
- **Advisory** — A concern or improvement that can be deferred within the
  agreed requirements. Record its disposition.

Reassess and record risk and any change in rationale from the final diff. Retain
the agreed minimum checks and reviews, complete additional requirements and
renew evidence and approvals affected by edits. Record required and completed
reviews, reviewer verdicts, decisions, approvals, findings and gaps with the
revision covered in the work record. Preserve enough context to resume.

Keep work pending while required evidence, checks, reviews, human decisions or
blocking findings remain unresolved. Report the blocker and required resolution.
Obtain explicit human approval before irreversible actions or publication.
Merge through the project's established process after required checks and reviews
pass and a human explicitly approves the current reviewed revision.

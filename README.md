# Workflow Kit

Workflow Kit provides reusable [AGENTS.md](AGENTS.md) guidance for planning,
risk-based verification and review, handoff and human approval. It includes
optional worker message and review templates, plus GitHub templates for tracking
that workflow in issues and pull requests.

## Workflow

The orchestrator dispatches each step to a separate fresh worker, checks the
handoffs and obtains required human decisions. Risk determines the minimum checks
and reviews in [AGENTS.md](AGENTS.md).

```mermaid
flowchart TD
    Start[Issue or work record] --> Plan["Plan scope, criteria and risk<br/>Obtain plan approval when required"]
    Plan --> Implement[Implement and self-review]
    Implement --> Verify["Verify against criteria and risk<br/>Critical: independent verification"]
    Verify --> RiskReview{Risk-based review}
    RiskReview -->|Lightweight| Gate
    RiskReview -->|Standard or above| Review["Independent review<br/>Elevated/Critical: relevant specialists"]
    Review --> Synthesis[Synthesize if several reviewers]
    Synthesis --> Gate{"Reassess final risk<br/>Current evidence and requirements met?"}
    Gate -->|Material scope or risk change| Plan
    Gate -->|Fix and recheck| Implement
    Gate -->|Blocked| Pending[Pending until resolved]
    Pending --> Gate
    Gate -->|Yes| Approval{"Human approves current<br/>reviewed revision?"}
    Approval -->|Pending| Pending
    Approval -->|Yes| Merge[Merge through established process]
```

Return to planning whenever scope or risk materially changes. Renew checks,
reviews and approvals affected by edits, and retain agreed minimum requirements.
Obtain explicit human approval before publication or any irreversible action.

## Setup

1. Read [AGENTS.md](AGENTS.md) and check how your coding agent discovers project
   instructions and delegates work to sub-agents or separate worker sessions.
2. Copy it into the project root or manually integrate it into existing
   instructions. Preserve project-specific rules, approvals and host controls.
3. Optionally copy the worker and review templates to the same paths in your
   project.

   - [Dispatch template](templates/dispatch.md) for orchestrator assignments.
   - [Handoff template](templates/handoff.md) for worker replies.
   - [Review template](templates/review.md) for assessments and synthesis.
4. If using GitHub, copy these optional templates to the same paths in your
   project's default branch.

   - [Issue template](.github/ISSUE_TEMPLATE/task.md) for stories, acceptance
     criteria, planning and required review.
   - [Pull request template](.github/pull_request_template.md) for reporting
     implementation, verification and review against the issue.
5. Review the resulting instructions and templates with your team and commit
   them through your project's established process.

Without GitHub, use your existing work record. AGENTS.md provides the
minimum instructions when optional templates are absent. Without sub-agents,
arrange manual handoffs to separate workers or keep the affected step pending.

## Use

Try the workflow in a fresh agent session with a small, reversible change.
Create an issue or work record using the available templates, then ask the
orchestrator to run the workflow. Inspect the resulting diff and evidence.

A [user story](https://www.atlassian.com/agile/project-management/user-stories) (US)
expresses a role, goal and benefit. [Acceptance criteria](https://www.atlassian.com/work-management/project-management/acceptance-criteria)
(AC) define observable pass or fail outcomes. An [invariant](https://lamport.azurewebsites.net/tla/tutorial/session6.html)
(INV) is a condition true in every reachable state within scope.

Consider a hypothetical issue #12.

- US-1 — As a CLI user, I want help to describe the supported output formats so
  I can select a valid format without guessing.
- AC-1 — Help lists text and JSON as supported formats.
- AC-2 — Help lists only formats the CLI accepts.
- INV-1 — In every valid CLI configuration, the default output format is one
  of the supported formats.

**Example dispatch (orchestrator to worker)**

- Role and scope — Verification of AC-2.
- Inputs — Issue #12, diff and revision `abc1234`, CLI help output.
- Constraints — Read-only.
- Completion criteria — Compare listed formats with the formats the CLI accepts.
  Return a handoff with the result and evidence.

**Example handoff (worker to orchestrator)**

- Status — Blocked.
- Evidence — At `abc1234`, the supplied help output lists text and JSON. The
  parser source and a runnable CLI are unavailable. AC-2 is unverified.
- Outstanding — Provide the parser source or runnable CLI at `abc1234` and
  repeat verification of AC-2.

The PR can reference `Refs #12`, map US-1 to AC-1 and AC-2, and record AC-1 as
pass based on current help output and INV-1 as pass based on current
configuration validation checks. A Lightweight change requires self-review and
the review verdict stays pending while AC-2 is unverified.

Use `Refs #12` for related or partial work and `Closes #12` when merging into
the default branch should close the completed issue.

AGENTS.md provides guidance to agents. Your project's permissions, checks,
review requirements and approval mechanisms provide enforcement.

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

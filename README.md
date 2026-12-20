# Workflow Kit

Workflow Kit provides reusable [AGENTS.md](AGENTS.md) guidance for planning,
risk-based verification and review, handoff and human approval. It includes
optional worker message and review templates, plus GitHub templates for tracking
that workflow in issues and pull requests.

## Workflow

The orchestrator dispatches each step to a fresh worker, checks handoffs and
obtains human decisions, including any required plan approval.

```mermaid
flowchart LR
    Plan["Plan and<br/>assess risk"] --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Verify the<br/>change"]
    Verify --> Review["Required<br/>reviews"]
    Review --> Gate["Confirm final<br/>risk and evidence"]
    Gate --> Merge["Human approval<br/>and merge"]
```

- Follow the [risk requirements](AGENTS.md#plan) for verification and review.
  Standard and higher risk changes require independent review. Synthesize
  findings with a separate worker when several reviewers are required.
- Replan material changes to scope or risk. Recheck failed or stale evidence
  and renew affected checks, reviews and approvals, retaining agreed minimums.
- Keep work pending while requirements or blockers remain unresolved. Obtain
  explicit human approval before publication or irreversible action and for
  the current reviewed revision before merging through the established process.

## Setup

Check how your coding agent uses [AGENTS.md](AGENTS.md) and delegates work.
Use the prompt below and specify any optional templates you want.

```text
Set up Workflow Kit in the current project. Check out the minimal branch from
this source in a separate directory:
https://github.com/patrickmediodia/workflow-kit.git
Copy only the files needed, without importing the source's Git history.

Initialize a repository only if the project has none. Copy AGENTS.md if absent.
Otherwise, manually merge the guidance into the existing file. Preserve
project-specific rules, host controls, CI, human approvals and review policies.

Preserve the project's own license. Copy the kit's LICENSE to
LICENSE.workflow-kit only if absent. Otherwise add any missing MIT copyright
and permission notice without removing existing text.

Add only requested optional templates at their original paths:
templates/dispatch.md, templates/handoff.md, templates/review.md,
.github/ISSUE_TEMPLATE/task.md, .github/pull_request_template.md.

Resolve conflicts manually without overwriting existing files. Limit project
changes to the selected files, verify them, review the diff and report changes,
conflicts and any unresolved checks.
```

### Optional templates

- [Dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
  [review](templates/review.md) for coordinating workers.
- [Issue](.github/ISSUE_TEMPLATE/task.md) and
  [pull request](.github/pull_request_template.md) templates for GitHub,
  which should be added to your project's default branch.

Review the changes with your team and commit through your established process.
Without GitHub, use your existing work record. Without sub-agents, arrange
manual handoffs to separate workers or keep affected steps pending.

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

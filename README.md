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
    Merge --> Outcome["Confirm and<br/>record outcome"]
```

- Follow the [risk requirements](AGENTS.md#plan) for verification and review.
  Standard and higher risk changes require independent review. Synthesize
  findings with a separate worker when several reviewers are required.
- After every agreed change to the plan, scope, user stories or acceptance
  criteria, including minor edits, obtain explicit human publication approval
  and confirm the existing remote GitHub issue is updated before proceeding.
  Keep work pending and report missing approval or an unconfirmed update. Without
  GitHub, update the existing work record before proceeding.
- Replan material changes to scope or risk. Recheck failed or stale evidence
  and renew affected checks, reviews and approvals, retaining agreed minimums.
- Keep work pending while requirements or blockers remain unresolved. Obtain
  explicit human approval before publication or irreversible action and for
  the current reviewed revision before merging through the established process.
- For GitHub PRs, follow the [issue-closure checks](AGENTS.md#review-and-handoff)
  before and after merge. Confirm the base and recognized closing issues before
  merge, then verify the intended issues are closed before reporting completion.

## Setup

Check how your coding agent uses [AGENTS.md](AGENTS.md) and delegates work.
Get the files from the [minimal branch](https://github.com/patrickmediodia/workflow-kit/tree/minimal)
in a separate directory and bring over only the selected files, without
importing the kit's Git history.

1. Initialize Git only if the project has no repository. Copy `AGENTS.md` into
   a new or existing project if absent. Otherwise merge its guidance by hand.
   Preserve project-specific rules, host controls, CI, human approvals and
   review policies.
2. Preserve the project's license. Copy the kit's `LICENSE` as
   `LICENSE.workflow-kit` if absent. If it already exists, keep its contents and
   add any missing MIT copyright and permission notice.
3. Add any optional templates you need at their original paths.
   - [Dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
     [review](templates/review.md) for coordinating workers.
   - [Monitor guide](docs/monitor.md) when adopting local reporting. The
     monitor package can run from its own checkout.
   - [Issue](.github/ISSUE_TEMPLATE/task.md) and
     [pull request](.github/pull_request_template.md) templates for GitHub,
     which should be added to your project's default branch.
4. Resolve file conflicts by hand and limit changes to the selected files.
   Verify the changes, review the diff with your team and report changes,
   conflicts and unresolved checks. Commit through your established process.

Without GitHub, use your existing work record. Without sub-agents, arrange
manual handoffs to separate workers or keep affected steps pending.

For Codex, the [optional role adapter](adapters/codex/README.md) can be adopted
selectively alongside the shared workflow.

## Use

Try the workflow in a fresh agent session with a small, reversible change.
Create an issue or work record using the available templates, then ask the
orchestrator to run the workflow. Inspect the resulting diff and evidence.

A [user story](https://www.atlassian.com/agile/project-management/user-stories) (US)
expresses a role, goal and benefit. [Acceptance criteria](https://www.atlassian.com/work-management/project-management/acceptance-criteria)
(AC) define observable pass or fail outcomes. An [invariant](https://lamport.azurewebsites.net/tla/tutorial/session6.html)
(INV) is a condition true in every reachable state within scope.

Consider a hypothetical issue #12. Name its branch `12-document-cli-help`,
following `<issue-id>-<issue-slug>` with an unpadded numeric issue ID and a
lowercase kebab-case slug. Invalid names include `012-document-cli-help`,
`12-Document-Cli-Help`, `12-document_cli_help` and `codex/12-document-cli-help`.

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

The PR template defaults to `Closes #...`. For completed issues, repeat the
keyword for each issue when merging into the default branch. For example,
`Closes #12, Closes #34` closes both completed issues. Add `Refs #56` if the PR
also relates to issue #56 or implements only part of it. Use only `Refs #...`
when the PR should close no issues.

AGENTS.md provides guidance to agents. Your project's permissions, checks,
review requirements and approval mechanisms provide enforcement.

## Optional live terminal monitor

Use the monitor on Linux to follow multiple local workflow runs. It shows task
counts, assignment details and the latest worker-reported evidence and handoff.
The orchestrator maintains the manifest and verifies the existing workflow gates.
The monitor is read-only and reports persist while it is closed.

From a separate Workflow Kit checkout with uv installed, run:

```sh
uv python install 3.14
uv sync --locked --extra ui
uv run --locked --extra ui workflow-monitor
```

Use `--once` for a JSON snapshot or `--headless` for a stream. See the [monitor guide](docs/monitor.md) for state-root
configuration, the JSON reporting contract, a dispatch example, host proxies,
recovery, rollback and benchmark reproduction. The shared guidance and templates
can still be adopted independently of the monitor package.

## Optional acceptance-verification skill

To opt in with Codex, manually copy [skills/verify-acceptance](skills/verify-acceptance/)
into your project's `.agents/skills/verify-acceptance/`, including its
`agents/openai.yaml`. Preserve existing skill files and settings when resolving
conflicts. See the [Codex skill documentation](https://developers.openai.com/codex/skills)
for discovery and invocation support.

In a Codex session, explicitly request `$verify-acceptance` with the agreed
issue or work record, change and verification evidence. The skill reports
story mappings, criterion and invariant results, and outstanding checks. Its
invocation policy disables implicit selection where supported. Custom agent
roles are optional.

To remove the skill, remove the files added during adoption and restore any
prior files or settings changed for it. The workflow, templates, independent
reviews and approval requirements continue to apply whether the skill is
available or absent.

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

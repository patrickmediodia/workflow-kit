# Workflow Kit

Workflow Kit helps coding agents plan changes, verify results, coordinate
reviews and hand work back to you for approval. Its reusable
[AGENTS.md](AGENTS.md) and optional templates work with your existing project
rules and agent host.

## Setup

[Follow the setup guide](SETUP.md) to download, verify and adopt the files you
need in a new or existing project. No installer or Python toolchain is required.

## Workflow

The orchestrator dispatches each step to a fresh worker and checks the evidence
before advancing, including any required plan approval. Follow the
[planning and risk rules](AGENTS.md#plan) and
[review and handoff rules](AGENTS.md#review-and-handoff).

```mermaid
flowchart LR
    Plan["Plan and<br/>assess risk"] --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Verify the<br/>change"]
    Verify --> Review["Required<br/>reviews"]
    Review --> Gate["Confirm final<br/>risk and evidence"]
    Gate --> Merge["Human approval<br/>and merge"]
    Merge --> Outcome["Confirm and<br/>record outcome"]
```

- Risk determines required checks and reviews. Retain agreed check and review
  minimums and meet new risk requirements. Standard and higher risk changes
  require independent review, with separate synthesis when several reviewers
  are required.
- Plan edits require explicit human publication approval and a confirmed update
  to the existing remote GitHub issue (or existing work record without GitHub).
  Replan material scope or risk changes and renew affected checks, reviews and
  approvals.
- Resolve failures and recheck failed or stale evidence. Keep work pending while
  evidence, blockers or required decisions remain unresolved. Obtain explicit
  human approval before publication, irreversible action and merge of the
  current reviewed revision. Follow the issue-closure checks before and after a
  GitHub PR merge.

## First use

Try a small, reversible change in a fresh agent session. Open a task using the
[issue template](.github/ISSUE_TEMPLATE/task.md) or your existing work record.
For example, a hypothetical issue #12 could use branch `12-document-cli-help`.

- US-1 — As a CLI user, I want help to describe the supported output formats so
  I can select a valid format.
- AC-1 — Help lists text and JSON as supported formats.
- AC-2 — Help lists only formats the CLI accepts.
- INV-1 — In every valid CLI configuration, the default output format is
  supported.

Ask the orchestrator to follow `AGENTS.md`. A verification worker for AC-2
compares help output with the CLI's accepted formats at the reviewed revision.
If the parser or runnable CLI is unavailable, the worker reports AC-2 as
unverified and the orchestrator keeps the review pending.

Inspect the resulting diff and evidence using the
[pull request template](.github/pull_request_template.md).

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

Use `--once` for a JSON snapshot or `--headless` for a stream. See the
[monitor guide](docs/monitor.md) for state-root configuration, the JSON reporting
contract, a dispatch example, host proxies, recovery, rollback and benchmark
reproduction. The shared guidance and templates can still be adopted
independently of the monitor package.

## Resources

- [Workflow rules](AGENTS.md)
- [Worker dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
  [review](templates/review.md) templates
- [Optional Codex role adapter](adapters/codex/README.md) and
  [acceptance-verification skill](SETUP.md#optional-acceptance-verification-skill)
- [Maintainer release checks](RELEASING.md)

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

# Workflow Kit

Workflow Kit helps coding agents plan changes, verify results, coordinate
reviews and hand work back to you for approval. Its reusable
[AGENTS.md](AGENTS.md), [workflow guide](docs/workflow.md) and optional
templates work with your existing project rules and agent host.

## Setup

Install the `workflow-kit` command in an isolated uv tool environment from a
verified checkout. Manage published releases independently in each project,
using a preview before every change. The project tracks its guidance and
version metadata under `.workflow-kit/`, with a link from its existing
`AGENTS.md`. Contributors can follow the checked-in guidance offline without
installing the manager.

[Get started with the manager](docs/SETUP.md#manage-published-releases), or use
the [standalone installer and manual adoption](docs/SETUP.md#quick-start).
For a previous copy-based installation, follow the
[migration guide](docs/MANAGER.md#migrate-an-existing-installation).

Trusted Codex sessions in Workflow Kit include project rules for routine
GitHub CLI reads. Consumer projects can review and opt into these
[GitHub read permissions](docs/INTEGRATIONS.md#optional-codex-github-read-permissions)
with the standalone installer's `--codex-github-reads` option.

## Workflow

The orchestrator dispatches fresh workers and checks the evidence at each
gate. The [workflow index](docs/workflow.md) directs the orchestrator and each
worker to the required procedures, including planning, risk, review and human
approval. After initial approval, workers carry out in-scope changes,
including issue and pull request publication and updates, until the final
approval gate. Follow the same gates in the existing work record when GitHub
is unavailable.

```mermaid
flowchart LR
    Plan["Draft issue and plan,<br/>assess risk"] --> Approve["Human approval<br/>of issue and plan"]
    Approve --> Record["Create or confirm<br/>approved issue"]
    Record --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Verify the<br/>change"]
    Verify --> Review["Required<br/>reviews"]
    Review --> Gate["Confirm final<br/>risk and evidence"]
    Gate --> FinalApproval["Human approval<br/>of reviewed revision"]
    FinalApproval --> Merge["Merge after<br/>closure checks"]
    Merge --> Outcome["Confirm and<br/>record outcome"]
```

## First use

Try a small, reversible change using the
[issue template](.github/ISSUE_TEMPLATE/task.md) or your existing work record.
For example, issue #12 might use branch `12-document-cli-help`.

- US-001 — As a CLI user, I want help to describe the supported output formats so
  I can select a valid format.
- AC-001 — Help lists text and JSON as supported formats.
- AC-002 — Help lists only formats the CLI accepts.
- INV-001 — In every valid CLI configuration, the default output format is
  supported.

Ask the orchestrator to follow `AGENTS.md` and the workflow guide. Inspect
the resulting diff and evidence using the [pull request template](.github/pull_request_template.md).

## Optional live reporting and terminal monitor

The workflow can operate entirely through the host's existing work record.
On Linux, hosts can also use live reporting to publish and verify progress,
without running a viewer. The orchestrator maintains the manifest, starts the
exclusive reporting writer and verifies the existing workflow gates.

Start the writer from a separate Workflow Kit checkout with uv installed.

```sh
uv python install 3.14
uv sync --locked
uv run --locked workflow-monitor-report serve
```

After the writer announces readiness, optionally open another shell with the
same state root and run `uv run --locked --extra ui workflow-monitor`.
The read-only Work view shows each deliverable, its child tasks, progress and
blockers. Switch to Workflow for a flat task list in planned order. Task
details show assignment context and the latest worker-reported evidence and
handoff. Reports persist while the viewer is closed.

Use `--once` for a JSON snapshot or `--headless` for a stream. See the
[monitor guide](docs/monitor.md) for state-root configuration, the host reporting
contract, the minimal reporting pilot, host proxies, recovery, rollback and
benchmark reproduction.

## Resources

- [Project entry](AGENTS.md), [workflow index](docs/workflow.md) and
  [ticket artifact IDs](docs/workflow.md#ticket-files)
- [Worker dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
  [review](templates/review.md) templates
- [Optional Codex role adapter](adapters/codex/README.md) and
  [acceptance-verification skill](docs/INTEGRATIONS.md#optional-acceptance-verification-skill)
- [Optional review skills](docs/INTEGRATIONS.md#optional-review-skills) for reviewer
  introductions and human decision briefs
- [Contributor checks](docs/RELEASING.md#development-checks) and
  [maintainer release checks](docs/RELEASING.md)

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

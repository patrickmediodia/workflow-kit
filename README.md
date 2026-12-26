# Workflow Kit

Workflow Kit helps coding agents plan changes, verify results, coordinate
reviews and hand work back to you for approval. Its reusable
[AGENTS.md](AGENTS.md), [workflow guide](workflow/README.md) and optional
templates work with your existing project rules and agent host.

## Setup

Set up the kit in one of these ways:

- **Managed installation.** Use the
  [manager](docs/setup/README.md#manage-published-releases) to install and switch
  verified releases under `.workflow-kit/`. Add `--host codex`, `--host claude`
  or both to install [worker roles](adapters/README.md) for your agent host.
- **Offline file adoption.** Use the
  [standalone installer or manual adoption](docs/setup/README.md#quick-start).
- **Existing copy-based installation.** See
  [migration](docs/setup/manager.md#migrate-an-existing-installation).

Commit the installed guidance. Current guidance requires
[state publication](docs/setup/README.md#required-state-publication) for every run
that dispatches a worker. The viewer is optional.

Codex and Claude Code can opt into
[GitHub read permissions](scripts/permissions/github-reads.md) with the manager.
Compatible hosts can set up
[scoped Git and GitHub operations](scripts/permissions/README.md) for approved
issue worktrees.

## Workflow

The orchestrator does
[Lightweight changes](workflow/README.md#short-path-for-lightweight-changes) and
publication steps itself, gives other work to fresh workers and checks the
evidence at each gate. The workflow runs as follows:

- The [workflow index](workflow/README.md) directs the orchestrator to the
  required procedures, including planning, risk, review and human approval.
- Each worker's brief names what that worker reads.
- Large work can be split into
  [milestones](workflow/planning.md#split-large-work-into-milestones). Tickets
  that must ship together use a
  [feature branch](workflow/publication.md#feature-branches). Both are tracked in
  a [parent issue](workflow/publication.md#parent-issues).
- After initial approval, in-scope work continues without routine approvals
  until the final approval gate.
- Follow the same gates in the existing work record when GitHub is unavailable.

The diagram shows changes above Lightweight.

```mermaid
flowchart LR
    Plan["Draft issue and plan,<br/>assess risk"] --> Approve["Human approval<br/>of issue and plan"]
    Approve --> Record["Create or confirm<br/>approved issue"]
    Record --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Open pull request,<br/>run CI and verify<br/>if needed"]
    Verify --> Review["Rate risk and<br/>review"]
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

## Resources

- [Project entry](AGENTS.md), [workflow index](workflow/README.md) and
  [ticket artifact IDs](workflow/artifacts.md#ticket-files)
- [Worker dispatch](workflow/templates/dispatch.md),
  [handoff](workflow/templates/handoff.md) and
  [review](workflow/templates/review.md) templates
- Optional [worker roles](adapters/README.md), with notes for
  [Codex](adapters/codex/README.md) and [Claude Code](adapters/claude/README.md)
- [Optional writing skill](docs/setup/integrations.md#optional-writing-skill),
  which agents start before they write project text
- [Optional acceptance-verification skill](docs/setup/integrations.md#optional-acceptance-verification-skill)
- [Optional review skills](docs/setup/integrations.md#optional-review-skills) for reviewer
  introductions and human decision briefs
- [Optional drive-to-completion skill](docs/setup/integrations.md#optional-drive-to-completion-skill)
  to work through a milestone's tickets
- [Optional pause and resume skills](docs/setup/integrations.md#optional-pause-and-resume-skills)
  to stop work and continue it in a new session
- [Contributor checks](docs/contributing.md) and
  [maintainer release checks](docs/releasing.md)

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

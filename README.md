# Workflow Kit

Workflow Kit is for people who use coding agents on a project. It helps the
agents plan changes, verify results, coordinate reviews and hand work back to you
for approval. Its reusable [AGENTS.md](AGENTS.md),
[workflow guide](workflow/README.md) and optional templates work with your
existing project rules and agent host.

## Setup

To install the newest release in your project:

1. [Install the `workflow-kit` command](docs/setup/README.md#install-the-command)
   from a verified source.
2. [Install in your project](docs/setup/README.md#install-in-your-project). The
   steps preview the files, apply them, add
   [worker roles](adapters/README.md) for Codex or Claude Code, and commit.
3. Prepare
   [state publication](docs/setup/README.md#required-state-publication). Current
   guidance requires it for every run that dispatches a worker. The viewer is
   optional.

To copy the files without the command, see
[install without the manager](docs/setup/README.md#install-without-the-manager).
If your project already has copied guidance, start with
[migration](docs/setup/manager.md#migrate-an-existing-installation). To work on a
project that already has the kit, see
[set up a cloned project](docs/setup/README.md#set-up-a-cloned-project).

## First use

Try a small, reversible change.

1. Write it up with the [issue template](.github/ISSUE_TEMPLATE/task.md) or your
   existing work record.
2. Ask the orchestrator, your main agent, to follow `AGENTS.md` and the
   workflow guide.
3. Inspect the resulting diff and evidence, using the
   [pull request template](.github/pull_request_template.md).

For example, issue #12 might use branch `12-document-cli-help`. Its user story
(US), acceptance criteria (AC) and invariant (INV, something that must stay true)
could read:

- US-001: As a CLI user, I want help to describe the supported output formats so
  I can select a valid format.
- AC-001: Help lists text and JSON as supported formats.
- AC-002: Help lists only formats the CLI accepts.
- INV-001: In every valid CLI configuration, the default output format is
  supported.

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

## Resources

To set up and adapt the kit:

- [Set up, upgrade or remove it](docs/setup/README.md)
- [Worker roles](adapters/README.md), with notes for
  [Codex](adapters/codex/README.md) and [Claude Code](adapters/claude/README.md)
- [GitHub read permissions](scripts/permissions/github-reads.md) for Codex and
  Claude Code, turned on with the manager
- [Scoped Git and GitHub operations](scripts/permissions/README.md) for approved
  issue worktrees on compatible hosts

To add optional skills:

- [Writing skill](docs/setup/integrations.md#optional-writing-skill), which
  agents start before they write project text
- [Review skills](docs/setup/integrations.md#optional-review-skills) for
  reviewer introductions and human decision briefs
- [Drive-to-completion skill](docs/setup/integrations.md#optional-drive-to-completion-skill)
  to work through a milestone's tickets
- [Pause and resume skills](docs/setup/integrations.md#optional-pause-and-resume-skills)
  to stop work and continue it in a new session

To follow the workflow:

- [Project entry](AGENTS.md), [workflow index](workflow/README.md) and
  [ticket artifact IDs](workflow/artifacts.md#ticket-files)
- [Worker dispatch](workflow/templates/dispatch.md),
  [handoff](workflow/templates/handoff.md) and
  [review](workflow/templates/review.md) templates

To change Workflow Kit itself:

- [Contributor checks](docs/contributing.md) and
  [maintainer release checks](docs/releasing.md)

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

# Workflow Kit

Workflow Kit provides reusable [AGENTS.md](AGENTS.md) guidance for planning,
risk-based verification and review, handoff and human approval. It includes
optional worker message and review templates, plus GitHub templates for tracking
that workflow in issues and pull requests.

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

Consider issue #12 as an example.

- US-1 — As a CLI user, I want help to describe the supported output formats.
- AC-1 — Help lists text and JSON as supported formats.
- AC-2 — Help lists only formats the CLI accepts.
- INV-1 — Default CLI output remains text.

The PR can reference `Refs #12` and map US-1 to AC-1 and AC-2. Its verification
might record AC-1 as pass with a current CLI help check and AC-2 as unverified
pending a check against the actual supported formats, and INV-1 as pass with a
current default-output regression test. For a Lightweight change, the review
section would identify self-review as required and report a pending verdict
while AC-2 remains unverified.

Use `Refs #12` for related or partial work and `Closes #12` when merging into
the default branch should close the completed issue.

AGENTS.md provides guidance to agents. Your project's permissions, checks,
review requirements and approval mechanisms provide enforcement.

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

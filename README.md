# Workflow Kit

Workflow Kit provides reusable [AGENTS.md](AGENTS.md) guidance for planning,
risk-based verification and review, handoff and human approval. It includes
optional worker message and review templates, plus GitHub templates for tracking
that workflow in issues and pull requests.

## Workflow

The orchestrator dispatches each step to a fresh worker, checks handoffs and
obtains human decisions, including any required plan approval.

```mermaid
flowchart TD
    Plan[Plan and assess risk] --> Implement[Implement and self-review]
    Implement --> Verify[Verify the change]
    Verify --> Review[Run required reviews]
    Review --> Gate[Confirm final risk and evidence]
    Gate --> Merge[Human approval and merge]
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

Read [AGENTS.md](AGENTS.md) and check how your coding agent discovers project
instructions and delegates work to separate workers. From a directory outside
your project, clone the `minimal` branch once. Keep the checkout separate
and copy only the files you need.

```sh
git clone --depth 1 --branch minimal https://github.com/patrickmediodia/workflow-kit.git workflow-kit-source
kit="$PWD/workflow-kit-source"
```

### Fresh project

Choose a new, unused project directory. Create your own repository and copy
the portable agent instructions and MIT license notice into it.

```sh
mkdir my-project && cd my-project && git init &&
  cp "$kit/AGENTS.md" AGENTS.md &&
  cp "$kit/LICENSE" LICENSE.workflow-kit
```

Add your project's own conventions, mandatory checks and approval policies.

### Existing project

Work from your project root. If you already have an `AGENTS.md`, compare it
with the kit before editing.

```sh
cd /path/to/your/project
git status --short
if [ -f AGENTS.md ]; then
  diff -u AGENTS.md "$kit/AGENTS.md"
fi
```

A `diff` exit status of 1 means the files differ. Manually integrate the
relevant guidance into your existing instructions. Keep
project-specific rules, human approvals, host controls, CI and review policies.
Copy the root instructions and MIT notice if those destination files are absent.

```sh
cp -n "$kit/AGENTS.md" .
if [ ! -e LICENSE.workflow-kit ] && [ ! -L LICENSE.workflow-kit ]; then
  cp -n "$kit/LICENSE" LICENSE.workflow-kit
fi
```

If you already have `LICENSE.workflow-kit`, ensure it includes Workflow Kit's
copyright and permission notice. Preserve your project's own license.

### Optional templates

From the project root, copy any missing templates you want. The `-n` option
skips existing files. Compare existing instruction and template files with
those in the kit and integrate applicable changes manually.

Choose from these worker templates.

```sh
mkdir -p templates
cp -n "$kit/templates/dispatch.md" "$kit/templates/handoff.md" \
  "$kit/templates/review.md" templates/
```

- [Dispatch template](templates/dispatch.md) for orchestrator assignments.
- [Handoff template](templates/handoff.md) for worker replies.
- [Review template](templates/review.md) for assessments and synthesis.

When using GitHub, copy the templates and add them to your project's default
branch.

```sh
mkdir -p .github/ISSUE_TEMPLATE
cp -n "$kit/.github/ISSUE_TEMPLATE/task.md" .github/ISSUE_TEMPLATE/
cp -n "$kit/.github/pull_request_template.md" .github/
```

- [Issue template](.github/ISSUE_TEMPLATE/task.md) for stories, acceptance
  criteria, planning and required review.
- [Pull request template](.github/pull_request_template.md) for implementation,
  verification and review against the issue.

Review the resulting instructions and templates with your team and commit
through your project's established process.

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

# Working on Workflow Kit

Use the CLI to inspect [explicit ticket state](examples/README.md) and generate
workflow diagrams. The host coordinates work and records decisions manually.

1. Read the current issue and the matching ticket under `tickets/`. Use
   [ticket 001](tickets/001/plan.md) as a worked example.
2. Consult [the workflow](docs/workflow.md) for the current stage. The main
   session only orchestrates. Delegate all execution to separate workers,
   including each stage or step, ticket updates, verification and GitHub
   publication. Use the [worker role assignments](#worker-role-assignments)
   and give workers the relevant inputs, scope and completion criteria.
   Reserve human approvals for designated people.
3. For engine, configuration, packaging or skill changes, check
   [the design](docs/design.md). Keep lasting decisions and handoffs in
   version control so another clone can resume without chat history.
4. Publication workers use `gh` for GitHub operations. Before implementation,
   open an issue with user stories and testable acceptance criteria including
   failure cases.
   Branch from `main`, verify against the criteria and open a pull request
   targeting `main`. Include `Closes #<issue-number>`, checks and gaps.
   Merge through the pull request.

For Python, follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column formatting target, type annotations and
Google-style docstrings. Use uv, Ruff, strict mypy and pytest when the
toolchain is in place.

## Worker role assignments

Use this table as the authority for dispatching workers on Workflow Kit.

| Role | Model | Reasoning effort |
| --- | --- | --- |
| Planning | `gpt-6.3-astra` | medium |
| Implementation | `gpt-6.2-sol` | medium |
| Independent and specialist review | `gpt-6.2-sol` | high |
| Synthesis | `gpt-6.3-astra` | medium |
| Review artifact | `gpt-6.2-sol` | medium |
| GitHub publication | `gpt-6.2-sol` | low |

The orchestrator dispatches each stage or step to a separate worker session
using the role’s assigned model and reasoning effort. Dispatch each
independent reviewer and specialist separately. Designated humans retain
approval authority.

Check that the host can select and verify both settings. If either setting
is unsupported or unverifiable, report the affected role and setting. Arrange
a separate manual handoff that can verify both settings, or obtain an explicit
exception from the designated human. Record the exception, approver and
authorized settings in the ticket. Keep the affected step pending until one
of those paths is available. Avoid silent substitutions and only report
dispatch settings the host or manual handoff can verify.

These assignments apply to this repository. The reusable workflow engine
and CLI stay host and model agnostic. Runtime role assignment support is
deferred to M5.

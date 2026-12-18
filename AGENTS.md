# Working on Workflow Kit

Use the CLI to inspect [explicit ticket state](examples/README.md) and generate
workflow diagrams. The host coordinates work and records decisions manually.

1. Read the current issue and its matching ticket directory. From the
   repository root, run `workflow find ISSUE` to locate the directory. Publish
   numbered drafts under the primary domain responsible for the outcome.
   Follow the [publication rules](docs/workflow.md#publish-a-ticket). Use
   [ticket 001](tickets/workflow/001-document-workflow/plan.md) as a worked example.
2. Consult [the workflow](docs/workflow.md) for the current stage and
   [Workflow Kit risk defaults](docs/workflow.md#risk-changes-which-steps-are-required).
   The main session only orchestrates. Delegate all execution to separate
   workers, including each stage or step, ticket updates, verification and
   GitHub publication. Use the [worker role assignments](#worker-role-assignments)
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

## Coding standards

- Use meaningful named constants for domain limits and policy values. Define
  each shared key or status in one place using an enum, a literal type or a
  named constant, as appropriate.
- Read deployment-specific paths and hosts from configuration. Retrieve
  credentials through the relevant configuration or secret provider.
- Extract shared logic when the third genuine use confirms the same behavior.
  Keep distinct behaviors separate when sharing would require mode flags.
- Start with a direct function. Introduce a base class, factory or registry
  only when a second concrete use needs that abstraction.
- Assemble dependencies such as clients, root paths, clocks and configuration
  at entry points. Pass them as keyword-only arguments to the code that uses
  them. Use direct parameter passing without an injection framework. Pure
  functions need no dependency injection.
- The locked checks in [CI](.github/workflows/checks.yml) must pass before
  handoff. The lint configuration lives in [pyproject.toml](pyproject.toml).
  Give each targeted suppression a reason and link a follow-up when it is
  temporary. Prime the isolated wheel builder cache before running pytest,
  which builds a wheel offline.

  ```sh
  uv run --locked ruff format --check .
  uv run --locked ruff check .
  uv run --locked ruff check --config lint.preview=true --select PLR1702 .
  uv run --locked python scripts/check_types.py
  uv build --wheel --python 3.14
  uv run --locked pytest
  ```

## Worker role assignments

Use the OpenAI column by default. Use the Claude column only when Claude is
explicitly selected for the work. Both columns use the listed reasoning effort.

| Role | OpenAI model | Claude model | Reasoning effort |
| --- | --- | --- | --- |
| Planning | `gpt-6.3-astra` | `claude-opus-5-5` | medium |
| Implementation | `gpt-6.2-sol` | `claude-sonnet-5-5` | medium |
| Independent and specialist review | `gpt-6.2-sol` | `claude-sonnet-5-5` | high |
| Synthesis | `gpt-6.3-astra` | `claude-opus-5-5` | medium |
| Final review classification | `gpt-6.2-sol` | `claude-sonnet-5-5` | low, then medium if uncertain |
| Review artifact | `gpt-6.2-sol` | `claude-sonnet-5-5` | medium |
| GitHub publication | `gpt-6.2-sol` | `claude-sonnet-5-5` | low |

Dispatch each stage or step to a separate worker session using the selected
provider, model and effort. Use one provider for all reviewers in a council
attempt. Dispatch each independent reviewer and specialist separately, and
assign synthesis to a separate worker. Designated humans retain approval
authority.

Dispatch [final review classification](docs/workflow.md#classify-the-reviewed-change)
to a fresh worker independent of planning, implementation, review and
synthesis for the ticket. Verify the settings for each dispatch. If the
low-effort assessment is uncertain, record the uncertainty and repeat at
medium with a fresh worker. Keep the step pending if uncertainty remains, a
required input is missing or the assigned settings cannot be verified. Use
the handoff and escalation rules below.

Verify the provider, model and effort the worker actually uses. If the host
cannot select or verify a setting, or uses a different one, report the role
and the gap. Keep the affected step pending until a separate manual handoff
can verify the assigned settings or the designated human authorizes an
exception. Record the exception, approver and authorized settings in the
ticket. Any authorized exception must preserve the one-provider rule for a
council attempt. Report only verified settings as used.

These assignments govern work on Workflow Kit. Runtime provider profiles
and role assignment support are deferred to M5. The reusable workflow engine
and CLI stay host and provider agnostic.

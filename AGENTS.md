# Working on Workflow Kit

Use the CLI to inspect [explicit ticket state](examples/README.md) and generate
workflow diagrams. The host coordinates work and records decisions manually.

1. Read the current issue and the matching ticket under `tickets/`. Use
   [ticket 001](tickets/001/plan.md) as a worked example.
2. Consult [the workflow](docs/workflow.md) for the current stage. The main
   session only orchestrates. Delegate all execution to separate workers,
   including each stage or step, ticket updates, verification and GitHub
   publication. Give workers the relevant inputs, scope and completion
   criteria. Reserve human approvals for designated people.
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

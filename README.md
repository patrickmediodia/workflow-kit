# Workflow Kit

The goal is a software factory where people and coding agents coordinate
planning, implementation, review and deployment through tickets
stored in the repository. Each ticket records the inputs, pending decisions
and evidence needed to complete a step.

The CLI currently shows help and the installed version. Follow the workflow
manually until commands for ticket processing and status are available.

## Run from a fresh clone

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run
these commands from the repository root. Workflow Kit requires Python 3.14
or later. The first command sets up Python 3.14 and installs the project and
development tools in `.venv` using `uv.lock`.

```sh
uv sync --locked --python 3.14
uv run --locked workflow
uv run --locked workflow --help
uv run --locked workflow --version
```

The first two CLI invocations show the same help. The last prints
`workflow 0.1.0.dev0`.

## Check a change

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy src tests
uv run --locked pytest
```

## Explore the workflow

- Follow [the first ticket](tickets/001/plan.md) to see a human-readable plan
  alongside its [structured inputs](tickets/001/plan/).
- Read [the workflow](docs/workflow.md) for stage responsibilities, risk,
  approvals and delegation to separate workers.
- Read [the design](docs/design.md) for the engine, project configuration,
  skills and open decisions.
- Start with [AGENTS.md](AGENTS.md) when contributing.

# Workflow Kit

The goal is a software factory where people and coding agents coordinate
planning, implementation, review and deployment through tickets
stored in the repository. Each ticket records the inputs, pending decisions
and evidence needed to complete a step.

Use `workflow status` to identify blockers, `workflow next` to find work
ready for delegation and `workflow graph` to generate a Mermaid diagram.
Use `workflow validate` before handing off a structured v1 ticket. The host
coordinates workers, records completions and obtains approvals.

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

## Try the example

```sh
uv run --locked workflow status examples/ticket.json --workflow examples/workflow.yaml
uv run --locked workflow next examples/ticket.json --workflow examples/workflow.yaml --json
uv run --locked workflow graph examples/workflow.yaml --output examples/README.md --check
```

The [four-stage example](examples/README.md) shows two steps ready in parallel
and explains how to regenerate the diagram. The commands above leave the
workflow, ticket and diagram unchanged.

## Check a change

Use the locked Python 3.14 environment from the fresh-clone steps. Prepare
the isolated wheel builder cache before running pytest, which builds a wheel
offline. The type check covers the engine, the mapped software development
package, tests and the check script.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

CI runs these four checks on every pull request and on every push to `main`,
as `Ruff format`, `Ruff lint`, `mypy` and `pytest`. Each job first installs
the locked environment. The Ruff lint job runs stable lint first, then
checks `PLR1702` in preview. The pytest job also primes the isolated wheel
builder cache before running the suite. A failed, cancelled, unfinished or
missing check blocks merging into `main` for everyone, including the owner.
A pull request can change the workflow in `.github/` and its own checks, so
review any change there.

The merge rule is a GitHub ruleset, kept in
[.github/rulesets/main.json](.github/rulesets/main.json). GitHub does not read
that file, so an administrator must apply each change. View the live rule, or
create it if it is missing:

```sh
gh api "repos/{owner}/{repo}/rules/branches/main"
gh api "repos/{owner}/{repo}/rulesets" --method POST --input .github/rulesets/main.json
```

To update an existing rule, or turn it back on, list the rules to find its ID.
Then replace `<id>` in the second command:

```sh
gh api "repos/{owner}/{repo}/rulesets"
gh api "repos/{owner}/{repo}/rulesets/<id>" --method PUT --input .github/rulesets/main.json
```

An administrator can turn the rule off or change it. A commit that already
passed can be pushed straight to `main`. Force pushes are not blocked, but the
pushed commit must have passed.

## Explore the workflow

From the repository root, run `workflow find 38` to locate issue #38 offline.
Pass the printed path to commands such as `workflow validate`.

- Follow [the first ticket](tickets/workflow/001-document-workflow/plan.md) to see a
  human-readable plan alongside its [structured inputs](tickets/workflow/001-document-workflow/plan).
- Read [the workflow](docs/workflow.md) for stage responsibilities, risk,
  approvals and delegation to separate workers.
- Read [the design](docs/design.md) for the engine, project configuration,
  skills and open decisions.
- Read the [proposed roadmap](docs/roadmap.md) for the delivery sequence.
- Start with [AGENTS.md](AGENTS.md) when contributing.

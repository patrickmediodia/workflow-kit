## Problem and scope

The repository describes a CLI but has no executable entry point. Give contributors a reproducible development environment and a small command they can verify before building workflow features.

Python 3.14 is the minimum supported version. The owner selected Typer. Use the command `workflow`. The initial development version is `0.1.0.dev0`. This ticket covers help and version only. Defer status and other workflow commands, ticket processing, CI automation, release distribution and deployment.

## Research and direction

Use a [uv packaged application](https://docs.astral.sh/uv/concepts/projects/init/#applications) with a console entry point and [locked dependencies](https://docs.astral.sh/uv/concepts/projects/sync/). [Typer](https://typer.tiangolo.com/tutorial/commands/one-or-multiple/) adds a runtime dependency compared with [argparse](https://docs.python.org/3.14/library/argparse.html), and supports typed command handlers as the CLI grows. Use a single callable for now. When adding the first subcommand, preserve its name with a group callback. Read the version from [installed distribution metadata](https://docs.python.org/3.14/library/importlib.metadata.html#distribution-versions).

## Risk assessment

Profile **Standard**. This is the first executable interface and affects contributors and future automation. No released consumers or data migration exist. The new Python floor may require contributors to install an interpreter. Document setup with uv and verify on Python 3.14. A revert removes the foundation without changing ticket data. Request independent review after self-review.

## User stories

- **US-001** As a contributor, I want to run Workflow Kit from a fresh clone so that I can confirm my setup and see what the CLI supports.
- **US-002** As a maintainer, I want repeatable checks for Python changes so that I can catch regressions before merging.

## Acceptance criteria

- [ ] **AC-001 · US-001** Following the README in a fresh clone, `uv sync --locked --python 3.14` installs the project and development tools using the committed lockfile. The project declares Python >=3.14 and rejects an explicitly requested Python 3.13 environment.
- [ ] **AC-002 · US-001** Both `workflow` and `workflow --help` exit 0 and print usage, purpose and available options to stdout. Help advertises no workflow commands. `workflow --version` exits 0 and prints `workflow <installed version>` to stdout.
- [ ] **AC-003 · US-001** Each of `workflow --unknown` and `workflow status` exits 2 with a useful diagnostic on stderr and no traceback. None of these invocations creates or modifies ticket data.
- [ ] **AC-004 · US-002** The README documents the checks below. All pass on Python 3.14 using locked project tools. Pytest exercises the installed command outside the checkout and checks the behavior in AC-002 and AC-003.
- [ ] **AC-005 · US-002** After self-review, an independent reviewer records a verdict and evidence for the reviewed revision. The linked pull request lists checks and any gaps.

## Implementation details

1. Configure `pyproject.toml`, `src/workflow_kit/`, the `workflow` console entry point, dev dependencies and `uv.lock`. Update README setup and distinguish available features from planned ones. Verify AC-001 in a clean environment and confirm the interpreter version.
2. Implement Typer help and version, then test the executable in a temporary working directory with and without existing ticket data. Check exit codes, output streams, key text and unchanged files. Avoid full help snapshots. (AC-002, AC-003)
3. Set Ruff's formatting target to 80 columns and extend default lint rules with Google docstrings, imports and naming (`D`, `I`, `N`). Enable strict mypy for source and tests. Run `uv run --locked ruff format --check .`, `uv run --locked ruff check .`, `uv run --locked mypy src tests` and `uv run --locked pytest`. Record evidence against each criterion and request independent review. (AC-004)

4. Review the implementation independently and record the verdict, checked revision and evidence in the ticket and linked pull request. (AC-005)

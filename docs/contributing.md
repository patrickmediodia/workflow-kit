# Contribute to Workflow Kit

This guide covers the checks for changes to Workflow Kit itself. Consumer
projects use their own checks. For releases, see the
[release guide](releasing.md).

## Development checks

Install [uv](https://docs.astral.sh/uv/) 0.13.6, Git and Bash. From the
repository root, set up Python 3.14.x and run the locked checks.

```sh
uv lock --check
uv sync --locked --python 3.14
bash scripts/ci/check-static.sh
uv run --locked --extra ui python -m pytest
```

The [static script](../scripts/ci/check-static.sh) first checks all tracked
`.py` and `.pyi` files for [`noqa` directives](../scripts/ci/check_noqa.py).
Stage new files before checking. To run this check alone, use
`uv run --locked --extra ui python scripts/ci/check_noqa.py` from the root.

The script rejects unassigned tracked Python tests and runs Ruff formatting
and lint. Its targeted preview checks
cover nested blocks (`PLR1702`), missing `Returns:` sections (`DOC201`) and
undocumented exceptions (`DOC501`). The script also runs strict mypy,
Pylint's [C9001 import rule](../scripts/ci/pylint_imports.py) and shell lint
and formatting checks.

During review:

- Check that docstrings explain what return values mean and when callers can
  expect each exception.
- Follow the [Python conventions](../workflow/implementation.md#python) for
  manual import review.

For `Raises:` entries and lint violations:

- Trace error handlers before adding a `Raises:` entry. If a function catches an
  exception and returns a status instead, document that status.
- Fix lint violations without adding ignores.

Resolve failures before handoff.

The locked contributor dependencies include ShellCheck (`shellcheck-py`),
shfmt (`shfmt-py`), PyYAML and its type stubs. The `uv sync` command above
installs these tools with the Python development tools. Run the shell checks
alone from the repository root with the following command.

```sh
uv run --locked python -m scripts.ci.check_shell
```

The shell gate runs ShellCheck and `shfmt -d -i 2 -ci -bn` against tracked
shell scripts and inline Bash in the checks and release workflows, including
single-line and multiline `run` steps and Bash shell aliases. It parses
workflow YAML and reads scripts as data, reports missing tools, unreadable
workflows and violations as failures, and leaves source files unchanged.
Review the [Bash conventions](../workflow/implementation.md#bash) for
manual checks.

The [contributor workflow](../.github/workflows/checks.yml) runs the same
static script and separate release, tooling (including the manager and package
checks) and monitor test jobs. Monitor tests cover both headless and UI
installations. Run any scope or file locally.

```sh
uv run --locked python -m pytest tests/release
uv run --locked python -m pytest tests/tooling
uv run --locked python -m pytest tests/tooling/test_manager_*.py
uv run --locked --extra ui python -m pytest \
  tests/state tests/persistence tests/reporting tests/monitoring
uv run --locked python -m pytest tests/release/test_init.py
```

For a small follow-up to a pull request, run the affected test files and the
static script locally. Hosted CI runs the full suite on the pushed commit.

Assign new tests to a covered scope or add CI coverage. Keep release tests flat
or use package markers in nested directories for unittest discovery.

Dependencies differ by use:

- Development dependencies, including the shell checking tools, are
  contributor-only.
- The required reporting tools have their own runtime dependencies.
- The terminal viewer uses the optional UI extra.
- The adoption and release scripts run without Bash using the Python 3.14
  standard library. Packaging and release verification also require Git.

The [monitor development reference](monitor/development.md) describes package
boundaries and includes checks for the headless installation.

When a change alters rules that agents or people follow, have a fresh worker act
out realistic scenarios using only the changed guides. Tests and CI cannot show
whether the text is clear.

Before proposing new wording for a rule, search the other guides for text about
the same step, and include any edits they need.

## Worker roles

To change a role:

- Edit roles, models and effort in `adapters/roles.toml`. The repository holds
  no finished role files.
- When a role's fixed reading changes, update the
  [worker reading table](../workflow/delegation.md#worker-reading) too. The
  tests compare them.

The [worker roles guide](../adapters/README.md#work-on-the-roles) explains each
change, including adding a role or host. Run the role tests alone with this
command.

```sh
uv run --locked python -m pytest tests/tooling/test_manager_roles.py tests/tooling/test_manager_hosts.py
```

## Codex rules

For `.codex/rules/*.rules`:

- Follow the
  [Bazel Starlark style guide](https://bazel.build/rules/bzl-style).
- Keep these files to literal `prefix_rule` calls with explicit keyword
  arguments. The restricted syntax is compatible with Python's parser.
- Use the locked Ruff formatter and targeted lint rules for that subset, with
  Ruff's keyword spacing and the kit's 80-column target. Ruff recognizes the
  Codex-provided `prefix_rule` builtin in this check.

Run the same formatting and lint commands as the blocking static gate.

```sh
uv run --locked --extra ui ruff format --check --extension rules:python .codex/rules/*.rules
uv run --locked --extra ui ruff check --extension rules:python \
  --select E4,E7,E9,E501,F --config 'builtins = ["prefix_rule"]' .codex/rules/*.rules
```

To format the rules, omit `--check` from the first command. Ruff's version is
locked in `uv.lock`.

The rules are checked in two ways:

- **Tests.** The [Codex adapter test](../tests/release/test_codex_adapter.py)
  checks the literal syntax, approved prefixes and decisions in blocking release
  tests.
- **Manual review.** Reviewers must also manually assess rule semantics,
  authority, inline examples and compatibility with the actual Codex policy
  engine. Use `codex execpolicy check` with a compatible installed Codex CLI
  (verified with 0.179.0), as described in
  [permission setup](../scripts/permissions/github-reads.md#codex-policy-checks).

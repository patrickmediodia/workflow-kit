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
`.py` and `.pyi` files for
[comments that turn off lint rules](../scripts/ci/check_noqa.py).
Stage new files before checking. To run this check alone, use
`uv run --locked --extra ui python scripts/ci/check_noqa.py` from the root.

The script rejects unassigned tracked Python tests and runs Ruff formatting
and lint, which includes the size limits. Its targeted preview checks cover
nested blocks (`PLR1702`), missing `Returns:` sections (`DOC201`) and
undocumented exceptions (`DOC501`). The script also runs strict mypy, Pylint's
[C9001 import rule](../scripts/ci/pylint_imports.py) and shell lint and
formatting checks.

During review:

- Check that docstrings explain what return values mean and when callers can
  expect each exception.
- Follow the [Python conventions](../workflow/implementation.md#python) for
  manual import review.

For `Raises:` entries and lint violations:

- Trace error handlers before adding a `Raises:` entry. If a function catches an
  exception and returns a status instead, document that status.
- Fix lint violations without adding ignores, in comments or settings. The
  general advice to suppress functions already over a limit does not apply here.
- Keep every function, tests included, within these limits: complexity 8, 30
  statements, 12 branches, 6 returns and 5 arguments. Simplify a function that
  goes over. Arguments are counted as Ruff counts them. It leaves out `*args`,
  `**kwargs` and parameters named like `_` or `_value`, though a name that also
  ends with an underscore, such as `_value_`, still counts. It also takes one
  off a method's count, for `self` or `cls`, unless the method is static. It
  skips functions decorated with `typing.override` or `typing.overload`, and
  stub files (`.pyi`).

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
  tests/tracking tests/monitoring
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

## Changing rules

When a change alters rules that agents or people follow, have a fresh worker act
out realistic scenarios using only the changed guides. Tests and CI cannot show
whether the text is clear.

Before you hand off shortened or reworded rules, compare old and new as
[Writing](../workflow/artifacts.md#writing) says. Have the reviewer compare them
too. Give the reviewer only the old text first, and the new text after they have
listed its rules.

Before proposing new wording for a rule, search the other guides for text about
the same step, and include any edits they need.

## Rules and what enforces them

[Enforce rules](../workflow/implementation.md#enforce-rules) says when a rule
gets a check. In the table, **CI** means the
[contributor workflow](../.github/workflows/checks.yml). Its jobs run on every
pull request and push to `main`. GitHub requires them on `main` and `feature/*`.

| Rule | What enforces it | Where it runs |
| --- | --- | --- |
| Python formatting, lint, docstrings, imports and strict types ([details](#development-checks)) | [Static script](../scripts/ci/check-static.sh), with [settings](../pyproject.toml) and the [import rule](../scripts/ci/pylint_imports.py) | Local, CI `static` |
| No comments that turn off lint rules: `noqa`, or Ruff's `ignore`, `disable` and `file-ignore` | [`check_noqa.py`](../scripts/ci/check_noqa.py) | Local, CI `static` |
| Functions stay within the [size limits](#development-checks), with no exceptions in settings | [Static script](../scripts/ci/check-static.sh), [limit tests](../tests/tooling/test_size_limits.py) | Local, CI `static` and `tooling-tests` |
| Tracked shell scripts, and Bash in the checks and release workflows, pass lint and formatting | [`check_shell.py`](../scripts/ci/check_shell.py) | Local, CI `static` |
| [GitHub read permissions](#github-read-permissions): the list, the guide and the approved commands agree, and list only known reads | [Permission tests](../tests/tooling/test_manager_permissions.py), manager validation | Local, CI `tooling-tests` |
| Generated Codex rules: format, lint, literal syntax and approved prefixes | [Static script](../scripts/ci/check-static.sh), [permission tests](../tests/tooling/test_manager_permissions.py) | Local, CI `static` and `tooling-tests` |
| The Claude Code hook only allows or stays silent, accepts only the recorded options, imports only the standard library, parses as Python 3.9 and starts only from system folders without site files | [Permission tests](../tests/tooling/test_manager_permissions.py), [static script](../scripts/ci/check-static.sh) | Local, CI `tooling-tests` and `static` |
| Python test files belong to a CI test job | [Static script](../scripts/ci/check-static.sh) | Local, CI `static` |
| The lockfile matches the project | `uv lock --check` in [CI](../.github/workflows/checks.yml) | Local, every CI job |
| Package layers import only what they may | [Boundary test](../tests/tooling/test_package_boundaries.py) | Local, CI `tooling-tests` |
| Reporting commands take names, never IDs, and refuse an event that the task's progress does not allow | [Reporting tests](../tests/tracking/reporting) | Local, CI `monitor-tests` |
| The monitor works without the UI extra | Headless steps in [CI](../.github/workflows/checks.yml) | Local, CI `monitor-tests` |
| [Worker roles](#worker-roles) match the reading and role tables | [Role tests](../tests/tooling/test_manager_roles.py) | Local, CI `tooling-tests` |
| Every workflow file is installed, by both installers | [Installer test](../tests/release/test_init.py), [manager test](../tests/tooling/test_manager_releases.py) | Local, CI `release-tests` and `tooling-tests` |
| Installed role and integration files name kit files that exist | [Lifecycle test](../tests/tooling/test_manager_lifecycle.py) | Local, CI `tooling-tests` |
| Only `write-docs-and-issues` starts without an explicit request | [Skill test](../tests/release/test_skills.py), [manager check](../src/workflow_kit/manager/skills.py) | Local, CI `release-tests` and `tooling-tests` |
| Skills hold only files and settings that the manager installs, and run no command while loading | [Local setting test](../tests/tooling/test_manager_local.py), [skill test](../tests/release/test_skills.py), manager validation | Local, CI `tooling-tests` and `release-tests` |
| A release tag is a version on `main`, and its downloads match it | [Release workflow](../.github/workflows/release.yml) | After a tag is pushed |
| `main` and `feature/*` change by pull request with CI passing, without force push or deletion | `main` branch protection, `Protect feature branches` ruleset | GitHub |
| Published release tags do not move or disappear | `Protect release tags` ruleset | GitHub |
| No auto-merge | **Allow auto-merge** is off | GitHub |
| No known kinds of credentials in pushes | Secret scanning push protection | GitHub |
| Known vulnerable dependencies are reported | Dependabot alerts | GitHub |

Nothing enforces these, and breaking one would be costly:

- A human [approves](../workflow/approvals.md#final-approval) before merge, tag
  or release. Agents use the owner's account, so
  [settings cannot tell them apart](setup/github-settings.md#what-these-settings-cannot-do).
- Above Lightweight, someone who did not write a change
  [reviews it](../workflow/delegation.md#worker-separation) before merge.
- CI checks are not weakened. GitHub matches required jobs by name only.
- Public records hold
  [no local paths or private data](../workflow/publication.md#issue-body-and-comments).
- GitHub settings stay on, and change only with the owner's approval
  ([recommended settings](setup/github-settings.md)).
- A listed command only reads, and an option the hook accepts cannot write,
  reach another host, read the environment or start a program. See
  [GitHub read permissions](#github-read-permissions).
- An orchestrator accepts a review only with a verdict and a result for each
  criterion ([recording a run](monitor/README.md#host-dispatch-and-reporting)).
  The commands do not check this.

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

## GitHub read permissions

The [permissions guide](../scripts/permissions/github-reads.md) covers users.
These are the sources:

| File | Content |
| --- | --- |
| [`adapters/github-reads.toml`](../adapters/github-reads.toml) | The commands |
| [`adapters/claude/github_reads.py`](../adapters/claude/github_reads.py) | The Claude Code hook and its reviewed options |
| [`adapters/claude/github_reads.json`](../adapters/claude/github_reads.json) | The plugin that registers the hook |
| [`permissions.py`](../src/workflow_kit/manager/permissions.py) | Which commands a list may contain, project paths and Codex rules |

The repository holds no generated permission files. Create them with
`uv run workflow-kit roles --github-reads --apply`, and see
[in a checkout](../scripts/permissions/github-reads.md#in-a-workflow-kit-checkout).

- **Commands.** Add only commands that read.
- **Options.** Read each command's `gh <command> --help` before allowing an
  option. When you move to another `gh` version, update the
  [recorded options](../tests/tooling/fixtures/gh-2.87.3-options.json) and the
  version named in the hook.
- **Hook.** It runs the first `python3` in the system folders, without site
  files, so the permission tests need one there too, 3.9 or later. Claude Code
  treats exit code 2 as a denial, which is why the plugin ends with `|| true`.
- **Codex rules.** They follow the
  [Bazel Starlark style guide](https://bazel.build/rules/bzl-style).

Reviewers must assess what each command and option can do, and check the
generated rules with `codex execpolicy check` (verified with Codex CLI
0.179.0), as in
[check that it works](../scripts/permissions/github-reads.md#check-that-it-works).

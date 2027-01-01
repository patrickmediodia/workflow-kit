# Contribute to Workflow Kit

Check a change to Workflow Kit itself before you hand it off. Consumer projects
use their own checks. For releases, see the [release guide](releasing.md).

| I want to... | Go to |
| --- | --- |
| Set up and check my change | [Development checks](#development-checks) |
| Change a rule that agents or people follow | [Changing rules](#changing-rules) |
| Change a worker role | [Worker roles](#worker-roles) |
| Change which GitHub commands run without asking | [GitHub read permissions](#github-read-permissions) |
| Find what enforces a rule | [Rules and what enforces them](#rules-and-what-enforces-them) |

## Development checks

1. Install [uv](https://docs.astral.sh/uv/) 0.13.6, Git, Bash and
   [Node.js](https://nodejs.org/) with npm.
2. Stage new files, because some static checks read only tracked files.
3. From the repository root, set up Python 3.14.x and run the locked checks.

   ```sh
   uv lock --check
   uv sync --locked --python 3.14
   npm ci --prefix src/workflow_kit/monitoring/web
   uv run --locked playwright install --only-shell chromium
   bash scripts/ci/check-static.sh
   uv run --locked --extra ui python -m pytest
   ```

4. Check by hand [the rules that no tool checks](#check-by-hand).
5. Resolve failures before handoff.

For a small follow-up to a pull request, run the affected test files and the
static script locally. Hosted CI runs the full suite on the pushed commit.

### Run one check or test scope

Run these from the repository root.

```sh
# Comments that turn off lint rules
uv run --locked --extra ui python scripts/ci/check_noqa.py
# Shell checks
uv run --locked python -m scripts.ci.check_shell
# Release tests
uv run --locked python -m pytest tests/release
# Tooling tests
uv run --locked python -m pytest tests/tooling
# Manager tests only
uv run --locked python -m pytest tests/tooling/test_manager_*.py
# Tracking and monitor tests
uv run --locked --extra ui python -m pytest \
  tests/tracking tests/monitoring
# Standalone installer tests
uv run --locked python -m pytest tests/release/test_init.py
# Lint and format check of the progress page
npm run --prefix src/workflow_kit/monitoring/web check
# Browser tests of the progress page
uv run --locked python -m pytest tests/monitoring/web
```

### Change the progress page

The [page](../src/workflow_kit/monitoring/web) has no build step. The export
copies the files that it lists, and the browser runs them as they are.

- Follow Google's
  [JavaScript](https://google.github.io/styleguide/jsguide.html) and
  [HTML/CSS](https://google.github.io/styleguide/htmlcssguide.html) style guides.
  [Biome](../src/workflow_kit/monitoring/web/biome.json) formats and lints
  JavaScript and CSS, with functions limited to cognitive complexity 8, 30 lines
  and 5 parameters. Fix findings without ignore comments.
- Run Biome with the `check` script above. In an editor that uses Biome, open
  the page folder itself: from the project root, it does not use the page
  settings and can reformat page files. In either case, the editor does not use
  them for `tests/monitoring/web/probes.js`, so do not format that file there.
- Biome does not check HTML, or HTML and SVG inside templates. Keep
  `index.html` a short shell.
- List a new file in the [export](../src/workflow_kit/monitoring/export.py), the
  [export test](../tests/monitoring/test_export.py) and the
  [package test](../tests/tracking/reporting/test_installed.py). Keep it out of
  subfolders, because the export makes none. List a new tool file instead in
  `source-exclude` in `pyproject.toml`, the export test and the
  [package contents test](../tests/tooling/test_package_contents.py).
- Before you check out a revision that has the tools in the project root, delete
  `node_modules` in the page folder. Otherwise, that revision packages it.
- To update lit-html, change its version in `package.json` in the page folder,
  run `npm install` there, and copy `lit-html.js` and `LICENSE` from
  `node_modules/lit-html` over the shipped copies.
- The browser tests use Chromium only. Try other browsers, screen readers and a
  real phone by hand.

### Fix lint violations

- Fix them without adding ignores, in comments or settings. Elsewhere, the
  [coding conventions](../workflow/implementation.md#coding-conventions) allow
  suppressing a function that was already over a new limit. This repository does
  not.
- Keep every function, tests included, within these limits, and simplify one that
  goes over: complexity 8, 30 statements, 12 branches, 6 returns and 5
  arguments.
- Before you add a `Raises:` entry, trace the error handlers. If a function
  catches an exception and returns a status instead, document that status.

Arguments are counted as Ruff counts them:

- `*args`, `**kwargs` and parameters named like `_` or `_value` do not count.
  `_value_` does count, because it also ends with an underscore.
- A method's count is one lower, for `self` or `cls`, unless the method is
  static.
- Functions decorated with `typing.override` or `typing.overload`, and stub files
  (`.pyi`), are skipped.

### Check by hand

During review, check that:

- Docstrings explain what return values mean, and when callers can expect each
  exception.
- Imports follow the
  [Python conventions](../workflow/implementation.md#python).
- Shell code follows the
  [Bash conventions](../workflow/implementation.md#bash).
- The progress page follows the
  [style guides](#change-the-progress-page) where Biome does not check them.
  With the keyboard and by eye, its focus order, zoom and labels still work, and
  it still looks as approved.

### What the static script checks

Besides what the [rules table](#rules-and-what-enforces-them) names, the
[static script](../scripts/ci/check-static.sh) runs Ruff preview checks for
nested blocks (`PLR1702`), missing `Returns:` sections (`DOC201`) and
undocumented exceptions (`DOC501`).

The shell checks run ShellCheck and `shfmt -d -i 2 -ci -bn` on tracked shell
scripts, and on inline Bash in the checks and release workflows, including
single-line and multiline `run` steps and Bash shell aliases. They parse the
workflow YAML and read scripts as data. Missing tools, unreadable workflows and
violations are failures. Source files are not changed.

### Tests in CI

The [contributor workflow](../.github/workflows/checks.yml) runs the static
script, and separate release, tooling (including the manager and package checks)
and monitor test jobs. The
[monitor development reference](monitor/development.md) describes package
boundaries and the headless checks.

Put each new test in a folder that a CI test job runs, or add CI coverage for
it. Keep tests directly in `tests/release`, or add `__init__.py` to each
subfolder, so that unittest finds them.

### Dependencies

- The page folder's `package.json` and its lockfile hold Biome, axe-core and
  lit-html for contributors. The package leaves these tools out. Installed users
  need no Node.js, because it ships a copy of lit-html.
- Development dependencies, including Playwright, the shell tools ShellCheck
  (`shellcheck-py`) and shfmt (`shfmt-py`), PyYAML and its type stubs, are for
  contributors only.
- The installed package's one runtime dependency is watchfiles.
- The terminal viewer uses the optional `ui` extra.
- The adoption and release scripts run without Bash, using the Python 3.14
  standard library. Packaging and release verification also need Git.

## Changing rules

Follow these steps to change a rule that agents or people follow.

1. Before you propose new wording for a rule, search the other guides for text
   about the same step, and include any edits they need.
2. When your change alters rules, give a fresh worker, who has not seen the
   change, only the changed guides, and ask what it would do in realistic cases.
3. Before you hand off shortened or reworded rules, compare old and new as
   [Writing](../workflow/artifacts.md#writing) says.
4. Have the reviewer compare the old and new text too. Give them the old text
   first, and the new text only after they have listed the old rules.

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
| A run saves only the steps and new attempts that the [saved steps table](monitor/reporting.md#saved-steps-and-dependencies) allows, whoever sends them | [Rule](../src/workflow_kit/tracking/state/decisions.py), [rule tests](../tests/tracking/state/test_decisions.py) | Local, CI `monitor-tests` |
| A state root that already had runs gets no kind, dependency or saved step before `turn-on-states` | [Command tests](../tests/tracking/reporting/test_step_commands.py) | Local, CI `monitor-tests` |
| The lockfile matches the project | `uv lock --check` in [CI](../.github/workflows/checks.yml) | Local, every CI job |
| The package leaves out the page tools | [Package contents test](../tests/tooling/test_package_contents.py) | Local, CI `tooling-tests` |
| Package layers import only what they may | [Boundary test](../tests/tooling/test_package_boundaries.py) | Local, CI `tooling-tests` |
| The progress page's JavaScript and CSS pass lint, formatting and size limits, with no ignore comments ([details](#change-the-progress-page)) | [Static script](../scripts/ci/check-static.sh), with [settings](../src/workflow_kit/monitoring/web/biome.json) | Local, CI `static` |
| Report text never becomes HTML or code in the page | [Biome rule](../scripts/ci/no-raw-html.grit), [hostile text test](../tests/monitoring/web/test_hostile.py) | Local, CI `static` and `monitor-tests` |
| The shipped lit-html is the published copy of the locked version | [Static script](../scripts/ci/check-static.sh) | Local, CI `static` |
| An export holds only the named runs and the listed fields, keeps each task's address, and goes only to a private folder outside Git checkouts | [Export tests](../tests/monitoring/test_export.py) | Local, CI `monitor-tests` |
| The page loads only its own files, follows the data contract, fits each screen and has no violation that axe detects | [Browser tests](../tests/monitoring/web) | Local, CI `monitor-tests` |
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
- The orchestrator approves a ticket plan only under a
  [delegated approval](../workflow/approvals.md#delegated-approval-of-ticket-plans),
  and never records it as the human's. The review of the ticket checks this.
- Above Lightweight, someone who did not write a change
  [reviews it](../workflow/delegation.md#worker-separation) before merge.
- CI checks are not weakened. GitHub requires a job by its name, so a job that
  does less under the same name still passes.
- For a [release assessment](releasing.md#request-a-release-assessment),
  independent reviewers check the history, test coverage, findings and notes
  against the current main SHA. Host settings control invocation only.
- The [`share-progress` skill](../skills/share-progress/SKILL.md) publishes only
  to a page private to the user, after the session reads the data for secrets.
  The export command cannot see who can open a hosted page.
- Public records hold
  [no local paths or private data](../workflow/publication.md#issue-body-and-comments).
- A temporary copy of `gh` runs only after the user agrees and
  [both checks of the download pass](../workflow/publication.md#when-gh-is-too-old).
- GitHub settings stay on, and change only with the owner's approval
  ([recommended settings](setup/github-settings.md)).
- A command in the GitHub read list only reads, and an option that the hook
  accepts cannot write, reach another host, read the environment or start a
  program. See [GitHub read permissions](#github-read-permissions).
- An orchestrator accepts a review only with a verdict and a result for each
  criterion ([recording a run](monitor/README.md#host-dispatch-and-reporting)).
  The commands do not check this.

## Worker roles

1. Edit roles, models and effort in `adapters/roles.toml`.
2. If you change what a role's `instructions` tell it to read, update the
   [worker reading table](../workflow/delegation.md#worker-reading) too.
3. Run the role tests.

   ```sh
   uv run --locked python -m pytest tests/tooling/test_manager_roles.py tests/tooling/test_manager_hosts.py
   ```

The [worker roles guide](../adapters/README.md#work-on-the-roles) explains each
kind of change, including adding a role or host.

## GitHub read permissions

For using the permissions, see the
[permissions guide](../scripts/permissions/github-reads.md). To change them, edit
these sources:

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
- **Options.** Read the command's `gh <command> --help` before you allow an
  option. When you move to another `gh` version, update the
  [recorded options](../tests/tooling/fixtures/gh-2.87.3-options.json) and the
  version named in the hook.
- **Hook.** It runs the first `python3` in the system folders and ignores
  installed packages. The permission tests also need Python 3.9 or later there.
  Claude Code treats exit code 2 as a denial, which is why the plugin command
  ends with `|| true`.
- **Codex rules.** Follow the
  [Bazel Starlark style guide](https://bazel.build/rules/bzl-style).

Reviewers must assess what each command and option can do, and check the
generated rules with `codex execpolicy check` (verified with Codex CLI 0.179.0),
as in
[check that it works](../scripts/permissions/github-reads.md#check-that-it-works).

### Add a read command

1. Add it to [`adapters/github-reads.toml`](../adapters/github-reads.toml).
2. In `gh pr view`, `pr` is the subject and `view` the verb. If yours is new,
   add it to `_ALLOWED` in
   [`permissions.py`](../src/workflow_kit/manager/permissions.py), which holds
   what the list may contain. `_ALLOWED` pairs every subject with every verb,
   except under `gh search`. So a new subject also allows `view`, `list`,
   `status`, `checks`, `diff` and `watch`, and a new verb applies to every
   subject. Check that each command your addition allows only reads.
3. Add its reviewed options to `OPTIONS` in the
   [hook](../adapters/claude/github_reads.py).
4. Add every option that `gh <command> --help` lists, not only the ones that you
   allow, to the
   [recorded options](../tests/tooling/fixtures/gh-2.87.3-options.json).
5. Add it to the command list in the
   [permission tests](../tests/tooling/test_manager_permissions.py).
6. Add it to the list at the top of the
   [permissions guide](../scripts/permissions/github-reads.md).
7. In the release notes,
   [say that users must first update the `workflow-kit` command](releasing.md#release-notes-for-the-manager).

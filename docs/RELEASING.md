# Release Workflow Kit

This guide is for Workflow Kit contributors and maintainers. Consumer projects
use their own checks and release processes.

Obtain explicit human approval before tagging and separate approval before
publishing a release.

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

During review, check that docstrings explain what return values mean and
when callers can expect each exception. Trace error handlers before adding
a `Raises:` entry. If a function catches an exception and returns a status
instead, document that status. Fix lint violations without adding ignores.
Follow the [Python conventions](workflow/implementation.md#python) for
manual import review. Resolve failures before handoff.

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
Review the [Bash conventions](workflow/implementation.md#bash) for
manual checks.

The [contributor workflow](../.github/workflows/checks.yml) runs the same
static script and separate release, tooling and monitor test jobs. The monitor
job covers the state, persistence, reporting and monitoring packages, including
the headless and optional UI environments. The tooling tests include the package dependency checks and manager tests for
release discovery, provenance, installation, lifecycle and recovery. Run any scope or an individual file locally.

```sh
uv run --locked python -m pytest tests/release
uv run --locked python -m pytest tests/tooling
uv run --locked python -m pytest tests/tooling/test_manager_*.py
uv run --locked --extra ui python -m pytest \
  tests/state tests/persistence tests/reporting tests/monitoring
uv run --locked python -m pytest tests/release/test_init.py
```

Assign new tests to a covered scope or add CI coverage. Keep release tests flat
or use package markers in nested directories for unittest discovery.

Development dependencies, including the shell checking tools, are
contributor-only. The optional reporting and monitoring package has its own
runtime dependencies. The [monitor guide](monitor.md) describes the package
boundaries and includes checks for the headless installation. The
adoption and release scripts run without Bash using the Python 3.14 standard
library. Packaging and release verification also require Git.

### Codex rules

Follow the [Bazel Starlark style guide](https://bazel.build/rules/bzl-style)
for `.codex/rules/*.rules`. Keep these files to literal `prefix_rule` calls
with explicit keyword arguments. The restricted syntax is compatible with
Python's parser. Use the locked Ruff formatter and targeted lint rules
for that subset, with Ruff's keyword spacing and the kit's 80-column target.
Ruff recognizes the Codex-provided `prefix_rule` builtin in this check.
Run the same formatting and lint commands as the blocking static gate.

```sh
uv run --locked --extra ui ruff format --check --extension rules:python .codex/rules/*.rules
uv run --locked --extra ui ruff check --extension rules:python \
  --select E4,E7,E9,E501,F --config 'builtins = ["prefix_rule"]' .codex/rules/*.rules
```

To format the rules, omit `--check` from the first command. Ruff's version is
locked in `uv.lock`. The
[Codex adapter test](../tests/release/test_codex_adapter.py) checks the
literal syntax, approved prefixes and decisions in blocking release tests.
Reviewers must also manually assess rule semantics, authority, inline
examples and compatibility with the actual Codex policy engine.
Use `codex execpolicy check` with a compatible installed Codex CLI
(verified with 0.179.0), as described in
[permission setup](INTEGRATIONS.md#optional-codex-github-read-permissions).

## Check the candidate

Use Git and Bash for the candidate checks, which include tests of the
workflow's provenance gates. From the root of a clean checkout of the approved
`main` commit, confirm `python3 --version` reports Python 3.14.x, then substitute
the approved full SHA.

```sh
set -eu
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
python3 -m unittest discover -s tests/release
python3 scripts/package.py "$revision" "$check_dir/candidate.zip"
```

[Package](../scripts/package.py) verifies an archive of the exact commit,
including hidden files, independently of dirty or untracked files. It checks
regular file paths, bytes, readability and the required SHA comment against
Git. The output parent must exist and support hard links. Success prints the
SHA and output path. Failure exits nonzero and cleans temporary files.
Existing files and dangling links block creation. Keep the output directory
stable and choose a new output path when retrying.

Confirm the candidate's [file list](STANDALONE.md#expected-source-files) matches
the approved commit and exercise [setup](STANDALONE.md#adopt-selected-files) in a
new project and one with local guidance, license, settings and conflicting
paths. Confirm the default selection contains the
[complete guide](STANDALONE.md#default-files), with working required links and
optional templates selected only by their flags.
Exercise [migration and rollback](STANDALONE.md#upgrade-or-roll-back) in the
customized project, checking retained rules and restored paths. Check that a
missing hidden file and a ZIP containing the wrong commit's bytes fail
verification.
Exercise the manager using the verified candidate and the local fixture tests.
Install the manager as an isolated uv tool from the verified source and check
`workflow-kit --version` and `workflow-kit --help`. Run the locked tooling tests
and rehearse managed installation, version changes, rollback, migration and
both exit operations in disposable projects. Use fixture releases for the
unpublished candidate and older verified releases for live checks.

Record the SHA and results and resolve failures before tagging.

For a manual alternative using Git and ZIP tools, create the candidate in a
new temporary directory.

```sh
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
```

Follow the [archive checks](STANDALONE.md#download-and-check-the-archive) before
extraction and require the SHA comment. Compare its relative file list with
`git ls-tree -r --name-only "$revision"` and each file with
`git show "$revision:<path>"`. Use the verified candidate as the adoption
and published-download reference. Delete unwanted candidates separately.

## Check the published downloads

Before an approved tag push, confirm the target contains the intended
[release workflow](../.github/workflows/release.yml). It runs on `v*` tag
pushes and skips deletions. It requires `vMAJOR.MINOR.PATCH` (decimal
components), checks lightweight or annotated tag provenance against the
event and fetched `origin/main`, selects Python 3.14 and runs the release
unittest suite before verifying the candidate and both GitHub ZIPs.

The workflow has read-only repository access, checks ZIPs as data and
leaves tag creation, asset uploads and publication to humans. It runs after
tagging. Require a successful hosted run.

From the reviewed checkout with Python 3.14.x, Git and network access,
confirm the intended tag resolves to the approved SHA and run the live
comparison, substituting the tag and SHA.

```sh
revision='<approved full commit SHA>'
python3 scripts/verify_release.py patrickmediodia/workflow-kit v0.1.0 "$revision"
```

[Verification](../scripts/verify_release.py) checks both the tag and full-SHA
ZIPs against Git, allowing variations in root names and encoding. It reports
each result and exits nonzero on any failure. Alternatively, repeat the
[manual archive checks](STANDALONE.md#download-and-check-the-archive) for both URLs
and compare each extracted root with the verified candidate using `diff -r`.

Record the hosted run and live comparison results against the approved SHA.
Resolve failures before announcing the release.


## Release notes for the manager

The release must be published and stable, with a `vMAJOR.MINOR.PATCH` tag.
After completing the existing approval and verification gates, include exactly
one machine-readable line with the previously approved full, lowercase,
40-character commit SHA in the release notes.

```text
Approved-Commit: <approved full commit SHA>
```

Replace the placeholder with the actual approved commit. The tag must resolve
to that commit. Older published releases without the field can be selected
with the manager's explicit `--approved-commit` option using the approved
release record. Existing managed installations retain their recorded pins.

After publication, verify that `workflow-kit versions` lists the released
version. Preview its installation with a verified installed manager in a
disposable project, confirm the release SHA and selected files, apply the
installation and check offline `status`. Review the resulting root entry and
workflow routes. Exercise uninstall or eject and record the result before
announcing the release. Follow the [manager guide](SETUP.md#manage-published-releases).

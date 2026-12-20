# Release Workflow Kit

Obtain explicit human approval before tagging or publishing.

## Development checks

Install [uv](https://docs.astral.sh/uv/) and run the locked checks from the
repository root. The [contributor workflow](.github/workflows/checks.yml)
runs three independent jobs (`static`, `release-tests` and `tooling-tests`)
on pull requests and pushes to `main`, using uv 0.13.6 and Python 3.14.x.
Git is required by the tests.

```sh
uv lock --check
uv sync --locked --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked mypy
uv run --locked python -m pylint scripts tests tools
uv run --locked python -m pytest
```

Ruff checks formatting, lint and nested code complexity. Strict mypy checks
types, and Pylint's configured
[`direct-symbol-import` rule](tools/check_imports.py) (C9001) flags absolute
`from` imports of uniquely resolved nonmodule symbols outside its exemptions.
Review aliases, exceptions and uncertain imports manually as required by the
[Python coding conventions](AGENTS.md#python-coding-conventions).
The `static` job also checks that every tracked Python file under `tests/`
belongs to one of the two test scopes. Assign new tests to the appropriate
directory or add CI coverage for any new scope. This command must succeed and
return no paths.

```sh
git ls-files -- ':(top,glob)tests/**/*.py' \
  ':(top,exclude,glob)tests/release/**' \
  ':(top,exclude,glob)tests/tooling/**'
```

The full local pytest command above runs both scopes. To run either scope
independently, use the same commands as the `release-tests` and `tooling-tests`
jobs, respectively.

```sh
uv run --locked python -m pytest tests/release
uv run --locked python -m pytest tests/tooling
```

`tests/release/` contains the standard-library unittest cases for the init,
package and release verification scripts. Keep these tests in a flat directory
or add package markers (`__init__.py`) to nested test directories so unittest
discovery finds them. `tests/tooling/` contains the Pylint CLI tests for the
contributor checks. For a focused check, pass an individual test file to pytest.

Resolve all failures before handoff. These tools are development dependencies.
Run the adoption and release scripts directly with Python 3.14.x, without
development tools. Candidate and tag verification use the standard-library
unittest suite.

## Check the candidate

From a clean checkout of the approved `main` commit, replace `revision` with its
full SHA and run the checks from the repository root. The release tools and
test suite require Python 3.14.x. Check that `python3 --version` reports that
version before running the commands.

```sh
set -eu
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
python3 -m unittest discover -s tests/release
python3 scripts/package.py "$revision" "$check_dir/candidate.zip"
```

The package command uses the Python 3.14 standard library and Git. The output's
parent directory must exist and support hard links. The command checks the
full commit SHA, archives exactly that commit (including hidden files), then
verifies ZIP readability, revision comment, relative paths and file bytes
against Git. It ignores dirty and untracked changes. It supports regular
tracked files and rejects unsupported tree entries.

Success prints the SHA and output path. Failure exits nonzero and cleans up
temporary files. The verified ZIP is placed at the requested path exclusively.
An existing file or dangling link causes failure. Choose a new output path on
retry. Keep the output directory stable during the check.

Compare the candidate with the [source inventory](SETUP.md#expected-source-files).
Exercise [setup](SETUP.md#adopt-selected-files) in a new project and in a
project with local guidance, license, settings and a conflicting destination.
Check that a missing hidden file and a readable ZIP with the wrong commit's
contents fail verification. Record the SHA, checks and failures in the release
work record and resolve failures before tagging. Delete unwanted candidates
separately.

For a manual package check without Python, use Git, ZIP utilities and standard
file tools. Create a candidate in a new temporary directory.

```sh
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
```

Use the [archive checks](SETUP.md#download-and-check-the-archive) for
readability and ZIP entry names and types before extraction. Require its SHA
comment. Compare the extracted relative file list against
`git ls-tree -r --name-only "$revision"` and each file's bytes against
`git show "$revision:<path>"`. Use the verified candidate as the reference for
manual adoption and live download checks.

## Check the published downloads

The release verification workflow runs on pushes of tags matching `v*` and
skips deletions. It requires a full version tag of the form
`vMAJOR.MINOR.PATCH` with decimal components. It verifies that the fetched
lightweight or annotated tag resolves to the event commit and that the commit
is reachable from fetched `origin/main` before executing project code.

After verifying provenance, the workflow selects Python 3.14.x, runs
standard-library unittest discovery from `tests/release/`, builds and verifies
a temporary candidate, then downloads both the tag and
full-SHA GitHub source ZIPs and checks each against the event commit. It
requires exact relative file paths and bytes, allows
different enclosing directory names and ZIP encoding, and validates any
revision comment. It fails on missing or altered files, unsafe or duplicate
paths, unreadable archives, incorrect comments or failed downloads.

The workflow uses read-only repository access and does not execute downloaded
code, upload assets, create tags or publish a release. A tag supplies its own
workflow revision. Confirm the approved tag target includes the intended
workflow before tagging. Checks run after a tag push and cannot establish
prior human approval or prevent a tag push. Require a successful hosted run.

You can run the same archive comparisons locally from the reviewed checkout
after verifying that the tag resolves to the approved commit and that
`python3 --version` reports Python 3.14.x.

```sh
python3 scripts/verify_release.py patrickmediodia/workflow-kit v0.1.0 "$revision"
```

Substitute the intended tag and SHA. The command needs Python 3.14.x, Git and
network access. It prints each result and exits nonzero if any check fails.
Alternatively, repeat the [manual archive checks](SETUP.md#download-and-check-the-archive)
with both GitHub URLs and compare both extracted roots to the verified
candidate using `diff -r`.

Resolve failures before announcing the release. Record the hosted run and live
download results against the approved SHA. Local tests and candidate checks
cannot establish that the live GitHub downloads are correct.

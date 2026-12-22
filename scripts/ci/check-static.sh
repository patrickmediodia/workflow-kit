#!/usr/bin/env bash
set -euo pipefail

CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

echo 'Check test scopes'
if ! unassigned=$(git ls-files -- ':(top,glob)tests/**/*.py' \
  ':(top,exclude,glob)tests/release/**' \
  ':(top,exclude,glob)tests/tooling/**'); then
  echo 'Unable to list tracked test files. Run from a Git checkout.' >&2
  exit 1
fi
if [[ -n "$unassigned" ]]; then
  echo 'Assign these Python files to tests/release or tests/tooling, or add CI coverage for their scope:' >&2
  printf '%s\n' "$unassigned" >&2
  exit 1
fi

echo 'Check shell scripts and workflow Bash'
uv run --locked python -m scripts.ci.check_shell

echo 'Check formatting'
uv run --locked ruff format --check .

echo 'Lint'
uv run --locked ruff check .

echo 'Check nested blocks and docstrings'
uv run --locked ruff check --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 .

echo 'Check types'
uv run --locked mypy

echo 'Check imports'
uv run --locked python -m pylint scripts tests

#!/usr/bin/env bash
set -euo pipefail

CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

echo 'Check Python files for noqa directives'
uv run --locked --extra ui python scripts/ci/check_noqa.py

echo 'Check test scopes'
if ! unassigned=$(git ls-files -- ':(top,glob)tests/**/*.py' \
  ':(top,exclude,glob)tests/release/**' \
  ':(top,exclude,glob)tests/tooling/**' \
  ':(top,exclude)tests/__init__.py' \
  ':(top,exclude)tests/conftest.py' \
  ':(top,exclude)tests/monitor_support.py' \
  ':(top,exclude,glob)tests/state/**' \
  ':(top,exclude,glob)tests/persistence/**' \
  ':(top,exclude,glob)tests/reporting/**' \
  ':(top,exclude,glob)tests/monitoring/**'); then
  echo 'Unable to list tracked test files. Run from a Git checkout.' >&2
  exit 1
fi
if [[ -n "$unassigned" ]]; then
  echo 'Assign these Python files to a covered test scope, or add CI coverage for their scope:' >&2
  printf '%s\n' "$unassigned" >&2
  exit 1
fi

echo 'Check generated role files'
uv run --locked --extra ui python -m scripts.generate_roles --check

echo 'Check shell scripts and workflow Bash'
uv run --locked --extra ui python -m scripts.ci.check_shell

echo 'Check formatting'
uv run --locked --extra ui ruff format --check .

echo 'Lint'
uv run --locked --extra ui ruff check .

echo 'Check Codex rules formatting and lint'
uv run --locked --extra ui ruff format --check --extension rules:python .codex/rules/*.rules
uv run --locked --extra ui ruff check --extension rules:python \
  --select E4,E7,E9,E501,F --config 'builtins = ["prefix_rule"]' .codex/rules/*.rules

echo 'Check nested blocks and docstrings'
uv run --locked --extra ui ruff check --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 .

echo 'Check types'
uv run --locked --extra ui mypy

echo 'Check imports'
uv run --locked --extra ui python -m pylint scripts src tests examples

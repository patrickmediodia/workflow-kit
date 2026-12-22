#!/usr/bin/env bash
set -euo pipefail

CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

echo 'Check test scopes'
if ! unassigned=$(git ls-files -- ':(top,glob)tests/**/*.py' \
  ':(top,exclude,glob)tests/release/**' \
  ':(top,exclude,glob)tests/tooling/**' \
  ':(top,exclude)tests/__init__.py' \
  ':(top,exclude)tests/conftest.py' \
  ':(top,exclude)tests/monitor_support.py' \
  ':(top,exclude)tests/test_queue_pressure.py' \
  ':(top,exclude)tests/test_recovery.py' \
  ':(top,exclude)tests/test_monitor.py' \
  ':(top,exclude)tests/test_observer.py' \
  ':(top,exclude)tests/test_state.py' \
  ':(top,exclude)tests/test_storage_properties.py' \
  ':(top,exclude)tests/test_narrative.py' \
  ':(top,exclude)tests/test_ui.py' \
  ':(top,exclude)tests/test_writer.py'); then
  echo 'Unable to list tracked test files. Run from a Git checkout.' >&2
  exit 1
fi
if [[ -n "$unassigned" ]]; then
  echo 'Assign these Python files to a covered test scope, or add CI coverage for their scope:' >&2
  printf '%s\n' "$unassigned" >&2
  exit 1
fi

echo 'Check shell scripts and workflow Bash'
uv run --locked --extra ui python -m scripts.ci.check_shell

echo 'Check formatting'
uv run --locked --extra ui ruff format --check .

echo 'Lint'
uv run --locked --extra ui ruff check .

echo 'Check nested blocks'
uv run --locked --extra ui ruff check --config lint.preview=true --select PLR1702 .

echo 'Check types'
uv run --locked --extra ui mypy

echo 'Check imports'
uv run --locked --extra ui python -m pylint scripts src tests benchmarks examples

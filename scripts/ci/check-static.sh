#!/usr/bin/env bash
set -euo pipefail

CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

echo 'Check Python files for comments that turn off lint rules'
uv run --locked --extra ui python scripts/ci/check_noqa.py

echo 'Check test scopes'
if ! unassigned=$(git ls-files -- ':(top,glob)tests/**/*.py' \
  ':(top,exclude,glob)tests/release/**' \
  ':(top,exclude,glob)tests/tooling/**' \
  ':(top,exclude)tests/__init__.py' \
  ':(top,exclude)tests/conftest.py' \
  ':(top,exclude)tests/monitor_support.py' \
  ':(top,exclude,glob)tests/tracking/**' \
  ':(top,exclude,glob)tests/monitoring/**'); then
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

echo 'Check size limits'
uv run --locked --extra ui ruff check \
  --select C901,PLR0911,PLR0912,PLR0913,PLR0915 src scripts adapters

echo 'Check generated GitHub read permissions'
generated=$(mktemp -d)
trap 'rm -rf -- "$generated"' EXIT
# The manager refuses paths with links, which some systems use for /tmp.
generated=$(cd -- "$generated" && pwd -P)
cp -R adapters "$generated/adapters"
uv run --locked --extra ui workflow-kit roles --project "$generated" \
  --github-reads --apply >/dev/null
rules=$generated/.codex/rules/workflow-kit-github-reads.rules
hook=$generated/.claude/hooks/workflow-kit-github-reads.py
uv run --locked --extra ui ruff format --check --config pyproject.toml \
  --extension rules:python "$rules"
uv run --locked --extra ui ruff check --config pyproject.toml \
  --extension rules:python --select E4,E7,E9,E501,F \
  --config 'builtins = ["prefix_rule"]' "$rules"
uv run --locked --extra ui ruff format --check --config pyproject.toml \
  --target-version py39 "$hook"
uv run --locked --extra ui ruff check --config pyproject.toml \
  --target-version py39 "$hook"

echo 'Check nested blocks and docstrings'
uv run --locked --extra ui ruff check --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 .

echo 'Check types'
uv run --locked --extra ui mypy

echo 'Check imports'
uv run --locked --extra ui python -m pylint adapters scripts src tests

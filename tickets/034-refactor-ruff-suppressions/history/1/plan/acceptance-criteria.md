## Acceptance criteria

- [ ] AC1 (US1) Verification evidence accounts for all 41 line-specific
  #34 TODOs in the 11 source and test files at `13d4374`. For each original
  path and line, list every suppressed rule, what changed and the check or
  test that verifies the result. Include all 51 rule occurrences, counting
  each rule on a multi-rule line.
- [ ] AC2 (US1) All 41 TODOs and their associated suppressions are gone.
  The affected code, including extracted helpers, passes both locked Ruff
  lint commands below under the existing policy. Inspect the diff and
  remaining suppressions. A moved or replacement suppression, a broader
  ignore or a relaxed limit that masks an affected violation fails this
  criterion even if lint passes. Leave unrelated exceptions intact.
- [ ] AC3 (US1) Tests demonstrate that affected entry points preserve
  successful results and failure behaviour. Cover invalid inputs, including
  multiple simultaneous errors where ordering matters. Compare outcomes
  with the baseline, including diagnostic locations, text and order and
  CLI exit status where applicable. Preserve existing test assertions or
  equivalent coverage and add regression tests for uncovered affected
  paths. Record passing results for all four CI checks below.

Run both commands for the lint check. Prime the wheel cache before pytest.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

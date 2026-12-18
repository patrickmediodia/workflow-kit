# Review brief for issue 31, attempt 3

Evaluate every acceptance criterion in the
[approved revision 1 plan](../../../plan.md). Its SHA-256 is
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.
See the [approval record](../../../plan-approval.md),
[implementation handoff](../../../implement/attempt/3/summary.json) and
[self-review](../../../implement/attempt/3/self-review.json).

The trusted base is `908d87d721f754d09f78ff7a9e10ff742b0a77f3`. Attempt 2
reviewed `466c6f5a5b2db1882aeffa051869acd06fd0b214`. Review the commit that
introduces this brief and the attempt 3 fixes.

```sh
base=908d87d721f754d09f78ff7a9e10ff742b0a77f3
previous=466c6f5a5b2db1882aeffa051869acd06fd0b214
brief=tickets/031-m325a-schema-installation/review/attempt/3/brief.md
reviewed_head=$(git log -1 --diff-filter=A --format=%H -- "$brief")
git diff "$base" "$reviewed_head"
git diff "$previous" "$reviewed_head"
git show "$base:AGENTS.md"
git show "$base:docs/workflow.md"
```

## Review the rework

Attempt 2 returned changes requested. The [original synthesis](../2/synthesis.json)
has SHA-256 `dadda8116b14e3377b751cc264133faa66d4586d966490c45b95db78da3be2ec`.
The handoff records the hashes of the five original review reports retained
beside it.

- Embedded resources keep their lexical reference bases during `contains`
  validation and `allOf` annotation collection for both unevaluated properties
  and items. Check accepted and rejected records.
- A selected dynamic anchor in a caller subschema resolves its internal
  fragment and sibling references against that caller's resource. Check that
  dynamic selection still honors the caller and that static references still
  resolve to their exact targets.
- Relative embedded IDs and both reference keywords work with HTTPS, CoAP and
  S3 resource URIs. Local targets resolve without network access. Include an
  unused absent target and the healthy dynamic and static controls.
- ZIP resource I/O failures, including corrupt DEFLATE, LZMA and Zstandard,
  unsupported methods and members requiring a password, return the same
  relative diagnostic from both APIs and stderr. Confirm that malformed JSON
  has its own diagnostic, that failures precede ticket reads, and that CLI
  readiness and restoration behave as before.
- Converting a static reference to a pointer reports an escaped lone surrogate
  at the referring keyword. Check both APIs and the real CLI, and include a
  valid astral character in the anchor's schema key.

## Run the checks

Use uv 0.13.12 and Python 3.14. Start from a clean checkout and populate the
dependency and build cache. Run the installed validation checks offline.

```sh
uv sync --locked --python 3.14
uv build --wheel --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python scripts/check_types.py
uv run --locked pytest -q tests/test_schema_registry.py tests/test_schema_installation.py tests/test_ticket_validation.py
uv run --locked pytest
```

Repeat the [attempt 1 distribution and compatibility checks](../1/brief.md#run-the-checks)
and the plan's independent V-005. Check that all 17 schema files and their 80
references match the trusted inventory. The guarded compatibility capture is
expected to match SHA-256
`720dc4e34254fde10eb3b361a32e555c5956f01df4902fbe173c074456af2ab5`.

Collect fresh council and specialist verdicts against this revision. Report
each criterion, reproduction evidence and verification gaps. The independent
V-005 rerun, hosted Ubuntu 26.04 cold-cache checks, synthesis, classification
and separate human merge decision remain pending at this freeze. This is the
third council attempt. Escalate outstanding blockers to the designated human
if the review requires further changes.

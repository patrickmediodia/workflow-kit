# Review brief for issue 31, attempt 2

Evaluate every acceptance criterion in the unchanged
[approved revision 1 plan](../../../plan.md). The plan SHA-256 is
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.
See the [approval record](../../../plan-approval.md),
[implementation handoff](../../../implement/attempt/2/summary.json) and
[self-review](../../../implement/attempt/2/self-review.json).

The trusted base is `908d87d721f754d09f78ff7a9e10ff742b0a77f3`. Attempt 1
reviewed `b56d5158d815dcc09a6b1e8e0fd153217702c651`. The reviewed head for
this attempt is the commit that introduces this brief and the fixes.

```sh
base=908d87d721f754d09f78ff7a9e10ff742b0a77f3
previous=b56d5158d815dcc09a6b1e8e0fd153217702c651
brief=tickets/031-m325a-schema-installation/review/attempt/2/brief.md
reviewed_head=$(git log -1 --diff-filter=A --format=%H -- "$brief")
git diff "$base" "$reviewed_head"
git diff "$previous" "$reviewed_head"
git show "$base:AGENTS.md"
git show "$base:docs/workflow.md"
```

## Review the rework

Attempt 1 returned changes requested. The [original synthesis](../1/synthesis.json)
has SHA-256 `33c57e379d8b893fbb6eb1c5f2a719ea86f7aa63862b815fb725aa127fbeb16d`.
The handoff records the hashes of the original council, packaging and offline
validation reports in the same directory. Verify the five fixes below against
the [Draft 2020-12 Core specification](https://json-schema.org/draft/2020-12/json-schema-core)
and the current tests.

- A static reference targeting a dynamic anchor resolves to that exact target,
  including when resolving evaluated properties. Dynamic references still
  honor the calling scope.
- The registry evaluates `multipleOf` under different Decimal contexts.
  Include native floats and exponents large enough to make a materialized power
  of ten impractical. The test covers an embedded resource with its own dialect.
- The registry rejects `$schema` at ordinary subschemas and `$vocabulary`
  below the document root. An embedded resource with its own `$id` and the
  supported `$schema` still works.
- Corrupt DEFLATE and unsupported ZIP compression yield the same relative
  unreadable-schema diagnostic. Both APIs and the CLI fail before ticket
  reads and keep stderr free of machine paths and tracebacks.
- Removing the workflow package or its `contracts.py` from an installation
  yields a stable relative error before ticket reads. Status, next, and graph
  still run, and validation succeeds after restoration.

A packaging advisory led to documenting clean checkout builds. The canonical
count, names, IDs, bytes and references still match the trusted #25 inventory.
Use the [attempt 1 check instructions](../1/brief.md#run-the-checks) to repeat
distribution and compatibility checks from clean inputs. The guarded
rework comparison SHA-256 is
`720dc4e34254fde10eb3b361a32e555c5956f01df4902fbe173c074456af2ab5`, identical
to the base snapshot.

## Run the checks

Use uv 0.13.12 and Python 3.14 in a clean checkout. Populate the dependency
and build cache first. The wheel tests and installed validation run offline.

```sh
uv sync --locked --python 3.14
uv build --wheel --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python scripts/check_types.py
uv run --locked pytest -q tests/test_schema_registry.py tests/test_schema_installation.py tests/test_ticket_validation.py
uv run --locked pytest
```

Use fresh independent council and specialist verdicts against this revision.
Report status against each criterion, reproduction evidence, and gaps. The
full independent V-005 rerun, hosted Ubuntu 26.04 cold-cache checks, synthesis,
classification and separate human merge decision are pending at this freeze.

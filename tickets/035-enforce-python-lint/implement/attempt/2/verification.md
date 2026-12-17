# Attempt 2 implementation verification

The local locked environment used uv 0.13.12, Python 3.14.10, Ruff 0.17.7,
mypy 2.4.1 and pytest 9.2.0. Run the commands from the repository root after
`uv sync --locked --python 3.14`. Hosted CI for this revision is pending.

## AC1 and AC4

| Command | Exit | Result |
| --- | --- | --- |
| `uv run --locked ruff format --check .` | 0 | All files already formatted. |
| `uv run --locked ruff check .` | 0 | No diagnostics. |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | 0 | No diagnostics. |
| `uv run --locked mypy src tests` | 0 | No issues in 21 source files. |
| `uv run --locked pytest` | 0 | 370 passed. |

Use these settings commands. Save the frozen configuration with its original
filename in a disposable directory so Ruff reads it as project configuration.

```sh
frozen_dir=$(mktemp -d)
git show 6162388823a7cdd40e0f0e890031c05f79f7dc1e:pyproject.toml > "$frozen_dir/pyproject.toml"
target=src/workflow_kit/ticket_schemas.py
uv run --locked ruff check --config "$frozen_dir/pyproject.toml" --no-preview --show-settings "$target"
uv run --locked ruff check --config "$frozen_dir/pyproject.toml" --show-settings "$target"
uv run --locked ruff check --show-settings "$target"
uv run --locked ruff check --config lint.preview=true --select PLR1702 --show-settings "$target"
```

Extract the parenthesized codes from only the `linter.rules.enabled`
block. The first command enabled 520 codes and warned that the explicitly
selected preview rule was inactive. The second enabled 566, comprising
the same 520, the 45 incidental codes listed in
[OBS1](../../../review/attempt/1/independent.json), and `PLR1702`. Ordinary
lint matched the first set exactly. Its sorted codes joined with LF and no
trailing LF hash to
`db2d37ea159af062d7e32b16971e08132fd40afbe7cd8f5ca42e2678e28247f1`.
The dedicated pass enabled only `PLR1702`. Neither pass enabled any of
the 45 incidental codes. Stable lint retained all 457 trusted base codes
and included `PLR0917` and `RUF100`. Neither pass enabled `PLR0913`.
Lint preview was disabled in the first pass and enabled in the second.
Both displayed complexity 10, nesting 3 and positional limit 3.
Formatter preview was disabled in both. The Google docstring convention
and the 80-column formatting target remain in the Ruff configuration.

The two contributor command lists matched the CI invocations, in order.
Replacing the Ruff lint entry with its previous command produced the same
parsed workflow as trusted base `908d87d721f754d09f78ff7a9e10ff742b0a77f3`.
The checked-in merge ruleset and lockfile matched that base byte for byte.
The coding standards retain guidance on named constants, configuration,
DRY, KISS, dependency injection and handoff. Ruff owns lint settings.

## AC2 and AC3

Run the fixture generator in the [attempt 1 lint probe](../1/verification.md#disposable-lint-probe)
with the current `pyproject.toml`. Feed each disposable file to both Ruff
passes with `--output-format=json` and the file path in place of `.`. For
the positive probes use `snippet(9, 3, 48, True)`. For the depth-only
probe use `snippet(9, 4, 48, True)`. For the five mirrored negative
paths use the same `snippet(10, 4, 49, False)`.

| Probe path | Stable exit and diagnostic codes | Nesting exit and diagnostic codes |
| --- | --- | --- |
| `src/wk_probe_positive.py`, `tests/wk_probe_positive.py` | 0 | 0 |
| `src/wk_probe_depth_only.py` | 0 | 1 `PLR1702` |
| `src/wk_probe.py`, `src/tests/wk_probe.py`, `tests_reference/wk_probe.py` | 1 `C901`, `PLR0915`, `PLR0917`, `PLR2004`, `S101`, `S603`, `S607` | 1 `PLR1702` |
| `tests/wk_probe.py`, `tests/nested/wk_probe.py` | 1 `PLR0917` | 1 `PLR1702` |

Complexity 10, nesting 3, three positional parameters plus four
keyword-only parameters, and 50 statements passed. The negative
control reported complexity 11, nesting 4, four positional parameters,
and 51 statements. The named comparison constant passed. Comparing
against a bare `42` produced `PLR2004`, an assertion produced `S101`,
a dynamic subprocess argument produced `S603`, and a partial executable
path produced `S607`. A fixed subprocess argument list with an absolute
executable path passed. The probe source was linted as text.

For [OBS1](../../../review/attempt/1/independent.json), a disposable file
defining an `ABC` subclass without abstract methods and a `class Color(str,
Enum)` exited 1 with `B024` and `UP042` under the frozen preview
configuration and 0 under each current pass. A separate file imported
`urllib.parse` and then `urllib` and called `urllib.parse.urlparse`.
Using `--select F401` to isolate import usage from sorting, it exited 0
with stable lint and exited 1 with an `F401` on the second import after
adding `--config lint.preview=true`. The current nesting command exited
0 on the file. A control with a genuinely unused `import urllib` exited
1 with `F401` in the ordinary pass and 0 in the nesting pass.

The literal Ruff lint matrix command ran through Bash in a disposable
project with the locked environment, current config and source. Clean
input exited 0 with two successful passes. Adding only the unused import
exited 1 with `F401` and stopped after stable lint. Adding only depth 4
exited 1 with `PLR1702` after successful stable lint. A fixture with both
defects exited 1 with `F401` and stopped after stable lint.

## AC5

Add `--ignore-noqa --output-format=json` to both repository lint commands.
Both exit 1 by design. The stable pass emitted 48 diagnostics and the
nesting pass five. Match each diagnostic's relative path, `noqa_row`
(or diagnostic row when absent) and code to the exact annotated line.
Every annotation matched. The counts were `C901` ×10, `PLR0911` ×1,
`PLR0912` ×6, `PLR0915` ×1, `PLR0917` ×28, `PLR1702` ×5, `S603` ×1
and `S607` ×1. Forty-one annotations carry a nearby `TODO(#34)`.
The other two are on the existing Git call, justified by fixed private
subcommands, separate argv values, a scrubbed Git environment, no shell,
and intentional PATH lookup. The per-file reasons in the
[attempt 1 table](../1/verification.md#suppressions) still apply.

| `PLR1702` suppression file | Exact lines |
| --- | --- |
| `src/workflow_kit/attempts.py` | 750, 955 |
| `src/workflow_kit/validation.py` | 97, 206 |
| `tests/test_ticket_contracts.py` | 203 |

The ordinary pass exited 1 with `RUF100` on a disposable
`VALUE = 1  # noqa: F401` fixture. The ordinary pass preserves the five
nesting annotations as external codes. Checking their locations against
the nesting pass accounts for stale nesting annotations at this handoff.

In a disposable tree with base Python files and the current configuration,
rerunning both commands with `--ignore-noqa --output-format=json` added
only the `PLR2004` for the unnamed 4300 in `ticket_schemas.py` when
compared by relative path, diagnostic code and message. The ASTs of all
12 changed Python files matched the base after removing the
`_MAX_JSON_INTEGER_DIGITS = 4300` declaration and substituting 4300 at its
single use. Running the existing
[precision probe](../1/verification.md#json-number-precision-probe) returned
identical integers for both signs at exponents 4298 and 4299. Both decoders
rejected both signs at 4300 and 4301 with pointer `/number` and message
`JSON number exceeds supported precision`. The Python and test files
match the prior attempt byte for byte.

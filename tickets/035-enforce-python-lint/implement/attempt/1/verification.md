# Acceptance evidence

Local tools were uv 0.13.12, CPython 3.14.10, Ruff 0.17.7, mypy 2.4.1 and
pytest 9.2.0. Run commands from the repository root with the locked
environment. The four check commands are the current CI matrix entries.

| Criterion | Check | Result |
| --- | --- | --- |
| AC1 | `uv run --locked ruff format --check .` | 64 files already formatted. |
| AC1 | `uv run --locked ruff check .` | All checks passed. |
| AC1 | `uv run --locked mypy src tests` | No issues in 21 source files. |
| AC1, AC5 | `uv run --locked pytest` | 370 passed. |
| AC1, AC2 | `uv run --locked ruff check --show-settings src/workflow_kit/ticket_schemas.py` | The prior selectors remain. The new security, complexity and refactor rules are active. Effective limits are 10, 3 and 3 for complexity, nesting and positional arguments. `PLR0917` and `PLR1702` appear in the enabled list. `PLR0913` is absent. Lint preview is enabled with explicit preview rules, and formatter preview is disabled. |
| AC2, AC3 | Run the disposable lint probe below | Covered all six exemptions and verified that positional and nesting limits still apply to tests. |
| AC4 | Inspect [Coding standards](../../../../../AGENTS.md#coding-standards) and the linked CI and Ruff settings | Covers the requested configuration, constants, DRY, KISS, dependency injection and handoff checks. |
| AC5 | `uv run --locked ruff check --extend-select RUF100 .` | All checks passed. Every inline suppression matches a current diagnostic. |
| AC5 | Compare Python ASTs against the trusted base | All 12 changed Python files match after inlining `_MAX_JSON_INTEGER_DIGITS = 4300` at its use and removing the declaration. |
| AC5 | Run the precision probe below | Base and current return identical Python integers at both signs of exponents 4298 and 4299. At 4300 and 4301 they both reject at `/number` with the same precision diagnostic. |

## Suppressions

The first run of `uv run --locked ruff check --output-format json .` with
the new configuration and the base Python files reported 54 diagnostics.
The named constant removes one `PLR2004` diagnostic. The existing Git
invocation has two line-specific suppressions. Its private callers provide
fixed Git subcommands, the directory and object data are argv elements,
the call uses no shell and the environment is scrubbed of inherited
`GIT_*` variables. Git is located by the process's PATH, as before.

The remaining 51 diagnostics are grouped into 41 targeted `noqa` comments,
each paired with a `TODO(#34)`. The counts below include violations that
still apply in test files. A statement taking several rules has one
targeted comment listing all its rules. [Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)

| File | Rules and counts | Reason to defer |
| --- | --- | --- |
| [attempts.py](../../../../../src/workflow_kit/attempts.py) | C901 ×4, PLR0912 ×4, PLR0917 ×15, PLR1702 ×2 | Retain review and implementation evidence validation, diagnostic ordering, and helper call shapes. |
| [ticket_approvals.py](../../../../../src/workflow_kit/ticket_approvals.py) | C901 ×3, PLR0911 ×1, PLR0912 ×1, PLR0917 ×1 | Retain approval replay, planning checks and reuse rejection paths. |
| [ticket_context.py](../../../../../src/workflow_kit/ticket_context.py) | PLR0917 ×1 | Retain the pin-checking call shape. |
| [ticket_planning.py](../../../../../src/workflow_kit/ticket_planning.py) | C901 ×1, PLR0912 ×1, PLR0915 ×1, PLR0917 ×1 | Retain plan indexing and link diagnostics. |
| [ticket_schemas.py](../../../../../src/workflow_kit/ticket_schemas.py) | C901 ×1 | Keep strict JSON normalization intact while naming its existing limit. |
| [validation.py](../../../../../src/workflow_kit/validation.py) | C901 ×1, PLR1702 ×2 | Preserve workflow and ticket loading diagnostics. |
| [test_attempts.py](../../../../../tests/test_attempts.py) | PLR0917 ×5 | Preserve evidence fixture and parametrized test signatures. |
| [test_ticket_contracts.py](../../../../../tests/test_ticket_contracts.py) | PLR1702 ×1 | Preserve the fixture digest traversal. |
| [test_ticket_validation.py](../../../../../tests/test_ticket_validation.py) | PLR0917 ×1 | Preserve CLI diagnostic test parameters. |
| [test_validation.py](../../../../../tests/test_validation.py) | PLR0917 ×3 | Preserve validation test parameters. |
| [test_validation_matrix.py](../../../../../tests/test_validation_matrix.py) | PLR0917 ×1 | Preserve decision pin matrix parameters. |

`uv run --locked ruff check --ignore-noqa --statistics .` reports the same
53 retained diagnostics. That includes 28 positional parameter, 10 complexity, six
branch count, five nesting, one return count, one statement count and two
subprocess diagnostics.

## Disposable lint probe

Save this Python block to a temporary file and run
`uv run --locked python <probe.py>`. It copies the actual configuration
to a disposable tree. The subprocess examples are linted as text.

```python
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path.cwd()
ruff = Path(sys.executable).parent / "ruff"


def complexity(branches: int) -> str:
    return "".join(
        f"    if flag:\n        result += {i}\n" for i in range(branches)
    )


def nested(depth: int) -> str:
    return "".join(
        f"{'    ' * i}if flag:\n{'    ' * (i + 1)}flag = bool(flag)\n"
        for i in range(1, depth + 1)
    )


def snippet(branches: int, depth: int, statements: int, passed: bool) -> str:
    signature = "a, b, c, *, d, e, f, g" if passed else "a, b, c, d"
    args = "a + b + c + d + e + f + g" if passed else "a + b + c + d"
    compared = "THRESHOLD" if passed else "42"
    assertion = "" if passed else "    assert result\n"
    executable = "/usr/bin/git" if passed else "git"
    extra = "    subprocess.run(command, check=True)\n" if not passed else ""
    return (
        '"""Probe lint behavior without executing this file."""\n\n'
        "import subprocess\n\n"
        "THRESHOLD = 42\n\n\n"
        "def many_branches(flag):\n"
        '    """Exercise the cyclomatic threshold."""\n'
        "    result = 0\n" + complexity(branches) + "    return result\n\n\n"
        "def nested_blocks(flag):\n"
        '    """Exercise the nesting threshold."""\n'
        "    result = False\n"
        + nested(depth)
        + "    " * (depth + 1)
        + "result = True\n"
        "    return result\n\n\n"
        f"def parameters({signature}):\n"
        '    """Exercise the positional parameter threshold."""\n'
        f"    return {args}\n\n\n"
        "def many_statements():\n"
        '    """Exercise the statement count threshold."""\n'
        "    result = 0\n"
        + "    result += 1\n"
        * statements
        + "    return result\n\n\n"
        "def literals(result):\n"
        '    """Exercise named literals and assertions."""\n'
        + assertion
        + f"    return result > {compared}\n\n\n"
        "def subprocesses(command):\n"
        '    """Exercise executable path and subprocess argument lint."""\n'
        + f'    subprocess.run(["{executable}", "--version"], check=True)\n'
        + extra
    )


with TemporaryDirectory() as temporary:
    project = Path(temporary)
    shutil.copyfile(root / "pyproject.toml", project / "pyproject.toml")
    positive = snippet(9, 3, 48, True)
    negative = snippet(10, 4, 49, False)
    exceptions = {"S101", "S603", "S607", "PLR2004", "PLR0915", "C901"}
    active_in_tests = {"PLR0917", "PLR1702"}
    for path, content, expected in (
        ("src/wk_probe_positive.py", positive, set()),
        ("tests/wk_probe_positive.py", positive, set()),
        ("src/wk_probe.py", negative, exceptions | active_in_tests),
        ("tests/wk_probe.py", negative, active_in_tests),
        ("tests/nested/wk_probe.py", negative, active_in_tests),
        ("tests_reference/wk_probe.py", negative, exceptions | active_in_tests),
        ("src/tests/wk_probe.py", negative, exceptions | active_in_tests),
    ):
        file = project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
        result = subprocess.run(
            [ruff, "check", "--output-format=json", path],
            cwd=project,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.stderr:
            print(result.stderr)
        diagnostics = json.loads(result.stdout)
        counts = Counter(hit["code"] for hit in diagnostics)
        print(path, result.returncode, dict(sorted(counts.items())), flush=True)
        assert set(counts) == expected and result.returncode == bool(expected)
        if path == "src/wk_probe.py":
            for hit in diagnostics:
                print(f"  {hit['code']} {hit['message']}")
```

Both passing files exited 0 at complexity 10, nesting depth 3, three
positional parameters with four further keyword-only parameters and 50
statements. They use a named literal and a fixed subprocess invocation
with an absolute executable. The source and both nonmatching path controls
exited 1 with all eight expected diagnostic codes. The failing limits were
11 complexity, four nested blocks, four positional parameters and 51
statements. The failing source also used a literal in a comparison, an
assertion, a partial executable path and a dynamic subprocess invocation.
Under `tests/` and `tests/nested/`, the identical file produced only
`PLR0917` and `PLR1702`. The file in `src/tests/` and the file in
`tests_reference/` both produced all eight diagnostics. `PLR0913` was
absent from all results.

## JSON number precision probe

Save this Python block to a temporary file and run
`uv run --locked python <probe.py>`. It loads the old decoder from the
trusted base and checks both implementations against the same inputs.

```python
import subprocess
import sys
from types import ModuleType

from workflow_kit.ticket_schemas import JsonError, strict_json

base = "908d87d721f754d09f78ff7a9e10ff742b0a77f3"
baseline = ModuleType("base_ticket_schemas")
sys.modules[baseline.__name__] = baseline
source = subprocess.check_output(
    ["git", "show", f"{base}:src/workflow_kit/ticket_schemas.py"]
)
exec(compile(source, "base_ticket_schemas.py", "exec"), baseline.__dict__)

for exponent in (4298, 4299, 4300, 4301):
    for sign in ("", "-"):
        data = f'{{"number":{sign}1e{exponent}}}'.encode()
        if exponent < 4300:
            number = int(sign + "1") * 10**exponent
            assert type(strict_json(data)["number"]) is int
            assert (
                strict_json(data)
                == baseline.strict_json(data)
                == {"number": number}
            )
            print(f"{sign}1e{exponent}: base and current return the same int")
            continue
        for decode, error_type in (
            (strict_json, JsonError),
            (baseline.strict_json, baseline.JsonError),
        ):
            try:
                decode(data)
            except error_type as exc:
                assert (exc.pointer, str(exc)) == (
                    "/number",
                    "JSON number exceeds supported precision",
                )
            else:
                raise AssertionError(f"accepted {data}")
        print(f"{sign}1e{exponent}: base and current reject at /number")
```

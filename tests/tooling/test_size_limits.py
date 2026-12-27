"""Check that the static script holds code to the size limits, unexcepted."""

import itertools
import json
import pathlib
import shlex
import shutil
import subprocess
import sys
import tomllib

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_FOLDERS = ("src", "scripts", "adapters", "tests")
_RUFF = (sys.executable, "-m", "ruff", "check")
_IF_NO_EXCEPTION = "If this makes no exception to the size limits, "


def _lint_commands() -> list[list[str]]:
    """Read the `ruff check` commands that the static script runs.

    Returns:
        The arguments that follow `ruff check` in each command.
    """
    script = (_ROOT / "scripts/ci/check-static.sh").read_text(encoding="utf-8")
    commands = []
    for line in script.replace("\\\n", " ").splitlines():
        _, found, arguments = line.partition("ruff check ")
        # Comments and lines such as `echo` run no lint.
        if found and line.startswith("uv run "):
            commands.append(shlex.split(arguments, comments=True))
    return commands


def _function(body: list[str], parameters: str = "") -> str:
    """Build one function from the lines of its body.

    Returns:
        Python source that defines the function.
    """
    return "\n    ".join([f"def planted({parameters}):", *body]) + "\n"


def _planted(extra: int) -> dict[str, str]:
    """Build one function for each limit, `extra` units above it.

    Returns:
        Source for each rule code, within every other limit.
    """
    branch = ["if value:", "    pass"]
    either = [*branch, "else:", "    pass"]
    exit_early = ["if value:", "    return"]
    return {
        "C901": _function(branch * (7 + extra)),
        "PLR0911": _function([*exit_early * (5 + extra), "return"]),
        "PLR0912": _function(either * 6 + branch * extra),
        "PLR0913": _function(["pass"], ", ".join("abcde" + "f" * extra)),
        "PLR0915": _function(["value = 1"] * (30 + extra)),
    }


def _findings(root: pathlib.Path) -> dict[str, set[str]]:
    """Run the static script's lint of whole folders on a copy of a project.

    Returns:
        The size rules that each file breaks.
    """
    findings: dict[str, set[str]] = {}
    # Commands with variables check generated files, not project folders.
    for arguments in _lint_commands():
        if any("$" in argument for argument in arguments):
            continue
        result = subprocess.run(
            [*_RUFF, "--no-cache", "--output-format", "json", *arguments],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode in (0, 1), result.stderr
        for violation in json.loads(result.stdout):
            if violation["code"] in _planted(0):
                path = pathlib.Path(violation["filename"])
                name = path.relative_to(root.resolve()).as_posix()
                findings.setdefault(name, set()).add(violation["code"])
    return findings


def _plant(root: pathlib.Path, extra: int) -> dict[str, set[str]]:
    """Fill a project copy with functions at or over each limit.

    Returns:
        The rule that each planted file is built for.
    """
    shutil.copy(_ROOT / "pyproject.toml", root)
    planted = {}
    for folder in _FOLDERS:
        (root / folder).mkdir()
        for code, source in _planted(extra).items():
            name = f"{folder}/planted_{code.lower()}.py"
            (root / name).write_text(source, encoding="utf-8")
            planted[name] = {code}
    return planted


def test_rejects_functions_just_over_a_limit(tmp_path: pathlib.Path) -> None:
    """Report exactly the exceeded limit, in every covered folder."""
    planted = _plant(tmp_path, 1)
    assert _findings(tmp_path) == planted, (
        "Lint these folders with every size limit in the static script, "
        "in a command that starts with `uv run`."
    )


def test_accepts_functions_at_the_limits(tmp_path: pathlib.Path) -> None:
    """Report nothing for functions exactly at a limit."""
    _plant(tmp_path, 0)
    assert _findings(tmp_path) == {}


def test_settings_hold_no_exception() -> None:
    """Allow only known settings, so none can ignore, skip or raise a limit."""
    project = tomllib.loads(
        (_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    ruff = project["tool"]["ruff"]
    add_setting = _IF_NO_EXCEPTION + "add the setting to the expected set."
    assert set(ruff) == {
        "target-version",
        "line-length",
        "indent-width",
        "per-file-target-version",
        "lint",
    }, add_setting
    assert set(ruff["lint"]) == {
        "extend-select",
        "mccabe",
        "pylint",
        "isort",
        "pydocstyle",
        "flake8-tidy-imports",
    }, add_setting
    keep_limits = "Restore the limit and simplify the function instead."
    assert ruff["lint"]["mccabe"] == {"max-complexity": 8}, keep_limits
    assert ruff["lint"]["pylint"] == {
        "max-args": 5,
        "max-branches": 12,
        "max-returns": 6,
        "max-statements": 30,
    }, keep_limits


def _configures_ruff(name: str) -> bool:
    """Tell whether Ruff reads settings from a tracked file.

    Returns:
        True for a Ruff file, or a project file with a `tool.ruff` table.
    """
    filename = pathlib.Path(name).name
    if filename != "pyproject.toml":
        return filename in ("ruff.toml", ".ruff.toml")
    project = tomllib.loads((_ROOT / name).read_text(encoding="utf-8"))
    return "ruff" in project.get("tool", {})


def test_no_other_file_configures_ruff() -> None:
    """Keep every Ruff setting in the root project file."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    assert [name for name in tracked if _configures_ruff(name)] == [
        "pyproject.toml"
    ], "Move the Ruff settings into the root pyproject.toml."


def test_lint_reads_every_tracked_file() -> None:
    """Catch exclusions, including ones from ignore files."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "--", *_FOLDERS],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    listed = subprocess.run(
        [*_RUFF, "--show-files", *_FOLDERS],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    sources = {name for name in tracked if name.endswith((".py", ".pyi"))}
    assert (
        sources
        - {pathlib.Path(name).relative_to(_ROOT).as_posix() for name in listed}
        == set()
    ), "Ruff skips these files. Remove the ignore or exclude rule for them."


def test_script_passes_no_option_that_makes_an_exception() -> None:
    """Allow only the options that the lint commands need."""
    values = {
        "pyproject.toml",
        "lint.preview=true",
        'builtins = ["prefix_rule"]',
    }
    commands = _lint_commands()
    assert commands, "Start each lint command with `uv run`, unindented."
    for arguments in commands:
        options = {item for item in arguments if item.startswith("-")}
        assert options <= {
            "--config",
            "--extension",
            "--select",
            "--target-version",
        }, _IF_NO_EXCEPTION + f"allow the option here: {arguments}"
        assert not {"||", "&&"} & set(arguments), (
            f"Remove `||` or `&&`, so a lint failure stops the script: "
            f"{arguments}"
        )
        assert {
            value
            for option, value in itertools.pairwise(arguments)
            if option == "--config"
        } <= values, _IF_NO_EXCEPTION + f"allow the value here: {arguments}"

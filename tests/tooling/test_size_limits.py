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
_FOLDERS = ("src", "scripts", "adapters")
_RUFF = (sys.executable, "-m", "ruff", "check")


def _lint_commands() -> list[list[str]]:
    """Read the `ruff check` commands of the static script.

    Returns:
        The arguments that follow `ruff check` in each command.
    """
    script = (_ROOT / "scripts/ci/check-static.sh").read_text(encoding="utf-8")
    commands = []
    for line in script.replace("\\\n", " ").splitlines():
        _, found, arguments = line.partition("ruff check ")
        if found:
            commands.append(shlex.split(arguments))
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
    assert _findings(tmp_path) == planted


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
    assert set(ruff) == {
        "target-version",
        "line-length",
        "indent-width",
        "per-file-target-version",
        "lint",
    }
    assert set(ruff["lint"]) == {
        "extend-select",
        "mccabe",
        "pylint",
        "isort",
        "pydocstyle",
        "flake8-tidy-imports",
    }
    assert ruff["lint"]["mccabe"] == {"max-complexity": 8}
    assert ruff["lint"]["pylint"] == {
        "max-args": 5,
        "max-branches": 12,
        "max-returns": 6,
        "max-statements": 30,
    }


def test_no_other_file_configures_ruff() -> None:
    """Keep every Ruff setting in the root project file."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    settings = {"pyproject.toml", "ruff.toml", ".ruff.toml"}
    assert [
        name for name in tracked if pathlib.Path(name).name in settings
    ] == ["pyproject.toml"]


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
    )


def test_script_passes_no_option_that_makes_an_exception() -> None:
    """Allow only the options that the lint commands need."""
    values = {
        "pyproject.toml",
        "lint.preview=true",
        'builtins = ["prefix_rule"]',
    }
    commands = _lint_commands()
    assert commands
    for arguments in commands:
        options = {item for item in arguments if item.startswith("-")}
        assert options <= {
            "--config",
            "--extension",
            "--select",
            "--target-version",
        }, arguments
        assert "||" not in arguments
        assert {
            value
            for option, value in itertools.pairwise(arguments)
            if option == "--config"
        } <= values, arguments

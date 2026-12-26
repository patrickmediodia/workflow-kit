"""Exercise the shell gate with tracked files and inline workflow Bash."""

import dataclasses
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path("script with spaces.sh")
EXTENSIONLESS = pathlib.Path("shell-entrypoint")
CHECKS = pathlib.Path(".github/workflows/checks.yml")
RELEASE = pathlib.Path(".github/workflows/release.yml")
UNTRACKED = pathlib.Path("untracked.sh")
SOURCES = (SCRIPT, EXTENSIONLESS, CHECKS, RELEASE, UNTRACKED)


@pytest.fixture
def repository(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a checkout with clean Bash and an untracked script.

    Returns:
        The root directory of the temporary Git repository.
    """
    subprocess.run(
        ["git", "init", str(tmp_path)], check=True, capture_output=True
    )
    (tmp_path / CHECKS.parent).mkdir(parents=True)
    (tmp_path / SCRIPT).write_text(
        "#!/bin/bash\ntouch executed\necho script\n", encoding="utf-8"
    )
    (tmp_path / EXTENSIONLESS).write_text(
        "#!/usr/bin/env bash\ntouch executed\necho entrypoint\n",
        encoding="utf-8",
    )
    (tmp_path / CHECKS).write_text(
        "defaults:\n"
        "  run:\n"
        "    shell: bash\n"
        "jobs:\n"
        "  check:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: touch executed\n"
        "      - run: echo default\n"
        "      - shell: &bash_shell bash --noprofile --norc -eo pipefail {0}\n"
        "        run: echo custom\n"
        "      - shell: *bash_shell\n"
        "        run: echo alias\n"
        "      - shell: python\n"
        "        run: print('not shell syntax')\n",
        encoding="utf-8",
    )
    (tmp_path / RELEASE).write_text(
        "jobs:\n"
        "  verify:\n"
        "    runs-on: ubuntu-latest\n"
        "    defaults:\n"
        "      run:\n"
        "        shell: bash\n"
        "    steps:\n"
        "      - run: |\n"
        "          touch executed\n"
        "          echo multiline\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", "."], cwd=tmp_path, check=True, capture_output=True
    )
    (tmp_path / UNTRACKED).write_text("invalid (", encoding="utf-8")
    return tmp_path


def _gate(
    repository: pathlib.Path, *, path: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the actual gate and verify it never rewrites or executes sources.

    Returns:
        The gate process result with its exit status and captured streams.
    """
    sources = [repository / source for source in SOURCES]
    before = {
        source: source.read_bytes() for source in sources if source.is_file()
    }
    repo = pathlib.Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(repo)}
    if path is not None:
        env["PATH"] = path
    result = subprocess.run(
        [sys.executable, "-m", "scripts.ci.check_shell"],
        cwd=repository,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert {
        source: source.read_bytes() for source in sources if source.is_file()
    } == before
    assert not (repository / "executed").exists()
    return result


def test_clean_scripts_and_workflow_snippets(repository: pathlib.Path) -> None:
    """Accept tracked Bash, shell aliases, defaults and other shells."""
    result = _gate(repository)
    assert result.returncode == 0, result.stdout + result.stderr


@dataclasses.dataclass
class _Violation:
    """A faulty line, and what the gate does and does not report for it."""

    line: str
    reported: str
    absent: str


@pytest.mark.parametrize(
    ("source", "clean"),
    [
        (SCRIPT, "echo script"),
        (EXTENSIONLESS, "echo entrypoint"),
        (CHECKS, "echo default"),
        (CHECKS, "echo custom"),
        (CHECKS, "echo alias"),
        (RELEASE, "echo multiline"),
    ],
)
@pytest.mark.parametrize(
    "violation",
    [
        _Violation("echo $value", "SC2086", "+++ "),
        _Violation("echo    unformatted", "+echo unformatted", "SC2086"),
    ],
    ids=lambda case: f"{case.line}-{case.reported}-{case.absent}",
)
def test_rejects_shell_violations(
    repository: pathlib.Path,
    source: pathlib.Path,
    clean: str,
    violation: _Violation,
) -> None:
    """Both tools report errors in tracked scripts and inline Bash."""
    target = repository / source
    target.write_text(
        target.read_text(encoding="utf-8").replace(clean, violation.line),
        encoding="utf-8",
    )
    result = _gate(repository)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert str(source) in output
    assert violation.reported in output
    assert violation.absent not in output


@pytest.mark.parametrize("tool", ["shellcheck", "shfmt"])
def test_rejects_missing_tool(repository: pathlib.Path, tool: str) -> None:
    """A missing required tool fails visibly instead of skipping its check."""
    commands = repository / "bin"
    commands.mkdir()
    for name in {"git", "shellcheck", "shfmt"} - {tool}:
        executable = shutil.which(name)
        assert executable is not None, f"Required test tool unavailable: {name}"
        (commands / name).symlink_to(executable)
    result = _gate(repository, path=str(commands))
    assert result.returncode != 0
    assert tool in (result.stdout + result.stderr).lower()


@pytest.mark.parametrize("contents", [None, "jobs: [", "jobs: []"])
def test_rejects_invalid_workflow(
    repository: pathlib.Path, contents: str | None
) -> None:
    """Missing, malformed and structurally invalid workflows fail visibly."""
    target = repository / RELEASE
    if contents is None:
        target.unlink()
    else:
        target.write_text(contents, encoding="utf-8")
    result = _gate(repository)
    assert result.returncode != 0
    assert str(RELEASE) in result.stdout + result.stderr

"""Exercise the standalone Python directive check in temporary checkouts."""

import pathlib
import subprocess
import sys

import pytest

_CHECK = (
    pathlib.Path(__file__).resolve().parents[2] / "scripts/ci/check_noqa.py"
)


def _run(root: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Run the same file consumers can copy into a project.

    Returns:
        The process status and diagnostics from the standalone check.
    """
    return subprocess.run(
        [sys.executable, str(_CHECK)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def repository(tmp_path: pathlib.Path) -> pathlib.Path:
    """Stage source, stub and unrelated files with permitted mentions.

    Returns:
        The checkout root with one untracked Python file.
    """
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/with spaces.py").write_text(
        '"""Examples:\n# noqa\n"""\n'
        'message = "# ruff: noqa: F401"\n'
        "# Avoid noqa directives.\n"
        "# noqa_examples\n"
        """note = "# ruff: ignore[F401]"\n"""
        '''doc = """\n# ruff: file-ignore[F401]\n# ruff: disable[F401]\n"""\n'''
        "# Do not use ruff: ignore[F401] comments.\n"
        "# ruff: enable[F401]\n"
        "# ruff: ignore\n"
        "# RUFF: ignore[F401]\n"
        "# ruff: Disable[F401]\n"
        "# ruff: FILE-IGNORE[F401]\n",
        encoding="utf-8",
    )
    (tmp_path / "api.pyi").write_text("x: int\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("# noqa\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    (tmp_path / "local.py").write_text("# noqa\n", encoding="utf-8")
    return tmp_path


def test_allows_literal_examples_and_prose(repository: pathlib.Path) -> None:
    """Ignore prose, strings, docstrings, unrelated and untracked files."""
    result = _run(repository)
    assert result.returncode == 0, result.stderr


def test_reports_every_directive(repository: pathlib.Path) -> None:
    """Detect file, inline, nested and self-targeted directives by line."""
    (repository / "api.pyi").write_text(
        "# Flake8: NoQA\n#ruff:NOQA: F401\nx: int  # noqa\n",
        encoding="utf-8",
    )
    (repository / "src/with spaces.py").write_bytes(
        b"# coding: latin-1\n"
        b"import os  # caf\xe9 #noqa:F401\n"
        b"# NoQa: RUF105\n"
        b"# noqa # noqa: E501\n"
    )
    result = _run(repository)
    assert result.returncode == 1
    assert [line.split(": ")[0] for line in result.stderr.splitlines()] == [
        "api.pyi:1",
        "api.pyi:2",
        "api.pyi:3",
        "src/with spaces.py:2",
        "src/with spaces.py:3",
        "src/with spaces.py:4",
        "src/with spaces.py:4",
    ]


@pytest.mark.parametrize("action", ["ignore", "disable", "file-ignore"])
@pytest.mark.parametrize(
    "comment",
    [
        "# ruff: {}[F401]",
        "#ruff:{}[F401]",
        "#\truff\t:\t{} [F401, E501] reason",
        "# Keep this. # ruff: {}[F401]",
    ],
)
def test_reports_ruff_comments(
    repository: pathlib.Path, action: str, comment: str
) -> None:
    """Name each Ruff comment that turns off rules and say how to fix it."""
    (repository / "api.pyi").write_text(
        f"x: int\n{comment.format(action)}\n", encoding="utf-8"
    )
    result = _run(repository)
    assert result.returncode == 1
    assert result.stderr == (
        f"api.pyi:2: remove the ruff: {action} directive "
        "and fix the lint violation\n"
    )


def test_incomplete_scan_fails_and_continues(repository: pathlib.Path) -> None:
    """Report broken input and missing files together."""
    (repository / "api.pyi").write_text("x = (\n", encoding="utf-8")
    (repository / "src/with spaces.py").unlink()
    result = _run(repository)
    assert result.returncode == 1
    assert "api.pyi: cannot scan" in result.stderr
    assert "src/with spaces.py: cannot scan" in result.stderr


def test_requires_git_checkout(tmp_path: pathlib.Path) -> None:
    """Fail closed if Git cannot enumerate tracked files."""
    result = _run(tmp_path)
    assert result.returncode == 1
    assert "Cannot list tracked Python files" in result.stderr

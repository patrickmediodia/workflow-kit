"""Exercise role generation against temporary copies of the adapters."""

import pathlib
import shutil
import tomllib

import pytest
import yaml

from scripts import generate_roles

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROLES = "adapters/roles.toml"
HOSTS = "adapters/hosts.toml"
CODEX_AGENTS = "adapters/codex/agents"
CLAUDE_AGENTS = "adapters/claude/agents"
CLAUDE_TEMPLATE = "adapters/claude/role.tmpl"
# One role whose text would break unquoted, ASCII-escaped or repeatedly
# expanded output.
AWKWARD_ROLE = r"""
[odd-role]
description = '''Say "yes": it's #1, not C:\new or $name — ${effort} $$ 🚀'''
tier = "general"
effort = "low"
instructions = '''
Say "yes": it's #1 for $name, ${effort} and $$.
---
name: other
'''
"""


@pytest.fixture
def repository(tmp_path: pathlib.Path) -> pathlib.Path:
    """Copy the role sources, templates and generated files.

    Returns:
        A temporary root that the generator can use in place of the checkout.
    """
    shutil.copytree(ROOT / "adapters", tmp_path / "adapters")
    return tmp_path


def _snapshot(root: pathlib.Path) -> dict[str, bytes]:
    """Read every file under a root.

    Returns:
        File contents by path relative to the root.
    """
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _replace(path: pathlib.Path, old: str, new: str) -> None:
    """Replace the last occurrence of text that must be present."""
    before, found, after = path.read_text(encoding="utf-8").rpartition(old)
    assert found, f"{old!r} is not in {path}"
    path.write_text(before + new + after, encoding="utf-8")


def _problems(error: str) -> list[str]:
    """Select the per-file messages from the generator's error output.

    Returns:
        The messages in reported order.
    """
    return [
        line
        for line in error.splitlines()
        if line.startswith(("missing: ", "stale: ", "unexpected: "))
    ]


def _edit(root: pathlib.Path, kind: str, name: str) -> str:
    """Make one role file stale, missing or unexpected.

    Returns:
        The message that should report the file.
    """
    path = root / name
    if kind == "missing":
        path.unlink()
    elif kind == "stale":
        path.write_bytes(path.read_bytes() + b"\n")
    else:
        assert not path.exists()
        path.write_bytes(b"extra")
    return f"{kind}: {path}"


def test_check_accepts_current_files(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The committed files match their source and stay untouched."""
    before = _snapshot(repository)

    assert generate_roles.main(["--check"], root=repository) == 0

    assert capsys.readouterr() == ("", "")
    assert _snapshot(repository) == before


@pytest.mark.parametrize(
    "edits",
    [
        [("stale", f"{CODEX_AGENTS}/planner.toml")],
        [("missing", f"{CODEX_AGENTS}/planner.toml")],
        [("unexpected", f"{CODEX_AGENTS}/extra.toml")],
        [("stale", f"{CLAUDE_AGENTS}/planner.md")],
        [("missing", f"{CLAUDE_AGENTS}/planner.md")],
        [("unexpected", f"{CLAUDE_AGENTS}/notes.txt")],
        [
            ("stale", f"{CODEX_AGENTS}/planner.toml"),
            ("missing", f"{CLAUDE_AGENTS}/publisher.md"),
            ("unexpected", f"{CLAUDE_AGENTS}/extra.md"),
        ],
    ],
    ids=lambda edits: "+".join(
        f"{kind}-{pathlib.PurePath(name).name}" for kind, name in edits
    ),
)
def test_check_names_each_problem_without_writing(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    edits: list[tuple[str, str]],
) -> None:
    """Every differing file is named, and none is repaired or removed."""
    expected = [_edit(repository, kind, name) for kind, name in edits]
    before = _snapshot(repository)

    assert generate_roles.main(["--check"], root=repository) == 1

    assert sorted(_problems(capsys.readouterr().err)) == sorted(expected)
    assert _snapshot(repository) == before


def test_write_restores_all_files(repository: pathlib.Path) -> None:
    """Writing recreates missing directories and replaces stale files."""
    expected = _snapshot(repository)
    shutil.rmtree(repository / CLAUDE_AGENTS)
    _edit(repository, "stale", f"{CODEX_AGENTS}/planner.toml")

    assert generate_roles.main([], root=repository) == 0

    assert _snapshot(repository) == expected


def test_write_reports_and_keeps_unexpected_files(
    repository: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Writing leaves unexpected files for a person to remove."""
    message = _edit(repository, "unexpected", f"{CLAUDE_AGENTS}/extra.md")
    before = _snapshot(repository)

    assert generate_roles.main([], root=repository) == 1

    assert _problems(capsys.readouterr().err) == [message]
    assert _snapshot(repository) == before


@pytest.mark.parametrize(
    "extra", ["", AWKWARD_ROLE], ids=["committed", "awkward"]
)
def test_output_parses_to_source_values(
    repository: pathlib.Path, extra: str
) -> None:
    """Real TOML and YAML parsers read back exactly the source values."""
    with (repository / ROLES).open("a", encoding="utf-8") as source:
        source.write(extra)
    assert generate_roles.main([], root=repository) == 0
    roles = tomllib.loads((repository / ROLES).read_text(encoding="utf-8"))
    hosts = tomllib.loads((repository / HOSTS).read_text(encoding="utf-8"))

    for name, role in roles.items():
        codex = tomllib.loads(
            (repository / CODEX_AGENTS / f"{name}.toml").read_text(
                encoding="utf-8"
            )
        )
        assert codex == {
            "name": name,
            "description": role["description"],
            "model": hosts["codex"]["models"][role["tier"]],
            "model_reasoning_effort": role["effort"],
            "developer_instructions": role["instructions"],
        }

        text = (repository / CLAUDE_AGENTS / f"{name}.md").read_text(
            encoding="utf-8"
        )
        start, frontmatter, body = text.split("---\n", 2)
        assert not start
        assert yaml.safe_load(frontmatter) == {
            "name": name,
            "description": role["description"],
            "model": hosts["claude"]["models"][role["tier"]],
            "effort": role["effort"],
        }
        assert body.strip() == role["instructions"].strip()


@pytest.mark.parametrize(
    ("source", "old", "new", "message"),
    [
        pytest.param(
            ROLES,
            'tier = "general"',
            'tier = "expert"',
            "[publisher]: unknown tier expert",
            id="unknown-tier",
        ),
        pytest.param(
            ROLES,
            'effort = "low"\n',
            "",
            "[publisher]: missing effort",
            id="missing-role-field",
        ),
        pytest.param(
            ROLES,
            'effort = "low"\n',
            'effort = "low"\ntools = "Read"\n',
            "[publisher]: unknown tools",
            id="unknown-role-field",
        ),
        pytest.param(
            HOSTS,
            'general = "claude-sonnet-5-6"\n',
            "",
            "[claude] models: missing general",
            id="missing-host-model",
        ),
        pytest.param(
            HOSTS,
            "[claude]\n",
            '[claude]\nsuffix = ".md"\n',
            "[claude]: unknown suffix",
            id="unknown-host-field",
        ),
        pytest.param(
            CLAUDE_TEMPLATE,
            "$effort",
            "$color",
            "undefined variable 'color'",
            id="undefined-variable",
        ),
        pytest.param(
            ROLES,
            "Publish approved",
            r"Publish\napproved",
            "[publisher] description: contains a nonprintable character",
            id="newline-in-description",
        ),
        pytest.param(
            ROLES,
            "Publish approved",
            r"Publish\u007Fapproved",
            "[publisher] description: contains a nonprintable character",
            id="delete-in-description",
        ),
        pytest.param(
            ROLES,
            "Publish or update",
            r"Publish\u007For update",
            "[publisher] instructions: contains a nonprintable character",
            id="delete-in-instructions",
        ),
        pytest.param(
            HOSTS,
            "claude-sonnet-5-6",
            r"claude\u0085sonnet",
            "[claude] models general: contains a nonprintable character",
            id="next-line-in-model",
        ),
        pytest.param(
            ROLES,
            "Publish or update",
            r"Publish \\ update",
            "[publisher] instructions: contains a backslash",
            id="backslash-in-instructions",
        ),
        pytest.param(
            ROLES,
            "Publish or update",
            r"Publish \"\"\" update",
            "[publisher] instructions: contains a backslash or triple quotes",
            id="triple-quotes-in-instructions",
        ),
    ],
)
def test_invalid_source_fails_before_writing(
    repository: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    source: str,
    old: str,
    new: str,
    message: str,
) -> None:
    """A fault in the last role or host prevents every write."""
    # Without existing output, any early write is visible.
    shutil.rmtree(repository / CODEX_AGENTS)
    shutil.rmtree(repository / CLAUDE_AGENTS)
    _replace(repository / source, old, new)
    before = _snapshot(repository)

    assert generate_roles.main([], root=repository) == 1

    error = capsys.readouterr().err
    assert error.startswith("Role generation failed: ")
    assert message in error
    assert _snapshot(repository) == before

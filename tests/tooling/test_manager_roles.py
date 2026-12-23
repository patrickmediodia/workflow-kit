"""Exercise role rendering with fixture data and the shipped source."""

import json
import pathlib
import re
import tomllib

import pytest
import yaml

from workflow_kit.manager import roles

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_HOSTS = ("codex", "claude")
_CODEX_TEMPLATE = "adapters/codex/role.tmpl"
_CLAUDE_TEMPLATE = "adapters/claude/role.tmpl"
_ROLE_NAMES = ("artifact-writer", "planner", "verifier")
_UNSAFE_NAMES = (
    "",
    ".",
    "..",
    "../escape",
    "/absolute",
    "team/planner",
    "team\\planner",
    "Planner",
    "planner\n",
    "planner.toml",
    "planner2",
    "team_planner",
    "team planner",
    "-planner",
    "planner-",
    "team--planner",
    "pl\u00e4nner",
    "\u0440lanner",
)
_MODELS = """
[models.codex]
advanced = "codex-large"
general = "codex-small"

[models.claude]
advanced = "claude-large"
general = "claude-small"
"""
# Text that would break unquoted, ASCII-escaped or repeatedly expanded output.
_PLANNER = r"""
[roles.planner]
description = '''Say "yes": it's #1, not C:\new or $name — ${effort} $$ 🚀'''
tier = "advanced"
effort = "low"
instructions = '''
Say "yes": it's #1 for $name, ${effort} and $$ 🚀.
---
name: other
'''
"""
_OTHER_ROLES = "".join(
    f"""
[roles.{name}]
description = "Do {name} work."
tier = "general"
effort = "high"
instructions = "Follow the {name} guide."
"""
    for name in _ROLE_NAMES
    if name != "planner"
)
_CODEX_PLANNER = r'''name = "planner"
description = "Say \"yes\": it's #1, not C:\\new or $name — ${effort} $$ 🚀"
model = "codex-large"
effort = "low"
developer_instructions = """
Say "yes": it's #1 for $name, ${effort} and $$ 🚀.
---
name: other
"""
'''
_CLAUDE_PLANNER = r"""---
name: "planner"
description: "Say \"yes\": it's #1, not C:\\new or $name — ${effort} $$ 🚀"
model: "claude-large"
effort: "low"
---

Say "yes": it's #1 for $name, ${effort} and $$ 🚀.
---
name: other
"""


@pytest.fixture
def fixture_source() -> dict[str, str]:
    """Build a complete source that is independent of the shipped one.

    Returns:
        Editable text by source path.
    """
    return {
        "adapters/roles.toml": _MODELS + _PLANNER + _OTHER_ROLES,
        _CODEX_TEMPLATE: (
            "name = $name\n"
            "description = $description\n"
            "model = $model\n"
            "effort = $effort\n"
            'developer_instructions = """\n$instructions"""\n'
        ),
        _CLAUDE_TEMPLATE: (
            "---\n"
            "name: $name\n"
            "description: $description\n"
            "model: $model\n"
            "effort: $effort\n"
            "---\n\n$instructions"
        ),
    }


def _encode(source: dict[str, str]) -> dict[str, bytes]:
    return {path: text.encode() for path, text in source.items()}


def _parse_claude(data: bytes) -> tuple[object, str]:
    """Split a Claude Code role with a real YAML parser.

    Returns:
        The frontmatter fields and the body.
    """
    start, frontmatter, body = data.decode().split("---\n", 2)
    assert not start
    return yaml.safe_load(frontmatter), body


def test_paths_are_fixed() -> None:
    """Hosts select a fixed set of sources and destinations."""
    assert roles.sources(_HOSTS) == (
        "adapters/roles.toml",
        _CODEX_TEMPLATE,
        _CLAUDE_TEMPLATE,
    )
    codex = tuple(f".codex/agents/{name}.toml" for name in _ROLE_NAMES)
    claude = tuple(f".claude/agents/{name}.md" for name in _ROLE_NAMES)
    assert roles.destinations(_HOSTS, _ROLE_NAMES) == codex + claude
    assert roles.destinations(("claude",), _ROLE_NAMES) == claude
    assert roles.names(_HOSTS, (*codex, *claude)) == set(_ROLE_NAMES)
    assert roles.names(("claude",), codex) == set()


@pytest.mark.parametrize(
    "path",
    [
        *(f".codex/agents/{name}.toml" for name in _UNSAFE_NAMES),
        ".codex/agents/planner.md",
        ".codex/agents/planner",
        ".codex/agents/planner.toml\n",
        ".codex/agents/planner.toml/",
        ".codex/agents/./planner.toml",
        ".codex/agents//planner.toml",
        ".codex/planner.toml",
        "./.codex/agents/planner.toml",
        "/.codex/agents/planner.toml",
        "project/.codex/agents/planner.toml",
        ".cursor/agents/planner.md",
        "",
    ],
)
def test_other_paths_are_not_role_files(path: str) -> None:
    """Only a safe name directly inside a host's folder is a role file."""
    assert roles.names(_HOSTS, (path,)) == set()


@pytest.mark.parametrize("name", _UNSAFE_NAMES)
def test_unsafe_role_name_in_source(
    fixture_source: dict[str, str], name: str
) -> None:
    """A source cannot introduce an unsafe name, which is shown escaped."""
    fixture_source["adapters/roles.toml"] += _PLANNER.replace(
        "roles.planner", f"roles.{json.dumps(name)}"
    )
    with pytest.raises(roles.RoleError) as failure:
        roles.render(_HOSTS, _encode(fixture_source))
    assert f"[roles]: role name {name!r} is not" in str(failure.value)


def test_no_hosts_need_nothing() -> None:
    """A selection without hosts reads and writes nothing."""
    assert roles.sources(()) == ()
    assert roles.destinations((), _ROLE_NAMES) == ()
    assert roles.render((), {}) == {}


def test_exact_output(fixture_source: dict[str, str]) -> None:
    """Awkward text is quoted once and never expanded again."""
    rendered = roles.render(_HOSTS, _encode(fixture_source))

    assert tuple(rendered) == roles.destinations(_HOSTS, _ROLE_NAMES)
    assert rendered[".codex/agents/planner.toml"].decode() == _CODEX_PLANNER
    assert rendered[".claude/agents/planner.md"].decode() == _CLAUDE_PLANNER


def test_awkward_text_parses_to_source_values(
    fixture_source: dict[str, str],
) -> None:
    """Real TOML and YAML parsers read back the awkward values."""
    planner = tomllib.loads(_PLANNER)["roles"]["planner"]
    rendered = roles.render(_HOSTS, _encode(fixture_source))

    codex = tomllib.loads(rendered[".codex/agents/planner.toml"].decode())
    assert codex["description"] == planner["description"]
    assert codex["developer_instructions"] == planner["instructions"]
    fields, body = _parse_claude(rendered[".claude/agents/planner.md"])
    assert isinstance(fields, dict)
    assert fields["description"] == planner["description"]
    assert body.strip() == planner["instructions"].strip()


@pytest.mark.parametrize("host", _HOSTS)
def test_one_host_needs_only_its_own_sources(
    fixture_source: dict[str, str], host: str
) -> None:
    """One host renders without the other host's models or template."""
    both = roles.render(_HOSTS, _encode(fixture_source))
    other = "claude" if host == "codex" else "codex"
    text = fixture_source["adapters/roles.toml"]
    fixture_source["adapters/roles.toml"] = text.replace(
        f"[models.{other}]", "[models.future]"
    )
    encoded = _encode(fixture_source)

    rendered = roles.render(
        (host,), {path: encoded[path] for path in roles.sources((host,))}
    )

    assert rendered == {
        path: both[path] for path in roles.destinations((host,), _ROLE_NAMES)
    }


@pytest.mark.parametrize(
    ("path", "old", "new", "message"),
    [
        pytest.param(
            "adapters/roles.toml",
            'tier = "advanced"',
            'tier = "expert"',
            "[roles.planner]: unknown tier expert",
            id="unknown-tier",
        ),
        pytest.param(
            "adapters/roles.toml",
            'effort = "low"\n',
            "",
            "[roles.planner]: missing effort",
            id="missing-role-field",
        ),
        pytest.param(
            "adapters/roles.toml",
            'effort = "low"\n',
            'effort = "low"\ntools = "Read"\n',
            "[roles.planner]: unknown 'tools'",
            id="unknown-role-field",
        ),
        pytest.param(
            "adapters/roles.toml",
            'effort = "low"\n',
            'effort = "low"\n"\\u001b[2J" = "Read"\n',
            r"[roles.planner]: unknown '\x1b[2J'",
            id="control-character-in-field",
        ),
        pytest.param(
            "adapters/roles.toml",
            'effort = "low"\n',
            "effort = 1\n",
            "[roles.planner] effort: expected text",
            id="wrong-field-type",
        ),
        pytest.param(
            "adapters/roles.toml",
            _PLANNER + _OTHER_ROLES,
            "[roles]",
            "[roles]: expected at least one role",
            id="no-roles",
        ),
        pytest.param(
            "adapters/roles.toml",
            _PLANNER,
            "\n[roles]\nplanner = 1\n",
            "[roles.planner]: expected a table",
            id="role-is-not-a-table",
        ),
        pytest.param(
            "adapters/roles.toml",
            "[models.codex]",
            "[settings]\n[models.codex]",
            "adapters/roles.toml: unknown 'settings'",
            id="unknown-table",
        ),
        pytest.param(
            "adapters/roles.toml",
            _MODELS,
            "",
            "adapters/roles.toml: missing models",
            id="missing-models",
        ),
        pytest.param(
            "adapters/roles.toml",
            "[models.claude]",
            "[models.future]",
            "[models]: missing claude",
            id="missing-host-models",
        ),
        pytest.param(
            "adapters/roles.toml",
            'general = "claude-small"\n',
            "",
            "[models.claude]: missing general",
            id="missing-tier-model",
        ),
        pytest.param(
            "adapters/roles.toml",
            'general = "claude-small"\n',
            'general = "claude-small"\nbasic = "claude-tiny"\n',
            "[models.claude]: unknown 'basic'",
            id="unknown-tier-model",
        ),
        pytest.param(
            _CLAUDE_TEMPLATE,
            "$effort",
            "$color",
            "adapters/claude/role.tmpl: undefined variable 'color'",
            id="undefined-variable",
        ),
        pytest.param(
            _CLAUDE_TEMPLATE,
            "$effort",
            "$1",
            "adapters/claude/role.tmpl: Invalid placeholder",
            id="invalid-placeholder",
        ),
        pytest.param(
            _CLAUDE_TEMPLATE,
            "name: $name\n",
            "",
            "adapters/claude/role.tmpl: does not declare the role name",
            id="undeclared-claude-name",
        ),
        pytest.param(
            _CODEX_TEMPLATE,
            "name = $name",
            "name $name",
            "adapters/codex/role.tmpl: ",
            id="invalid-codex-layout",
        ),
    ],
)
def test_unsupported_format_suggests_an_update(
    fixture_source: dict[str, str],
    path: str,
    old: str,
    new: str,
    message: str,
) -> None:
    """A format this version does not know is located and explained."""
    assert old in fixture_source[path]
    fixture_source[path] = fixture_source[path].replace(old, new, 1)

    with pytest.raises(roles.RoleError) as failure:
        roles.render(_HOSTS, _encode(fixture_source))

    assert message in str(failure.value)
    assert "update workflow-kit" in str(failure.value)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        pytest.param(
            '"Do verifier work."',
            r'"Do\nverifier work."',
            "[roles.verifier] description: contains a nonprintable character",
            id="newline-in-description",
        ),
        pytest.param(
            '"Do verifier work."',
            r'"Do\u007Fverifier work."',
            "[roles.verifier] description: contains a nonprintable character",
            id="delete-in-description",
        ),
        pytest.param(
            '"Do verifier work."',
            '" "',
            "[roles.verifier] description: expected nonempty text",
            id="blank-description",
        ),
        pytest.param(
            '"Follow the verifier guide."',
            r'"Follow\u007Fthe guide."',
            "[roles.verifier] instructions: contains a nonprintable character",
            id="delete-in-instructions",
        ),
        pytest.param(
            '"Follow the verifier guide."',
            r'"\n"',
            "[roles.verifier] instructions: expected nonempty text",
            id="blank-instructions",
        ),
        pytest.param(
            '"Follow the verifier guide."',
            r'"Follow \\ guide."',
            "[roles.verifier] instructions: contains a backslash",
            id="backslash-in-instructions",
        ),
        pytest.param(
            '"Follow the verifier guide."',
            r'"Follow \"\"\" guide."',
            "[roles.verifier] instructions: contains a backslash or triple",
            id="triple-quotes-in-instructions",
        ),
        pytest.param(
            '"claude-small"',
            r'"claude\u0085small"',
            "[models.claude] general: contains a nonprintable character",
            id="next-line-in-model",
        ),
        pytest.param(
            "[models.codex]",
            "[models.codex",
            "adapters/roles.toml: ",
            id="invalid-toml",
        ),
    ],
)
def test_unsafe_text_names_its_location(
    fixture_source: dict[str, str], old: str, new: str, message: str
) -> None:
    """Text that cannot be quoted safely is rejected where it occurs."""
    path = "adapters/roles.toml"
    assert old in fixture_source[path]
    fixture_source[path] = fixture_source[path].replace(old, new, 1)

    with pytest.raises(roles.RoleError) as failure:
        roles.render(_HOSTS, _encode(fixture_source))

    assert message in str(failure.value)


def test_documented_roles() -> None:
    """The guide's role table lists exactly the shipped roles."""
    guide = (_ROOT / "adapters/README.md").read_text()
    _, section = guide.split("\n## Roles\n")
    table, _ = section.split("\n## ", 1)
    source = tomllib.loads((_ROOT / roles.SOURCE).read_text())
    documented = re.findall(r"^\| `([^`]+)` \|", table, re.MULTILINE)
    assert sorted(documented) == sorted(source["roles"])


def test_shipped_source() -> None:
    """The shipped roles hold the source values and valid references."""
    contents = {
        path: (_ROOT / path).read_bytes() for path in roles.sources(_HOSTS)
    }
    source = tomllib.loads(contents["adapters/roles.toml"].decode())
    rendered = roles.render(_HOSTS, contents)

    # A host is added to or removed from the release as a whole.
    templates = (_ROOT / "adapters").glob("*/role.tmpl")
    assert {path.parent.name for path in templates} == set(source["models"])
    for name, role in source["roles"].items():
        # Codex and Claude Code both accept these levels.
        assert role["effort"] in {"low", "medium", "high", "xhigh", "max"}
        assert tomllib.loads(
            rendered[f".codex/agents/{name}.toml"].decode()
        ) == {
            "name": name,
            "description": role["description"],
            "model": source["models"]["codex"][role["tier"]],
            "model_reasoning_effort": role["effort"],
            "developer_instructions": role["instructions"],
        }
        fields, body = _parse_claude(rendered[f".claude/agents/{name}.md"])
        assert fields == {
            "name": name,
            "description": role["description"],
            "model": source["models"]["claude"][role["tier"]],
            "effort": role["effort"],
        }
        assert body.strip() == role["instructions"].strip()


def _headings(path: str) -> set[str]:
    """Read the section names of a cited guide, which must exist.

    Returns:
        The heading text of every section.
    """
    text = (_ROOT / path).read_text()
    return set(re.findall(r"^#+ (.+)$", text, re.MULTILINE))


def _reading(text: str) -> set[tuple[str, str]]:
    """Find the guides that a role or table cell names.

    A quoted section belongs to the next guide in its sentence, or else to
    the last guide named before it.

    Returns:
        Pairs of guide path and part. The part is a section name, "except"
        and a section name, "part" for sections chosen by the brief, or empty
        for a whole guide. The path is empty if no guide was named before a
        section.
    """
    found: set[tuple[str, str]] = set()
    last = ""
    for sentence in re.split(r"\.\s", " ".join(text.split())):
        guides = list(re.finditer(r"docs/[\w/-]+\.md", sentence))
        divided: set[str] = set()
        for section in re.finditer(r'"([^"]+)"', sentence):
            before = [g for g in guides if g.end() <= section.start()]
            after = [g for g in guides if g.start() >= section.end()]
            excluded = "except" in sentence[: section.start()]
            if after:
                path = after[0].group()
            else:
                path = before[-1].group() if before else last
            found.add((path, "except " * excluded + section.group(1)))
            divided.add(path)
        for guide in guides:
            last = guide.group()
            if last not in divided:
                chosen = re.search(r"sections? of $", sentence[: guide.start()])
                found.add((last, "part" if chosen else ""))
    return found


def _reading_table() -> dict[str, tuple[str, str]]:
    """Read the worker reading table with its links as project paths.

    Returns:
        The "Always" and "When it applies" cells by role name.
    """
    guide = (_ROOT / "docs/workflow/delegation.md").read_text()
    _, section = guide.split("\n## Worker reading\n")
    table, _ = section.split("\n## ", 1)
    # A link to a section explains a term. Only whole-file links are reading.
    table = re.sub(r"\[([^]]+)\]\([^)#]*#[^)]*\)", r"\1", table)
    table = re.sub(r"\[[^]]+\]\(([^)]+)\)", r"docs/workflow/\1", table)
    rows = re.findall(
        r"^\| `([^`]+)`[^|]* \| ([^|]+) \| ([^|]+) \|$", table, re.MULTILINE
    )
    assert len({name for name, _, _ in rows}) == len(rows)
    return {name: (always, applies) for name, always, applies in rows}


def test_role_reading_matches_table() -> None:
    """Each role cites its fixed reading and nothing outside its row."""
    source = tomllib.loads((_ROOT / roles.SOURCE).read_text())
    table = _reading_table()
    assert sorted(table) == sorted(source["roles"])

    for name, (always_cell, applies_cell) in table.items():
        required = _reading(always_cell)
        assert required, name
        required.add(("docs/workflow/handoff.md", ""))
        conditional = _reading(applies_cell)
        headings = {
            path: _headings(path) for path, _ in required | conditional if path
        }
        for path, part in required:
            section = part.removeprefix("except ")
            if section not in {"", "part"}:
                assert section in headings[path], (name, path, section)

        allowed = set(required)
        for path, part in conditional:
            if part in {"", "part"}:
                allowed.add((path, part))
                continue
            # This column can name a section without repeating its guide.
            owners = [path for path in headings if part in headings[path]]
            assert len(owners) == 1, (name, part, owners)
            allowed.add((owners[0], part))

        cited = _reading(source["roles"][name]["instructions"])
        assert required <= cited, (name, required - cited)
        assert cited <= allowed, (name, cited - allowed)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("---\nname: planner\n---\n", "planner"),
        ('---\nname: "planner"\n---\n', "planner"),
        ("---\nname: 'planner' # Ours\n---\n", "planner"),
        ("---\nname: planner # Ours\n---\n", "planner"),
        ('---\n"name" : planner\n---\n', "planner"),
        ("---\r\nmodel: opus\r\nname: planner\r\n---\r\n", "planner"),
        ("\ufeff---\nname: planner\n---\n", "planner"),
        ("---\nname: team#planner\n---\n", "team#planner"),
        ("---\nmetadata:\n  name: planner\n---\n", None),
        ("---\nmodel: opus\n---\nname: planner\n", None),
        ("name: planner\n", None),
        ("", None),
    ],
    ids=[
        "plain",
        "double-quoted",
        "single-quoted-comment",
        "comment",
        "quoted-key",
        "crlf",
        "byte-order-mark",
        "hash-in-name",
        "nested",
        "body-only",
        "no-frontmatter",
        "empty",
    ],
)
def test_claude_declared_name(text: str, expected: str | None) -> None:
    """Only a top-level frontmatter name counts as a declaration."""
    assert roles.HOSTS["claude"].declared_name(text.encode()) == expected


def test_claude_name_beside_invalid_text() -> None:
    """Undecodable text elsewhere does not hide a declared name."""
    data = b"---\ndescription: caf\xe9\nname: planner\n---\n"
    assert roles.HOSTS["claude"].declared_name(data) == "planner"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('name = "planner"\n', "planner"),
        ('name = " planner "\n', "planner"),
        ("name = 1\n", None),
        ('[metadata]\nname = "planner"\n', None),
        ("", None),
    ],
    ids=["text", "padded", "wrong-type", "nested", "empty"],
)
def test_codex_declared_name(text: str, expected: str | None) -> None:
    """Only a top-level text name counts as a declaration."""
    assert roles.HOSTS["codex"].declared_name(text.encode()) == expected


@pytest.mark.parametrize("data", [b"name = ", b'name = "\xff"'])
def test_codex_declared_name_rejects_invalid_toml(data: bytes) -> None:
    """Callers can block a file whose name cannot be read."""
    with pytest.raises(ValueError):
        roles.HOSTS["codex"].declared_name(data)

"""Render untrusted narrative as inert, width-aware terminal text."""

import json
import re

from rich import console
from rich import markdown
from rich import segment
from rich import syntax
from rich import text
from rich import theme

from workflow_monitor import handoff
from workflow_monitor import state

# Fall back to literal text for exceptionally large input or expanded output.
# Ordinary replies fit within the worker handoff budget.
MAX_FORMAT_INPUT = handoff.MAX_RESULT_BYTES
MAX_RENDERED_CHARS = 8 * MAX_FORMAT_INPUT
MAX_JSON_DEPTH = 64
# Bold underlined narrative headings sit below the reversed pane labels.
MARKDOWN_THEME = theme.Theme(
    {f"markdown.h{level}": "bold underline" for level in range(1, 7)}
)
_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\],:]|[^\s{}\[\],:"]+')
_JSON_ARRAY_FRAGMENT = re.compile(
    r'\[(?:[ \r]*\n|\s*(?:[{\[]|"[^"\n]*"|-?\d+|true|false|null)\s*,)'
)
_MARKDOWN_HEADING = re.compile(r"#{2,6}(?:\s|$)")
_YAML_KEY = re.compile(r"(?:- +)?(?:[\w.-]+|'[^']+'|\"[^\"]+\"):(?:\s|$)")


def _reject_constant(value: str) -> str:
    raise ValueError(f"Not a JSON constant: {value}")


def _pretty_json(value: str) -> str | None:
    if not value.lstrip().startswith(("{", "[")):
        return None
    try:
        json.loads(
            value,
            parse_int=str,
            parse_float=str,
            parse_constant=_reject_constant,
        )
    except ValueError, RecursionError:
        return None

    # Validation above establishes a complete JSON document. Reformat its
    # original tokens to retain duplicate keys, escapes and numeric precision.
    tokens = _JSON_TOKEN.findall(value)
    pieces: list[str] = []
    depth = 0
    size = 0
    previous = ""
    for token in tokens:
        if token in ("}", "]"):
            depth -= 1
        if depth > MAX_JSON_DEPTH:
            return None
        prefix = ""
        if (
            previous == ","
            or (previous in ("{", "[") and token not in ("}", "]"))
            or (token in ("}", "]") and previous not in ("{", "["))
        ):
            prefix = "\n" + "  " * depth
        elif previous == ":":
            prefix = " "
        piece = prefix + token
        pieces.append(piece)
        size += len(piece)
        if size > MAX_RENDERED_CHARS:
            return None
        if token in ("{", "["):
            depth += 1
        previous = token
    return "".join(pieces)


def _looks_like_yaml(value: str) -> bool:
    """Recognize conventional block YAML without loading YAML as data."""
    keys = 0
    structure = False
    lines = value.splitlines()
    document = any(line == "---" or line.startswith("%YAML ") for line in lines)
    sequence = False
    for line in lines:
        if not line.strip():
            continue
        if line.lstrip().startswith("#"):
            if not document and _MARKDOWN_HEADING.match(line):
                return False
            continue
        if line in ("---", "...") or line.startswith("%YAML "):
            continue
        elif line.startswith(" "):
            structure = True
        elif _YAML_KEY.match(line):
            keys += 1
        elif line.startswith("- "):
            sequence = True
        else:
            return False
    # A lone "name: value" or a Markdown list is ambiguous.
    return (
        keys >= 2
        or (keys >= 1 and (structure or sequence))
        or (document and (keys >= 1 or sequence))
    )


def _renderable(value: str) -> console.RenderableType:
    pretty = _pretty_json(value)
    # An unmistakable JSON-shaped fragment may be incomplete or malformed.
    # Retain its source instead of interpreting its contents as Markdown.
    stripped = value.lstrip()
    if (
        pretty is not None
        or stripped.startswith("{")
        or _JSON_ARRAY_FRAGMENT.match(stripped)
    ):
        return syntax.Syntax(
            pretty if pretty is not None else value,
            "json",
            word_wrap=True,
            padding=1,
        )
    if _looks_like_yaml(value):
        return syntax.Syntax(value, "yaml", word_wrap=True, padding=1)

    document = markdown.Markdown(value, hyperlinks=False)
    for token in document.parsed:
        if token.type == "fence" and token.info.lower().split()[:1] == ["json"]:
            pretty = _pretty_json(token.content)
            if pretty is not None:
                token.content = pretty + "\n"
        if token.type == "html_block":
            token.type = "fence"
            token.info = "text"
        for child in token.children or []:
            # Keep raw tags inert and avoid Rich's special handling of <kbd>.
            if child.type == "html_inline":
                child.type = "text"
                child.tag = ""
            elif child.type == "image":
                # Render an image description and URL inline as inert text.
                child.type = "text"
                child.tag = ""
                child.content += f" ({child.attrs.get('src', '')})"
                child.children = None
    return document


def _styled_text(value: str, *, width: int) -> text.Text:
    renderer = console.Console(
        width=width, color_system="truecolor", theme=MARKDOWN_THEME
    )
    rendered = renderer.render(_renderable(value))
    result = text.Text()
    for index, line in enumerate(segment.Segment.split_lines(rendered)):
        if index:
            result.append("\n")
        line_text = text.Text()
        has_background = False
        for part in line:
            if part.control:
                continue
            style = part.style
            if style is not None:
                has_background |= style.bgcolor is not None
                style = style.clear_meta_and_links()
            # Markdown entities and highlighters can transform the source.
            line_text.append(state.safe_text(part.text), style=style)
        if not has_background:
            line_text.rstrip()
        result.append_text(line_text)
        if len(result) > MAX_RENDERED_CHARS:
            return text.Text(value)
    return result


def render(value: str, *, width: int) -> text.Text:
    """Render Markdown and structured snippets with a safe literal fallback."""
    safe_value = "\n".join(state.safe_text(line) for line in value.split("\n"))
    if len(safe_value) > MAX_FORMAT_INPUT or width < 8:
        return text.Text(safe_value)
    try:
        return _styled_text(safe_value, width=width)
    except ValueError, RecursionError, IndexError, AssertionError:
        # Invalid or deeply nested markup must not break the monitor.
        return text.Text(safe_value)

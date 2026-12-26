"""Render untrusted narrative as inert, width-aware terminal text."""

import json
import re

from rich import console
from rich import markdown
from rich import segment
from rich import syntax
from rich import text
from rich import theme

from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

# Fall back to literal text for exceptionally large input or expanded output.
# Ordinary report fields fit within the persisted report budget.
MAX_FORMAT_INPUT = models.MAX_REPORT_BYTES
MAX_RENDERED_CHARS = 8 * MAX_FORMAT_INPUT
MAX_JSON_DEPTH = 64
# Bold underlined narrative headings sit below the reversed pane labels.
MARKDOWN_THEME = theme.Theme(
    {f"markdown.h{level}": "bold underline" for level in range(1, 7)}
)
_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\],:]|[^\s{}\[\],:"]+')
_JSON_WORD = r"(?:true|false|null|NaN|[+-]?Infinity)\b"
_JSON_VALUE_START = re.compile(rf"(?:[\"'{{}}\[\]]|[+-]?\d|{_JSON_WORD})")
_JSON_ARRAY_START = re.compile(
    rf"\[(?:[ \r]*\n|\s*{_JSON_VALUE_START.pattern})"
)
_JSON_DELIMITER = re.compile(r"\s*[,:]\s*")
_MARKDOWN_HEADING = re.compile(r"#{1,6}(?:\s|$)")
_YAML_KEY = re.compile(r"(?:- +)?(?:[\w.-]+|'[^']+'|\"[^\"]+\"):(?:\s|$)")
_YAML_BLOCK_HEADER = re.compile(r"[|>](?:[1-9][+-]?|[+-][1-9]?)?(?:\s+#.*)?\s*")


def _reject_constant(value: str) -> str:
    raise ValueError(f"Not a JSON constant: {value}")


def _is_complete_json(value: str) -> bool:
    try:
        json.loads(
            value,
            parse_int=str,
            parse_float=str,
            parse_constant=_reject_constant,
        )
    except ValueError, RecursionError:
        return False
    return True


def _spacing(previous: str, token: str, depth: int) -> str:
    """Choose what goes between two JSON tokens.

    Returns:
        A new line indented to the depth, a space or nothing.
    """
    if (
        previous == ","
        or (previous in ("{", "[") and token not in ("}", "]"))
        or (token in ("}", "]") and previous not in ("{", "["))
    ):
        return "\n" + "  " * depth
    return " " if previous == ":" else ""


def _pretty_json(value: str) -> str | None:
    stripped = value.lstrip()
    if not stripped or stripped[0] not in '{["-0123456789tfn':
        return None
    if not _is_complete_json(value):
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
        piece = _spacing(previous, token, depth) + token
        pieces.append(piece)
        size += len(piece)
        if size > MAX_RENDERED_CHARS:
            return None
        if token in ("{", "["):
            depth += 1
        previous = token
    return "".join(pieces)


def _looks_like_yaml(value: str) -> bool:
    """Recognize conventional block YAML without loading YAML as data.

    Returns:
        True if the text has enough structure to suggest a YAML document.
    """
    keys = 0
    structure = False
    lines = value.splitlines()
    first_line = value.lstrip().split("\n", 1)[0].rstrip()
    document = first_line == "---"
    sequence = False
    if not document and any(map(_MARKDOWN_HEADING.match, lines)):
        return False
    # Blank lines, comments and document markers say nothing about structure.
    meaningful = (
        line
        for line in lines
        if line.strip()
        and not line.lstrip().startswith("#")
        and line.rstrip() not in ("---", "...")
    )
    for line in meaningful:
        if document and (
            line.lstrip().startswith(("[", "{"))
            or _YAML_BLOCK_HEADER.fullmatch(line.lstrip())
        ):
            return True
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


def _syntax_block(value: str, language: str) -> syntax.Syntax:
    return syntax.Syntax(value, language, word_wrap=True, padding=1)


def _starts_with_link(document: markdown.Markdown) -> bool:
    # An array-shaped label can still be an ordinary Markdown link.
    tokens = document.parsed
    if tokens and tokens[0].type == "hr":
        tokens = tokens[1:]
    if len(tokens) < 2 or tokens[0].type != "paragraph_open":
        return False
    children = tokens[1].children or []
    return bool(children and children[0].type == "link_open")


def _has_structured_suffix(value: str, start: int) -> bool:
    decoder = json.JSONDecoder(parse_int=str, parse_float=str)
    delimiter = _JSON_DELIMITER.match(value, start)
    end = start
    while delimiter is not None:
        start = delimiter.end()
        try:
            _, end = decoder.raw_decode(value, start)
        except json.JSONDecodeError as error:
            # A parsed link can continue prose after a scalar and delimiter.
            if value[start:].startswith("[") and _starts_with_link(
                markdown.Markdown(value[start:], hyperlinks=False)
            ):
                return False
            # Missing or malformed values retain their literal source.
            return (
                error.pos == len(value)
                or error.pos > start
                or bool(_JSON_VALUE_START.match(value, start))
            )
        delimiter = _JSON_DELIMITER.match(value, end)
    remainder = value[end:].lstrip()
    return not remainder or remainder.startswith(("]", "}"))


def _looks_like_json_fragment(value: str) -> bool:
    if value.startswith("["):
        # A comma-delimited initial bracket looks like an array even when
        # the elements are invalid. A lone bracketed phrase is ambiguous.
        return "," in value.partition("]")[0] or bool(
            _JSON_ARRAY_START.match(value)
        )
    if not value or not _JSON_VALUE_START.match(value):
        return False
    first = _JSON_TOKEN.match(value)
    if first is None:
        # An opening double quote without a matching string token.
        return value.startswith('"')
    remainder = value[first.end() :].strip()
    if not remainder:
        return value.startswith('"')
    return _has_structured_suffix(value, first.end())


def _is_explicit_yaml(stripped: str) -> bool:
    first_line = stripped.split("\n", 1)[0].split(maxsplit=1)
    # Inline YAML document markers and directives carry explicit format
    # intent. A bare document marker can also be a Markdown rule.
    return first_line[:1] == ["%YAML"] or (
        first_line[:1] == ["---"]
        and (
            len(first_line) == 2
            or any(line.rstrip() == "..." for line in stripped.splitlines())
        )
    )


def _detected_language(value: str) -> str | None:
    if _looks_like_yaml(value):
        return "yaml"
    if _looks_like_json_fragment(value.lstrip()):
        return "json"
    return None


def _would_hide_content(document: markdown.Markdown, *, width: int) -> bool:
    # Rich tables can ellipsize cells and quotations can silently clip nested
    # content. Keep their source visible at every width. Deeply nested lists
    # can exhaust the available width or the Markdown parser's nesting budget.
    return any(
        token.type in {"table_open", "blockquote_open"}
        or token.level >= min(width // 4, 10)
        for token in document.parsed
    )


def _make_inert(document: markdown.Markdown) -> None:
    """Lay out JSON fences and turn HTML and images into plain text."""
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


def _renderable(value: str, *, width: int) -> console.RenderableType:
    pretty = _pretty_json(value)
    if pretty is not None:
        return _syntax_block(pretty, "json")
    stripped = value.lstrip()
    if stripped.startswith("{"):
        return _syntax_block(value, "json")
    if _is_explicit_yaml(stripped):
        return _syntax_block(value, "yaml")
    document = markdown.Markdown(value, hyperlinks=False)
    # Array-like labels can start ordinary Markdown links, including after
    # a horizontal rule. Keep those links in the Markdown document.
    if not _starts_with_link(document):
        language = _detected_language(value)
        if language is not None:
            return _syntax_block(value, language)
    if _would_hide_content(document, width=width):
        return text.Text(value)
    _make_inert(document)
    return document


def _styled_line(line: list[segment.Segment]) -> text.Text:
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
        line_text.append(records.safe_text(part.text), style=style)
    if not has_background:
        line_text.rstrip()
    return line_text


def _styled_text(value: str, *, width: int) -> text.Text:
    renderer = console.Console(
        width=width, color_system="truecolor", theme=MARKDOWN_THEME
    )
    renderable = _renderable(value, width=width)
    if isinstance(renderable, text.Text):
        return renderable
    rendered = renderer.render(renderable)
    result = text.Text()
    for index, line in enumerate(segment.Segment.split_lines(rendered)):
        if index:
            result.append("\n")
        result.append_text(_styled_line(line))
        if len(result) > MAX_RENDERED_CHARS:
            return text.Text(value)
    return result


def render(value: str, *, width: int) -> text.Text:
    """Render Markdown and structured snippets with a safe literal fallback.

    Returns:
        Sanitized Rich text, with literal text when formatting is unsafe or the
        available width is too small.
    """
    safe_value = records.safe_narrative(value, multiline=True)
    if len(safe_value) > MAX_FORMAT_INPUT or width < 8:
        return text.Text(safe_value)
    try:
        return _styled_text(safe_value, width=width)
    except ValueError, RecursionError, IndexError, AssertionError:
        # Invalid or deeply nested markup must not break the monitor.
        return text.Text(safe_value)

"""Which narrative text is marked as which format, at the format boundaries."""

from unittest import mock

import pytest
from rich import console
from rich import style
from rich import text

from workflow_kit.monitoring.tui import narrative


def _is_block(rendered: text.Text) -> bool:
    return any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in rendered.spans
    )


def _painted(rendered: text.Text) -> list[tuple[str, str]]:
    return [
        (char, str(rendered.get_style_at_offset(console.Console(), index)))
        for index, char in enumerate(rendered.plain)
        if not char.isspace()
    ]


@pytest.mark.parametrize(
    ("source", "language"),
    [
        ('[1, "two", true]', "json"),
        ('{"one": 1, "two": ', "json"),
        ('[1, "two", ', "json"),
        ("one: 1\ntwo: true # three", "yaml"),
        ("--- {one: 1, two: true}", "yaml"),
    ],
)
def test_detected_format_is_highlighted_like_its_fence(
    source: str, language: str
) -> None:
    """Detected text looks the same as a fence that names its format."""
    detected = narrative.render(source, width=80)
    fenced = narrative.render(f"```{language}\n{source}\n```", width=80)
    assert _painted(detected) == _painted(fenced)


@pytest.mark.parametrize(
    "source", ["> quoted **proof**", "- a\n  - b\n    - **proof**"]
)
def test_clippable_markdown_keeps_its_source(source: str) -> None:
    """A quotation, or nesting too deep for the width, stays literal."""
    assert narrative.render(source, width=12).plain == source


def test_unmarked_fence_is_not_reformatted() -> None:
    """Only a JSON fence has its contents laid out again."""
    rendered = narrative.render("```python\n[1,2]\n```", width=40)
    assert "[1,2]" in rendered.plain


@pytest.mark.parametrize(
    "source", ["-5", "12", "true", "false", "null", '"quoted"']
)
def test_complete_scalar_is_a_block(source: str) -> None:
    """Every kind of complete JSON scalar is marked as JSON."""
    assert _is_block(narrative.render(source, width=40))


@pytest.mark.parametrize(("depth", "laid_out"), [(64, True), (65, False)])
def test_json_layout_depth_limit(depth: int, laid_out: bool) -> None:
    """JSON nested past the limit keeps its single source line."""
    source = "[" * depth + "1" + "]" * depth
    rendered = narrative.render(source, width=200)
    lines = [line for line in rendered.plain.splitlines() if line.strip()]
    assert (len(lines) > 2) is laid_out
    assert _is_block(rendered)


def test_json_layout_size_limit() -> None:
    """JSON whose layout would be too large keeps its source."""
    source = "[" * 64 + ",".join("1" * 4000) + "]" * 64
    rendered = narrative.render(source, width=200)
    assert _is_block(rendered)
    assert len(rendered) < len(source) * 2


@pytest.mark.parametrize(
    "source",
    [
        # One-space indentation is structure.
        "items: **a**\n second",
        # One key with a list, or a marked document with either one.
        "one: **a**\n- two",
        "---\n- **a**",
        "---\none: **a**",
        # A closing document marker does not end recognition.
        "one: **a**\ntwo: b\n...",
    ],
)
def test_yaml_layout_is_a_block(source: str) -> None:
    """Block YAML keeps its source in a highlighted block."""
    rendered = narrative.render(source, width=40)
    assert _is_block(rendered)
    assert "**a**" in rendered.plain


@pytest.mark.parametrize(
    "source",
    [
        # A Markdown list is not a YAML document marker.
        "- **only**",
        # A blank line with spaces is not indentation.
        "Result: **ok**\n   \n",
    ],
)
def test_ambiguous_layout_stays_markdown(source: str) -> None:
    """A single key or a list alone is not taken for YAML."""
    rendered = narrative.render(source, width=40)
    assert not _is_block(rendered)
    assert "**" not in rendered.plain


@pytest.mark.parametrize("language", ["JSON", "json title"])
def test_json_fence_is_laid_out(language: str) -> None:
    """The fence's first word names its language, in any case."""
    rendered = narrative.render(f"```{language}\n[1,2]\n```", width=40)
    assert "[1,2]" not in rendered.plain


def test_raw_html_block_is_shown_as_plain_text() -> None:
    """A raw block keeps its source, without markup highlighting."""
    source = "<div>\nproof\n</div>"
    rendered = narrative.render(source, width=40)
    fenced = narrative.render(f"```text\n{source}\n```", width=40)
    assert _painted(rendered) == _painted(fenced)
    assert "<div>" in rendered.plain


def test_inline_tags_have_no_keyboard_styling() -> None:
    """A keyboard tag stays literal and looks like the words around it."""
    rendered = narrative.render("press <kbd>q</kbd> now", width=40)
    assert rendered.plain.strip() == "press <kbd>q</kbd> now"
    assert len({look for _, look in _painted(rendered)}) == 1


def test_image_shows_its_address() -> None:
    """An image becomes its description and address, as inert text."""
    rendered = narrative.render("![chart](chart.png)", width=40)
    assert "chart (chart.png)" in rendered.plain


@pytest.mark.parametrize(("depth", "literal"), [(2, False), (6, True)])
def test_nesting_limit_of_a_wide_window(depth: int, literal: bool) -> None:
    """Deep nesting stays literal however wide the window is."""
    source = "\n".join(f"{'  ' * level}- **a**" for level in range(depth))
    assert (narrative.render(source, width=200).plain == source) is literal


@pytest.mark.parametrize(("width", "literal"), [(20, True), (24, False)])
def test_nesting_limit_follows_the_window_width(
    width: int, literal: bool
) -> None:
    """A window keeps a list literal from a quarter of its width deep."""
    source = "- **a**\n  - b"
    assert (narrative.render(source, width=width).plain == source) is literal


def test_oversized_layout_keeps_the_source() -> None:
    """A rendering that grows past the limit is replaced by its source."""
    source = "```\n" + "a\n" * 2000 + "```"
    with mock.patch.object(narrative, "MAX_RENDERED_CHARS", len(source)):
        assert narrative.render(source, width=80).plain == source


def test_narrative_structured_snippets() -> None:
    """Highlight fenced and complete JSON and YAML while preserving data."""
    json_source = '{"x":[1,{},1e999],"x":"\\u001b"}'
    yaml_source = "name: example\nsteps:\n  # keep this note\n  - task: check"
    for source in (json_source, f"```json\n{json_source}\n```"):
        rendered = narrative.render(source, width=36)
        assert [line.rstrip() for line in rendered.plain.splitlines()] == [
            "",
            " {",
            '   "x": [',
            "     1,",
            "     {},",
            "     1e999",
            "   ],",
            '   "x": "\\u001b"',
            " }",
            "",
        ]
        assert any(
            isinstance(span.style, style.Style) and span.style.bgcolor
            for span in rendered.spans
        )
    for source in (yaml_source, f"```yaml\n{yaml_source}\n```"):
        rendered = narrative.render(source, width=36)
        assert [line.rstrip() for line in rendered.plain.splitlines()] == [
            "",
            " name: example",
            " steps:",
            "   # keep this note",
            "   - task: check",
            "",
        ]
        assert any(
            isinstance(span.style, style.Style) and span.style.bgcolor
            for span in rendered.spans
        )
    arr = narrative.render('[{"x":1},2]', width=32)
    assert [line.rstrip() for line in arr.plain.splitlines()] == [
        "",
        " [",
        "   {",
        '     "x": 1',
        "   },",
        "   2",
        " ]",
        "",
    ]

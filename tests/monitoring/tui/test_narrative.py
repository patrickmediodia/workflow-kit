"""Regression coverage for readable and inert narrative details."""

import asyncio
import dataclasses
import pathlib

import pytest
from rich import cells
from rich import style
from rich import text
from textual import geometry
from textual import widgets

from tests import monitor_support
from tests.monitoring.tui import support
from tests.tracking.state import fixtures
from workflow_kit.monitoring.tui import app as ui
from workflow_kit.monitoring.tui import narrative
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_TABLE = (
    "## Result\n\n"
    "| Step | Owner | Gate | Expected | Actual | Evidence | "
    "Result | Verdict |\n"
    "|---|---|---|---|---|---|---|---|\n"
    "| P4 | UI reviewer | Ready | visible | missing | important-proof | "
    "failure | changes requested |\n\n"
    "Final line."
)
_QUOTE = ">>>>>>>>>> Important blocker with trailing proof"


@pytest.mark.parametrize("source", [_TABLE, _QUOTE])
@pytest.mark.parametrize("width", [8, 25, 34, 100])
def test_lossy_markdown_falls_back_to_source(source: str, width: int) -> None:
    """Keep all table cells and quotations available for viewport wrapping."""
    rendered = narrative.render(source, width=width)
    assert rendered.plain == source
    assert not rendered.spans


def test_persisted_narrative_survives_resize(tmp_path: pathlib.Path) -> None:
    """Evidence from a saved report remains in the actual rendered widget."""
    assignment = models.Assignment(
        "task", "Task", "2034bfc9-0e38-497e-b976-d5d7cf0d0c74", 1, "worker"
    )
    manifest = models.Manifest(
        "run", 1, (models.Parent("parent", "Parent", (assignment,)),)
    )
    source = f"{_TABLE}\n\n{_QUOTE}"
    report = models.Report(
        run_id="run",
        parent_id="parent",
        task_id="task",
        assignment_id=assignment.assignment_id,
        revision=1,
        sequence=1,
        progress=models.Progress.RUNNING,
        event=models.Event.START,
        updated_at="2026-12-20T12:00:00+00:00",
        details=source,
    )
    store = storage.StateStore(tmp_path)
    with store.writer() as writer:
        writer.write_manifest(manifest)
        writer.write_report(report)
    assert (
        monitor_support.saved_report(store, "run", assignment.assignment_id)
        == report
    )

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            details = app.query_one("#details", widgets.Static)
            await support.wait_until(
                pilot, lambda: app.task_table.row_count > 0
            )
            for width in (120, 160, 42, 24, 120):
                await pilot.resize_terminal(width, 40)
                await pilot.pause(0.1)
                content = details.content
                assert isinstance(content, text.Text)
                assert source in content.plain
                strips = details.render_lines(
                    geometry.Region(
                        0, 0, details.size.width, details.size.height
                    )
                )
                rendered = "".join(
                    "".join(strip.text.split()) for strip in strips
                )
                for marker in (
                    "important-proof",
                    "failure",
                    "changesrequested",
                    "Finalline.",
                    "Importantblockerwithtrailingproof",
                ):
                    assert marker in rendered

    asyncio.run(inspect())


@pytest.mark.parametrize(
    ("section", "following", "source", "expected"),
    [
        (
            "Summary",
            "Blockers",
            '{"items":\t[1,2]}',
            [" {", '   "items": [', "     1,", "     2", "   ]", " }"],
        ),
        (
            "Details",
            "Evidence",
            '{"items":\t[1,2]}',
            [" {", '   "items": [', "     1,", "     2", "   ]", " }"],
        ),
        (
            "Details",
            "Evidence",
            "```text\r\n\titem\r\n\t\tnext\x1b\u202e\r\n```\r\n",
            ["     item", "         next��"],
        ),
    ],
)
def test_persisted_narrative_whitespace(
    tmp_path: pathlib.Path,
    section: str,
    following: str,
    source: str,
    expected: list[str],
) -> None:
    """Format narrative with tabs and CRLF from the durable report."""
    report = dataclasses.replace(
        fixtures.START,
        summary=source if section == "Summary" else "Read code",
        details=source if section == "Details" else "Inspect evidence",
    )
    store = storage.StateStore(tmp_path)
    with store.writer() as writer:
        writer.write_manifest(fixtures.MANIFEST)
        writer.write_report(report)

    async def inspect() -> None:
        app = ui.MonitorApp(tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            details = app.query_one("#details", widgets.Static)
            await support.wait_until(
                pilot, lambda: app.task_table.row_count > 0
            )
            content = details.content
            assert isinstance(content, text.Text)
            prose = content.plain.split(f"\n{section}\n", 1)[1]
            prose = prose.split(f"\n\n{following}", 1)[0]
            assert [
                line.rstrip() for line in prose.splitlines() if line.strip()
            ] == expected
            assert all(
                not isinstance(span.style, style.Style)
                or (span.style.link is None and not span.style.meta)
                for span in content.spans
            )

    asyncio.run(inspect())


@pytest.mark.parametrize(
    "source",
    [
        '"**verbatim**"',
        '"**verbatim**',
        r'"\q**verbatim**"',
        '["**verbatim**"',
        '["unterminated **verbatim**',
        '[null,"**verbatim**"',
        '[NaN, "**verbatim**"]',
        '[Infinity, "**verbatim**"]',
        '[+Infinity, "**verbatim**"]',
        '[-Infinity, "**verbatim**"]',
        '[unquoted, "**verbatim**"]',
        '[foo,bar,"**verbatim**"]',
        '[foo-bar, "**verbatim**"]',
        '[foo,bar,"**verbatim**"',
        "['**verbatim**']",
        'NaN, "**verbatim**"',
        '01, "**verbatim**"',
        '{"result":"**verbatim**"',
        '```json\n["**verbatim**"\n```',
    ],
)
def test_json_narrative_preserves_literal_characters(source: str) -> None:
    """Complete scalars and malformed JSON-shaped snippets keep asterisks."""
    rendered = narrative.render(source, width=34)
    assert "**verbatim**" in rendered.plain
    assert any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in rendered.spans
    )


@pytest.mark.parametrize(
    "source",
    [
        '"**verbatim**", [1,',
        '"**verbatim**", "unterminated',
        '"**verbatim**",',
        '"**verbatim**":',
        '"**verbatim**"]',
        '"**verbatim**"}',
        'true, "**verbatim**',
        '"**verbatim**": {"key":',
        '"**verbatim**", [1,}',
        '"**verbatim**", 2,',
        '"**verbatim**", 2, [3,',
        '"**verbatim**", [1]',
        '"**verbatim**", "[link](https://example.test)",',
    ],
)
def test_truncated_json_fragments_keep_source(source: str) -> None:
    """Incomplete suffixes after a scalar retain every original character."""
    rendered = narrative.render(source, width=80)
    assert rendered.plain.strip() == source
    assert any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in rendered.spans
    )


@pytest.mark.parametrize(
    "label",
    [
        "1, 2",
        '"quoted"',
        "site",
        "NaN",
        "-Infinity",
        'unquoted, "foo"',
        'foo,bar,"quoted"',
        'foo-bar, "quoted"',
    ],
)
def test_json_shaped_markdown_links_are_inert(label: str) -> None:
    """An explicit Markdown link wins over an array-shaped fragment."""
    rendered = narrative.render(f"[{label}](https://example.test)", width=80)
    assert rendered.plain == f"{label} (https://example.test)"
    assert all(
        not isinstance(span.style, style.Style) or span.style.link is None
        for span in rendered.spans
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("true **proof**", "true proof"),
        ("NaN: **proof**", "NaN: proof"),
        ("1, **proof**", "1, proof"),
        ('"A quote": **proof**', '"A quote": proof'),
        ("[unquoted] **proof**", "[unquoted] proof"),
        ("[truthful **proof**]", "[truthful proof]"),
        ('"A quote" with **proof**', '"A quote" with proof'),
        (
            '"See docs": [check](https://example.test) **next**',
            '"See docs": check (https://example.test) next',
        ),
        (
            "1, [link](https://example.test) **pass**",
            "1, link (https://example.test) pass",
        ),
        ("1, 2, and 3 **passed**", "1, 2, and 3 passed"),
        (
            '"Suite A": 2 failures **investigated**',
            '"Suite A": 2 failures investigated',
        ),
        (
            '"Issue A", "Issue B" and **proof**',
            '"Issue A", "Issue B" and proof',
        ),
    ],
)
def test_ordinary_prose_keeps_markdown(source: str, expected: str) -> None:
    """Leave ordinary narrative starting with JSON-like tokens as Markdown."""
    rendered = narrative.render(source, width=80)
    assert rendered.plain == expected
    assert all(
        not isinstance(span.style, style.Style) or span.style.link is None
        for span in rendered.spans
    )


def test_explicit_yaml_and_markdown_heading_precedence() -> None:
    """Headings take precedence over bare YAML, unless a YAML marker is used."""
    source = "# Summary\n\nTests: **passed**\nBuild: success"
    formatted = narrative.render(source, width=40)
    assert "Summary" in formatted.plain
    assert "#" not in formatted.plain
    assert "**" not in formatted.plain
    assert "Tests: passed" in formatted.plain
    yaml = narrative.render(f"---\n{source}", width=40)
    assert "# Summary" in yaml.plain
    assert "Tests: **passed**" in yaml.plain
    assert any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in yaml.spans
    )


@pytest.mark.parametrize("marker", ["---", "%YAML 1.2\n---"])
@pytest.mark.parametrize(
    "body",
    [
        '[foo-bar, "**verbatim**"]',
        '{key: "**verbatim**"}',
        "|\n  **verbatim**\n...",
        ">-2 # scalar\n  **verbatim**",
    ],
)
def test_explicit_yaml_structured_source(marker: str, body: str) -> None:
    """Keep explicitly marked YAML collections and block scalars as source."""
    source = f"{marker}\n{body}"
    rendered = narrative.render(source, width=80)
    assert [
        line[1:].rstrip()
        for line in rendered.plain.splitlines()
        if line.strip()
    ] == source.splitlines()
    assert any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in rendered.spans
    )


@pytest.mark.parametrize(
    "source",
    [
        "%YAML 1.2\n---\n**verbatim**\n...",
        "%YAML 1.2\n---\n[**verbatim**](https://example.test)",
        "%YAML\n**verbatim**",
        "--- |2-\n  **verbatim**",
        '--- {key: "**verbatim**"}',
        '--- ["**verbatim**"]',
        '--- # document\nkey: "**verbatim**"\n...',
        '--- # document\nnotes: "[**verbatim**](https://example.test)"',
        "---\n**verbatim**\n...",
        "---\n[**verbatim**](https://example.test)\n...",
    ],
)
def test_explicit_yaml_document_markers(source: str) -> None:
    """Keep explicit directives and document markers intact."""
    rendered = narrative.render(source, width=80)
    assert [
        line[1:].rstrip()
        for line in rendered.plain.splitlines()
        if line.strip()
    ] == source.splitlines()
    assert any(
        isinstance(span.style, style.Style) and span.style.bgcolor
        for span in rendered.spans
    )


def test_standalone_markdown_rule() -> None:
    """A rule without a structured YAML body remains Markdown."""
    assert narrative.render("---", width=20).plain.strip() == "-" * 20
    source = "---\n[1, 2](https://example.test) **proof**"
    rendered = narrative.render(source, width=80)
    assert "1, 2 (https://example.test) proof" in rendered.plain
    rendered = narrative.render("---\nOrdinary **prose**.", width=80)
    assert "Ordinary prose." in rendered.plain


def test_available_tab_indentation_and_controls() -> None:
    """Expand available tabs without relaxing other terminal sanitization."""
    source = "```text\n\titem\n\t\tnext\x1b\u202e\n```"
    rendered = narrative.render(source, width=40)
    assert [line.rstrip() for line in rendered.plain.splitlines()] == [
        "",
        "     item",
        "         next��",
        "",
    ]
    for control in ("\t", "\x1b", "\u202e"):
        assert control not in rendered.plain
    fallback = narrative.render("\titem\x1b", width=7)
    assert fallback.plain == "    item�"


def test_narrative_untrusted_and_large_input() -> None:
    """Keep rendered links inert, controls absent and fallbacks readable."""
    value = (
        "**Title** and &#x1b;[2J and &#x202e;abc\n\n"
        "- [site](https://example.test)\n"
        "- ![image](https://example.test/image.png)\n\n"
        "<kbd>key</kbd> </kbd>\n\n"
        "```unknown-language\n  " + "a" * 200 + "\n```"
    )
    rendered = narrative.render(value, width=25)
    assert "Title" in rendered.plain
    assert "• site" in rendered.plain
    assert "• image" in rendered.plain
    assert "\x1b" not in rendered.plain
    assert "\u202e" not in rendered.plain
    assert "</kbd>" in rendered.plain
    assert rendered.plain.count("a") >= 200
    assert all(
        cells.cell_len(line) <= 25 for line in rendered.plain.splitlines()
    )
    assert all(
        not isinstance(span.style, style.Style)
        or (span.style.link is None and not span.style.meta)
        for span in rendered.spans
    )
    malformed = narrative.render("```json\n{broken\n```", width=25)
    assert "{broken" in malformed.plain
    fragment = narrative.render('{\n  "key": "**verbatim**"', width=25)
    assert '   "key": "**verbatim**"' in fragment.plain
    array_fragment = narrative.render('[1,"**verbatim**"', width=25)
    assert '[1,"**verbatim**"' in array_fragment.plain
    heading = narrative.render(
        "## Findings\n\nTests: passed\nBuild: success", width=32
    )
    assert heading.plain.startswith("Findings\n")
    assert "##" not in heading.plain
    large = "# Title\n" + "x" * narrative.MAX_FORMAT_INPUT + "\x1bEND"
    fallback = narrative.render(large, width=25)
    assert fallback.plain == large.replace("\x1b", "�")
    assert not fallback.spans

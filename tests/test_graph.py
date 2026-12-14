"""Verify static workflow diagrams and lossless Markdown updates."""

from pathlib import Path

import pytest

from workflow_kit import graph

_START = b"<!-- workflow-graph:start -->"
_END = b"<!-- workflow-graph:end -->"
_EMPTY = _START + b"\n" + _END


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """Create a workflow with two independent steps and a cross-stage join."""
    path = tmp_path / "workflow.yaml"
    path.write_text(
        """name: demo
version: 1
stages:
  p:
    steps:
      a: {}
      b: {}
  r:
    steps:
      c:
        requires: [b, a]
""",
        encoding="utf-8",
    )
    return path


def test_graph_declares_only_explicit_edges(source: Path) -> None:
    """Stable node IDs and edges follow declaration order."""
    expected = """flowchart TD
    classDef default fill:#ffffff,stroke:#64748b,stroke-width:1px,color:#172033
    linkStyle default interpolate linear stroke:#78879b,stroke-width:1.5px
    subgraph stage_70 ["p"]
        step_61["a"]
        step_62["b"]
    end
    style stage_70 fill:transparent,stroke:#94a3b8,stroke-width:1px
    subgraph stage_72 ["r"]
        step_63["c"]
    end
    style stage_72 fill:transparent,stroke:#94a3b8,stroke-width:1px
    step_62 --> step_63
    step_61 --> step_63"""
    assert graph.run_graph(source, None, False) == expected
    assert graph.run_graph(source, None, False) == expected


def test_actor_labels_and_shapes(source: Path) -> None:
    """Encode only declared responsibilities, keeping IDs and edges stable."""
    source.write_text(
        """name: demo
version: 1
stages:
  p:
    steps:
      approval: {}
      a: {actor: human}
      b: {actor: orchestrator, requires: [a]}
      c: {actor: agent, requires: [b]}
""",
        encoding="utf-8",
    )
    result = graph.run_graph(source, None, False)
    assert result is not None
    assert result == graph.run_graph(source, None, False)
    assert 'step_617070726f76616c["approval"]' in result
    assert 'step_61{"Human<br/>a"}:::human' in result
    assert 'step_62["Orchestrator<br/>b"]:::orchestrator' in result
    assert 'step_63["Agent<br/>c"]:::agent' in result
    assert "classDef human fill:#fef3c7" in result
    assert "classDef orchestrator fill:#dcfce7" in result
    assert "classDef agent fill:#dbeafe" in result
    assert result.count("-->") == 2
    assert "step_61 --> step_62" in result
    assert "step_62 --> step_63" in result


def test_graph_escapes_labels(source: Path) -> None:
    """Text cannot break out of its node, subgraph or Markdown fence."""
    source.write_text(
        """name: example
version: 1
stages:
  'Review"] --> x':
    steps:
      'Étude <b> # ``` %%': {}
      end: {}
      'x-y': {}
      'x y': {}
""",
        encoding="utf-8",
    )
    result = graph.run_graph(source, None, False)
    assert result is not None
    assert '["Review#34;#93; --#62; x"]' in result
    assert '["Étude #60;b#62; #35; #96;#96;#96; #37;#37;"]' in result
    assert "-->" not in result
    assert 'step_656e64["end"]' in result
    assert 'step_782d79["x-y"]' in result
    assert 'step_782079["x y"]' in result


def test_update_preserves_prose_and_permissions(source: Path) -> None:
    """Only the stale Mermaid block changes, retaining surrounding bytes."""
    output = source.with_suffix(".md")
    before = b"\xef\xbb\xbf# Text\n" + _START + b"\r\nCaption\r\n"
    after = b"\n" + _END + b"\r\n\xff"
    output.write_bytes(before + b"```mermaid\r\nold\r\n```\r\n" + after)
    output.chmod(0o640)
    result = graph.run_graph(source, None, False)
    assert result is not None
    block = f"```mermaid\n{result}\n```\n".replace("\n", "\r\n").encode()
    assert graph.run_graph(source, output, False) is None
    assert output.read_bytes() == before + block + after
    assert output.stat().st_mode & 0o777 == 0o640


def test_check_and_idempotent_update(source: Path) -> None:
    """A stale check and subsequent fresh operations never write."""
    output = source.with_suffix(".md")
    output.write_bytes(_EMPTY)
    with pytest.raises(ValueError, match="stale"):
        graph.run_graph(source, output, True)
    assert output.read_bytes() == _EMPTY
    graph.run_graph(source, output, False)
    current = output.read_bytes()
    metadata = output.stat()
    for check in (True, False):
        graph.run_graph(source, output, check)
        assert output.read_bytes() == current
        assert output.stat().st_ino == metadata.st_ino
        assert output.stat().st_mtime_ns == metadata.st_mtime_ns


@pytest.mark.parametrize(
    "original",
    [
        b"",
        _START,
        _END + b"\n" + _START,
        _START + b"\n" + _EMPTY,
        _EMPTY + b"\n" + _END,
        b"inline " + _EMPTY,
        _START + b"\nKeep this prose.\n" + _END,
        _START + b"\n```mermaid\nmissing fence\n" + _END,
        _START + b"\n```python\n```\n" + _END,
    ],
)
def test_refuse_ambiguous_document(source: Path, original: bytes) -> None:
    """Reject ambiguous sections before writing to the file."""
    output = source.with_suffix(".md")
    output.write_bytes(original)
    for check in (True, False):
        with pytest.raises(ValueError, match=output.name):
            graph.run_graph(source, output, check)
        assert output.read_bytes() == original


def test_refuse_invalid_paths(source: Path) -> None:
    """Missing documents, aliases and symlinks are unsafe destinations."""
    original = source.read_bytes()
    missing = source.with_suffix(".md")
    alias = source.with_suffix(".hardlink")
    alias.hardlink_to(source)
    link = source.with_suffix(".symlink")
    link.symlink_to(source)
    for path in (missing, source, alias, link):
        with pytest.raises(ValueError, match=path.name):
            graph.run_graph(source, path, False)
        assert source.read_bytes() == original
    assert not missing.exists()
    assert link.is_symlink()


def test_validation_precedes_update(source: Path) -> None:
    """Reject a workflow with a missing dependency before updating."""
    source.write_text(source.read_text().replace("[b, a]", "[unknown]"))
    output = source.with_suffix(".md")
    output.write_bytes(_EMPTY)
    with pytest.raises(ValueError, match="unknown"):
        graph.run_graph(source, output, False)
    assert output.read_bytes() == _EMPTY


def test_failed_replace(source: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed replacement leaves no partial files in the directory."""
    output = source.with_suffix(".md")
    output.write_bytes(_EMPTY)

    def fail(path: Path, destination: Path) -> None:
        raise OSError("replacement failed")

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(ValueError, match="replacement failed"):
        graph.run_graph(source, output, False)
    assert output.read_bytes() == _EMPTY
    assert set(output.parent.iterdir()) == {output, source}


@pytest.mark.parametrize(
    "body",
    [
        (
            b"Here is how to document a graph.\n~~~markdown\n"
            b"```mermaid\nflowchart LR\n    guide --> preserve\n```\n~~~"
        ),
        b"~~~text\n```mermaid\nKeep this example.\n```\n~~~",
        b"\n    ```mermaid\n\nKeep this paragraph.\n\n    ```\n",
        b"\n\t```mermaid\n\tindented\n\t```",
        b"<pre>\n```mermaid\nkeep\n```\n</pre>",
        b"- Example\n  ```mermaid\n  keep\n  ```",
        b"```mermaid\nold\n```\n~~~mermaid\nanother\n~~~",
    ],
)
def test_reject_literal_or_duplicate_diagrams(
    source: Path, body: bytes
) -> None:
    """Only one actual top-level Mermaid block can be updated."""
    output = source.with_suffix(".md")
    original = b"\n".join((_START, body, _END))
    output.write_bytes(original)
    for check in (False, True):
        with pytest.raises(ValueError, match=output.name):
            graph.run_graph(source, output, check)
        assert output.read_bytes() == original


@pytest.mark.parametrize(
    "wrapper",
    [
        b"~~~text\n%s\n~~~",
        b"````md\n%s\n````",
        b"<pre>\n%s\n</pre>",
    ],
)
def test_reject_nested_markers(source: Path, wrapper: bytes) -> None:
    """Markers in code samples never identify a live diagram."""
    output = source.with_suffix(".md")
    original = wrapper % _EMPTY
    output.write_bytes(original)
    for check in (False, True):
        with pytest.raises(ValueError, match="markers"):
            graph.run_graph(source, output, check)
        assert output.read_bytes() == original


def test_reject_fresh_literal_graph(source: Path) -> None:
    """Exact generated bytes in literal text must fail a freshness check."""
    output = source.with_suffix(".md")
    result = graph.run_graph(source, None, False)
    assert result is not None
    block = f"~~~markdown\n```mermaid\n{result}\n```\n~~~".encode()
    original = b"\n".join((_START, block, _END))
    output.write_bytes(original)
    with pytest.raises(ValueError, match=output.name):
        graph.run_graph(source, output, True)
    assert output.read_bytes() == original


def test_insertion_preserves_blank_lines(source: Path) -> None:
    """Inserting a new block preserves existing whitespace exactly."""
    output = source.with_suffix(".md")
    before = _START + b"\n  \n\t\n"
    output.write_bytes(before + _END)
    result = graph.run_graph(source, None, False)
    assert result is not None
    block = f"```mermaid\n{result}\n```\n".encode()
    graph.run_graph(source, output, False)
    assert output.read_bytes() == before + block + _END
    graph.run_graph(source, output, True)

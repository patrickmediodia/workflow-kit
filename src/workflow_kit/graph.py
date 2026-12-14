"""Render a validated workflow to Mermaid and refresh marked Markdown."""

import itertools
from pathlib import Path
import stat
import tempfile

from markdown_it import MarkdownIt

from workflow_kit import validation

_START = "<!-- workflow-graph:start -->"
_END = "<!-- workflow-graph:end -->"
_ACTOR_COLORS = {
    validation.Actor.HUMAN: ("#fef3c7", "#a16207"),
    validation.Actor.AGENT: ("#dbeafe", "#2563eb"),
    validation.Actor.ORCHESTRATOR: ("#dcfce7", "#15803d"),
}


def _label(value: str) -> str:
    """Keep workflow text inside a quoted label using Mermaid entities."""
    return "".join(
        char if char.isalnum() or char in " ._-" else f"#{ord(char)};"
        for char in value
    )


def _node(step: validation.Step) -> str:
    """Show an explicit actor even when the diagram is read without color."""
    node_id = f"step_{step.id.encode().hex()}"
    label = _label(step.id)
    if step.actor is None:
        return f'{node_id}["{label}"]'
    text = f'"{step.actor.capitalize()}<br/>{label}"'
    shape = (
        "{" + text + "}"
        if step.actor is validation.Actor.HUMAN
        else f"[{text}]"
    )
    return f"{node_id}{shape}:::{step.actor}"


def _render(workflow: validation.Workflow) -> str:
    """Keep IDs independent of declaration order and display labels."""
    lines = [
        "flowchart TD",
        (
            "    classDef default fill:#ffffff,stroke:#64748b,"
            "stroke-width:1px,color:#172033"
        ),
        (
            "    linkStyle default interpolate linear stroke:#78879b,"
            "stroke-width:1.5px"
        ),
    ]
    actors = {step.actor for step in workflow.steps}
    for actor, (fill, stroke) in _ACTOR_COLORS.items():
        if actor in actors:
            lines.append(
                f"    classDef {actor} fill:{fill},stroke:{stroke},"
                "stroke-width:1px,color:#172033"
            )
    for stage, steps in itertools.groupby(
        workflow.steps, key=lambda step: step.stage
    ):
        stage_id = f"stage_{stage.encode().hex()}"
        lines.append(f'    subgraph {stage_id} ["{_label(stage)}"]')
        for step in steps:
            lines.append(f"        {_node(step)}")
        lines.append("    end")
        lines.append(
            f"    style {stage_id} fill:transparent,"
            "stroke:#94a3b8,stroke-width:1px"
        )
    for step in workflow.steps:
        for prerequisite in step.requires:
            lines.append(
                f"    step_{prerequisite.encode().hex()} --> "
                f"step_{step.id.encode().hex()}"
            )
    return "\n".join(lines)


def _updated_document(content: bytes, diagram: str) -> bytes:
    """Locate one generated section, preserving bytes outside its fence."""
    # Parse the whole document for context, but splice original bytes so that
    # newline normalization and decoding never change surrounding prose.
    lines = content.splitlines(keepends=True)
    text = content.decode("utf-8-sig", errors="replace")
    tokens = MarkdownIt().disable("inline").parse(text)
    markers = [
        (token.map[0], token.content.strip())
        for token in tokens
        if token.level == 0
        and token.type == "html_block"
        and token.map
        and token.content.strip() in (_START, _END)
    ]
    if [marker for _, marker in markers] != [_START, _END]:
        raise ValueError(
            "expected one ordered pair of top-level workflow-graph markers"
        )

    start, end = markers[0][0], markers[1][0]
    first = last = end
    if any(line.strip() for line in lines[start + 1 : end]):
        fences = [
            token.map
            for token in tokens
            if token.level == 0
            and token.type == "fence"
            and token.info.strip() == "mermaid"
            and token.map
            and start < token.map[0] < token.map[1] <= end
        ]
        if len(fences) != 1:
            raise ValueError(
                "expected one top-level fenced Mermaid block between markers"
            )
        first, last = fences[0]

    newline = b"\r\n" if lines[start].endswith(b"\r\n") else b"\n"
    block = f"```mermaid\n{diagram}\n```\n".encode().replace(b"\n", newline)
    return b"".join([*lines[:first], block, *lines[last:]])


def _replace(output: Path, content: bytes, mode: int) -> None:
    """Write beside the destination so a failed write leaves it intact."""
    path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output.parent, delete=False
        ) as temporary:
            path = Path(temporary.name)
            temporary.write(content)
        path.chmod(mode & 0o777)
        path.replace(output)
        path = None
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def run_graph(source: Path, output: Path | None, check: bool) -> str | None:
    """Generate the static graph or refresh a Markdown document.

    Args:
        source: Path to the workflow definition.
        output: Existing Markdown file, or None to return the diagram.
        check: Only compare the existing diagram to the generated one.

    Returns:
        Mermaid source without a trailing newline, or None for file operations.

    Raises:
        ValueError: If inputs are invalid, an update fails or a check is stale.
    """
    diagram = _render(validation.load_workflow(source))
    if output is None:
        if check:
            raise ValueError("--check requires --output")
        return diagram

    try:
        mode = output.lstat().st_mode
        if not stat.S_ISREG(mode) or output.samefile(source):
            raise ValueError("expected a separate regular Markdown file")
        content = output.read_bytes()
        updated = _updated_document(content, diagram)
        if content != updated:
            if check:
                raise ValueError("workflow graph is stale")
            _replace(output, updated, mode)
    except (ValueError, OSError) as error:
        raise ValueError(f"{output}: {error}") from error
    return None

"""Render a validated workflow to Mermaid and refresh marked Markdown."""

import itertools
from pathlib import Path
import stat
import tempfile

from workflow_kit import validation

_START = b"<!-- workflow-graph:start -->"
_END = b"<!-- workflow-graph:end -->"


def _label(value: str) -> str:
    """Keep workflow text inside a quoted label using Mermaid entities."""
    return "".join(
        char if char.isalnum() or char in " ._-" else f"#{ord(char)};"
        for char in value
    )


def _render(workflow: validation.Workflow) -> str:
    """Keep IDs independent of declaration order and display labels."""
    lines = ["flowchart TD"]
    for stage, steps in itertools.groupby(
        workflow.steps, key=lambda step: step.stage
    ):
        lines.append(
            f'    subgraph stage_{stage.encode().hex()} ["{_label(stage)}"]'
        )
        for step in steps:
            lines.append(
                f'        step_{step.id.encode().hex()}["{_label(step.id)}"]'
            )
        lines.append("    end")
    for step in workflow.steps:
        for prerequisite in step.requires:
            lines.append(
                f"    step_{prerequisite.encode().hex()} --> "
                f"step_{step.id.encode().hex()}"
            )
    return "\n".join(lines)


def _updated_document(content: bytes, diagram: str) -> bytes:
    """Locate one generated section, preserving bytes outside its fence."""
    lines = content.splitlines(keepends=True)
    markers = [
        (index, line.strip())
        for index, line in enumerate(lines)
        if line.strip() in (_START, _END)
    ]
    if [marker for _, marker in markers] != [_START, _END]:
        raise ValueError("expected one ordered pair of workflow-graph markers")

    start, end = markers[0][0], markers[1][0]
    newline = b"\r\n" if lines[start].endswith(b"\r\n") else b"\n"
    first, last = start + 1, end
    if any(line.strip() for line in lines[first:last]):
        fences = [
            index
            for index in range(first, last)
            if lines[index].strip().startswith(b"```")
        ]
        if [lines[i].strip() for i in fences] != [b"```mermaid", b"```"]:
            raise ValueError(
                "expected one fenced Mermaid block between markers"
            )
        first, last = fences[0], fences[1] + 1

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

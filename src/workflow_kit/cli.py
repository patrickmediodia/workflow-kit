"""Command-line interface for Workflow Kit."""

from importlib import metadata
import json
from pathlib import Path
from typing import Annotated
from typing import Never

import typer

from workflow_kit import files
from workflow_kit import graph
from workflow_kit import readiness
from workflow_kit import ticket_validation
from workflow_kit import validation

app = typer.Typer(add_completion=False, rich_markup_mode=None)

_WorkflowPath = Annotated[
    Path, typer.Option("--workflow", metavar="FILE", help="YAML definition.")
]
_JsonOutput = Annotated[bool, typer.Option("--json", help="Emit JSON.")]


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", help="Show the installed version and exit."),
    ] = False,
) -> None:
    """Coordinate work between people and coding agents with Workflow Kit."""
    if version:
        typer.echo(f"workflow {metadata.version('workflow-kit')}")
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


def _fail(error: Exception) -> Never:
    typer.echo(f"Error: {error}", err=True)
    raise typer.Exit(code=1) from error


def _inspect(
    ticket: Path, workflow: Path, *, ready_only: bool, as_json: bool
) -> None:
    try:
        definition = validation.load_workflow(workflow)
        current = validation.load_ticket(ticket, definition)
    except validation.ValidationError as error:
        _fail(error)

    steps = readiness.evaluate(definition, current)
    complete = all(item["state"] == "completed" for item in steps)
    if ready_only:
        steps = [item for item in steps if item["state"] == "ready"]

    if as_json:
        report: dict[str, object] = {"ticket": current.id, "complete": complete}
        if ready_only:
            report["ready"] = [
                {"stage": item["stage"], "step": item["step"]} for item in steps
            ]
        else:
            report["steps"] = steps
        typer.echo(json.dumps(report, indent=2))
        return

    typer.echo(f"Ticket {current.id}" + (" complete" if complete else ""))
    for item in steps:
        line = f"{item['stage']} / {item['step']}  {item['state']}"
        if item["unmet"]:
            line += f" (requires {', '.join(item['unmet'])})"
        typer.echo(line)


@app.command()
def status(
    ticket: Path, workflow: _WorkflowPath, as_json: _JsonOutput = False
) -> None:
    """Show every step's state and any unmet prerequisites."""
    _inspect(ticket, workflow, ready_only=False, as_json=as_json)


@app.command("next")
def next_steps(
    ticket: Path, workflow: _WorkflowPath, as_json: _JsonOutput = False
) -> None:
    """Show all ready steps in declaration order."""
    _inspect(ticket, workflow, ready_only=True, as_json=as_json)


@app.command("graph")
def workflow_graph(
    file: Path,
    output: Annotated[
        Path | None, typer.Option(metavar="DOC", help="Update marked Markdown.")
    ] = None,
    check: Annotated[
        bool, typer.Option("--check", help="Check --output without writing.")
    ] = False,
) -> None:
    """Render the YAML workflow definition as a Mermaid graph."""
    if check and output is None:
        raise typer.BadParameter("--check requires --output DOC")
    try:
        diagram = graph.run_graph(file, output, check)
    except (ValueError, OSError) as error:
        _fail(error)
    if diagram is not None:
        typer.echo(diagram)


@app.command()
def validate(ticket_dir: Path) -> None:
    """Validate one v1 structured ticket directory offline."""
    diagnostics = ticket_validation.validate_ticket(ticket_dir)
    if diagnostics:
        for diagnostic in diagnostics:
            typer.echo(str(diagnostic), err=True)
        raise typer.Exit(code=1)


@app.command()
def find(issue: Annotated[str, typer.Argument(metavar="ISSUE")]) -> None:
    """Find a numbered ticket directory from the repository root."""
    from workflow_kit_software_development import ticket_find

    try:
        number = ticket_find.issue_number(issue)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="ISSUE") from error
    try:
        directory = ticket_find.find_ticket(
            number=number,
            root=Path.cwd(),
            directories=files.real_directories,
            read_metadata=files.read_optional_regular_file,
        )
    except (OSError, ValueError) as error:
        _fail(error)
    typer.echo(directory.as_posix())

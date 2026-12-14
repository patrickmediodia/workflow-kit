"""Command-line interface for Workflow Kit."""

from importlib import metadata
from typing import Annotated

import typer

app = typer.Typer(add_completion=False, rich_markup_mode=None)


@app.command()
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
    else:
        typer.echo(ctx.get_help())

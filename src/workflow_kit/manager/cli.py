"""Manage a project's versioned Workflow Kit installation."""

import argparse
from collections.abc import Sequence
import importlib.metadata
import sys

from workflow_kit.manager import releases


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Workflow Kit manager command line.

    Returns:
        Zero on success or one for a release operation error.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {importlib.metadata.version('workflow-kit')}",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("versions", help="List published stable versions.")
    parser.parse_args(argv)
    try:
        available = releases.list_releases()
    except releases.ReleaseError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    for release in available:
        print(release.version)
    if not available:
        print("No published stable releases.")
    return 0

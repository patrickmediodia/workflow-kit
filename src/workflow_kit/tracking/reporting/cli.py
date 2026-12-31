"""Command line of the state writer and the recording commands."""

import argparse
from collections.abc import Sequence
import json
import pathlib
import signal
import sys
import threading

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import commands as named_commands
from workflow_kit.tracking.reporting import step_commands
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Record workflow runs through their single writer."
    )
    parser.add_argument(
        "--root", type=pathlib.Path, default=storage.default_root()
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="Run the exclusive publishing writer")
    named_commands.add_commands(commands)
    step_commands.add_commands(commands)
    return parser


def _serve(store: storage.StateStore) -> None:
    stop = threading.Event()

    def request_stop(signum: int, frame: object) -> None:
        del signum, frame
        stop.set()

    previous = {
        sig: signal.signal(sig, request_stop)
        for sig in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        writer.serve(
            store,
            stop=stop,
            ready=lambda: print(json.dumps({"ready": True}), flush=True),
        )
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def main(argv: Sequence[str] | None = None) -> int:
    """Process a publishing command, returning nonzero if it fails.

    Returns:
        Zero on success or one for an I/O or record error.
    """
    args = _parser().parse_args(argv)
    try:
        store = storage.StateStore(args.root)
        if args.command == "serve":
            _serve(store)
        elif (status := step_commands.run(store, args)) is not None:
            return status
        else:
            return named_commands.run(store, args)
    except (OSError, models.InvalidRecordError) as error:
        print(records.safe_text(str(error)), file=sys.stderr)
        return 1
    return 0

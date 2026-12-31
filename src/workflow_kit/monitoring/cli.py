"""Command-line entry point for the live monitor and the progress export."""

import argparse
from collections.abc import Sequence
import dataclasses
import datetime
import json
import pathlib
import signal
import threading
import types

from workflow_kit.monitoring import backend
from workflow_kit.monitoring import export
from workflow_kit.monitoring import export_folder
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


def main(argv: Sequence[str] | None = None) -> None:
    """Run the configured view of persisted workflow state, or export it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=pathlib.Path, default=storage.default_root()
    )
    parser.add_argument("--headless", action="store_true", help="Stream JSON")
    parser.add_argument("--once", action="store_true", help="Read a snapshot")
    parser.add_argument(
        "--export",
        type=pathlib.Path,
        metavar="FOLDER",
        help="Write the progress of the named runs to FOLDER",
    )
    parser.add_argument(
        "--run",
        action="append",
        default=[],
        metavar="NAME",
        help="A run to export; repeat for more runs",
    )
    args = parser.parse_args(argv)
    if args.export is not None or args.run:
        _export(parser, args)
        return
    reconcile = threading.Event()

    def request_reconcile(_signum: int, _frame: types.FrameType | None) -> None:
        reconcile.set()

    if hasattr(signal, "SIGUSR1"):
        signal.signal(signal.SIGUSR1, request_reconcile)
    if args.once:
        delta = backend.Monitor(args.root).scan(force=True)
        print(json.dumps(dataclasses.asdict(delta.snapshot), ensure_ascii=True))
    elif args.headless:
        _headless(args.root, reconcile=reconcile)
    else:
        # Headless usage needs neither Textual nor its rendering dependencies.
        from workflow_kit.monitoring.tui import app

        app.MonitorApp(args.root, reconcile=reconcile).run()


def _export(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.export is None:
        parser.error("--run needs --export FOLDER.")
    if args.once or args.headless:
        parser.error("Use --export without --once or --headless.")
    try:
        files = export.export(
            args.root,
            args.run,
            args.export,
            saved_at=datetime.datetime.now(datetime.UTC),
        )
    except export_folder.RefusedError as error:
        parser.exit(1, f"{error}\n")
    except (OSError, models.InvalidRecordError) as error:
        parser.exit(1, f"{records.safe_text(str(error))}\n")
    for path in files:
        print(path)


def _headless(root: pathlib.Path, *, reconcile: threading.Event) -> None:
    stop = threading.Event()
    initial = True
    try:
        for delta in backend.Monitor(root).updates(
            stop=stop, reconcile=reconcile
        ):
            if initial or delta.changed:
                print(
                    json.dumps(
                        dataclasses.asdict(delta.snapshot), ensure_ascii=True
                    ),
                    flush=True,
                )
                initial = False
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":
    main()

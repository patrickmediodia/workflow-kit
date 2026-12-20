"""Command-line entry point for the live terminal or headless monitor."""

import argparse
import dataclasses
import json
import pathlib
import signal
import threading
import types

from workflow_monitor import monitor
from workflow_monitor import storage


def main() -> None:
    """Run the configured view of persisted workflow state."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=pathlib.Path, default=storage.default_root()
    )
    parser.add_argument("--headless", action="store_true", help="Stream JSON")
    parser.add_argument("--once", action="store_true", help="Read a snapshot")
    args = parser.parse_args()
    reconcile = threading.Event()

    def request_reconcile(_signum: int, _frame: types.FrameType | None) -> None:
        reconcile.set()

    if hasattr(signal, "SIGUSR1"):
        signal.signal(signal.SIGUSR1, request_reconcile)
    if args.once:
        delta = monitor.Monitor(args.root).scan(force=True)
        print(json.dumps(dataclasses.asdict(delta.snapshot), ensure_ascii=True))
    elif args.headless:
        _headless(args.root, reconcile=reconcile)
    else:
        # Headless usage needs neither Textual nor its rendering dependencies.
        from workflow_monitor import ui

        ui.MonitorApp(args.root, reconcile=reconcile).run()


def _headless(root: pathlib.Path, *, reconcile: threading.Event) -> None:
    stop = threading.Event()
    initial = True
    try:
        for delta in monitor.Monitor(root).updates(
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

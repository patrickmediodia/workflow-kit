"""Run the real monitor with a controlled loss of native notifications."""

import argparse
from collections.abc import Callable, Generator
import pathlib
import signal
import threading
import time
import types

import watchfiles

from workflow_kit.monitoring import cli

RECOVERY_REQUEST = "recovery-request"
RECOVERY_READY = "recovery-ready"


def _gated_watch[**P](
    watch: Callable[P, Generator[set[tuple[watchfiles.Change, str]]]],
    *,
    control: pathlib.Path,
    reconcile: threading.Event,
) -> Callable[P, Generator[set[tuple[watchfiles.Change, str]]]]:
    def wrapped(
        *args: P.args, **kwargs: P.kwargs
    ) -> Generator[set[tuple[watchfiles.Change, str]]]:
        ready = control / RECOVERY_READY
        for changes in watch(*args, **kwargs):
            if (control / RECOVERY_REQUEST).exists() and not ready.exists():
                # Acknowledge that event delivery is suspended before the
                # writer publishes missed updates. The normal periodic scan
                # also runs outside this generator and cannot race recovery.
                ready.touch()
                while not reconcile.is_set():
                    time.sleep(0.001)
                # Deliver no file changes: the actual monitor must process
                # SIGUSR1 through its explicit full reconciliation branch.
                yield set()
            else:
                yield changes

    return wrapped


def main() -> None:
    """Run the same headless service or UI as the installed CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, required=True)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    reconcile = threading.Event()

    def request_reconcile(_signum: int, _frame: types.FrameType | None) -> None:
        reconcile.set()

    signal.signal(signal.SIGUSR1, request_reconcile)
    watchfiles.watch = _gated_watch(
        watchfiles.watch, control=args.root.parent, reconcile=reconcile
    )
    if args.headless:
        cli._headless(args.root, reconcile=reconcile)
    else:
        from workflow_kit.monitoring.tui import app

        app.MonitorApp(args.root, reconcile=reconcile).run()


if __name__ == "__main__":
    main()

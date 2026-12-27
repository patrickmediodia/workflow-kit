"""Support for tests using the shared monitor writer."""

from collections.abc import Iterator
import concurrent.futures
import contextlib
import threading

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def saved_manifest(
    store: storage.StateStore, run_id: str
) -> models.Manifest | None:
    """Return a run's saved task list, or None if the run cannot be read."""
    run = store.read_run(run_id)
    return run.manifest if run else None


def saved_report(
    store: storage.StateStore, run_id: str, assignment_id: str
) -> models.Report | None:
    """Return an attempt's saved report, or None if there is none to read."""
    run = store.read_run(run_id)
    reports = run.reports if run else ()
    return next(
        (item for item in reports if item.assignment_id == assignment_id),
        None,
    )


@contextlib.contextmanager
def server(store: storage.StateStore) -> Iterator[threading.Event]:
    """Serve one store until the test exits, then drain and stop."""
    ready, stop = threading.Event(), threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        result = executor.submit(
            writer.serve, store, stop=stop, ready=ready.set
        )
        try:
            assert ready.wait(5)
            yield stop
        finally:
            stop.set()
            result.result(timeout=10)

"""Support for tests using the shared monitor writer."""

from collections.abc import Iterator
import concurrent.futures
import contextlib
import threading

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import writer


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

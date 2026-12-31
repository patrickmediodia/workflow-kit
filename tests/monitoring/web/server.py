"""Serve a folder under a policy that allows only its own files."""

from collections.abc import Iterator
import contextlib
import functools
import http.server
import pathlib
import threading

POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'"
)


class _Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Content-Security-Policy", POLICY)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        del format, args


@contextlib.contextmanager
def served(
    folder: pathlib.Path,
    handler: type[http.server.SimpleHTTPRequestHandler] = _Handler,
) -> Iterator[str]:
    """Serve a folder on this computer until the block ends.

    Yields:
        The address of the folder, ending in a slash.
    """
    bound = functools.partial(handler, directory=str(folder))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), bound) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()

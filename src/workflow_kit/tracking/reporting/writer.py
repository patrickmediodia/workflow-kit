"""Private local single-writer service and bounded publishing client."""

from collections.abc import Callable, Iterator
import concurrent.futures
import dataclasses
import json
import os
import queue
import socket
import stat
import struct
import threading
import time
from typing import cast

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_SOCKET_NAME = ".writer.sock"
_MAX_FRAME_BYTES = models.MAX_MANIFEST_BYTES + 1024
_DEADLINE_SECONDS = 30.0
_POLL_SECONDS = 0.1
_BATCH_SECONDS = 0.01
_MAX_CLIENTS = 64
_FRAME_HEADER = struct.Struct("!I")
_AGGREGATE_SIZE_REJECTION = "aggregate-size"
_MANIFEST_REJECTION = "manifest-precommit"


type Update = models.Manifest | models.Report
type Outcome = Update | Exception


@dataclasses.dataclass(frozen=True)
class _Request:
    update: Update
    receipt: concurrent.futures.Future[Outcome] = dataclasses.field(
        default_factory=concurrent.futures.Future
    )


def _socket_path(root_fd: int) -> str:
    # The pinned directory also avoids Unix socket pathname length limits.
    return f"/proc/self/fd/{root_fd}/{_SOCKET_NAME}"


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise models.InvalidRecordError("Duplicate JSON field")
        result[key] = value
    return result


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Writer request deadline exceeded")
    return remaining


def _receive_exact(
    connection: socket.socket, size: int, deadline: float
) -> bytes:
    data = bytearray()
    while len(data) < size:
        connection.settimeout(_remaining(deadline))
        part = connection.recv(size - len(data))
        if not part:
            raise ConnectionError("Incomplete writer frame")
        data.extend(part)
    return bytes(data)


def _receive(connection: socket.socket, deadline: float) -> dict[str, object]:
    length = int(
        _FRAME_HEADER.unpack(
            _receive_exact(connection, _FRAME_HEADER.size, deadline)
        )[0]
    )
    if not 0 < length <= _MAX_FRAME_BYTES:
        raise models.InvalidRecordError("Writer frame exceeds bounds")
    raw = _receive_exact(connection, length, deadline)
    try:
        payload = json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError) as error:
        raise models.InvalidRecordError("Malformed writer frame") from error
    if not isinstance(payload, dict):
        raise models.InvalidRecordError("Expected a writer object")
    return cast(dict[str, object], payload)


def _send(
    connection: socket.socket, payload: dict[str, object], deadline: float
) -> None:
    raw = json.dumps(payload, ensure_ascii=True).encode("ascii")
    if not 0 < len(raw) <= _MAX_FRAME_BYTES:
        raise models.InvalidRecordError("Writer frame exceeds bounds")
    connection.settimeout(_remaining(deadline))
    connection.sendall(_FRAME_HEADER.pack(len(raw)) + raw)


def _data(update: Update) -> dict[str, object]:
    if isinstance(update, models.Manifest):
        return records.manifest_data(update)
    return records.report_data(update)


def _parse_request(payload: dict[str, object]) -> Update:
    if set(payload) != {"command", "record"}:
        raise models.InvalidRecordError("Invalid writer request")
    if payload["command"] == "manifest":
        return records.parse_manifest(payload["record"])
    if payload["command"] == "publish":
        return records.parse_report(payload["record"])
    raise models.InvalidRecordError("Unknown writer command")


def publish(store: storage.StateStore, update: Update) -> dict[str, object]:
    """Send an update to the exclusive writer and return its durable receipt.

    A failed connection or missing acknowledgment is an uncertain save. The
    caller may reconcile against current state or retry the exact request.

    Returns:
        A dictionary containing the confirmed manifest or report.

    Raises:
        AggregateSizeRejectedError: The writer rejected the report before
            publication because it would exceed run capacity.
        ManifestRejectedError: The writer refused the manifest before
            publication for capacity or assignment ID reasons.
        InvalidRecordError: The writer reports another error or its receipt is
            malformed or mismatched.
        PermissionError: The socket is missing required privacy or ownership
            protections, the path is not a socket or access is denied.
        OSError: The writer connection or message exchange failed.
    """
    command = "manifest" if isinstance(update, models.Manifest) else "publish"
    deadline = time.monotonic() + _DEADLINE_SECONDS
    with (
        store.open_root() as root_fd,
        socket.socket(socket.AF_UNIX) as connection,
    ):
        info = os.stat(_SOCKET_NAME, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISSOCK(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise PermissionError("Expected a private writer socket")
        connection.settimeout(_remaining(deadline))
        connection.connect(_socket_path(root_fd))
        _send(
            connection, {"command": command, "record": _data(update)}, deadline
        )
        response = _receive(connection, deadline)
    if (
        set(response) == {"error", "rejected"}
        and response["rejected"] == _AGGREGATE_SIZE_REJECTION
        and isinstance(response["error"], str)
        and isinstance(update, models.Report)
    ):
        raise storage.AggregateSizeRejectedError(response["error"])
    if (
        set(response) == {"error", "rejected"}
        and response["rejected"] == _MANIFEST_REJECTION
        and isinstance(response["error"], str)
        and isinstance(update, models.Manifest)
    ):
        raise models.ManifestRejectedError(response["error"])
    if set(response) == {"error"} and isinstance(response["error"], str):
        raise models.InvalidRecordError(response["error"])
    if set(response) != {"record"}:
        raise models.InvalidRecordError("Invalid writer confirmation")
    if isinstance(update, models.Manifest):
        saved: Update = records.parse_manifest(response["record"])
    else:
        saved = records.parse_report(response["record"])
    if saved != update:
        raise models.InvalidRecordError(
            "Writer confirmation does not match request"
        )
    return _data(saved)


def _handle(
    connection: socket.socket,
    pending: queue.Queue[_Request],
    slots: threading.BoundedSemaphore,
) -> None:
    with connection:
        deadline = time.monotonic() + _DEADLINE_SECONDS
        try:
            request = _Request(_parse_request(_receive(connection, deadline)))
            pending.put(request, timeout=_remaining(deadline))
            outcome = request.receipt.result(timeout=_remaining(deadline))
            if isinstance(outcome, storage.AggregateSizeRejectedError):
                response: dict[str, object] = {
                    "error": records.safe_text(str(outcome)),
                    "rejected": _AGGREGATE_SIZE_REJECTION,
                }
            elif isinstance(outcome, models.ManifestRejectedError):
                response = {
                    "error": records.safe_text(str(outcome)),
                    "rejected": _MANIFEST_REJECTION,
                }
            elif isinstance(outcome, Exception):
                raise models.InvalidRecordError(str(outcome))
            else:
                response = {"record": _data(outcome)}
        except (OSError, models.InvalidRecordError, queue.Full) as error:
            response = {"error": records.safe_text(str(error))}
        try:
            _send(connection, response, deadline)
        except OSError, models.InvalidRecordError:
            # Once queued, a disconnection does not cancel publication.
            pass
        finally:
            slots.release()


def _groups(requests: list[_Request]) -> Iterator[list[_Request]]:
    group: list[_Request] = []
    seen: set[tuple[str, str]] = set()
    for request in requests:
        update = request.update
        if isinstance(update, models.Manifest):
            if group:
                yield group
            yield [request]
            group = []
            seen.clear()
            continue
        key = (update.run_id, update.assignment_id)
        if key in seen:
            yield group
            group = []
            seen.clear()
        group.append(request)
        seen.add(key)
    if group:
        yield group


def _consume(
    owner: storage.StateWriter, pending: queue.Queue[_Request]
) -> None:
    while True:
        try:
            first = pending.get()
        except queue.ShutDown:
            return
        requests = [first]
        deadline = time.monotonic() + _BATCH_SECONDS
        while len(requests) < storage.MAX_BATCH_SIZE:
            try:
                requests.append(
                    pending.get(timeout=max(0, deadline - time.monotonic()))
                )
            except queue.Empty, queue.ShutDown:
                break
        for group in _groups(requests):
            outcomes = owner.commit_batch([request.update for request in group])
            for request, outcome in zip(group, outcomes, strict=True):
                request.receipt.set_result(outcome)
                pending.task_done()


def _accept(
    listener: socket.socket,
    pending: queue.Queue[_Request],
    stop: threading.Event,
) -> None:
    slots = threading.BoundedSemaphore(_MAX_CLIENTS)
    threads: list[threading.Thread] = []
    listener.settimeout(_POLL_SECONDS)
    try:
        while not stop.is_set():
            if not slots.acquire(timeout=_POLL_SECONDS):
                continue
            if stop.is_set():
                slots.release()
                break
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                slots.release()
                continue
            threads = [thread for thread in threads if thread.is_alive()]
            thread = threading.Thread(
                target=_handle, args=(connection, pending, slots)
            )
            thread.start()
            threads.append(thread)
    finally:
        listener.close()
        for thread in threads:
            thread.join()


def _remove_socket(root_fd: int) -> None:
    try:
        info = os.stat(_SOCKET_NAME, dir_fd=root_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise PermissionError("Unexpected writer socket path")
    os.unlink(_SOCKET_NAME, dir_fd=root_fd)


def serve(
    store: storage.StateStore,
    *,
    stop: threading.Event,
    ready: Callable[[], None],
) -> None:
    """Acquire ownership, serve requests and drain before releasing the lock."""
    with store.writer() as owner, socket.socket(socket.AF_UNIX) as listener:
        root_fd = owner.root_fd
        _remove_socket(root_fd)
        listener.bind(_socket_path(root_fd))
        try:
            os.chmod(_SOCKET_NAME, 0o600, dir_fd=root_fd)
            listener.listen(_MAX_CLIENTS)
            pending: queue.Queue[_Request] = queue.Queue(storage.MAX_BATCH_SIZE)
            consumer = threading.Thread(target=_consume, args=(owner, pending))
            consumer.start()
            try:
                ready()
                _accept(listener, pending, stop)
            finally:
                pending.shutdown()
                consumer.join()
        finally:
            _remove_socket(root_fd)

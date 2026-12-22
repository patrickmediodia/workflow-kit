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

from workflow_monitor import state
from workflow_monitor import storage

_SOCKET_NAME = ".writer.sock"
_MAX_FRAME_BYTES = state.MAX_MANIFEST_BYTES + 1024
_DEADLINE_SECONDS = 30.0
_POLL_SECONDS = 0.1
_BATCH_SECONDS = 0.01
_MAX_CLIENTS = 64
_FRAME_HEADER = struct.Struct("!I")
_AGGREGATE_SIZE_REJECTION = "aggregate-size"
_MANIFEST_REJECTION = "manifest-precommit"


type Update = state.Manifest | state.Report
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
            raise state.InvalidRecordError("Duplicate JSON field")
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
        raise state.InvalidRecordError("Writer frame exceeds bounds")
    raw = _receive_exact(connection, length, deadline)
    try:
        payload = json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError) as error:
        raise state.InvalidRecordError("Malformed writer frame") from error
    if not isinstance(payload, dict):
        raise state.InvalidRecordError("Expected a writer object")
    return cast(dict[str, object], payload)


def _send(
    connection: socket.socket, payload: dict[str, object], deadline: float
) -> None:
    raw = json.dumps(payload, ensure_ascii=True).encode("ascii")
    if not 0 < len(raw) <= _MAX_FRAME_BYTES:
        raise state.InvalidRecordError("Writer frame exceeds bounds")
    connection.settimeout(_remaining(deadline))
    connection.sendall(_FRAME_HEADER.pack(len(raw)) + raw)


def _data(update: Update) -> dict[str, object]:
    if isinstance(update, state.Manifest):
        return state.manifest_data(update)
    return state.report_data(update)


def _parse_request(payload: dict[str, object]) -> Update:
    if set(payload) != {"command", "record"}:
        raise state.InvalidRecordError("Invalid writer request")
    if payload["command"] == "manifest":
        return state.parse_manifest(payload["record"])
    if payload["command"] == "publish":
        return state.parse_report(payload["record"])
    raise state.InvalidRecordError("Unknown writer command")


def publish(store: storage.StateStore, update: Update) -> dict[str, object]:
    """Send an update to the exclusive writer and return its durable receipt.

    A failed connection or missing acknowledgment is an uncertain save. The
    caller may reconcile against current state or retry the exact request.
    AggregateSizeRejectedError identifies a definitive capacity rejection
    of a report before publication. ManifestRejectedError identifies a
    definitive capacity or assignment ID refusal before manifest publication.
    """
    command = "manifest" if isinstance(update, state.Manifest) else "publish"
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
        and isinstance(update, state.Report)
    ):
        raise storage.AggregateSizeRejectedError(response["error"])
    if (
        set(response) == {"error", "rejected"}
        and response["rejected"] == _MANIFEST_REJECTION
        and isinstance(response["error"], str)
        and isinstance(update, state.Manifest)
    ):
        raise storage.ManifestRejectedError(response["error"])
    if set(response) == {"error"} and isinstance(response["error"], str):
        raise state.InvalidRecordError(response["error"])
    if set(response) != {"record"}:
        raise state.InvalidRecordError("Invalid writer confirmation")
    if isinstance(update, state.Manifest):
        saved: Update = state.parse_manifest(response["record"])
    else:
        saved = state.parse_report(response["record"])
    if saved != update:
        raise state.InvalidRecordError(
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
                    "error": state.safe_text(str(outcome)),
                    "rejected": _AGGREGATE_SIZE_REJECTION,
                }
            elif isinstance(outcome, storage.ManifestRejectedError):
                response = {
                    "error": state.safe_text(str(outcome)),
                    "rejected": _MANIFEST_REJECTION,
                }
            elif isinstance(outcome, Exception):
                raise state.InvalidRecordError(str(outcome))
            else:
                response = {"record": _data(outcome)}
        except (OSError, state.InvalidRecordError, queue.Full) as error:
            response = {"error": state.safe_text(str(error))}
        try:
            _send(connection, response, deadline)
        except OSError, state.InvalidRecordError:
            # Once queued, a disconnection does not cancel publication.
            pass
        finally:
            slots.release()


def _groups(requests: list[_Request]) -> Iterator[list[_Request]]:
    group: list[_Request] = []
    seen: set[tuple[str, str]] = set()
    for request in requests:
        update = request.update
        if isinstance(update, state.Manifest):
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

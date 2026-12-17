"""Read repository entries through Windows handles without following links."""

from collections.abc import Iterator
from contextlib import ExitStack
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import msvcrt
import os
from pathlib import Path
import stat
import struct
import sys
from typing import cast

if sys.platform != "win32":
    raise ImportError("Windows filesystem operations require Windows")


_GENERIC_READ = 0x80000000
_SYNCHRONIZE = 0x00100000
_FILE_READ_ATTRIBUTES = 0x80
_FILE_READ_DATA = 0x01  # Also named FILE_LIST_DIRECTORY for a directory.
_SHARE_READ_WRITE_DELETE = 7
_OPEN_EXISTING = 3
_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_OPEN = 1
_FILE_OPEN_REPARSE_POINT = 0x00200000
_FILE_SYNCHRONOUS_IO_NONALERT = 0x20
_OBJ_CASE_INSENSITIVE = 0x40
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_STATUS_NO_SUCH_FILE = 0xC000000F
_STATUS_OBJECT_NAME_NOT_FOUND = 0xC0000034
_FILE_TYPE_DISK = 1
_FILE_ATTRIBUTE_TAG_INFO = 9
_FILE_FULL_DIRECTORY_INFO = 14
_ERROR_NO_MORE_FILES = 18
_DIRECTORY_BUFFER_SIZE = 64 * 1024
_MAX_UNICODE_STRING_BYTES = 65535

# FILE_FULL_DIR_INFO up to its variable UTF-16 filename field. The layout
# is identical on 32-bit and 64-bit Windows.
_DIRECTORY_ENTRY = struct.Struct("<II6qIII")
_ATTRIBUTES = struct.Struct("<II")


class _UnicodeString(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.USHORT),
        ("maximum_length", wintypes.USHORT),
        ("buffer", ctypes.c_void_p),
    ]


class _ObjectAttributes(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.ULONG),
        ("root_directory", wintypes.HANDLE),
        ("object_name", ctypes.POINTER(_UnicodeString)),
        ("attributes", wintypes.ULONG),
        ("security_descriptor", ctypes.c_void_p),
        ("security_quality_of_service", ctypes.c_void_p),
    ]


class _IoStatusBlock(ctypes.Structure):
    _fields_ = [
        ("status_or_pointer", ctypes.c_void_p),
        ("information", ctypes.c_size_t),
    ]


# NtCreateFile's RootDirectory makes every open relative to the handle
# previously checked. GetFileInformationByHandleEx keeps enumeration on
# that same handle. See the Microsoft Win32 documentation for both APIs.
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_nt = ctypes.WinDLL("ntdll")

_create_root = _kernel.CreateFileW
_create_root.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
_create_root.restype = wintypes.HANDLE

_create_child = _nt.NtCreateFile
_create_child.argtypes = [
    ctypes.POINTER(wintypes.HANDLE),
    wintypes.DWORD,
    ctypes.POINTER(_ObjectAttributes),
    ctypes.POINTER(_IoStatusBlock),
    ctypes.c_void_p,
    wintypes.ULONG,
    wintypes.ULONG,
    wintypes.ULONG,
    wintypes.ULONG,
    ctypes.c_void_p,
    wintypes.ULONG,
]
_create_child.restype = wintypes.ULONG

_status_to_error = _nt.RtlNtStatusToDosError
_status_to_error.argtypes = [wintypes.ULONG]
_status_to_error.restype = wintypes.ULONG

_information = _kernel.GetFileInformationByHandleEx
_information.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.DWORD,
]
_information.restype = wintypes.BOOL

_file_type = _kernel.GetFileType
_file_type.argtypes = [wintypes.HANDLE]
_file_type.restype = wintypes.DWORD

_close = _kernel.CloseHandle
_close.argtypes = [wintypes.HANDLE]
_close.restype = wintypes.BOOL


def _check_kind(handle: int, *, directory: bool) -> None:
    buffer = ctypes.create_string_buffer(_ATTRIBUTES.size)
    if not _information(handle, _FILE_ATTRIBUTE_TAG_INFO, buffer, len(buffer)):
        raise ctypes.WinError()
    attributes, _ = _ATTRIBUTES.unpack(buffer)
    if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("symbolic link or other reparse point is not allowed")
    if bool(attributes & stat.FILE_ATTRIBUTE_DIRECTORY) != directory:
        raise ValueError(
            "expected a directory" if directory else "expected a regular file"
        )
    if not directory and _file_type(handle) != _FILE_TYPE_DISK:
        raise ValueError("expected a regular file")


def _root_handle(root: Path) -> int:
    handle = cast(
        "int | None",
        _create_root(
            str(root),
            _GENERIC_READ,
            _SHARE_READ_WRITE_DELETE,
            None,
            _OPEN_EXISTING,
            _FILE_FLAG_BACKUP_SEMANTICS | _FILE_FLAG_OPEN_REPARSE_POINT,
            None,
        ),
    )
    if handle is None or handle == _INVALID_HANDLE_VALUE:
        raise ctypes.WinError()
    return handle


def _child_handle(parent: int, name: str) -> int:
    encoded = name.encode("utf-16-le", errors="surrogatepass")
    if not encoded or len(encoded) > _MAX_UNICODE_STRING_BYTES or ":" in name:
        raise ValueError(f"{name!r} is not a literal file name")
    buffer = ctypes.create_string_buffer(encoded, len(encoded))
    text = _UnicodeString(len(encoded), len(encoded), ctypes.addressof(buffer))
    attributes = _ObjectAttributes(
        ctypes.sizeof(_ObjectAttributes),
        parent,
        ctypes.pointer(text),
        _OBJ_CASE_INSENSITIVE,
        None,
        None,
    )
    child = wintypes.HANDLE()
    status = _create_child(
        ctypes.byref(child),
        _FILE_READ_DATA | _FILE_READ_ATTRIBUTES | _SYNCHRONIZE,
        ctypes.byref(attributes),
        ctypes.byref(_IoStatusBlock()),
        None,
        0,
        _SHARE_READ_WRITE_DELETE,
        _FILE_OPEN,
        _FILE_OPEN_REPARSE_POINT | _FILE_SYNCHRONOUS_IO_NONALERT,
        None,
        0,
    )
    if status in {_STATUS_NO_SUCH_FILE, _STATUS_OBJECT_NAME_NOT_FOUND}:
        raise FileNotFoundError(f"{name!r} is absent")
    if status or child.value is None:
        error = ctypes.WinError(_status_to_error(status))
        # A lookup error becomes absence only for the exact statuses above.
        raise OSError(f"cannot open {name!r}: {error}") from error
    return child.value


@contextmanager
def _open_directories(root: Path, relative: Path) -> Iterator[int]:
    with ExitStack() as handles:
        directory = _root_handle(root)
        handles.callback(_close, directory)
        _check_kind(directory, directory=True)
        for component in relative.parts:
            directory = _child_handle(directory, component)
            handles.callback(_close, directory)
            _check_kind(directory, directory=True)
        yield directory


def _directory_names(buffer: bytes) -> Iterator[str]:
    offset = 0
    while True:
        following, *_, attributes, length, _ea_size = (
            _DIRECTORY_ENTRY.unpack_from(buffer, offset)
        )
        first_byte = offset + _DIRECTORY_ENTRY.size
        if (
            attributes & stat.FILE_ATTRIBUTE_DIRECTORY
            and not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            name = buffer[first_byte : first_byte + length].decode(
                "utf-16-le", errors="surrogatepass"
            )
            if name not in {".", ".."}:
                yield name
        if not following:
            return
        offset += following


def real_directories(*, root: Path, path: Path) -> list[str]:
    """List ordinary directories from a verified directory handle."""
    names: list[str] = []
    with _open_directories(root, path) as directory:
        buffer = ctypes.create_string_buffer(_DIRECTORY_BUFFER_SIZE)
        while _information(
            directory, _FILE_FULL_DIRECTORY_INFO, buffer, len(buffer)
        ):
            names.extend(_directory_names(buffer.raw))
        error = ctypes.get_last_error()
        if error != _ERROR_NO_MORE_FILES:
            raise ctypes.WinError(error)
    return names


def read_optional_regular_file(
    *, root: Path, path: Path, allow_missing_parents: bool
) -> bytes | None:
    """Read a verified regular file through its original opened handle."""
    with ExitStack() as handles:
        try:
            parent = handles.enter_context(_open_directories(root, path.parent))
        except FileNotFoundError:
            if allow_missing_parents:
                return None
            raise
        try:
            handle = _child_handle(parent, path.name)
        except FileNotFoundError:
            return None
        try:
            _check_kind(handle, directory=False)
            descriptor = msvcrt.open_osfhandle(
                handle, os.O_RDONLY | os.O_BINARY
            )
        except BaseException:
            _close(handle)
            raise
        with os.fdopen(descriptor, "rb") as file:
            return file.read()

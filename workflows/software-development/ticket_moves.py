"""Resolve authorized working-tree pins after a ticket directory move."""

from pathlib import Path
import re
from typing import cast

from workflow_kit.files import read_optional_regular_file
from workflow_kit.schema_registry import strict_json

_MOVE_MAP = Path("tickets/moves.json")
_MAP_VERSION = 1
_GROUPED_PATH_PARTS = 3
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_LEGACY_ROOT = re.compile(
    rf"tickets/((?!000-)[0-9]{{3}}|[1-9][0-9]{{3,}})-{_SLUG}"
)
_DOMAIN = re.compile(rf"(?!draft-)(?=[a-z]){_SLUG}")
_FILE_COMPONENT = re.compile(r"[A-Za-z0-9_.-]+")
_GIT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_SHA256 = re.compile(r"[0-9a-f]{64}")


def legacy_pin_path(path: str) -> tuple[str, str] | None:
    """Split a canonical legacy file path into ticket root and suffix."""
    parent, separator, suffix = path.partition("/")
    basename, _, suffix = suffix.partition("/")
    source = f"{parent}{separator}{basename}"
    if _LEGACY_ROOT.fullmatch(source) and _valid_suffix(suffix):
        return source, suffix
    return None


def _valid_suffix(suffix: object) -> bool:
    return isinstance(suffix, str) and all(
        part not in {".", ".."} and _FILE_COMPONENT.fullmatch(part)
        for part in suffix.split("/")
    )


def _object(value: object, fields: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"expected an object with fields {sorted(fields)}")
    return cast(dict[str, object], value)


def _text(value: object, pattern: re.Pattern[str], field: str) -> str:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise ValueError(f"invalid {field}")
    return value


def _pins(value: object) -> dict[str, str]:
    if not isinstance(value, list):
        raise TypeError("pins must be an array")
    pins: dict[str, str] = {}
    for entry in value:
        pin = _object(entry, {"path", "sha256"})
        suffix = pin["path"]
        if not isinstance(suffix, str) or not _valid_suffix(suffix):
            raise ValueError("invalid pin path")
        if suffix in pins:
            raise ValueError(f"duplicate pin path {suffix!r}")
        pins[suffix] = _text(pin["sha256"], _SHA256, "pin SHA-256")
    return pins


def _move_table(data: bytes) -> dict[str, tuple[str, dict[str, str]]]:
    document = _object(strict_json(data), {"version", "sourceCommit", "moves"})
    version = document["version"]
    if type(version) is not int or version != _MAP_VERSION:
        raise ValueError("unsupported move map version")
    _text(document["sourceCommit"], _GIT_ID, "sourceCommit")
    rows = document["moves"]
    if not isinstance(rows, list):
        raise TypeError("moves must be an array")
    moves: dict[str, tuple[str, dict[str, str]]] = {}
    numbers: set[str] = set()
    for entry in rows:
        row = _object(entry, {"from", "to", "pins"})
        source = _text(row["from"], _LEGACY_ROOT, "source directory")
        _, basename = source.split("/")
        destination = row["to"]
        if not isinstance(destination, str):
            raise TypeError("invalid destination directory")
        parts = destination.split("/")
        if (
            len(parts) != _GROUPED_PATH_PARTS
            or parts[0] != "tickets"
            or _DOMAIN.fullmatch(parts[1]) is None
            or parts[2] != basename
        ):
            raise ValueError(f"invalid destination directory {destination!r}")
        number, _, _ = basename.partition("-")
        if number in numbers:
            raise ValueError(f"duplicate move for issue {number}")
        numbers.add(number)
        moves[source] = (destination, _pins(row["pins"]))
    return moves


def read_relocated_pin(
    *, root: Path, source: str, suffix: str, digest: str
) -> bytes:
    """Read one exact target authorized by the repository move map."""
    try:
        map_bytes = read_optional_regular_file(root=root, path=_MOVE_MAP)
        if map_bytes is None:
            raise ValueError("move map is missing")
        move = _move_table(map_bytes).get(source)
    except (OSError, TypeError, ValueError) as error:
        raise ValueError(f"{_MOVE_MAP}: {error}") from error
    if move is None or move[1].get(suffix) != digest:
        raise ValueError(f"{_MOVE_MAP}: no exact move authorization")
    target = Path(move[0]) / suffix
    try:
        data = read_optional_regular_file(root=root, path=target)
    except (OSError, ValueError) as error:
        raise ValueError(
            f"cannot read mapped target {target}: {error}"
        ) from error
    if data is None:
        raise ValueError(f"mapped target {target} is missing")
    return data

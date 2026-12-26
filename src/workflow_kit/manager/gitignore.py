"""Edit the .gitignore block that keeps the host folders out of Git.

Only the block is added or removed. Every other line keeps its bytes, except
that a last line without a newline gains one when the block follows it.
"""

import re

PATH = ".gitignore"
FOLDERS = (".claude/", ".codex/", ".agents/")
_START = b"# workflow-kit:start"
_END = b"# workflow-kit:end"
_BLOCK = (_START, *(f"/{folder}".encode() for folder in FOLDERS), _END)
_LINE = re.compile(rb"[^\n]*\n|[^\n]+\Z")
# A damaged marker line counts too, such as one with added text.
_MARKER = re.compile(rb"[\s#]*workflow-kit:\s*(?:start|end)")


class BlockError(ValueError):
    """The kit's lines in .gitignore were changed."""


def _find(lines: list[bytes]) -> int | None:
    """Locate the block, with either newline convention.

    Returns:
        The index of its first line, or None if no kit line is present.

    Raises:
        BlockError: The kit's lines are not exactly one complete block.
    """
    stripped = [line.rstrip(b"\r\n") for line in lines]
    starts = [i for i, line in enumerate(stripped) if _MARKER.match(line)]
    if not starts:
        return None
    first = starts[0]
    end = first + len(_BLOCK)
    if starts != [first, end - 1] or tuple(stripped[first:end]) != _BLOCK:
        raise BlockError(
            f"{PATH} has edited workflow-kit lines. Restore the block from "
            f"{_START.decode()} to {_END.decode()}, or delete all of it, then "
            "retry."
        )
    return first


def present(data: bytes | None) -> bool:
    """Check for the block.

    Returns:
        Whether the file has it.
    """
    return data is not None and _find(_LINE.findall(data)) is not None


def add(data: bytes | None) -> bytes:
    """Append the block, unless the file already has it.

    Returns:
        The file's contents with the block.
    """
    current = data or b""
    if present(current):
        return current
    newline = b"\r\n" if b"\r\n" in current else b"\n"
    if current and not current.endswith(b"\n"):
        current += newline
    return current + newline.join((*_BLOCK, b""))


def remove(data: bytes) -> bytes | None:
    """Remove the block, if the file has it.

    Returns:
        The remaining contents, or None if the block was all there was.
    """
    lines = _LINE.findall(data)
    first = _find(lines)
    if first is None:
        return data
    del lines[first : first + len(_BLOCK)]
    return b"".join(lines) or None

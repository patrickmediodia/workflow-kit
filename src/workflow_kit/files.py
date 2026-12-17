"""Read contained files without depending on a workflow."""

from hashlib import sha256
from pathlib import Path
from pathlib import PurePosixPath
import stat


def sha256_digest(data: bytes) -> str:
    """Return the hexadecimal SHA-256 of the supplied bytes."""
    return sha256(data).hexdigest()


class ContainedFiles:
    """Resolve paths and cache successful reads for one operation."""

    def __init__(self) -> None:
        """Start with an empty byte cache."""
        self._files: dict[Path, bytes] = {}

    def resolve(self, root: Path, path: str) -> Path:
        """Resolve a relative path without leaving the supplied root."""
        relative = PurePosixPath(path)
        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
            or "\\" in path
        ):
            raise ValueError(f"path {path!r} escapes its root")
        resolved_root = root.resolve()
        resolved = (resolved_root / relative).resolve()
        if not resolved.is_relative_to(resolved_root):
            raise ValueError(
                f"path {path!r} escapes its root through a symlink"
            )
        return resolved

    def read(self, root: Path, path: str) -> bytes:
        """Read a regular file and reuse successful reads by resolved path."""
        resolved = self.resolve(root, path)
        if resolved not in self._files:
            if not stat.S_ISREG(resolved.stat().st_mode):
                raise ValueError(f"{path!r} is not a regular file")
            self._files[resolved] = resolved.read_bytes()
        return self._files[resolved]

    def children(self, root: Path, path: str) -> list[str]:
        """List sorted child names from a contained directory."""
        return sorted(
            child.name for child in self.resolve(root, path).iterdir()
        )

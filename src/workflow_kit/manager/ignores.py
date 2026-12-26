"""Write and read the ignore files that list what was fetched into a folder."""

from collections.abc import Callable, Iterable, Mapping
import dataclasses
import re

_HEADER = "# Created by workflow-kit. To refresh: workflow-kit roles --apply\n"
_ENTRY = re.compile(r"# sha256 ([0-9a-f]{64})\n/([^\n]+)\n")


class EditedError(ValueError):
    """An ignore file starts like a generated one but was changed."""


@dataclasses.dataclass(frozen=True)
class Folder:
    """A host folder that can hold fetched files and their ignore file.

    Attributes:
        host: The host that reads the folder.
        directory: The project-relative folder.
        kind: What the folder holds, as a plural noun for messages.
        files: Selects the folder's kit files from untrusted project paths.
    """

    host: str
    directory: str
    kind: str
    files: Callable[[Iterable[str]], tuple[str, ...]]

    @property
    def path(self) -> str:
        """The project-relative path of the folder's ignore file."""
        return f"{self.directory}/.gitignore"

    def render(self, checksums: Mapping[str, str]) -> bytes:
        """List the folder's kit files, and the ignore file itself, for Git.

        Args:
            checksums: Checksums by project path. Paths that are not kit files
                of this folder are left out.

        Returns:
            The complete ignore file.
        """
        entries = (
            f"# sha256 {checksums[path]}\n"
            f"/{path.removeprefix(f'{self.directory}/')}\n"
            for path in sorted(self.files(checksums))
        )
        return "".join((_HEADER, "/.gitignore\n", *entries)).encode()

    def parse(self, data: bytes) -> dict[str, str] | None:
        """Read the files that an untrusted ignore file says were fetched.

        Only the exact output of render is accepted, so a result names only
        kit files of this folder.

        Returns:
            Checksums by project path, or None if the file is not a generated
            one.

        Raises:
            EditedError: The file starts like a generated one but was changed.
        """
        text = data.decode("utf-8", errors="replace")
        checksums = {
            f"{self.directory}/{name}": checksum
            for checksum, name in _ENTRY.findall(text)
        }
        if self.render(checksums) == data:
            return checksums
        if text.startswith(_HEADER.rstrip()):
            raise EditedError(f"{self.path} was edited")
        return None

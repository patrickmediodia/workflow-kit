"""Package a verified source ZIP for a full commit SHA."""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
import zlib


def git(*args: str) -> bytes:
    """Read local Git objects without fetching or applying replacement refs.

    Returns:
        The command's standard output as bytes.

    Raises:
        ValueError: If Git exits with a nonzero status.
    """
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        # Block all transports even on Git versions without GIT_NO_LAZY_FETCH.
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
        capture_output=True,
        check=False,
    )
    if result.returncode:
        message = result.stderr.decode(errors="replace").strip()
        raise ValueError(f"Git {args[0]} failed: {message}")
    return result.stdout


def commit_sha(revision: str) -> str:
    """Require a full object ID identifying an available commit.

    Returns:
        The full commit SHA in lowercase.

    Raises:
        ValueError: If the SHA is malformed, the object is missing or
            is not a commit, or a Git command fails.
    """
    sha_lengths = {b"sha1": 40, b"sha256": 64}
    length = sha_lengths[git("rev-parse", "--show-object-format").strip()]
    if len(revision) != length or not re.fullmatch(r"[0-9a-fA-F]+", revision):
        raise ValueError("A full commit SHA is required")
    commit = revision.lower()
    if git("cat-file", "-t", commit).strip() != b"commit":
        raise ValueError(f"Object is not a commit: {commit}")
    return commit


def commit_files(commit: str) -> dict[str, str]:
    """Read all regular file paths and blob IDs from a commit's tree.

    Returns:
        A mapping from repository-relative paths to Git blob IDs.

    Raises:
        ValueError: If Git fails, a path is not UTF-8 or the tree
            contains an unsupported entry such as a symlink.
    """
    files: dict[str, str] = {}
    records = git("ls-tree", "--full-tree", "-r", "-z", commit)
    for record in records.split(b"\0"):
        if not record:
            continue
        metadata, filename = record.split(b"\t", 1)
        mode, kind, object_id = metadata.split(b" ")
        path = filename.decode("utf-8")
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError(f"Unsupported Git tree entry: {path}")
        files[path] = object_id.decode("ascii")
    return files


def archive_path(info: zipfile.ZipInfo) -> tuple[str, ...]:
    """Validate an archive member's path and regular file/directory type.

    Returns:
        The path components without a trailing directory separator.

    Raises:
        ValueError: If the path is unsafe or the member type is
            unsupported or inconsistent with the path.
    """
    name = info.orig_filename
    member = name.removesuffix("/")
    parts = tuple(member.split("/"))
    if any(
        part in ("", ".", "..")
        or part.endswith((".", " "))
        or any(character in part for character in ("\\", ":", "\0"))
        for part in parts
    ):
        raise ValueError(f"Unsafe archive path: {name!r}")

    mode = stat.S_IFMT(info.external_attr >> 16)
    expected_mode = stat.S_IFDIR if info.is_dir() else stat.S_IFREG
    dos_directory_flag = 0x10
    if mode not in (0, expected_mode) or (
        not info.is_dir() and info.external_attr & dos_directory_flag
    ):
        raise ValueError(f"Unsupported archive entry type: {name!r}")
    return parts


def _check_directory_entry(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    relative: str,
    directories: set[str],
) -> None:
    """Require a folder entry to be in the tree and to hold no data.

    Raises:
        ValueError: The tree has no such folder, or the entry has content.
        OSError: The entry cannot be read.
        zipfile.BadZipFile: The entry is malformed.
    """
    if relative and relative not in directories:
        raise ValueError(f"Unexpected archive directory: {relative}")
    if archive.read(info):
        raise ValueError(f"Nonempty directory entry: {relative}")


def _check_file_entry(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    relative: str,
    expected: dict[str, str],
) -> None:
    """Require a file entry to be in the tree with the same bytes.

    Raises:
        ValueError: The tree has no such file, its content differs or Git
            fails.
        OSError: The entry or the Git object cannot be read.
        zipfile.BadZipFile: The entry is malformed.
    """
    if relative not in expected:
        raise ValueError(f"Unexpected archive file: {info.filename}")
    blob = git("cat-file", "blob", expected[relative])
    if archive.read(info) != blob:
        raise ValueError(f"Archive content differs: {relative}")


def verify_archive(
    path: pathlib.Path, commit: str, *, require_comment: bool = False
) -> None:
    """Check ZIP member names, contents and optional commit SHA against Git.

    Args:
        path: ZIP archive to inspect without extracting files.
        commit: Full commit SHA in the current Git repository.
        require_comment: Require a Git archive comment containing the commit.

    Raises:
        ValueError: The revision or archive does not match the required tree.
        OSError: An archive or Git operation fails.
        zipfile.BadZipFile: The ZIP archive is malformed.
    """
    commit = commit_sha(commit)
    expected = commit_files(commit)
    directories: set[str] = set()
    for name in expected:
        path_parts = name.split("/")
        directories.update(
            "/".join(path_parts[:index]) for index in range(1, len(path_parts))
        )
    seen: set[tuple[str, ...]] = set()
    roots: set[str] = set()
    files: set[str] = set()
    with zipfile.ZipFile(path) as archive:
        if (require_comment or archive.comment) and (
            archive.comment != commit.encode("ascii")
        ):
            raise ValueError("ZIP comment does not match the commit SHA")

        for info in archive.infolist():
            parts = archive_path(info)
            if parts in seen:
                raise ValueError(f"Duplicate archive entry: {info.filename}")
            seen.add(parts)
            roots.add(parts[0])
            relative = "/".join(parts[1:])
            if info.is_dir():
                _check_directory_entry(archive, info, relative, directories)
            else:
                _check_file_entry(archive, info, relative, expected)
                files.add(relative)

    if len(roots) != 1:
        raise ValueError("A ZIP must have exactly one enclosing root directory")
    missing = expected.keys() - files
    if missing:
        raise ValueError(f"Missing archive files: {', '.join(sorted(missing))}")


def package_commit(revision: str, output: pathlib.Path) -> str:
    """Build a ZIP, verify it, then exclusively publish it in its directory.

    Args:
        revision: Full SHA of the commit to package.
        output: New ZIP file path in an existing destination directory.

    Returns:
        The verified commit SHA.

    Raises:
        FileExistsError: The output path is already occupied.
        OSError: A filesystem or Git operation fails.
        ValueError: The revision or archive does not match the required tree.
        zipfile.BadZipFile: The ZIP archive is malformed.
    """
    commit = commit_sha(revision)
    try:
        output.lstat()
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(f"Output already exists: {output}")
    # A hard link publishes the verified archive atomically without replacing
    # a destination created in the time between the check and the link.
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        candidate = pathlib.Path(directory) / "candidate.zip"
        git(
            "archive",
            "--format=zip",
            f"--prefix=workflow-kit-{commit}/",
            f"--output={candidate.absolute()}",
            commit,
        )
        verify_archive(candidate, commit, require_comment=True)
        os.link(candidate, output)
    return commit


def main() -> int:
    """Run the package command.

    Returns:
        Zero after verifying the output ZIP or one on packaging failure.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit", help="full commit SHA")
    parser.add_argument("output", type=pathlib.Path, help="new output ZIP path")
    args = parser.parse_args()
    try:
        commit = package_commit(args.commit, args.output)
    except (
        OSError,
        ValueError,
        RuntimeError,
        NotImplementedError,
        zipfile.BadZipFile,
        zlib.error,
    ) as error:
        print(f"Packaging failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified {commit}: {args.output.absolute()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

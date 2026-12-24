"""Preview or add selected files from a verified Workflow Kit source tree."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import os
import pathlib
import stat
import sys

BASE_FILES = (
    ("AGENTS.md", "AGENTS.md"),
    ("LICENSE", "LICENSE.workflow-kit"),
    ("docs/workflow.md", "docs/workflow.md"),
    ("docs/workflow/approvals.md", "docs/workflow/approvals.md"),
    ("docs/workflow/artifacts.md", "docs/workflow/artifacts.md"),
    ("docs/workflow/cleanup.md", "docs/workflow/cleanup.md"),
    ("docs/workflow/delegation.md", "docs/workflow/delegation.md"),
    ("docs/workflow/handoff.md", "docs/workflow/handoff.md"),
    ("docs/workflow/implementation.md", "docs/workflow/implementation.md"),
    (
        "docs/workflow/lenses/architecture.md",
        "docs/workflow/lenses/architecture.md",
    ),
    (
        "docs/workflow/lenses/compatibility.md",
        "docs/workflow/lenses/compatibility.md",
    ),
    (
        "docs/workflow/lenses/correctness.md",
        "docs/workflow/lenses/correctness.md",
    ),
    (
        "docs/workflow/lenses/performance.md",
        "docs/workflow/lenses/performance.md",
    ),
    (
        "docs/workflow/lenses/reliability.md",
        "docs/workflow/lenses/reliability.md",
    ),
    ("docs/workflow/lenses/security.md", "docs/workflow/lenses/security.md"),
    ("docs/workflow/lenses/testing.md", "docs/workflow/lenses/testing.md"),
    ("docs/workflow/lenses/usability.md", "docs/workflow/lenses/usability.md"),
    ("docs/workflow/planning.md", "docs/workflow/planning.md"),
    ("docs/workflow/publication.md", "docs/workflow/publication.md"),
    ("docs/workflow/review.md", "docs/workflow/review.md"),
    ("docs/workflow/risk.md", "docs/workflow/risk.md"),
    ("docs/workflow/testing.md", "docs/workflow/testing.md"),
    ("docs/workflow/verification.md", "docs/workflow/verification.md"),
)
WORKER_TEMPLATES = (
    "templates/dispatch.md",
    "templates/handoff.md",
    "templates/review.md",
)
GITHUB_TEMPLATES = (
    ".github/ISSUE_TEMPLATE/task.md",
    ".github/pull_request_template.md",
)
CODEX_GITHUB_READ_RULES = ".codex/rules/workflow-kit-github-reads.rules"


def path_exists(path: pathlib.Path, *, directory: bool) -> bool:
    """Check all path components for symlinks and incompatible file types.

    Args:
        path: Absolute path to inspect.
        directory: Whether the final component must be a directory.

    Returns:
        True if the entire path exists with the expected types.

    Raises:
        ValueError: A component is a symlink or has an invalid type.
        OSError: A component could not be inspected.
    """
    for component in (*reversed(path.parents), path):
        try:
            mode = component.lstat().st_mode
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(mode):
            raise ValueError(f"Symlink is not allowed: {component}")
        if component != path or directory:
            if not stat.S_ISDIR(mode):
                raise ValueError(f"Expected a directory: {component}")
        elif not stat.S_ISREG(mode):
            raise ValueError(f"Expected a regular file: {component}")
    return True


def project_path(
    project: pathlib.Path, *, kit_root: pathlib.Path
) -> pathlib.Path:
    """Check an input project path before normalizing it.

    Args:
        project: Requested project destination.
        kit_root: Absolute path to the kit source directory.

    Returns:
        The normalized absolute project path.

    Raises:
        ValueError: The path contains a missing traversal, a symlink, an
            invalid file type, or a destination within the kit.
        OSError: An existing path could not be inspected.
    """
    absolute = project.absolute()
    # Check before collapsing "..", so a symlink followed by ".." cannot
    # disappear from the path checks.
    for component in (*reversed(absolute.parents), absolute):
        if component.name == ".." and not path_exists(
            component, directory=True
        ):
            raise ValueError(f"Cannot traverse a missing path: {component}")
    path_exists(absolute, directory=True)
    target = pathlib.Path(os.path.abspath(absolute))
    path_exists(target, directory=True)
    check_outside_kit(target, kit_root=kit_root)
    return target


def check_outside_kit(path: pathlib.Path, *, kit_root: pathlib.Path) -> None:
    """Reject a project or selected destination inside the kit.

    Args:
        path: Absolute path to the project or selected destination.
        kit_root: Absolute path to the kit source directory.

    Raises:
        ValueError: The path is inside the kit.
        OSError: A path other than a missing destination cannot be inspected.
    """
    kit_status = kit_root.stat()
    for ancestor in (path, *path.parents):
        if ancestor == kit_root:
            raise ValueError(f"Destination must be outside the kit: {path}")
        # Only missing paths are acceptable. Python 3.14 Path.exists() also
        # returns False for inaccessible paths.
        try:
            status = ancestor.stat()
        except FileNotFoundError:
            continue
        # Also detect aliases on case-insensitive filesystems.
        if os.path.samestat(status, kit_status):
            raise ValueError(f"Destination must be outside the kit: {path}")


def preflight(
    *,
    kit_root: pathlib.Path,
    target: pathlib.Path,
    selection: Sequence[tuple[str, str]],
) -> list[tuple[pathlib.Path, bytes]] | None:
    """Inspect all selected files, reporting results before making changes.

    Args:
        kit_root: Absolute path to the kit source directory.
        target: Absolute path to the project destination.
        selection: Relative source and destination path pairs.

    Returns:
        Missing destinations and their source bytes, or None on any error.
    """
    additions: list[tuple[pathlib.Path, bytes]] = []
    blocked = False
    for source_name, destination_name in selection:
        source = kit_root / source_name
        destination = target / destination_name
        location = f"{destination} <- {source}"
        try:
            if not path_exists(source, directory=False):
                print(
                    f"Error: {location}: Missing kit source: {source}",
                    file=sys.stderr,
                )
                blocked = True
                continue
            contents = source.read_bytes()
            destination_exists = path_exists(destination, directory=False)
            check_outside_kit(destination, kit_root=kit_root)
            if not destination_exists:
                print(f"Add: {location}")
                additions.append((destination, contents))
            elif destination.read_bytes() == contents:
                print(f"Identical: {location}")
            else:
                print(f"Conflict: {location}")
                blocked = True
        except (OSError, ValueError) as error:
            print(f"Error: {location}: {error}", file=sys.stderr)
            blocked = True
    if blocked:
        print(
            "No files added. Finish setup manually using the listed kit "
            "sources and docs/setup.md. Preserve local guidance and licenses. "
            "Hand-merged files that differ will still be conflicts.",
            file=sys.stderr,
        )
        return None
    return additions


def prepare_destination(destination: pathlib.Path) -> None:
    """Create missing parents and recheck the destination before opening it.

    Args:
        destination: Absolute file path found missing during preflight.

    Raises:
        FileExistsError: A file appeared at the destination or a parent
            was created concurrently.
        ValueError: A component is a symlink or has an invalid type.
        OSError: A path could not be inspected or a directory created.
    """
    for directory in reversed(destination.parents):
        if not path_exists(directory, directory=True):
            directory.mkdir()
    if path_exists(destination, directory=False):
        raise FileExistsError(f"Destination appeared: {destination}")


def apply_additions(additions: Sequence[tuple[pathlib.Path, bytes]]) -> int:
    """Create selected files exclusively and report any partial application.

    Args:
        additions: Missing destination paths and their preflight source bytes.

    Returns:
        Zero on success, or one if application was interrupted or failed.
    """
    completed: list[pathlib.Path] = []
    incomplete: pathlib.Path | None = None
    try:
        for destination, contents in additions:
            prepare_destination(destination)
            with destination.open("xb") as output:
                incomplete = destination
                output.write(contents)
            completed.append(destination)
            incomplete = None
    except (OSError, ValueError, KeyboardInterrupt) as error:
        print(f"Application stopped: {error}", file=sys.stderr)
        for destination in completed:
            print(f"Added: {destination}")
        if incomplete is not None:
            print(f"Added (may be incomplete): {incomplete}")
        print(
            "Inspect the project for additions and any directories created "
            "before the failure.",
            file=sys.stderr,
        )
        return 1
    for destination in completed:
        print(f"Added: {destination}")
    print(f"Complete. Added {len(completed)} file(s).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run initialization in preview mode unless application is requested.

    Returns:
        Zero on a successful preview or application, or one if setup fails.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=pathlib.Path)
    parser.add_argument(
        "--templates", action="store_true", help="Include worker templates."
    )
    parser.add_argument(
        "--github", action="store_true", help="Include two GitHub templates."
    )
    parser.add_argument(
        "--codex-github-reads",
        action="store_true",
        help="Include project-scoped Codex rules allowing GitHub CLI reads.",
    )
    parser.add_argument(
        "--apply", action="store_true", help="Create files after preflight."
    )
    args = parser.parse_args(argv)

    kit_root = pathlib.Path(__file__).absolute().parent.parent
    try:
        if not path_exists(kit_root, directory=True):
            print(f"Error: Missing kit directory: {kit_root}", file=sys.stderr)
            return 1
        kit_root = pathlib.Path(os.path.abspath(kit_root))
        target = project_path(args.project_dir, kit_root=kit_root)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    selection = list(BASE_FILES)
    if args.templates:
        selection.extend((path, path) for path in WORKER_TEMPLATES)
    if args.github:
        selection.extend((path, path) for path in GITHUB_TEMPLATES)
    if args.codex_github_reads:
        selection.append((CODEX_GITHUB_READ_RULES, CODEX_GITHUB_READ_RULES))

    additions = preflight(kit_root=kit_root, target=target, selection=selection)
    if additions is None:
        return 1
    if args.apply:
        return apply_additions(additions)
    print("Preview only. Use --apply to add missing files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

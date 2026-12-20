"""Preview or add selected files from a verified Workflow Kit source tree."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys
from typing import Sequence


BASE_FILES = (
    ("AGENTS.md", "AGENTS.md"),
    ("LICENSE", "LICENSE.workflow-kit"),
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


def path_exists(path: Path, *, directory: bool) -> bool:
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


def project_path(project: Path, *, kit_root: Path) -> Path:
    """Check an input project path and reject destinations inside the kit."""
    absolute = project.absolute()
    # Check before collapsing "..", so a symlink followed by ".." cannot
    # disappear from the path checks.
    for component in (*reversed(absolute.parents), absolute):
        if component.name == ".." and not path_exists(
            component, directory=True
        ):
            raise ValueError(f"Cannot traverse a missing path: {component}")
    path_exists(absolute, directory=True)
    target = Path(os.path.abspath(absolute))
    path_exists(target, directory=True)
    check_outside_kit(target, kit_root=kit_root)
    return target


def check_outside_kit(path: Path, *, kit_root: Path) -> None:
    """Reject a project or selected destination inside the kit."""
    for ancestor in (path, *path.parents):
        if ancestor == kit_root:
            raise ValueError(f"Destination must be outside the kit: {path}")
        # Also detect aliases on case-insensitive filesystems.
        if ancestor.exists() and ancestor.samefile(kit_root):
            raise ValueError(f"Destination must be outside the kit: {path}")


def preflight(
    *,
    kit_root: Path,
    target: Path,
    selection: Sequence[tuple[str, str]],
) -> list[tuple[Path, bytes]] | None:
    """Inspect all selected files, reporting results before making changes.

    Returns:
        Missing destinations and their source bytes, or None on any error.
    """
    additions: list[tuple[Path, bytes]] = []
    blocked = False
    for source_name, destination_name in selection:
        source = kit_root / source_name
        destination = target / destination_name
        location = f"{destination} <- {source}"
        try:
            if not path_exists(source, directory=False):
                raise ValueError(f"Missing kit source: {source}")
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
            "sources and SETUP.md. Preserve local guidance and licenses. "
            "Hand-merged files that differ will still be conflicts.",
            file=sys.stderr,
        )
        return None
    return additions


def create_directories(path: Path) -> None:
    """Create missing directories after checking every component again."""
    for directory in (*reversed(path.parents), path):
        if not path_exists(directory, directory=True):
            directory.mkdir()


def apply_additions(additions: Sequence[tuple[Path, bytes]]) -> int:
    """Create selected files exclusively and report any partial application."""
    completed: list[Path] = []
    incomplete: Path | None = None
    try:
        for destination, contents in additions:
            create_directories(destination.parent)
            if path_exists(destination, directory=False):
                raise FileExistsError(f"Destination appeared: {destination}")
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
    """Run initialization in preview mode unless application is requested."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=Path)
    parser.add_argument(
        "--templates", action="store_true", help="Include worker templates."
    )
    parser.add_argument(
        "--github", action="store_true", help="Include two GitHub templates."
    )
    parser.add_argument(
        "--apply", action="store_true", help="Create files after preflight."
    )
    args = parser.parse_args(argv)

    kit_root = Path(__file__).absolute().parent.parent
    try:
        if not path_exists(kit_root, directory=True):
            raise ValueError(f"Missing kit directory: {kit_root}")
        kit_root = Path(os.path.abspath(kit_root))
        target = project_path(args.project_dir, kit_root=kit_root)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    selection = list(BASE_FILES)
    if args.templates:
        selection.extend((path, path) for path in WORKER_TEMPLATES)
    if args.github:
        selection.extend((path, path) for path in GITHUB_TEMPLATES)

    additions = preflight(kit_root=kit_root, target=target, selection=selection)
    if additions is None:
        return 1
    if args.apply:
        return apply_additions(additions)
    print("Preview only. Use --apply to add missing files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

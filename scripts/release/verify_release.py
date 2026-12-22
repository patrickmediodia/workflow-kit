"""Verify a temporary candidate and GitHub's public source archives."""

import argparse
import http.client
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
import zlib

# Direct execution starts with scripts/release/ on sys.path. Add the kit root
# so both standalone execution and imported tests use scripts.release.package.
if not __package__:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from scripts.release import package

DOWNLOAD_TIMEOUT_SECONDS = 60
PACKAGE_SCRIPT = pathlib.Path(__file__).resolve().with_name("package.py")


def download(url: str, path: pathlib.Path) -> None:
    """Download an archive into a new local file."""
    with (
        urllib.request.urlopen(
            url, timeout=DOWNLOAD_TIMEOUT_SECONDS
        ) as response,
        path.open("xb") as output,
    ):
        shutil.copyfileobj(response, output)


def verify_release(repository: str, tag: str, commit: str) -> None:
    """Build a candidate and compare each archive directly against Git.

    Args:
        repository: GitHub repository in owner/name format.
        tag: Version tag in vMAJOR.MINOR.PATCH format.
        commit: Full commit SHA checked by the workflow's provenance step.

    Raises:
        ValueError: If the repository, tag or SHA has an invalid format
            or an archive fails provenance or content checks.
        subprocess.CalledProcessError: If candidate packaging fails.
        OSError: If a download or file operation fails.
        zipfile.BadZipFile: If an archive is not a valid ZIP file.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Expected GitHub repository in owner/name format.")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Expected a tag in vMAJOR.MINOR.PATCH format.")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Expected a full commit SHA.")

    archive_base = f"https://github.com/{repository}/archive"
    print(f"Checking release {tag} at {commit}", flush=True)
    with tempfile.TemporaryDirectory(prefix="workflow-kit-release-") as temp:
        candidate = pathlib.Path(temp) / "candidate.zip"
        subprocess.run(
            [sys.executable, str(PACKAGE_SCRIPT), commit, str(candidate)],
            check=True,
        )
        package.verify_archive(candidate, commit, require_comment=True)
        print("Local candidate ZIP verified.", flush=True)

        for label, ref in (("Tag", f"refs/tags/{tag}"), ("Full-SHA", commit)):
            archive = pathlib.Path(temp) / f"{label}.zip"
            url = f"{archive_base}/{ref}.zip"
            print(f"Checking {label} ZIP {url}", flush=True)
            download(url, archive)
            package.verify_archive(archive, commit)
            print(f"{label} ZIP verified.", flush=True)


def main() -> int:
    """Return a failing status if any release verification step fails."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("tag")
    parser.add_argument("commit")
    args = parser.parse_args()
    try:
        verify_release(args.repository, args.tag, args.commit)
    except (
        zipfile.BadZipFile,
        http.client.HTTPException,
        OSError,
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
        zlib.error,
    ) as exc:
        print(f"Release verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

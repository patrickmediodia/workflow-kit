"""List published releases and find their approved commits."""

from collections.abc import Callable, Sequence
import dataclasses
import http.client
import json
import re
from typing import cast
import urllib.request

from workflow_kit.manager import releases as release_content

_APPROVAL_FIELD = "Approved-Commit:"


@dataclasses.dataclass(frozen=True)
class Release:
    """A published stable release and its maintainer's release notes."""

    version: str
    notes: str


def github_release_page(page: int) -> tuple[object, bool]:
    """Read a page of the public release API.

    Returns:
        Decoded JSON and whether GitHub advertises a subsequent page.

    Raises:
        ReleaseError: The request failed or the response was invalid.
    """
    url = (
        f"https://api.github.com/repos/{release_content.REPOSITORY}/releases"
        f"?per_page=100&page={page}"
    )
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
            "User-Agent": "workflow-kit",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            result: object = json.load(response)
            link = response.headers.get("Link", "")
            return result, re.search(r';\s*rel="next"', link) is not None
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise release_content.ReleaseError(
            f"Could not read GitHub releases (page {page})."
        ) from error


def _parse_release(value: object) -> Release | None:
    """Read a stable published record from untrusted release metadata.

    Returns:
        The release, or None for a draft, prerelease or nonstable tag.

    Raises:
        ReleaseError: The GitHub record has an unexpected shape.
    """
    if not isinstance(value, dict):
        raise release_content.ReleaseError("Expected a GitHub release object.")
    record = cast(dict[str, object], value)
    version = record.get("tag_name")
    draft = record.get("draft")
    prerelease = record.get("prerelease")
    published = record.get("published_at")
    notes = record.get("body")
    if (
        not isinstance(version, str)
        or not isinstance(draft, bool)
        or not isinstance(prerelease, bool)
        or "published_at" not in record
        or (published is not None and not isinstance(published, str))
        or (notes is not None and not isinstance(notes, str))
    ):
        raise release_content.ReleaseError("Invalid GitHub release metadata.")
    if (
        draft
        or prerelease
        or not published
        or not release_content.VERSION_PATTERN.fullmatch(version)
    ):
        return None
    release_content.version_key(version)
    return Release(version, notes or "")


def list_releases(
    fetch_page: Callable[[int], tuple[object, bool]] = github_release_page,
) -> tuple[Release, ...]:
    """Collect every published stable release.

    Returns:
        Releases ordered from highest to lowest numeric version.

    Raises:
        ReleaseError: The API response failed validation or was unavailable.
    """
    releases: dict[str, Release] = {}
    page = 1
    while True:
        contents, has_next = fetch_page(page)
        if not isinstance(contents, list):
            raise release_content.ReleaseError(
                "Expected a list of GitHub releases."
            )
        for entry in cast(list[object], contents):
            release = _parse_release(entry)
            if release is None:
                continue
            if release.version in releases:
                raise release_content.ReleaseError(
                    "Duplicate published release metadata."
                )
            releases[release.version] = release
        if not has_next:
            break
        if not contents:
            raise release_content.ReleaseError(
                "Unexpected empty page of GitHub releases."
            )
        page += 1
    return tuple(
        sorted(
            releases.values(),
            key=lambda item: release_content.version_key(item.version),
            reverse=True,
        )
    )


def select_release(
    releases: Sequence[Release], version: str | None = None
) -> Release:
    """Resolve a version request using the published release catalog.

    Returns:
        The matching release, or the highest stable release by default.

    Raises:
        ReleaseError: No matching published release is available.
    """
    if version is not None:
        release_content.version_key(version)
        for release in releases:
            if release.version == version:
                return release
        raise release_content.ReleaseError(
            f"Published release {version} is unavailable."
        )
    if not releases:
        raise release_content.ReleaseError(
            "No published stable releases are available."
        )
    return max(
        releases,
        key=lambda release: release_content.version_key(release.version),
    )


def approved_pin(
    release: Release, approved_commit: str | None = None
) -> release_content.ReleasePin:
    """Require the approved SHA in release notes or from the caller.

    An explicit SHA must match the record when both are present.

    Returns:
        A validated release pin.

    Raises:
        ReleaseError: Approval is absent, malformed, ambiguous or conflicting.
    """
    fields = [
        line.removeprefix(_APPROVAL_FIELD).strip()
        for line in release.notes.splitlines()
        if line.startswith(_APPROVAL_FIELD)
    ]
    if len(fields) > 1:
        raise release_content.ReleaseError(
            "Release notes contain multiple Approved-Commit fields."
        )
    recorded = fields[0] if fields else None
    if recorded is not None and not release_content.SHA_PATTERN.fullmatch(
        recorded
    ):
        raise release_content.ReleaseError(
            "Invalid Approved-Commit in release notes."
        )
    if approved_commit is not None and recorded not in (None, approved_commit):
        raise release_content.ReleaseError(
            "Supplied SHA conflicts with the approved release SHA."
        )
    commit = approved_commit if approved_commit is not None else recorded
    if commit is None:
        raise release_content.ReleaseError(
            "Supply the full maintainer-approved commit SHA."
        )
    return release_content.ReleasePin(release.version, commit)

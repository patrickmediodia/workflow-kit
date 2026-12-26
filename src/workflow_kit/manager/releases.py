"""Discover published releases and read their approved Git content."""

from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Mapping,
    Sequence,
)
import dataclasses
import http.client
import json
import os
import pathlib
import re
import subprocess
import tempfile
from typing import cast
import urllib.request

from workflow_kit.manager import permissions
from workflow_kit.manager import roles
from workflow_kit.manager import skills

REPOSITORY = "patrickmediodia/workflow-kit"
GITHUB_REMOTE = f"https://github.com/{REPOSITORY}.git"
# Every install copies exactly these files. A release or manifest with any other
# set of guides is refused.
BASE_FILES = (
    "AGENTS.md",
    "LICENSE",
    "workflow/README.md",
    "workflow/approvals.md",
    "workflow/artifacts.md",
    "workflow/delegation.md",
    "workflow/handoff.md",
    "workflow/implementation.md",
    "workflow/lenses/architecture.md",
    "workflow/lenses/compatibility.md",
    "workflow/lenses/correctness.md",
    "workflow/lenses/performance.md",
    "workflow/lenses/reliability.md",
    "workflow/lenses/security.md",
    "workflow/lenses/testing.md",
    "workflow/lenses/usability.md",
    "workflow/planning.md",
    "workflow/publication.md",
    "workflow/review.md",
    "workflow/risk.md",
    "workflow/testing.md",
    "workflow/verification.md",
)
WORKER_TEMPLATES = (
    "workflow/templates/dispatch.md",
    "workflow/templates/handoff.md",
    "workflow/templates/review.md",
)
GITHUB_TEMPLATES = (
    ".github/ISSUE_TEMPLATE/task.md",
    ".github/pull_request_template.md",
)
_VERSION = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
_SHA = re.compile(r"[0-9a-f]{40}")
_APPROVAL_FIELD = "Approved-Commit:"
# The AGENTS.md heading of the step that fetches a --local project's files.
_SESSION_START = b"## Start of a session"


class ReleaseError(ValueError):
    """Release discovery, provenance or content could not be verified."""


def version_key(version: str) -> tuple[int, int, int]:
    """Parse a stable release tag for numeric comparison.

    Returns:
        The major, minor and patch numbers.

    Raises:
        ReleaseError: The tag is outside the supported version format.
    """
    match = _VERSION.fullmatch(version)
    if match is None:
        raise ReleaseError("Expected a stable vMAJOR.MINOR.PATCH release.")
    try:
        return int(match[1]), int(match[2]), int(match[3])
    except ValueError as error:
        raise ReleaseError("Release version is too large.") from error


@dataclasses.dataclass(frozen=True)
class Release:
    """A published stable release and its maintainer's release notes."""

    version: str
    notes: str


@dataclasses.dataclass(frozen=True)
class ReleasePin:
    """A stable release and its approved immutable commit identifier."""

    version: str
    commit: str

    def __post_init__(self) -> None:
        """Validate both values before using them to access Git objects.

        Raises:
            ReleaseError: The release tag or full commit SHA is invalid.
        """
        version_key(self.version)
        if not _SHA.fullmatch(self.commit):
            raise ReleaseError("Expected a full lowercase 40-character SHA.")


def github_release_page(page: int) -> tuple[object, bool]:
    """Read a page of the public release API.

    Returns:
        Decoded JSON and whether GitHub advertises a subsequent page.

    Raises:
        ReleaseError: The request failed or the response was invalid.
    """
    url = (
        f"https://api.github.com/repos/{REPOSITORY}/releases"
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
        raise ReleaseError(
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
        raise ReleaseError("Expected a GitHub release object.")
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
        raise ReleaseError("Invalid GitHub release metadata.")
    if draft or prerelease or not published or not _VERSION.fullmatch(version):
        return None
    version_key(version)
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
            raise ReleaseError("Expected a list of GitHub releases.")
        for entry in cast(list[object], contents):
            release = _parse_release(entry)
            if release is None:
                continue
            if release.version in releases:
                raise ReleaseError("Duplicate published release metadata.")
            releases[release.version] = release
        if not has_next:
            break
        if not contents:
            raise ReleaseError("Unexpected empty page of GitHub releases.")
        page += 1
    return tuple(
        sorted(
            releases.values(),
            key=lambda item: version_key(item.version),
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
        version_key(version)
        for release in releases:
            if release.version == version:
                return release
        raise ReleaseError(f"Published release {version} is unavailable.")
    if not releases:
        raise ReleaseError("No published stable releases are available.")
    return max(releases, key=lambda release: version_key(release.version))


def approved_pin(
    release: Release, approved_commit: str | None = None
) -> ReleasePin:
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
        raise ReleaseError(
            "Release notes contain multiple Approved-Commit fields."
        )
    recorded = fields[0] if fields else None
    if recorded is not None and not _SHA.fullmatch(recorded):
        raise ReleaseError("Invalid Approved-Commit in release notes.")
    if approved_commit is not None and recorded not in (None, approved_commit):
        raise ReleaseError(
            "Supplied SHA conflicts with the approved release SHA."
        )
    commit = approved_commit if approved_commit is not None else recorded
    if commit is None:
        raise ReleaseError("Supply the full maintainer-approved commit SHA.")
    return ReleasePin(release.version, commit)


def _git(directory: pathlib.Path, *args: str) -> bytes:
    """Run Git using the temporary repository and isolated configuration.

    Returns:
        Standard output from the successful command.

    Raises:
        ReleaseError: Git could not be run or the command failed.
    """
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("GIT_")
    }
    environment.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="https:file",
        GIT_NO_LAZY_FETCH="1",
    )
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", *args],
            cwd=directory,
            env=environment,
            capture_output=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReleaseError(f"Could not run Git {args[0]}.") from error
    if result.returncode:
        raise ReleaseError(
            f"Git {args[0]} failed (exit status {result.returncode})."
        )
    return result.stdout


def _resolve_tag(directory: pathlib.Path, pin: ReleasePin, remote: str) -> None:
    """Fetch only the pinned tag and require its peeled commit to match.

    Raises:
        ReleaseError: Fetch failed or the tag no longer resolves to its pin.
    """
    _git(directory, "init", "--bare", "--template=", "--object-format=sha1")
    _git(
        directory,
        "fetch",
        "--depth=1",
        "--no-tags",
        "--no-recurse-submodules",
        "--",
        remote,
        f"refs/tags/{pin.version}",
    )
    commit = _git(
        directory, "rev-parse", "--verify", "FETCH_HEAD^{commit}"
    ).strip()
    if commit != pin.commit.encode("ascii"):
        raise ReleaseError(f"{pin.version} no longer resolves to {pin.commit}.")


def _tree_entries(
    directory: pathlib.Path, pin: ReleasePin
) -> dict[str, tuple[bytes, bytes, str]]:
    """Index file paths and metadata from the approved Git tree.

    Returns:
        Mapping from path to mode, object type and object ID.

    Raises:
        ReleaseError: Git failed, or a path cannot be decoded or is repeated.
    """
    records = _git(directory, "ls-tree", "--full-tree", "-r", "-z", pin.commit)
    entries: dict[str, tuple[bytes, bytes, str]] = {}
    for record in records.split(b"\0"):
        if not record:
            continue
        metadata, filename = record.split(b"\t", 1)
        mode, kind, object_id = metadata.split(b" ")
        try:
            path = filename.decode("utf-8")
        except UnicodeError as error:
            raise ReleaseError("Invalid UTF-8 path in release tree.") from error
        if path in entries:
            raise ReleaseError("Duplicate path in release tree.")
        entries[path] = mode, kind, object_id.decode("ascii")
    return entries


def _guides(paths: Iterable[str]) -> set[str]:
    """Keep only the workflow guides, without the optional templates.

    Returns:
        The paths below workflow/, except those below workflow/templates/.
    """
    return {
        path
        for path in paths
        if path.startswith("workflow/")
        and not path.startswith("workflow/templates/")
    }


def _selected_objects(
    entries: dict[str, tuple[bytes, bytes, str]], optional: Sequence[str]
) -> dict[str, str]:
    """Verify the release's guides and each selected blob type.

    Returns:
        Selected source paths mapped to their verified Git blob IDs.

    Raises:
        ReleaseError: The guides or an expected entry are unsupported.
    """
    if _guides(entries) != _guides(BASE_FILES):
        raise ReleaseError("Unsupported workflow documentation layout.")
    objects: dict[str, str] = {}
    for path in (*BASE_FILES, *optional):
        if path not in entries:
            raise ReleaseError(f"Missing release file: {path}")
        mode, kind, object_id = entries[path]
        if mode not in (b"100644", b"100755") or kind != b"blob":
            raise ReleaseError(f"Expected a regular file: {path}")
        if not _SHA.fullmatch(object_id):
            raise ReleaseError(f"Invalid release blob identifier: {path}")
        objects[path] = object_id
    return objects


def _require_role_sources(
    entries: Collection[str], pin: ReleasePin, hosts: Sequence[str]
) -> None:
    """Require the role source and a template for each selected host.

    Raises:
        ReleaseError: The release cannot supply roles for a host.
    """
    missing = [
        host
        for host in hosts
        if any(path not in entries for path in roles.sources((host,)))
    ]
    if not missing:
        return
    problem = f"{pin.version} has no worker roles for {' or '.join(missing)}"
    if any(roles.HOSTS[host].retired for host in missing):
        raise ReleaseError(
            f"{problem}. Choose other hosts or --host none with init, use or "
            "upgrade."
        )
    raise ReleaseError(
        f"{problem} that this version can install. Choose a newer "
        "release, or select it without roles: --host none with init or use."
    )


def _require_permission_sources(
    entries: Collection[str], pin: ReleasePin, sources: Sequence[str]
) -> None:
    """Require the shared list and what the selected hosts need to use it.

    Raises:
        ReleaseError: The release cannot supply GitHub read permissions.
    """
    if any(path not in entries for path in sources):
        raise ReleaseError(
            f"{pin.version} has no GitHub read permissions for these hosts. "
            "Choose a newer release, or add --no-github-reads with init or use."
        )


def require_session_start(
    pin: ReleasePin, content: Mapping[str, bytes]
) -> None:
    """Require the step that makes a --local project fetch its files.

    Raises:
        ReleaseError: The release's AGENTS.md has no session start step.
    """
    if _SESSION_START not in content["AGENTS.md"].splitlines():
        raise ReleaseError(
            f"{pin.version} has no session start step, so a --local project "
            "would not fetch its roles and skills. Choose a newer release. To "
            f"use this one, run workflow-kit use '{pin.version}' --no-local, "
            "or add --no-local to init."
        )


def load_release(
    pin: ReleasePin,
    components: Collection[str] = (),
    *,
    remote: str = GITHUB_REMOTE,
) -> dict[str, bytes]:
    """Acquire selected regular file bytes from the approved Git commit.

    Under the local setting, the release's skills are selected too, and the
    hosts' rules are left out.

    The remote is injected by callers for local fixture tests. The CLI uses
    the canonical GitHub repository.

    Returns:
        A mapping of original source paths to their exact bytes.

    Raises:
        ReleaseError: Release retrieval, provenance or content checks failed.
        skills.SkillError: The release has an unknown skill file.
        OSError: Temporary repository creation or cleanup failed.
    """
    optional: list[str] = []
    if "templates" in components:
        optional.extend(WORKER_TEMPLATES)
    if "github" in components:
        optional.extend(GITHUB_TEMPLATES)
    hosts = [host for host in roles.HOSTS if host in components]
    optional.extend(roles.sources(hosts))
    reads = permissions.sources(
        hosts if permissions.COMPONENT in components else ()
    )
    optional.extend(reads)
    with tempfile.TemporaryDirectory(prefix="workflow-kit-fetch-") as temp:
        directory = pathlib.Path(temp)
        _resolve_tag(directory, pin, remote)
        entries = _tree_entries(directory, pin)
        _require_role_sources(entries, pin, hosts)
        _require_permission_sources(entries, pin, reads)
        if skills.COMPONENT not in components:
            optional.extend(
                path for path in roles.rules(hosts) if path in entries
            )
        elif hosts:
            optional.extend(skills.sources(entries))
        objects = _selected_objects(entries, optional)
        return {
            path: _git(directory, "cat-file", "blob", object_id)
            for path, object_id in objects.items()
        }

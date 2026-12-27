"""Map release files to installed files."""

import re

from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import releases
from workflow_kit.manager import roles
from workflow_kit.manager import skills

# A guide or template named from the project root. URLs, paths below other
# folders and paths already in the kit's folder do not match.
_KIT_REFERENCE = re.compile(rb"(?<![\w./-])workflow/(?=[\w/-]+\.md\b)")
# These name guides from the project root. Other files use relative links.
_ROOT_REFERENCES = (
    *releases.WORKER_TEMPLATES,
    *releases.GITHUB_TEMPLATES,
    "workflow/delegation.md",
)


def destination_files(
    selection: manifest.Selection, content: dict[str, bytes]
) -> dict[str, bytes]:
    """Map exactly the selected release files to their installed locations.

    Returns:
        All desired file contents, at their selected destinations.

    Raises:
        manifest.ProjectError: The release content does not match the selection.
        roles.RoleError: The release's role source or a template is invalid.
        skills.SkillError: The release has a skill that is not allowed.
        permissions.PermissionSourceError: The release's list of GitHub reads
            or the hook script is invalid.
    """
    paths = manifest.selected_paths(selection)
    skill_sources: tuple[str, ...] = ()
    if not selection.local:
        paths.update(
            (source, target)
            for source, target in roles.rules(selection.hosts).items()
            if source in content
        )
    elif selection.hosts:
        skill_sources = skills.sources(content)
    readers = selection.hosts if selection.github_reads else ()
    if set(content) != {
        *paths,
        *roles.sources(selection.hosts),
        *permissions.sources(readers),
        *skill_sources,
    }:
        raise manifest.ProjectError(
            "Release files do not match the selected components."
        )
    files = {
        target: (
            _adapt_references(content[source])
            if source in _ROOT_REFERENCES
            else content[source]
        )
        for source, target in paths.items()
    }
    for target, data in roles.render(selection.hosts, content).items():
        files[target] = _adapt_references(data)
    skills.check({source: content[source] for source in skill_sources})
    web = (
        f"https://github.com/{releases.REPOSITORY}/blob/{selection.pin.commit}"
    )
    for target, source in skills.destinations(
        selection.hosts, skill_sources
    ).items():
        files[target] = skills.link_uninstalled_guides(
            _adapt_references(content[source]), web
        )
    files.update(permissions.render(readers, content))
    return files


def _adapt_references(data: bytes) -> bytes:
    """Route project-root references to guides and templates to the kit.

    Returns:
        The adapted bytes.
    """
    return _KIT_REFERENCE.sub(f"{manifest.KIT}/workflow/".encode(), data)

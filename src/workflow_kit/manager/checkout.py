"""Create roles in a Workflow Kit checkout."""

from collections.abc import Collection

from workflow_kit.manager import folders
from workflow_kit.manager import manifest
from workflow_kit.manager import permissions
from workflow_kit.manager import project
from workflow_kit.manager import roles
from workflow_kit.manager import transaction


def plan_checkout_roles(
    target: project.Project, *, github_reads: bool | None = None
) -> transaction.Plan:
    """Preview each offered host's roles from this Workflow Kit checkout.

    Args:
        target: The checkout.
        github_reads: Whether to have the GitHub read permission files.
            None keeps to the ones that exist.

    Returns:
        A plan that changes only the kit's role and permission files.

    Raises:
        manifest.ProjectError: This is not a Workflow Kit checkout, or a
            link or special file is in the way.
    """
    transaction.require_idle(target.root)
    hosts = roles.offered()
    files = roles.render(hosts, checkout_sources(target, roles.sources(hosts)))
    for host in hosts:
        folders.require_unlinked(target.root, roles.folder(host))
    states = {path: target.read(path) for path in files}
    wanted = []
    for path in permissions.destinations(hosts):
        try:
            states[path] = target.read(path)
        except manifest.ProjectError:
            if github_reads is None:
                continue  # The kit writes no file behind a link.
            raise
        if github_reads or (github_reads is None and states[path]):
            wanted.append(path)
    if wanted:
        sources = checkout_sources(target, permissions.sources(hosts))
        rendered = permissions.render(hosts, sources)
        files.update((path, rendered[path]) for path in wanted)
    return transaction.Plan(
        target.root,
        tuple(
            transaction.Change(
                path,
                state,
                project.with_contents(state, files[path])
                if path in files
                else None,
            )
            for path, state in states.items()
        ),
    )


def checkout_sources(
    target: project.Project, paths: Collection[str]
) -> dict[str, bytes]:
    """Read sources from the working copy of a Workflow Kit checkout.

    Returns:
        Contents by path.

    Raises:
        manifest.ProjectError: A source is missing.
    """
    contents = {}
    for path in paths:
        source = transaction.read(target.root, path)
        if source is None:
            raise manifest.ProjectError(
                f"No {path} here. Run this from a Workflow Kit checkout. "
                "In your own project, use workflow-kit init --host."
            )
        contents[path] = source.data
    return contents

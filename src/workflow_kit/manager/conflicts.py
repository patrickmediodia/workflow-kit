"""Find roles that conflict with kit roles."""

from collections.abc import Collection, Iterator
import pathlib
import tomllib

from workflow_kit.manager import folders
from workflow_kit.manager import manifest
from workflow_kit.manager import roles
from workflow_kit.manager import transaction


def check_role_conflicts(
    root: pathlib.Path,
    selection: manifest.Selection,
    files: Collection[str],
    owned: Collection[str],
) -> None:
    """Reject unmanaged declarations of the roles among the new files.

    Raises:
        manifest.ProjectError: A role conflicts or cannot be inspected.
    """
    names = roles.names(selection.hosts, files)
    if "codex" in selection.hosts:
        _check_registered_roles(root, names)
    for host in selection.hosts:
        for path in _role_files(root, host):
            if path in owned:
                continue
            state = transaction.read(root, path)
            if state is None:
                continue
            try:
                name = roles.HOSTS[host].declared_name(state.data)
            except ValueError as error:
                raise manifest.ProjectError(
                    f"Could not read the role name in {path}: {error}. "
                    f"Fix or remove it, or choose hosts without {host}."
                ) from error
            if name in names:
                raise manifest.ProjectError(_role_conflict(path, name, host))


def _role_files(root: pathlib.Path, host: str) -> Iterator[str]:
    """Find a host's role files, including those in subfolders.

    Yields:
        Project-relative paths.

    Raises:
        manifest.ProjectError: A link could hide roles from this check.
    """
    folders.require_unlinked(root, roles.folder(host))
    settings = roles.HOSTS[host]
    if not transaction.directory_exists(root, settings.directory):
        return
    for path in sorted((root / settings.directory).rglob("*")):
        relative = path.relative_to(root).as_posix()
        is_role = path.suffix == settings.suffix
        if path.is_symlink() and (is_role or path.is_dir()):
            raise manifest.ProjectError(
                folders.describe_link(relative, "roles")
            )
        if is_role and not path.is_dir():
            yield relative


def _role_conflict(path: str, name: str, host: str) -> str:
    """Describe an unmanaged role that would compete with a kit role.

    Returns:
        The error message.
    """
    return (
        f'{path} already defines the role "{name}". '
        f"Rename or remove it, or choose hosts without {host}."
    )


def _check_registered_roles(root: pathlib.Path, names: Collection[str]) -> None:
    """Check role declarations in the project's Codex configuration.

    Raises:
        manifest.ProjectError: A kit role is registered or the file is invalid.
    """
    path = ".codex/config.toml"
    state = transaction.read(root, path)
    if state is None:
        return
    try:
        agents = tomllib.loads(state.data.decode("utf-8")).get("agents")
    except ValueError as error:
        raise manifest.ProjectError(
            f"Could not read {path}: {error}. "
            "Fix it, or choose hosts without codex."
        ) from error
    if isinstance(agents, dict):
        for name in agents:
            if name in names:
                raise manifest.ProjectError(_role_conflict(path, name, "codex"))

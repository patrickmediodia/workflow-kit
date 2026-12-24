"""Check a recorded installation of the v0.3.0 release.

The fixture holds the release's role sources and the manifest of a project with
its templates, GitHub files and both hosts. Never regenerate it. A failure means
that the manager reports the unedited files of such a project as edited, or
rewrites its manifest.
"""

import pathlib

import pytest

from workflow_kit.manager import manifest
from workflow_kit.manager import project
from workflow_kit.manager import releases
from workflow_kit.manager import roles

_FIXTURE = pathlib.Path(__file__).parent / "fixtures/roles/v0.3.0"


@pytest.fixture
def recorded() -> bytes:
    """Read the recorded manifest.

    Returns:
        The exact bytes.
    """
    return (_FIXTURE / "manifest.json").read_bytes()


def test_manifest_round_trips(recorded: bytes) -> None:
    """Parsing and encoding the manifest keeps its exact bytes."""
    installed = manifest.parse(recorded)
    assert installed.previous is not None
    assert not installed.selection.local_roles
    assert installed.encode() == recorded


def test_released_roles_keep_their_bytes(recorded: bytes) -> None:
    """The release's sources render to the checksums in the manifest."""
    installed = manifest.parse(recorded)
    hosts = installed.selection.hosts
    assert hosts == ("codex", "claude")
    # The guides only identify the layout, so their text does not matter.
    content = dict.fromkeys(releases.LAYOUTS[-1], b"")
    content.update(
        (path, (_FIXTURE / path).read_bytes()) for path in roles.sources(hosts)
    )
    selection = manifest.Selection(installed.selection.pin, hosts)

    files = project.destination_files(selection, content)

    rendered = {
        path: manifest.digest(data)
        for path, data in files.items()
        if roles.names(hosts, (path,))
    }
    assert len(rendered) == 16
    assert rendered == {
        path: checksum
        for path, checksum in installed.checksums.items()
        if roles.names(hosts, (path,))
    }

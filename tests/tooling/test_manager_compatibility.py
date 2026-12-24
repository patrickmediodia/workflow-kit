"""Check that later commands keep what the v0.3.0 command installed.

The fixture holds the role sources of the v0.3.0 release and the manifest that
its command wrote in a project with every component of that release. Never
regenerate it. A failure means that existing installations would no longer
match the release they were installed from.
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
    """Read the manifest that the v0.3.0 command wrote.

    Returns:
        The exact bytes.
    """
    return (_FIXTURE / "manifest.json").read_bytes()


def test_manifest_round_trips(recorded: bytes) -> None:
    """A manifest written before local roles keeps its exact bytes."""
    installed = manifest.parse(recorded)
    assert installed.previous is not None
    assert not installed.selection.local_roles
    assert installed.encode() == recorded


def test_released_roles_keep_their_bytes(recorded: bytes) -> None:
    """A released source renders to the checksums recorded at the time."""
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

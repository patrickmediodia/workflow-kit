"""Shared monitor fixtures."""

from collections.abc import Iterator
import pathlib

import pytest

from workflow_kit.tracking.persistence import storage


@pytest.fixture
def state_writer(tmp_path: pathlib.Path) -> Iterator[storage.StateWriter]:
    """Publish test data through one writer for the test's lifetime."""
    with storage.StateStore(tmp_path).writer() as owner:
        yield owner

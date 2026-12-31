"""Share the saved made-up runs between monitor tests."""

import pathlib

import pytest

from tests.monitoring import step_samples


@pytest.fixture(scope="module")
def states_root(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """Save the made-up runs once for each module, since no test changes them.

    Returns:
        The state root that holds them.
    """
    root = tmp_path_factory.mktemp("states") / "state"
    step_samples.save(root)
    return root

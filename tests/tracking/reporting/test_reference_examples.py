"""Run the examples in the reporting reference."""

import json
import pathlib
import re
import subprocess
import sys

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

_REFERENCE = pathlib.Path(__file__).parents[3] / "docs/monitor/reporting.md"


def test_documented_examples_are_valid_records() -> None:
    """The reference's examples parse, and its report fits its manifest."""
    blocks = re.findall(
        r"^```json\n(.*?)^```", _REFERENCE.read_text(), re.MULTILINE | re.DOTALL
    )
    manifest_example, report_example = (json.loads(block) for block in blocks)
    manifest = records.parse_manifest(manifest_example)
    report = records.parse_report(report_example)
    parent, assignment = next(manifest.iter_tasks())
    assert transitions.match_report(manifest, parent, assignment, report)


def test_documented_python_example_runs(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reference's example runs as written and starts a new attempt."""
    (example,) = re.findall(
        r"^```python\n(.*?)^```",
        _REFERENCE.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    store = named_support.state_store(tmp_path)
    monkeypatch.setenv(storage.ROOT_ENV, str(store.root))
    with monitor_support.server(store):
        for args in (
            named_support.new("create", "verify", "issue-12"),
            named_support.on("record start", "verify", "issue-12"),
        ):
            assert named_support.run(store, *args) == 0
        subprocess.run([sys.executable, "-c", example], check=True, timeout=20)
    run = named_support.saved(store, "issue-12")
    assert [task.revision for _, task in run.manifest.iter_tasks()] == [2]

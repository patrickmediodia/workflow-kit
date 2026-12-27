"""Names continue a run that the commands with JSON files recorded."""

import json
import pathlib

from tests import monitor_support
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from workflow_kit.tracking.state import records


def test_continue_by_name_and_verify(tmp_path: pathlib.Path) -> None:
    """Old and new commands read and extend the same saved run."""
    store = named_support.state_store(tmp_path)
    manifest = support.new_manifest("r", 2)
    handoff = support.handoff_report(manifest)
    source = tmp_path / "update.json"
    with monitor_support.server(store):
        source.write_text(json.dumps(records.manifest_data(manifest)))
        assert named_support.run(store, "manifest", str(source)) == 0
        source.write_text(json.dumps(records.report_data(handoff)))
        assert named_support.run(store, "publish", str(source)) == 0
        args = named_support.on("record start", "task1")
        assert named_support.run(store, *args) == 0
        assert support.verify_cli(store.root, handoff).returncode == 0
        args = named_support.on("retry", "task0")
        assert named_support.run(store, *args) == 0
    run = named_support.saved(store)
    assert [report.task_id for report in run.reports] == ["task1"]
    assert run.retired_ids == {handoff.assignment_id}
    assert run.manifest.parents[0].title == "Parent"

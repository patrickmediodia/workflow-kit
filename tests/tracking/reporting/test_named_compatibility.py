"""Names continue a run that a caller with its own IDs recorded."""

import pathlib

from tests import monitor_support
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from workflow_kit.tracking.reporting import writer


def test_continue_a_run_by_name(tmp_path: pathlib.Path) -> None:
    """The commands read and extend a run that they did not create."""
    store = named_support.state_store(tmp_path)
    manifest = support.new_manifest("r", 2)
    handoff = support.handoff_report(manifest)
    with monitor_support.server(store):
        writer.publish(store, manifest)
        writer.publish(store, handoff)
        args = named_support.on("record start", "task1")
        assert named_support.run(store, *args) == 0
        args = named_support.on("retry", "task0")
        assert named_support.run(store, *args) == 0
    run = named_support.saved(store)
    assert [report.task_id for report in run.reports] == ["task1"]
    assert run.retired_ids == {handoff.assignment_id}
    assert run.manifest.parents[0].title == "Parent"

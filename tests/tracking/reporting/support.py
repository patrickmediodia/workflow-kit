"""Help the reporting tests build runs, save records and run commands."""

from collections.abc import Callable, Iterator
import contextlib
import json
import os
import pathlib
import subprocess
import sys
from unittest import mock
import uuid

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def new_manifest(run_id: str = "run", count: int = 1) -> models.Manifest:
    """Allocate a manifest whose tasks have fresh attempt IDs.

    Returns:
        A manifest of one parent with the requested number of tasks.
    """
    tasks = tuple(
        models.Assignment(
            f"task{i}", f"Task {i}", str(uuid.uuid4()), 1, "worker"
        )
        for i in range(count)
    )
    return models.Manifest(
        run_id, 1, (models.Parent("parent", "Parent", tasks),)
    )


def handoff_report(manifest: models.Manifest, index: int = 0) -> models.Report:
    """Report a completed handoff for one task of the manifest.

    Returns:
        The first report of that attempt.
    """
    parent = manifest.parents[0]
    task = parent.tasks[index]
    return models.Report(
        manifest.run_id,
        parent.parent_id,
        task.task_id,
        task.assignment_id,
        task.revision,
        1,
        models.Progress.DONE,
        models.Event.HANDOFF,
        "2026-12-20T12:00:00+00:00",
        summary="Checked work",
        handoff=models.Handoff.COMPLETED,
        evidence=("check output",),
    )


@contextlib.contextmanager
def lost_acknowledgment() -> Iterator[None]:
    """Publish each update, then lose its confirmation."""
    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        publish(destination, update)
        raise TimeoutError("Lost acknowledgment")

    with mock.patch.object(writer, "publish", lose_ack):
        yield


def command(
    root: pathlib.Path, *args: str, bin_dir: pathlib.Path | None = None
) -> list[str]:
    """Build a report command for an installation, by default this one.

    Returns:
        The program path and its arguments.
    """
    if bin_dir is None:
        bin_dir = pathlib.Path(sys.executable).parent
    return [
        str(bin_dir / "workflow-monitor-report"),
        "--root",
        str(root),
        *args,
    ]


def run_report(
    root: pathlib.Path, *args: str, bin_dir: pathlib.Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the report command against a state root.

    A named installation runs outside the checkout and its import path.

    Returns:
        The finished process with its captured output.
    """
    return subprocess.run(
        command(root, *args, bin_dir=bin_dir),
        cwd=root.parent if bin_dir is not None else None,
        env=outside_environment() if bin_dir is not None else None,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def synced_save(
    work: pathlib.Path,
) -> Callable[[host.AttemptRecord], None]:
    """Keep a host's attempt record durably in one file.

    Returns:
        The save callback, which replaces the file's record.
    """

    def save(record: host.AttemptRecord) -> None:
        with work.open("w", encoding="utf-8") as destination:
            json.dump(host.record_data(record), destination)
            destination.flush()
            os.fsync(destination.fileno())

    return save


def outside_environment() -> dict[str, str]:
    """Copy the environment without the import path.

    Returns:
        The variables for a process that imports only installed packages.
    """
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    return env


def verify_cli(
    root: pathlib.Path, handoff: models.Report
) -> subprocess.CompletedProcess[str]:
    """Verify the handoff that a report identifies, through the command.

    Returns:
        The finished verify process.
    """
    return run_report(
        root,
        "verify",
        "--run-id",
        handoff.run_id,
        "--parent-id",
        handoff.parent_id,
        "--task-id",
        handoff.task_id,
        "--assignment-id",
        handoff.assignment_id,
        "--revision",
        str(handoff.revision),
        "--sequence",
        str(handoff.sequence),
    )

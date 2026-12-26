"""Measure local monitor latency through JSON and a real Linux PTY."""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import importlib.metadata
import itertools
import json
import math
import os
import pathlib
import platform
import signal
import subprocess
import sys
import tempfile
import time
import uuid

from scripts.monitor.benchmarks import reader
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

SNAPSHOT_BYTES = 2048
UPDATE_COUNT = 100
BURST_WRITES = 500
BURST_SECONDS = 2
IDLE_SECONDS = 60
RECOVERY_WRITES = 10
TASK_COUNTS = (100, 1000)
TRIALS = 3

BUDGETS = {
    100: (1.0, 0.200, 0.01, 1.0, 2.0),
    1000: (3.0, 0.350, 0.01, 2.0, 5.0),
}
METRICS = (
    "startup_seconds",
    "p95_update_seconds",
    "idle_cpu_core_fraction",
    "burst_settle_seconds",
    "recovery_seconds",
)


def _timestamp() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


def _seed(
    root: pathlib.Path, count: int, *, owner: storage.StateWriter
) -> list[models.Report]:
    tasks = tuple(
        models.Assignment(
            f"task-{index:04}",
            f"task-{index:04}",
            str(uuid.uuid4()),
            1,
            reader.ASSIGNMENT_OWNER,
        )
        for index in range(count)
    )
    if not tasks:
        raise ValueError("Seed at least one task")
    groups = tuple(reader.PARENT_TITLES.items())[:count]
    parents = []
    for index, (parent_id, title) in enumerate(groups):
        start = index * count // len(groups)
        end = (index + 1) * count // len(groups)
        parents.append(models.Parent(parent_id, title, tasks[start:end]))
    manifest = models.Manifest(
        reader.RUN_ID, reader.MANIFEST_REVISION, tuple(parents)
    )
    reports = []
    for parent, task in manifest.iter_tasks():
        report = models.Report(
            reader.RUN_ID,
            parent.parent_id,
            task.task_id,
            task.assignment_id,
            1,
            1,
            models.Progress.RUNNING,
            models.Event.START,
            _timestamp(),
            evidence=("",),
            summary="Benchmark start",
        )
        unpadded_size = len(
            storage._encode_json(
                records.report_data(report), models.MAX_REPORT_BYTES
            )
        )
        report = dataclasses.replace(
            report, evidence=("x" * (SNAPSHOT_BYTES - unpadded_size),)
        )
        reports.append(report)
    if owner.write_manifest(manifest) != manifest:
        raise RuntimeError("Benchmark manifest confirmation mismatch")
    for batch in itertools.batched(reports, storage.MAX_BATCH_SIZE):
        if owner.commit_batch(batch) != batch:
            raise RuntimeError("Benchmark seed commit mismatch")
    if any(
        len(
            storage._encode_json(
                records.report_data(report), models.MAX_REPORT_BYTES
            )
        )
        != SNAPSHOT_BYTES
        for report in reports
    ):
        raise RuntimeError("Unexpected seeded report size")
    # Warm the filesystem cache without warming any monitor instance.
    (root / reader.RUN_ID / models.STATE_NAME).read_bytes()
    return reports


@dataclasses.dataclass(frozen=True)
class _Step:
    """The event, progress and outcome that the next report records."""

    event: models.Event
    progress: models.Progress
    handoff: models.Handoff | None = None


def _write_next(
    reports: list[models.Report],
    index: int,
    step: _Step,
    *,
    owner: storage.StateWriter,
) -> float:
    previous = reports[index]
    report = dataclasses.replace(
        previous,
        sequence=previous.sequence + 1,
        event=step.event,
        progress=step.progress,
        handoff=step.handoff,
        updated_at=_timestamp(),
    )
    if owner.write_report(report) != report:
        raise RuntimeError("Benchmark update confirmation mismatch")
    saved = time.monotonic()
    reports[index] = report
    return saved


def _update(
    reports: list[models.Report], index: int, *, owner: storage.StateWriter
) -> float:
    running = reports[index].progress is models.Progress.BLOCKED
    step = _Step(
        models.Event.RESUME if running else models.Event.BLOCK,
        models.Progress.RUNNING if running else models.Progress.BLOCKED,
    )
    return _write_next(reports, index, step, owner=owner)


def _finish(
    reports: list[models.Report], index: int, *, owner: storage.StateWriter
) -> float:
    step = _Step(
        models.Event.HANDOFF, models.Progress.DONE, models.Handoff.COMPLETED
    )
    return _write_next(reports, index, step, owner=owner)


def _expected_manifest(reports: list[models.Report]) -> models.Manifest:
    parents = tuple(
        models.Parent(
            parent_id,
            reader.PARENT_TITLES[parent_id],
            tuple(
                models.Assignment(
                    report.task_id,
                    report.task_id,
                    report.assignment_id,
                    report.revision,
                    reader.ASSIGNMENT_OWNER,
                )
                for report in group
            ),
        )
        for parent_id, group in itertools.groupby(
            reports, key=lambda report: report.parent_id
        )
    )
    return models.Manifest(reader.RUN_ID, reader.MANIFEST_REVISION, parents)


def _disk_matches(root: pathlib.Path, reports: list[models.Report]) -> bool:
    run = storage.StateStore(root).read_run(reader.RUN_ID)
    if run is None or run.manifest != _expected_manifest(reports):
        return False
    actual = {report.assignment_id: report for report in run.reports}
    expected = {report.assignment_id: report for report in reports}
    return actual == expected


def _process_stats(pid: int) -> list[str]:
    return (
        pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    )


def _cpu_seconds(pid: int) -> float:
    # Linux procfs reports process user and system CPU ticks.
    fields = _process_stats(pid)
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def _startup_seconds(
    observation: reader.Observation, reports: list[models.Report]
) -> float:
    return (
        observation.await_state(lambda: observation.matches(reports))
        - observation.started_at
    )


def _update_latencies(
    observation: reader.Observation,
    reports: list[models.Report],
    *,
    owner: storage.StateWriter,
) -> list[float]:
    latency = []
    # Allow native watch registration following the initial scan.
    time.sleep(0.2)
    for _ in range(UPDATE_COUNT):
        saved = _update(reports, 0, owner=owner)
        seen = observation.await_state(lambda: observation.matches(reports))
        latency.append(max(0.0, seen - saved))
    return latency


def _idle_cpu_fraction(
    observation: reader.Observation, idle_seconds: float
) -> float:
    idle_cpu_start = _cpu_seconds(observation.process.pid)
    idle_start = time.monotonic()
    time.sleep(idle_seconds)
    return (_cpu_seconds(observation.process.pid) - idle_cpu_start) / (
        time.monotonic() - idle_start
    )


def _burst_seconds(
    observation: reader.Observation,
    reports: list[models.Report],
    *,
    owner: storage.StateWriter,
) -> tuple[float, float]:
    """Write a burst of updates and wait until all of them are visible.

    Returns:
        The seconds the writes took, then the seconds from the last save until
        the final state was visible.
    """
    task_count = len(reports)
    burst_start = time.monotonic()
    saved = burst_start
    completions = min(BURST_WRITES, task_count - RECOVERY_WRITES)
    progress_writes = BURST_WRITES - completions
    for index in range(BURST_WRITES):
        target = burst_start + BURST_SECONDS * (index + 1) / BURST_WRITES
        time.sleep(max(0.0, target - time.monotonic()))
        if index < progress_writes:
            # Preserve progress until the monotonic completion phase.
            step = _Step(models.Event.PROGRESS, models.Progress.RUNNING)
            saved = _write_next(reports, index % task_count, step, owner=owner)
        else:
            # Each completion increases the done count on a distinct task.
            # The final aggregate requires every progress transition.
            saved = _finish(
                reports,
                RECOVERY_WRITES + index - progress_writes,
                owner=owner,
            )
    duration = saved - burst_start
    settle = max(
        0.0,
        observation.await_state(lambda: observation.matches(reports)) - saved,
    )
    return duration, settle


def _recovery_seconds(
    observation: reader.Observation,
    reports: list[models.Report],
    *,
    owner: storage.StateWriter,
) -> float:
    # Suppress native notifications before saving the recovery workload.
    # The signal releases the watcher with an empty batch, forcing a scan.
    observation.suppress_notifications()
    for index in range(RECOVERY_WRITES):
        _finish(reports, index, owner=owner)
    recovery_start = time.monotonic()
    observation.process.send_signal(signal.SIGUSR1)
    return (
        observation.await_state(lambda: observation.matches(reports))
        - recovery_start
    )


def _trial(
    root: pathlib.Path,
    task_count: int,
    *,
    owner: storage.StateWriter,
    headless: bool,
    idle_seconds: float,
) -> dict[str, object]:
    reports = _seed(root, task_count, owner=owner)
    observation = reader.Observation(root, headless=headless)
    try:
        startup = _startup_seconds(observation, reports)
        latency = _update_latencies(observation, reports, owner=owner)
        idle = _idle_cpu_fraction(observation, idle_seconds)
        burst_duration, burst = _burst_seconds(
            observation, reports, owner=owner
        )
        recovered = _recovery_seconds(observation, reports, owner=owner)
        final_rows = observation.verify_final_rows(reports)
        disk_matches = _disk_matches(root, reports)
        p95 = sorted(latency)[math.ceil(0.95 * len(latency)) - 1]
        measurements = (startup, p95, idle, burst, recovered)
        return {
            **dict(zip(METRICS, measurements, strict=True)),
            "isolated_update_seconds": latency,
            "actual_burst_duration_seconds": burst_duration,
            "full_idle_sample": idle_seconds >= IDLE_SECONDS,
            "disk_matches": disk_matches,
            "rendered_or_headless_matches": final_rows,
            "budget_pass": {
                metric: measured <= limit
                for metric, measured, limit in zip(
                    METRICS, measurements, BUDGETS[task_count], strict=True
                )
            },
        }
    finally:
        observation.close()


def _environment(parent: pathlib.Path) -> dict[str, object]:
    return {
        "platform": platform.platform(),
        "python": sys.version,
        "cpu": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "cpuinfo": next(
            (
                line
                for line in pathlib.Path("/proc/cpuinfo")
                .read_text()
                .splitlines()
                if line.startswith("model name")
            ),
            "Unavailable",
        ),
        "storage": records._object(
            json.loads(
                subprocess.check_output(
                    ["findmnt", "-J", "-T", str(parent)], text=True
                )
            )
        ),
        "watchfiles": importlib.metadata.version("watchfiles"),
        "textual": importlib.metadata.version("textual"),
        "pyte": importlib.metadata.version("pyte"),
        "terminal_dimensions": [reader.WIDTH, reader.HEIGHT],
        "seed_record_bytes": SNAPSHOT_BYTES,
        "isolated_updates": UPDATE_COUNT,
        "burst_writes": BURST_WRITES,
        "target_burst_seconds": BURST_SECONDS,
        "recovery_writes": RECOVERY_WRITES,
        "recovery_method": "SIGUSR1 rescan with native notifications held",
        "writer_method": (
            "Exclusive StateWriter for the trial; bounded seed batches and "
            "individual validated, durable run image replacements"
        ),
    }


def main() -> None:
    """Run default full workloads, writing individual trials as JSON lines."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=pathlib.Path, required=True)
    parser.add_argument(
        "--tasks", type=int, nargs="+", choices=TASK_COUNTS, default=TASK_COUNTS
    )
    parser.add_argument("--trials", type=int, default=TRIALS)
    parser.add_argument(
        "--mode", choices=("both", "headless", "terminal"), default="both"
    )
    parser.add_argument("--idle-seconds", type=float, default=IDLE_SECONDS)
    args = parser.parse_args()
    if args.trials <= 0 or args.idle_seconds <= 0:
        parser.error("Trials and idle duration must be positive.")
    parent = args.parent.resolve(strict=True)
    print(json.dumps({"environment": _environment(parent)}), flush=True)
    modes = {"both": (True, False), "headless": (True,), "terminal": (False,)}[
        args.mode
    ]
    for count in args.tasks:
        for number in range(1, args.trials + 1):
            for headless in modes:
                with tempfile.TemporaryDirectory(
                    prefix="workflow-benchmark-", dir=parent
                ) as directory:
                    root = pathlib.Path(directory) / "state"
                    with storage.StateStore(root).writer() as owner:
                        data = _trial(
                            root,
                            count,
                            owner=owner,
                            headless=headless,
                            idle_seconds=args.idle_seconds,
                        )
                print(
                    json.dumps(
                        {
                            "task_count": count,
                            "trial": number,
                            "mode": "headless" if headless else "terminal",
                            "idle_seconds": args.idle_seconds,
                            **data,
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    main()

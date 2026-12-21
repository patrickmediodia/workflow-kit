"""Measure local monitor latency through JSON and a real Linux PTY."""

from __future__ import annotations

import argparse
import collections
from collections.abc import Callable
import dataclasses
import datetime
import fcntl
import functools
import hashlib
import importlib.metadata
import json
import math
import os
import pathlib
import platform
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
from typing import cast

import observe
import pyte

from workflow_monitor import state
from workflow_monitor import storage

RUN_ID = "benchmark"
WIDTH = 120
HEIGHT = 40
SNAPSHOT_BYTES = 2048
UPDATE_COUNT = 100
BURST_WRITES = 500
BURST_SECONDS = 2
IDLE_SECONDS = 60
WAIT_TIMEOUT = 20
RECOVERY_WRITES = 10
TASK_COUNTS = (100, 1000)
TRIALS = 3
PROGRESSES = tuple(state.Progress)
DOWN = b"\x1b[B"
TOP = b"\x1b[1;5H"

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


def _counts(reports: list[state.Report]) -> tuple[int, ...]:
    count = collections.Counter(report.progress for report in reports)
    return tuple(count[progress] for progress in PROGRESSES)


def _timestamp() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


def _seed(root: pathlib.Path, count: int) -> list[state.Report]:
    tasks = tuple(
        state.Assignment(
            f"task-{index:04}",
            f"task-{index:04}",
            f"attempt-{index:04}",
            1,
            "worker",
        )
        for index in range(count)
    )
    store = storage.StateStore(root)
    store.write_manifest(
        state.Manifest(
            RUN_ID, 1, (state.Parent("deliverable", "Deliverable", tasks),)
        )
    )
    reports = []
    for task in tasks:
        report = state.Report(
            RUN_ID,
            "deliverable",
            task.task_id,
            task.assignment_id,
            1,
            1,
            state.Progress.RUNNING,
            state.Event.START,
            _timestamp(),
            evidence=("",),
        )
        unpadded_size = len(
            storage._encode_json(
                state.report_data(report), state.MAX_REPORT_BYTES
            )
        )
        report = dataclasses.replace(
            report, evidence=("x" * (SNAPSHOT_BYTES - unpadded_size),)
        )
        store.write_report(report)
        reports.append(report)
    sizes = {
        (root / RUN_ID / f"{report.assignment_id}.json").stat().st_size
        for report in reports
    }
    if sizes != {SNAPSHOT_BYTES}:
        raise RuntimeError(f"Unexpected seeded report sizes: {sizes}")
    # Warm the filesystem cache without warming any monitor instance.
    for path in (root / RUN_ID).iterdir():
        path.read_bytes()
    return reports


def _publish_fixture(root: pathlib.Path, report: state.Report) -> None:
    """Publish a validated synthetic update using the production disk format.

    The private benchmark run has one writer, a fixed manifest and seeded
    watermark markers. The caller generates strictly increasing sequences.
    Avoid repeated manifest validation and fsync to isolate monitor latency,
    while preserving the real writer's lock and atomic replacement order.
    """
    value = state.parse_report(state.report_data(report))
    raw = storage._encode_json(state.report_data(value), state.MAX_REPORT_BYTES)
    watermark = storage._encode_json(
        {
            "run_id": value.run_id,
            "parent_id": value.parent_id,
            "task_id": value.task_id,
            "assignment_id": value.assignment_id,
            "revision": value.revision,
            "sequence": value.sequence,
            "digest": hashlib.sha256(raw).hexdigest(),
        },
        storage._MAX_WATERMARK_BYTES,
    )
    directory = root / value.run_id
    records = (
        (f"{storage.WATERMARK_PREFIX}{value.assignment_id}", watermark),
        (f"{value.assignment_id}.json", raw),
    )
    # Reuse the production directory lock, so the reader cannot observe the
    # watermark and snapshot during the interval between replacements.
    with storage.StateStore(root)._run(value.run_id) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        for name, data in records:
            with tempfile.NamedTemporaryFile(
                dir=directory, prefix=".", suffix=".tmp", delete=False
            ) as output:
                temporary = pathlib.Path(output.name)
                output.write(data)
            try:
                temporary.replace(directory / name)
            finally:
                temporary.unlink(missing_ok=True)


def _write_next(
    root: pathlib.Path,
    reports: list[state.Report],
    index: int,
    *,
    event: state.Event,
    progress: state.Progress,
    handoff: state.Handoff | None = None,
) -> float:
    previous = reports[index]
    report = dataclasses.replace(
        previous,
        sequence=previous.sequence + 1,
        event=event,
        progress=progress,
        handoff=handoff,
        updated_at=_timestamp(),
    )
    _publish_fixture(root, report)
    saved = time.monotonic()
    reports[index] = report
    return saved


def _update(
    root: pathlib.Path, reports: list[state.Report], index: int
) -> float:
    running = reports[index].progress is state.Progress.BLOCKED
    return _write_next(
        root,
        reports,
        index,
        event=state.Event.RESUME if running else state.Event.BLOCK,
        progress=state.Progress.RUNNING if running else state.Progress.BLOCKED,
    )


def _finish(
    root: pathlib.Path, reports: list[state.Report], index: int
) -> float:
    return _write_next(
        root,
        reports,
        index,
        event=state.Event.HANDOFF,
        progress=state.Progress.DONE,
        handoff=state.Handoff.COMPLETED,
    )


def _disk_matches(root: pathlib.Path, reports: list[state.Report]) -> bool:
    store = storage.StateStore(root)
    manifest = store.read_manifest(RUN_ID)
    if manifest is None or sum(1 for _ in manifest.iter_tasks()) != len(
        reports
    ):
        return False
    expected = {report.assignment_id: report for report in reports}
    # The manifest is fixed, and the only writer is idle at final comparison.
    # Check the assignments and committed snapshot/watermark pairs in one pass.
    return all(
        state.match_report(
            manifest, parent, task, expected.get(task.assignment_id)
        )
        and store.read_report(RUN_ID, task.assignment_id)
        == expected[task.assignment_id]
        for parent, task in manifest.iter_tasks()
    )


def _expected_reports(reports: list[state.Report]) -> dict[str, object]:
    return {
        report.task_id: json.loads(json.dumps(dataclasses.asdict(report)))
        for report in reports
    }


class _ObservationScreen(pyte.Screen):
    """Keep emoji presentation selectors compatible with pyte's grid."""

    def draw(self, data: str) -> None:
        """Preserve the extra cell used by Rich's two-cell running gear."""
        # Pyte stops drawing the rest of a string at VS16. The synthetic
        # reports use ASCII, and the viewer uses VS16 for the running gear.
        # Reserve its second cell with a space while retaining the gear.
        super().draw(data.replace("\ufe0f", " "))


class Observation:
    """Continuously drain output and observe the current rendered state."""

    def __init__(self, root: pathlib.Path, *, headless: bool) -> None:
        """Start the real application or its headless CLI."""
        self.headless = headless
        self.control = root.parent
        self.condition = threading.Condition()
        self.screen = _ObservationScreen(WIDTH, HEIGHT)
        self.stream = pyte.ByteStream(self.screen)
        self.snapshot: dict[str, object] = {}
        self.pending = b""
        self.stopped = threading.Event()
        self.error: Exception | None = None
        self.observed_at = 0.0
        command = [
            sys.executable,
            str(pathlib.Path(__file__).with_name("observe.py")),
            "--root",
            str(root),
        ]
        self.started_at = time.monotonic()
        if headless:
            self.process = subprocess.Popen(
                [*command, "--headless"], stdout=subprocess.PIPE
            )
            assert self.process.stdout is not None
            self.fd = self.process.stdout.fileno()
        else:
            master, slave = os.openpty()
            fcntl.ioctl(
                slave,
                termios.TIOCSWINSZ,
                struct.pack("HHHH", HEIGHT, WIDTH, 0, 0),
            )
            try:
                self.process = subprocess.Popen(
                    command,
                    stdin=slave,
                    stdout=slave,
                    stderr=slave,
                    env={**os.environ, "TERM": "xterm-256color"},
                    start_new_session=True,
                )
            finally:
                os.close(slave)
            self.fd = master
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        try:
            self._drain()
        except (OSError, ValueError) as error:
            if not self.stopped.is_set():
                with self.condition:
                    self.error = error
                    self.condition.notify_all()

    def _drain(self) -> None:
        while not self.stopped.is_set():
            ready, _, _ = select.select([self.fd], [], [], 0.05)
            if not ready:
                continue
            chunk = os.read(self.fd, 65536)
            if not chunk:
                return
            with self.condition:
                if self.headless:
                    self.pending += chunk
                    last_newline = self.pending.rfind(b"\n")
                    if last_newline == -1:
                        continue
                    lines = self.pending[:last_newline].splitlines()
                    self.pending = self.pending[last_newline + 1 :]
                    self.snapshot = cast(
                        dict[str, object], json.loads(lines[-1])
                    )
                else:
                    self.stream.feed(chunk)
                self.observed_at = time.monotonic()
                self.condition.notify_all()

    def await_state(self, predicate: Callable[[], bool]) -> float:
        """Wait for a predicate on the consumed output."""
        deadline = time.monotonic() + WAIT_TIMEOUT
        with self.condition:
            while not predicate():
                if self.error is not None:
                    raise RuntimeError(
                        "Observation failed:\n" + "\n".join(self.screen.display)
                    ) from self.error
                remaining = deadline - time.monotonic()
                if remaining <= 0 or self.process.poll() is not None:
                    raise RuntimeError(
                        "Timed out awaiting output; last screen:\n"
                        + "\n".join(self.screen.display)
                    )
                self.condition.wait(min(remaining, 0.5))
            return self.observed_at

    def _runs(self) -> list[dict[str, object]]:
        return cast(list[dict[str, object]], self.snapshot.get("runs", []))

    def matches(self, reports: list[state.Report]) -> bool:
        """Compare all headless report data or the visible PTY run counts."""
        if self.headless:
            runs = self._runs()
            if len(runs) != 1 or runs[0]["run_id"] != RUN_ID:
                return False
            expected_counts = dict(
                zip(PROGRESSES, _counts(reports), strict=True)
            )
            if runs[0]["counts"] != expected_counts:
                return False
            tasks = cast(list[dict[str, object]], runs[0]["tasks"])
            actual = {
                task["task_id"]: (
                    cast(dict[str, object], task["report"])["sequence"],
                    task["progress"],
                )
                for task in tasks
            }
            expected = {
                report.task_id: (report.sequence, report.progress)
                for report in reports
            }
            return actual == expected
        counts = r"\s+".join(
            str(value) for value in (*_counts(reports), len(reports))
        )
        header = r"^│\s*Run\s+Planned\s+Running\s+Blocked\s+Done\s+Total\s*│"
        pattern = rf"^│\s*{RUN_ID}\s+{counts}\s*│"
        lines = self.screen.display
        return any(re.search(header, line) for line in lines) and any(
            re.search(pattern, line) for line in lines
        )

    def verify_final_rows(self, reports: list[state.Report]) -> bool:
        """Page through the real terminal task table and compare every row."""
        if self.headless:
            if not self.matches(reports):
                return False
            tasks = cast(list[dict[str, object]], self._runs()[0]["tasks"])
            actual_reports = {task["task_id"]: task["report"] for task in tasks}
            return actual_reports == _expected_reports(reports)
        # The default status groups can hide completed tasks. Confirm the
        # flat workflow mode before navigating, outside measured intervals.
        os.write(self.fd, b"g")
        self.await_state(
            lambda: any(
                line.startswith("┌─ Tasks · Workflow ")
                for line in self.screen.display
            )
        )
        # Run focus is unchanged by the grouping shortcut. Enter focuses the
        # task table. Ctrl+Home selects the first task even if the status view
        # had selected a different one. Confirm each row before moving down.
        os.write(self.fd, b"\r")
        # Enter posts RowSelected, so let its focus change settle first.
        time.sleep(0.2)
        os.write(self.fd, TOP)
        for index, report in enumerate(reports):
            if index:
                os.write(self.fd, DOWN)
            self.await_state(
                functools.partial(self._selected_task_matches, report)
            )
        with self.condition:
            return self.matches(reports)

    def _selected_task_matches(self, report: state.Report) -> bool:
        progress = (
            "⚙  running"
            if report.progress is state.Progress.RUNNING
            else report.progress
        )
        expected = (
            ("Task", report.task_id),
            ("Progress", progress),
            ("Run", report.run_id),
            ("Attempt", report.assignment_id),
            ("Owner", "worker"),
            ("Latest event", report.event),
            ("Handoff", report.handoff or "Unknown"),
        )
        lines = self.screen.display
        return all(
            any(
                re.search(rf"│\s*{label}:\s+{re.escape(value)}\s*│\s*$", line)
                for line in lines
            )
            for label, value in expected
        )

    def suppress_notifications(self) -> None:
        """Wait until the observer stops delivering native notifications."""
        (self.control / observe.RECOVERY_REQUEST).touch()
        deadline = time.monotonic() + WAIT_TIMEOUT
        while not (self.control / observe.RECOVERY_READY).exists():
            if time.monotonic() >= deadline or self.process.poll() is not None:
                raise RuntimeError("Observer did not suspend notifications")
            time.sleep(0.001)

    def close(self) -> None:
        """Stop the application and drain thread, including on trial failure."""
        self.stopped.set()
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.reader.join(timeout=2)
        if self.headless:
            assert self.process.stdout is not None
            self.process.stdout.close()
        else:
            os.close(self.fd)


def _process_stats(pid: int) -> list[str]:
    return (
        pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    )


def _cpu_seconds(pid: int) -> float:
    # Linux procfs reports process user and system CPU ticks.
    fields = _process_stats(pid)
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def _trial(
    root: pathlib.Path, task_count: int, *, headless: bool, idle_seconds: float
) -> dict[str, object]:
    reports = _seed(root, task_count)
    observation = Observation(root, headless=headless)
    try:
        startup = (
            observation.await_state(lambda: observation.matches(reports))
            - observation.started_at
        )
        latency = []
        # Allow native watch registration following the initial scan.
        time.sleep(0.2)
        for _ in range(UPDATE_COUNT):
            saved = _update(root, reports, 0)
            seen = observation.await_state(lambda: observation.matches(reports))
            latency.append(max(0.0, seen - saved))
        idle_cpu_start = _cpu_seconds(observation.process.pid)
        idle_start = time.monotonic()
        time.sleep(idle_seconds)
        idle = (_cpu_seconds(observation.process.pid) - idle_cpu_start) / (
            time.monotonic() - idle_start
        )
        burst_start = time.monotonic()
        saved = burst_start
        completions = min(BURST_WRITES, task_count - RECOVERY_WRITES)
        progress_writes = BURST_WRITES - completions
        for index in range(BURST_WRITES):
            target = burst_start + BURST_SECONDS * (index + 1) / BURST_WRITES
            time.sleep(max(0.0, target - time.monotonic()))
            if index < progress_writes:
                # Preserve progress until the monotonic completion phase.
                saved = _write_next(
                    root,
                    reports,
                    index % task_count,
                    event=state.Event.PROGRESS,
                    progress=state.Progress.RUNNING,
                )
            else:
                # Each completion increases the done count on a distinct task.
                # The final aggregate requires every progress transition.
                saved = _finish(
                    root, reports, RECOVERY_WRITES + index - progress_writes
                )
        burst_duration = saved - burst_start
        burst = max(
            0.0,
            observation.await_state(lambda: observation.matches(reports))
            - saved,
        )
        # Suppress native notifications before saving the recovery workload.
        # The signal releases the watcher with an empty batch, forcing a scan.
        observation.suppress_notifications()
        for index in range(RECOVERY_WRITES):
            _finish(root, reports, index)
        recovery_start = time.monotonic()
        observation.process.send_signal(signal.SIGUSR1)
        recovered = (
            observation.await_state(lambda: observation.matches(reports))
            - recovery_start
        )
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
        "storage": json.loads(
            subprocess.check_output(
                ["findmnt", "-J", "-T", str(parent)], text=True
            )
        ),
        "watchfiles": importlib.metadata.version("watchfiles"),
        "textual": importlib.metadata.version("textual"),
        "pyte": importlib.metadata.version("pyte"),
        "terminal_dimensions": [WIDTH, HEIGHT],
        "seed_record_bytes": SNAPSHOT_BYTES,
        "isolated_updates": UPDATE_COUNT,
        "burst_writes": BURST_WRITES,
        "target_burst_seconds": BURST_SECONDS,
        "recovery_writes": RECOVERY_WRITES,
        "recovery_method": "SIGUSR1 rescan with native notifications held",
        "writer_method": (
            "StateStore.write_report seed; validated synthetic watermark then "
            "snapshot sibling atomic replacements under the production "
            "writer lock (no per-update manifest validation or fsync)"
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
                    data = _trial(
                        pathlib.Path(directory) / "state",
                        count,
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

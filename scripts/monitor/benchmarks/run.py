"""Measure local monitor latency through JSON and a real Linux PTY."""

from __future__ import annotations

import argparse
import collections
from collections.abc import Callable
import dataclasses
import datetime
import fcntl
import functools
import importlib.metadata
import itertools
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
import uuid

import pyte

from scripts.monitor.benchmarks import observe
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

RUN_ID = "benchmark"
MANIFEST_REVISION = 1
ASSIGNMENT_OWNER = "worker"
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
PROGRESSES = tuple(models.Progress)
DOWN = b"\x1b[B"
TOP = b"\x1b[1;5H"
BOTTOM = b"\x1b[1;5F"
PARENT_TITLES = {
    "prepare": "Prepare input",
    "capture": "Capture reports",
    "verify": "Verify results",
    "deliver": "Deliver evidence",
}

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


def _expected_run_name(task_count: int) -> str:
    first_title = next(iter(PARENT_TITLES.values()))
    additional = min(task_count, len(PARENT_TITLES)) - 1
    return f"{first_title} + {additional} more" if additional else first_title


def _counts(reports: list[models.Report]) -> tuple[int, ...]:
    count = collections.Counter(report.progress for report in reports)
    return tuple(count[progress] for progress in PROGRESSES)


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
            ASSIGNMENT_OWNER,
        )
        for index in range(count)
    )
    if not tasks:
        raise ValueError("Seed at least one task")
    groups = tuple(PARENT_TITLES.items())[:count]
    parents = []
    for index, (parent_id, title) in enumerate(groups):
        start = index * count // len(groups)
        end = (index + 1) * count // len(groups)
        parents.append(models.Parent(parent_id, title, tasks[start:end]))
    manifest = models.Manifest(RUN_ID, MANIFEST_REVISION, tuple(parents))
    reports = []
    for parent, task in manifest.iter_tasks():
        report = models.Report(
            RUN_ID,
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
    (root / RUN_ID / models.STATE_NAME).read_bytes()
    return reports


def _write_next(
    reports: list[models.Report],
    index: int,
    *,
    owner: storage.StateWriter,
    event: models.Event,
    progress: models.Progress,
    handoff: models.Handoff | None = None,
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
    if owner.write_report(report) != report:
        raise RuntimeError("Benchmark update confirmation mismatch")
    saved = time.monotonic()
    reports[index] = report
    return saved


def _update(
    reports: list[models.Report], index: int, *, owner: storage.StateWriter
) -> float:
    running = reports[index].progress is models.Progress.BLOCKED
    return _write_next(
        reports,
        index,
        owner=owner,
        event=models.Event.RESUME if running else models.Event.BLOCK,
        progress=models.Progress.RUNNING
        if running
        else models.Progress.BLOCKED,
    )


def _finish(
    reports: list[models.Report], index: int, *, owner: storage.StateWriter
) -> float:
    return _write_next(
        reports,
        index,
        owner=owner,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
    )


def _expected_manifest(reports: list[models.Report]) -> models.Manifest:
    parents = tuple(
        models.Parent(
            parent_id,
            PARENT_TITLES[parent_id],
            tuple(
                models.Assignment(
                    report.task_id,
                    report.task_id,
                    report.assignment_id,
                    report.revision,
                    ASSIGNMENT_OWNER,
                )
                for report in group
            ),
        )
        for parent_id, group in itertools.groupby(
            reports, key=lambda report: report.parent_id
        )
    )
    return models.Manifest(RUN_ID, MANIFEST_REVISION, parents)


def _disk_matches(root: pathlib.Path, reports: list[models.Report]) -> bool:
    run = storage.StateStore(root).read_run(RUN_ID)
    if run is None or run.manifest != _expected_manifest(reports):
        return False
    actual = {report.assignment_id: report for report in run.reports}
    expected = {report.assignment_id: report for report in reports}
    return actual == expected


def _json_equals(actual: object, expected: object) -> bool:
    # JSON comparison distinguishes numbers from booleans and normalizes
    # tuples in the expected dataclasses to arrays.
    return json.dumps(actual, sort_keys=True) == json.dumps(
        expected, sort_keys=True
    )


def _objects(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list) or any(
        not isinstance(item, dict) for item in value
    ):
        return []
    return cast(list[dict[str, object]], value)


def _fields_match(
    record: dict[str, object], expected: dict[str, object]
) -> bool:
    return all(
        type(record.get(key)) is type(value) and record[key] == value
        for key, value in expected.items()
    )


def _task_matches(task: dict[str, object], report: models.Report) -> bool:
    actual_report = task.get("report")
    return (
        isinstance(actual_report, dict)
        and _fields_match(actual_report, {"sequence": report.sequence})
        and _fields_match(
            task,
            {
                "parent_id": report.parent_id,
                "task_id": report.task_id,
                "title": report.task_id,
                "assignment_id": report.assignment_id,
                "revision": report.revision,
                "owner": ASSIGNMENT_OWNER,
                "progress": report.progress.value,
            },
        )
    )


def _expected_reports(reports: list[models.Report]) -> list[dict[str, object]]:
    return [
        records._object(json.loads(json.dumps(records.report_data(report))))
        for report in reports
    ]


def _expected_parents(reports: list[models.Report]) -> list[dict[str, object]]:
    parents = []
    for parent_id, group in itertools.groupby(
        reports, key=lambda report: report.parent_id
    ):
        children = list(group)
        parents.append(
            {
                "parent_id": parent_id,
                "title": PARENT_TITLES[parent_id],
                "task_ids": [report.task_id for report in children],
                "counts": dict(zip(PROGRESSES, _counts(children), strict=True)),
                "total": len(children),
                "blocked_task_ids": [
                    report.task_id
                    for report in children
                    if report.progress == models.Progress.BLOCKED
                ],
            }
        )
    return parents


def _detail_matches(lines: list[str], label: str, value: str) -> bool:
    """Match a complete detail value, including indented wrapped fragments.

    Returns:
        Whether the labeled field has the exact expected value.
    """
    # The details scrollbar can paint a block glyph next to the field.
    lines = [re.sub(r"[▁▂▃▄▅▆▇█](?= │\s*$)", " ", line) for line in lines]
    for index, line in enumerate(lines):
        match = re.search(rf"│\s*{re.escape(label)}:\s+(.+?)\s*│\s*$", line)
        if match is None:
            continue
        fragments = [match[1].strip()]
        for next_line in lines[index + 1 :]:
            continuation = re.search(
                r"│\s{16,}([^\s│][^│]*?)\s*│\s*$", next_line
            )
            if continuation is None:
                break
            fragments.append(continuation[1].strip())
        remaining = value
        for fragment in fragments:
            # Cell padding and spaces at a wrap boundary look identical.
            if not remaining.startswith(fragment):
                return False
            remaining = remaining[len(fragment) :].lstrip()
        return not remaining
    return False


class Observation:
    """Continuously drain output and observe the current rendered state."""

    def __init__(self, root: pathlib.Path, *, headless: bool) -> None:
        """Start the real application or its headless CLI."""
        self.headless = headless
        self.control = root.parent
        self.condition = threading.Condition()
        self.screen = pyte.Screen(WIDTH, HEIGHT)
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
                    line = self.pending[:last_newline].rsplit(b"\n", 1)[-1]
                    self.pending = self.pending[last_newline + 1 :]
                    self.snapshot = records._object(json.loads(line))
                else:
                    self.stream.feed(chunk)
                self.observed_at = time.monotonic()
                self.condition.notify_all()

    def await_state(self, predicate: Callable[[], bool]) -> float:
        """Wait for a predicate on the consumed output.

        Returns:
            Monotonic time at which the matching output was observed.

        Raises:
            RuntimeError: The reader failed, exited or exceeded its deadline.
        """
        deadline = time.monotonic() + WAIT_TIMEOUT
        with self.condition:
            while True:
                if self.error is not None:
                    raise RuntimeError(
                        "Observation failed:\n" + "\n".join(self.screen.display)
                    ) from self.error
                if predicate():
                    return self.observed_at
                remaining = deadline - time.monotonic()
                if remaining <= 0 or self.process.poll() is not None:
                    raise RuntimeError(
                        "Timed out awaiting output; last screen:\n"
                        + "\n".join(self.screen.display)
                    )
                self.condition.wait(min(remaining, 0.5))

    def _runs(self) -> list[dict[str, object]]:
        return _objects(self.snapshot.get("runs"))

    def _matching_run(
        self, reports: list[models.Report]
    ) -> dict[str, object] | None:
        runs = self._runs()
        if len(runs) != 1:
            return None
        run = runs[0]
        if not _fields_match(
            run, {"run_id": RUN_ID, "revision": MANIFEST_REVISION}
        ):
            return None
        expected_counts = dict(zip(PROGRESSES, _counts(reports), strict=True))
        if not _json_equals(run.get("counts"), expected_counts):
            return None
        tasks = _objects(run.get("tasks"))
        if len(tasks) != len(reports) or not all(
            _task_matches(task, report)
            for task, report in zip(tasks, reports, strict=True)
        ):
            return None
        return run

    def matches(self, reports: list[models.Report]) -> bool:
        """Compare headless assignment data or visible PTY run counts.

        Returns:
            Whether the observed state matches the expected current workload.
        """
        if self.headless:
            return self._matching_run(reports) is not None
        counts = r"\s+".join(
            str(value) for value in (*_counts(reports), len(reports))
        )
        header = r"^│\s*Run\s+Planned\s+Running\s+Blocked\s+Done\s+Total\s*│"
        run_name = re.escape(_expected_run_name(len(reports)))
        pattern = rf"^│\s*{run_name}\s+{counts}\s*│"
        lines = self.screen.display
        return any(re.search(header, line) for line in lines) and any(
            re.search(pattern, line) for line in lines
        )

    def verify_final_rows(self, reports: list[models.Report]) -> bool:
        """Compare every report or page through the real terminal task table.

        Returns:
            Whether the final headless or terminal state matches the workload.
        """
        if self.headless:
            run = self._matching_run(reports)
            if run is None:
                return False
            tasks = _objects(run.get("tasks"))
            return _json_equals(
                [task["report"] for task in tasks],
                _expected_reports(reports),
            ) and _json_equals(run.get("parents"), _expected_parents(reports))
        # Work can hide completed groups. Confirm Workflow before navigation,
        # then confirm the task table actually receives focus after Enter.
        self.await_state(functools.partial(self._mode_visible, "Work"))
        os.write(self.fd, b"g")
        self.await_state(functools.partial(self._mode_visible, "Workflow"))
        with self.condition:
            colors = self._table_border_colors()
        if colors is None or colors[0] == colors[1]:
            return False
        os.write(self.fd, b"\r")
        self.await_state(lambda: self._table_border_colors() == colors[::-1])
        # Arrange a visible transition for Ctrl+Home even when the first
        # task was already selected. Checking Ctrl+End also detects extra
        # rows beyond the expected final task.
        run_name = _expected_run_name(len(reports))
        with self.condition:
            at_end = self._workflow_task_matches(reports[-1], run_name)
        if len(reports) > 1 and at_end:
            self._navigate_to(TOP, reports[0], run_name)
        self._navigate_to(BOTTOM, reports[-1], run_name)
        self._navigate_to(TOP, reports[0], run_name)
        for report in reports[1:]:
            self._navigate_to(DOWN, report, run_name)
        with self.condition:
            return self._mode_visible("Workflow") and self.matches(reports)

    def _mode_visible(self, mode: str) -> bool:
        return any(
            re.match(rf"^┌─ Tasks · {mode} ─+┐", line)
            for line in self.screen.display
        )

    def _table_border_colors(self) -> tuple[str, str] | None:
        # Compare the actual border styles to the initial focused Runs
        # border. This does not depend on a particular configured palette.
        runs = tasks = None
        for index, line in enumerate(self.screen.display):
            if line.startswith("┌─ Runs "):
                runs = self.screen.buffer[index][0].fg
            elif line.startswith("┌─ Tasks · Workflow "):
                tasks = self.screen.buffer[index][0].fg
        if runs is None or tasks is None:
            return None
        return runs, tasks

    def _workflow_task_matches(
        self, report: models.Report, run_name: str
    ) -> bool:
        return self._mode_visible("Workflow") and self._selected_task_matches(
            report, run_name
        )

    def _navigate_to(
        self, key: bytes, report: models.Report, run_name: str
    ) -> None:
        os.write(self.fd, key)
        self.await_state(
            functools.partial(self._workflow_task_matches, report, run_name)
        )

    def _selected_task_matches(
        self, report: models.Report, run_name: str
    ) -> bool:
        progress = (
            "⚙ running"
            if report.progress is models.Progress.RUNNING
            else report.progress
        )
        handoff = (
            report.handoff.value
            if report.handoff is not None
            else "In progress"
            if report.progress == models.Progress.RUNNING
            else "Unknown"
        )
        expected = (
            ("Task", report.task_id),
            ("Progress", progress),
            ("Run", run_name),
            ("Parent", PARENT_TITLES[report.parent_id]),
            ("Task ID", report.task_id),
            ("Run ID", report.run_id),
            ("Parent ID", report.parent_id),
            ("Attempt", report.assignment_id),
            ("Revision", str(report.revision)),
            ("Sequence", str(report.sequence)),
            ("Owner", ASSIGNMENT_OWNER),
            ("Latest event", report.event),
            ("Handoff", handoff),
        )
        lines = self.screen.display
        return all(
            _detail_matches(lines, label, value) for label, value in expected
        )

    def suppress_notifications(self) -> None:
        """Wait until the observer stops delivering native notifications.

        Raises:
            RuntimeError: The observer exits or fails to acknowledge suspension.
        """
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
    root: pathlib.Path,
    task_count: int,
    *,
    owner: storage.StateWriter,
    headless: bool,
    idle_seconds: float,
) -> dict[str, object]:
    reports = _seed(root, task_count, owner=owner)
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
            saved = _update(reports, 0, owner=owner)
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
                    reports,
                    index % task_count,
                    owner=owner,
                    event=models.Event.PROGRESS,
                    progress=models.Progress.RUNNING,
                )
            else:
                # Each completion increases the done count on a distinct task.
                # The final aggregate requires every progress transition.
                saved = _finish(
                    reports,
                    RECOVERY_WRITES + index - progress_writes,
                    owner=owner,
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
            _finish(reports, index, owner=owner)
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
        "terminal_dimensions": [WIDTH, HEIGHT],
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

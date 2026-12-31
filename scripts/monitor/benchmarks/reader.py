"""Start the monitor under measurement and recognize what it shows."""

from __future__ import annotations

import collections
from collections.abc import Callable
import fcntl
import functools
import itertools
import json
import os
import pathlib
import re
import select
import struct
import subprocess
import sys
import termios
import threading
import time
from typing import cast

import pyte

from scripts.monitor.benchmarks import observe
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

RUN_ID = "benchmark"
MANIFEST_REVISION = 1
ASSIGNMENT_OWNER = "worker"
WIDTH = 120
HEIGHT = 40
WAIT_TIMEOUT = 20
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


def _expected_run_name(task_count: int) -> str:
    first_title = next(iter(PARENT_TITLES.values()))
    additional = min(task_count, len(PARENT_TITLES)) - 1
    return f"{first_title} + {additional} more" if additional else first_title


def _counts(reports: list[models.Report]) -> tuple[int, ...]:
    count = collections.Counter(report.progress for report in reports)
    return tuple(count[progress] for progress in PROGRESSES)


def _headless_counts(reports: list[models.Report]) -> dict[str, int]:
    # The workload cancels nothing.
    return dict(zip(PROGRESSES, _counts(reports), strict=True)) | {
        "cancelled": 0
    }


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
                "counts": _headless_counts(children),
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
        if not _json_equals(run.get("counts"), _headless_counts(reports)):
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

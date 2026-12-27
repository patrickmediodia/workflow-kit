"""Exercise a benchmark trial's workload and measurements without timing."""

from collections.abc import Callable, Iterator
import os
import pathlib
import signal
import subprocess
from typing import cast
from unittest import mock

import pytest

from scripts.monitor.benchmarks import reader
from scripts.monitor.benchmarks import run
from tests import monitor_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_WRITE_SECONDS = 0.125
# What starting the process and signalling it cost on the fake clock.
_LAUNCH_SECONDS = 0.25
_SIGNAL_SECONDS = 0.25


class _Clock:
    """A monotonic clock that advances only when told to."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class _Writer:
    """Log each saved report through a real writer that takes time."""

    def __init__(
        self,
        owner: storage.StateWriter,
        log: list[object],
        clock: _Clock,
    ) -> None:
        self.owner = owner
        self.log = log
        self.clock = clock
        self.saves_from: list[float] = []
        self.write_manifest = owner.write_manifest
        self.commit_batch = owner.commit_batch

    def write_report(self, report: models.Report) -> models.Report:
        self.log.append((report.task_id[-1], report.event.value))
        self.saves_from.append(self.clock.now)
        self.clock.now += _WRITE_SECONDS
        return self.owner.write_report(report)


class _Monitor:
    """Stand in for the observed application and its process."""

    pid = 123

    def __init__(
        self, clock: _Clock, log: list[object], delays: Iterator[float]
    ) -> None:
        self.clock = clock
        self.log = log
        self.delays = delays
        self.process = self
        self.seen_at: list[float] = []
        self.started_at = clock.now
        clock.now += _LAUNCH_SECONDS

    def matches(self, _: list[models.Report]) -> bool:
        return True

    def await_state(self, predicate: Callable[[], bool]) -> float:
        assert predicate()
        self.log.append("seen")
        self.clock.now += next(self.delays)
        self.seen_at.append(self.clock.now)
        return self.clock.now

    def suppress_notifications(self) -> None:
        self.log.append("suppress")

    def send_signal(self, number: int) -> None:
        self.log.append(number)
        self.clock.now += _SIGNAL_SECONDS

    def verify_final_rows(self, _: list[models.Report]) -> str:
        self.log.append("rows")
        return "rows result"

    def close(self) -> None:
        self.log.append("close")


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    """Shrink the workload and replace every source of time.

    Returns:
        The clock that the trial reads.
    """
    result = _Clock()
    monkeypatch.setattr(run, "time", result)
    monkeypatch.setattr(run, "UPDATE_COUNT", 20)
    monkeypatch.setattr(run, "BURST_WRITES", 6)
    monkeypatch.setattr(run, "BURST_SECONDS", 3)
    monkeypatch.setattr(run, "RECOVERY_WRITES", 2)
    monkeypatch.setattr(run, "IDLE_SECONDS", 10)
    monkeypatch.setitem(run.BUDGETS, 6, (2.0, 0.1, 0.1, 0.5, 2.0))
    return result


def _trial(
    root: pathlib.Path, owner: _Writer, idle_seconds: float
) -> dict[str, object]:
    return run._trial(
        root,
        6,
        owner=cast(storage.StateWriter, owner),
        headless=True,
        idle_seconds=idle_seconds,
    )


def test_trial_workload_and_measurements(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: _Clock,
    state_writer: storage.StateWriter,
) -> None:
    """Drive each phase in order and derive each measurement from it."""
    log: list[object] = []
    # Startup takes 1.5 seconds with the launch, and recovery 2.5 with the
    # signal.
    delays = iter([1.25, *(n / 100 for n in range(20, 0, -1)), 0.75, 2.25])
    monitor = _Monitor(clock, log, delays)
    monkeypatch.setattr(reader, "Observation", lambda *_, **__: monitor)
    samples: list[tuple[float, int]] = []
    cpu = iter((4.0, 4.5))

    def cpu_seconds(_: int) -> float:
        samples.append((clock.now, log.count("seen")))
        return next(cpu)

    monkeypatch.setattr(run, "_cpu_seconds", cpu_seconds)
    monkeypatch.setattr(run, "_disk_matches", lambda *_: "disk result")
    writer = _Writer(state_writer, log, clock)

    result = _trial(tmp_path, writer, 10)

    # Both CPU samples follow the updates, one idle period apart.
    (start, seen_first), (end, seen_last) = samples
    assert seen_first == seen_last == 21
    assert end - start == pytest.approx(10)
    # Isolated updates wait for the watcher to register after the first scan.
    assert writer.saves_from[0] - monitor.seen_at[0] == pytest.approx(0.2)

    updates: list[object] = []
    for index in range(20):
        updates += [("0", "resume" if index % 2 else "block"), "seen"]
    burst = [("0", "progress"), ("1", "progress")]
    burst += [(str(task), "handoff") for task in (2, 3, 4, 5)]
    recovery = [("0", "handoff"), ("1", "handoff")]
    assert log == [
        "seen",
        *updates,
        *burst,
        "seen",
        "suppress",
        *recovery,
        signal.SIGUSR1,
        "seen",
        "rows",
        "close",
    ]
    assert result == {
        "startup_seconds": pytest.approx(1.5),
        "p95_update_seconds": pytest.approx(0.19),
        "idle_cpu_core_fraction": pytest.approx(0.05),
        "burst_settle_seconds": pytest.approx(0.75),
        "recovery_seconds": pytest.approx(2.5),
        "isolated_update_seconds": pytest.approx(
            [n / 100 for n in range(20, 0, -1)]
        ),
        "actual_burst_duration_seconds": pytest.approx(3.0 + _WRITE_SECONDS),
        "full_idle_sample": True,
        "disk_matches": "disk result",
        "rendered_or_headless_matches": "rows result",
        "budget_pass": {
            "startup_seconds": True,
            "p95_update_seconds": False,
            "idle_cpu_core_fraction": True,
            "burst_settle_seconds": False,
            "recovery_seconds": False,
        },
    }


def test_startup_is_timed_from_before_the_process_starts(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: _Clock,
) -> None:
    """Count the time that launching the application takes."""
    monkeypatch.setattr(reader, "time", clock)
    before = clock.now
    read_end, write_end = os.pipe()
    os.close(write_end)
    with open(read_end, "rb") as output:

        def launch(*_: object, **__: object) -> mock.Mock:
            clock.now += _LAUNCH_SECONDS
            return mock.Mock(stdout=output)

        with mock.patch.object(subprocess, "Popen", side_effect=launch):
            observation = reader.Observation(tmp_path, headless=True)
        observation.reader.join(timeout=5)

    assert observation.started_at == before


def test_short_trial_closes_after_a_failed_observation(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: _Clock,
    state_writer: storage.StateWriter,
) -> None:
    """Stop the application even when it never shows the seeded state."""
    log: list[object] = []
    monitor = _Monitor(clock, log, iter(()))
    monkeypatch.setattr(reader, "Observation", lambda *_, **__: monitor)
    with pytest.raises(StopIteration):
        _trial(tmp_path, _Writer(state_writer, log, clock), 1)
    assert log == ["seen", "close"]


def test_short_idle_sample_is_marked(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: _Clock,
    state_writer: storage.StateWriter,
) -> None:
    """A shortened idle period cannot count as a full sample."""
    monitor = _Monitor(clock, [], iter([0.1] * 23))
    monkeypatch.setattr(reader, "Observation", lambda *_, **__: monitor)
    monkeypatch.setattr(run, "_cpu_seconds", lambda _: 1.0)
    result = _trial(tmp_path, _Writer(state_writer, [], clock), 9)
    assert result["full_idle_sample"] is False
    assert result["disk_matches"] is True


@pytest.mark.parametrize("write", ["_update", "_finish"])
def test_workload_write_advances_the_saved_report(
    tmp_path: pathlib.Path,
    clock: _Clock,
    state_writer: storage.StateWriter,
    write: str,
) -> None:
    """Save the next report before recording it and its save time."""
    reports = run._seed(tmp_path, 1, owner=state_writer)
    before = reports[0]
    assert getattr(run, write)(reports, 0, owner=state_writer) == clock.now
    after = reports[0]
    assert after.sequence == 2
    assert after.updated_at > before.updated_at
    handoff = write == "_finish"
    assert after.progress == ("done" if handoff else "blocked")
    assert after.event == ("handoff" if handoff else "block")
    assert after.handoff == ("Completed" if handoff else None)
    store = storage.StateStore(tmp_path)
    assert (
        monitor_support.saved_report(store, "benchmark", after.assignment_id)
        == after
    )


def test_unconfirmed_workload_write_stops_the_trial(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    state_writer: storage.StateWriter,
) -> None:
    """A differing confirmation leaves the expected reports unchanged."""
    reports = run._seed(tmp_path, 1, owner=state_writer)
    before = list(reports)
    monkeypatch.setattr(state_writer, "write_report", lambda _: before[0])
    with pytest.raises(RuntimeError) as error:
        run._finish(reports, 0, owner=state_writer)
    assert str(error.value) == "Benchmark update confirmation mismatch"
    assert reports == before

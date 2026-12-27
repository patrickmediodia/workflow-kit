"""Compare generated durable write histories with a serial reference model."""

from collections.abc import Callable
import contextlib
import dataclasses
import enum
import os
import pathlib
import stat
import tempfile
from unittest import mock
import uuid

import hypothesis
from hypothesis import stateful
from hypothesis import strategies
import pytest

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models


class _Operation(enum.Enum):
    ADVANCE = enum.auto()
    REPLAY = enum.auto()
    CONFLICT = enum.auto()
    GAP = enum.auto()
    DELAYED = enum.auto()
    WRONG_PARENT = enum.auto()
    WRONG_REVISION = enum.auto()
    REASSIGN = enum.auto()
    RETIRED_REPORT = enum.auto()
    REUSE_RETIRED = enum.auto()
    REUSE_OTHER_RUN = enum.auto()
    REUSE_OTHER_RETIRED = enum.auto()
    REPLAY_MANIFEST = enum.auto()
    STALE_MANIFEST = enum.auto()


@dataclasses.dataclass
class _Run:
    manifest: models.Manifest
    reports: dict[str, models.Report] = dataclasses.field(default_factory=dict)
    retired: dict[str, models.Assignment] = dataclasses.field(
        default_factory=dict
    )
    old_manifests: list[models.Manifest] = dataclasses.field(
        default_factory=list
    )


type _Action = tuple[int, int, _Operation]
_ACTIONS = strategies.tuples(
    strategies.integers(0, 1),
    strategies.integers(0, 1),
    strategies.sampled_from(list(_Operation)),
)
_MANIFEST_OPERATIONS = frozenset(
    {
        _Operation.REASSIGN,
        _Operation.REUSE_RETIRED,
        _Operation.REUSE_OTHER_RUN,
        _Operation.REUSE_OTHER_RETIRED,
        _Operation.REPLAY_MANIFEST,
        _Operation.STALE_MANIFEST,
    }
)


def _gap(report: models.Report, _: models.Report | None) -> models.Report:
    return dataclasses.replace(report, sequence=report.sequence + 1)


def _conflict(
    report: models.Report, previous: models.Report | None
) -> models.Report:
    if previous is None:
        return _gap(report, previous)
    return dataclasses.replace(previous, summary="Conflict")


def _delayed(
    report: models.Report, previous: models.Report | None
) -> models.Report:
    if report.sequence <= 2:
        return _gap(report, previous)
    return dataclasses.replace(report, sequence=report.sequence - 2)


def _wrong_parent(
    report: models.Report, _: models.Report | None
) -> models.Report:
    return dataclasses.replace(report, parent_id="other")


def _wrong_revision(
    report: models.Report, _: models.Report | None
) -> models.Report:
    return dataclasses.replace(report, revision=report.revision + 1)


# Each builds a refused report from the next valid one and the saved one.
_INVALID_REPORTS: dict[
    _Operation,
    Callable[[models.Report, models.Report | None], models.Report],
] = {
    _Operation.CONFLICT: _conflict,
    _Operation.DELAYED: _delayed,
    _Operation.GAP: _gap,
    _Operation.WRONG_PARENT: _wrong_parent,
    _Operation.WRONG_REVISION: _wrong_revision,
}


class _SerialOracle:
    """Generate requests with known outcomes and track accepted intent only."""

    def __init__(self) -> None:
        self._next_id = 0
        self.runs = [self._create_run(index) for index in range(2)]

    def _fresh_id(self) -> str:
        self._next_id += 1
        return str(uuid.UUID(int=self._next_id, version=4))

    def _create_run(self, index: int) -> _Run:
        tasks = tuple(
            models.Assignment(
                f"task{slot}", f"Task {slot}", self._fresh_id(), 1, "worker"
            )
            for slot in range(2)
        )
        parent = models.Parent("parent", "Parent", tasks)
        return _Run(models.Manifest(f"run{index}", 1, (parent,)))

    def _manifest_request(
        self, run: _Run, index: int, slot: int, operation: _Operation
    ) -> tuple[storage.Update, bool]:
        manifest = run.manifest
        parent = manifest.parents[0]
        current = parent.tasks[slot]
        if operation is _Operation.REPLAY_MANIFEST:
            return manifest, True
        if operation is _Operation.STALE_MANIFEST:
            if run.old_manifests:
                return run.old_manifests[0], False
            return dataclasses.replace(
                manifest,
                revision=1,
                parents=(
                    dataclasses.replace(
                        parent, tasks=tuple(reversed(parent.tasks))
                    ),
                ),
            ), False
        if operation is _Operation.REUSE_RETIRED:
            assignment_id = next(iter(run.retired), current.assignment_id)
        elif operation in {
            _Operation.REUSE_OTHER_RUN,
            _Operation.REUSE_OTHER_RETIRED,
        }:
            other = self.runs[1 - index]
            active_id = other.manifest.parents[0].tasks[slot].assignment_id
            assignment_id = (
                active_id
                if operation is _Operation.REUSE_OTHER_RUN
                else next(iter(other.retired), active_id)
            )
        else:
            assignment_id = self._fresh_id()
        replacement = dataclasses.replace(
            current, assignment_id=assignment_id, revision=current.revision + 1
        )
        tasks = list(parent.tasks)
        tasks[slot] = replacement
        request = dataclasses.replace(
            manifest,
            revision=manifest.revision + 1,
            parents=(dataclasses.replace(parent, tasks=tuple(tasks)),),
        )
        if operation is not _Operation.REASSIGN:
            return request, False
        run.old_manifests.append(manifest)
        run.manifest = request
        run.retired[current.assignment_id] = current
        run.reports.pop(current.assignment_id, None)
        return request, True

    def _retired_report(
        self, run: _Run, report: models.Report
    ) -> models.Report:
        retired = next(iter(run.retired.values()), None)
        if retired is None:
            return dataclasses.replace(report, assignment_id=self._fresh_id())
        return dataclasses.replace(
            report,
            task_id=retired.task_id,
            assignment_id=retired.assignment_id,
            revision=retired.revision,
            sequence=1,
        )

    def _report_request(
        self, run: _Run, slot: int, operation: _Operation
    ) -> tuple[storage.Update, bool]:
        task = run.manifest.parents[0].tasks[slot]
        previous = run.reports.get(task.assignment_id)
        sequence = 1 if previous is None else previous.sequence + 1
        report = models.Report(
            run_id=run.manifest.run_id,
            parent_id="parent",
            task_id=task.task_id,
            assignment_id=task.assignment_id,
            revision=task.revision,
            sequence=sequence,
            progress=models.Progress.RUNNING,
            event=models.Event.START
            if previous is None
            else models.Event.PROGRESS,
            updated_at="2026-01-01T00:00:00+00:00",
            summary=f"Progress {sequence}",
        )
        if operation is _Operation.REPLAY and previous is not None:
            return previous, True
        if operation is _Operation.RETIRED_REPORT:
            return self._retired_report(run, report), False
        broken = _INVALID_REPORTS.get(operation)
        if broken is not None:
            return broken(report, previous), False
        run.reports[task.assignment_id] = report
        return report, True

    def prepare(self, action: _Action) -> tuple[storage.Update, bool]:
        """Advance the oracle through one intent in serial request order.

        Returns:
            A pair containing the requested update and whether the oracle
            expects it to succeed.
        """
        index, slot, operation = action
        run = self.runs[index]
        if operation in _MANIFEST_OPERATIONS:
            return self._manifest_request(run, index, slot, operation)
        return self._report_request(run, slot, operation)


class _DurableHistory(stateful.RuleBasedStateMachine):
    """Exercise actual file-backed ownership, batches, replay, and restart."""

    def __init__(self) -> None:
        super().__init__()
        self.resources = contextlib.ExitStack()
        temporary = self.resources.enter_context(tempfile.TemporaryDirectory())
        self.root = pathlib.Path(temporary)
        self.store = storage.StateStore(self.root)
        self.owner = self.resources.enter_context(contextlib.ExitStack())
        self.writer = self.owner.enter_context(self.store.writer())
        self.oracle = _SerialOracle()
        for run in self.oracle.runs:
            assert self.writer.write_manifest(run.manifest) == run.manifest

    def _restart(self) -> None:
        self.owner.close()
        self.store = storage.StateStore(self.root)
        self.writer = self.owner.enter_context(self.store.writer())

    @stateful.rule(actions=strategies.lists(_ACTIONS, min_size=1, max_size=6))
    def batch(self, actions: list[_Action]) -> None:
        """Match every FIFO receipt, including invalid requests in a batch."""
        expected = [self.oracle.prepare(action) for action in actions]
        results = self.writer.commit_batch([request for request, _ in expected])
        for (request, accepted), result in zip(expected, results, strict=True):
            if accepted:
                assert result == request
            else:
                assert isinstance(result, models.InvalidRecordError)

    @stateful.rule(action=_ACTIONS)
    def serial(self, action: _Action) -> None:
        """The same reference model applies to single-request writes."""
        request, accepted = self.oracle.prepare(action)
        if isinstance(request, models.Manifest):
            write = self.writer.write_manifest
            if accepted:
                assert write(request) == request
            else:
                with pytest.raises(models.InvalidRecordError):
                    write(request)
        elif accepted:
            assert self.writer.write_report(request) == request
        else:
            with pytest.raises(models.InvalidRecordError):
                self.writer.write_report(request)

    @stateful.rule()
    def restart(self) -> None:
        """Release ownership and reconstruct exclusively from the disk."""
        self._restart()

    @stateful.rule(
        index=strategies.integers(0, 1),
        slot=strategies.integers(0, 1),
        sync_failure=strategies.booleans(),
    )
    def lose_confirmation(
        self, index: int, slot: int, sync_failure: bool
    ) -> None:
        """Discard an acknowledgment, restart, and replay the same intent."""
        request, accepted = self.oracle.prepare(
            (index, slot, _Operation.ADVANCE)
        )
        assert accepted
        assert isinstance(request, models.Report)
        real_fsync = os.fsync

        def fsync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("directory sync interrupted")
            real_fsync(fd)

        if sync_failure:
            with (
                mock.patch(
                    "workflow_kit.tracking.persistence.storage.os.fsync",
                    side_effect=fsync,
                ),
                pytest.raises(OSError, match="directory sync interrupted"),
            ):
                self.writer.write_report(request)
        else:
            self.writer.write_report(request)
        self.durable_state_matches()
        self._restart()
        assert self.writer.write_report(request) == request

    @stateful.invariant()
    def durable_state_matches(self) -> None:
        """Fresh lock-free reads expose only the accepted current state."""
        reader = storage.StateStore(self.root)
        for run in self.oracle.runs:
            actual = reader.read_run(run.manifest.run_id)
            assert actual is not None
            assert actual.manifest == run.manifest
            assert {
                item.assignment_id: item for item in actual.reports
            } == run.reports
            assert actual.retired_ids == frozenset(run.retired)

    def teardown(self) -> None:
        """Clean up writer ownership and the private root for each history."""
        self.resources.close()


def test_generated_durable_histories() -> None:
    """Explore and shrink histories against an independent serial oracle."""
    stateful.run_state_machine_as_test(
        _DurableHistory,
        settings=hypothesis.settings(
            max_examples=40, stateful_step_count=25, deadline=None
        ),
    )

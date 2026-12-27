"""Exercise benchmark reader acceptance without running timed trials."""

import dataclasses
import json
import os
import pathlib
import threading

import pyte
import pytest

from scripts.monitor.benchmarks import reader
from scripts.monitor.benchmarks import run
from tests import monitor_support
from workflow_kit.monitoring import backend
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

RUN_NAME = "Prepare input + 2 more"


def _reports() -> list[models.Report]:
    running = models.Report(
        "benchmark",
        "prepare",
        "task-0000",
        "00000000-0000-4000-8000-000000000001",
        1,
        1,
        models.Progress.RUNNING,
        models.Event.START,
        "2026-12-21T00:00:00+00:00",
    )
    blocked = dataclasses.replace(
        running,
        parent_id="capture",
        task_id="task-0001",
        assignment_id="00000000-0000-4000-8000-000000000002",
        progress=models.Progress.BLOCKED,
        event=models.Event.BLOCK,
    )
    done = dataclasses.replace(
        running,
        parent_id="verify",
        task_id="task-0002",
        assignment_id="00000000-0000-4000-8000-000000000003",
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        handoff=models.Handoff.COMPLETED,
        summary="Completed fixture",
        evidence=("Fixture result",),
    )
    return [running, blocked, done]


def _screen(
    report: models.Report, *, original: str = "", replacement: str = ""
) -> reader.Observation:
    progress = (
        "⚙ running"
        if report.progress == models.Progress.RUNNING
        else report.progress
    )
    labels = (
        ("Task:", report.task_id),
        ("Progress:", progress),
        ("Run:", RUN_NAME),
        ("Parent:", reader.PARENT_TITLES[report.parent_id]),
        ("Task ID:", report.task_id),
        ("Run ID:", report.run_id),
        ("Parent ID:", report.parent_id),
        ("Attempt:", report.assignment_id),
        ("Revision:", str(report.revision)),
        ("Sequence:", str(report.sequence)),
        ("Owner:", "worker"),
        ("Latest event:", report.event),
        (
            "Handoff:",
            report.handoff
            or (
                "In progress"
                if report.progress == models.Progress.RUNNING
                else "Unknown"
            ),
        ),
    )
    left = (
        "│ Run  Planned Running Blocked Done Total │",
        f"│ {RUN_NAME}  0    1    1    1    3         │",
        "┌─ Tasks · Workflow ──────────────────────┐",
    )
    lines = []
    for index, (label, value) in enumerate(labels):
        pane = left[index] if index < len(left) else "│ │"
        lines.append(f"{pane}│ {label:16}{value}   │")
    data = "\r\n".join(lines)
    if original:
        assert original in data
        data = data.replace(original, replacement)
    observation = reader.Observation.__new__(reader.Observation)
    observation.headless = False
    observation.screen = pyte.Screen(reader.WIDTH, reader.HEIGHT)
    stream = pyte.ByteStream(observation.screen)
    # Feed split UTF-8 sequences, including the running gear.
    for byte in data.encode():
        stream.feed(bytes([byte]))
    return observation


@pytest.mark.parametrize("index", [0, 1, 2])
def test_terminal_reader_accepts_exact_fields(index: int) -> None:
    """Recognize counts and each complete selected identity in Workflow."""
    reports = _reports()
    observation = _screen(reports[index])
    assert observation.matches(reports)
    assert observation._workflow_task_matches(reports[index], RUN_NAME)
    assert not observation._workflow_task_matches(
        reports[(index + 1) % 3], RUN_NAME
    )


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("Done Total", "Done"),
        ("Done Total", "Total Done"),
        ("1    3 ", "1    2 "),
        ("1    3 ", "1    30 "),
        ("1    3 ", "2    3 "),
        ("1    3 ", "1    3 4 "),
        ("│ Prepare input", "│ Wrong name"),
    ],
)
def test_terminal_reader_rejects_bad_counts(
    original: str, replacement: str
) -> None:
    """Require exact labels, run identity and totals."""
    reports = _reports()
    observation = _screen(
        reports[0], original=original, replacement=replacement
    )
    assert not observation.matches(reports)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("Tasks · Workflow", "Tasks · Work"),
        ("task-0000", "task-0001"),
        (
            "00000000-0000-4000-8000-000000000001",
            "00000000-0000-4000-8000-000000000002",
        ),
        ("prepare", "capture"),
        ("Task:           task-0000", "Task:           Wrong title"),
        ("Run ID:         benchmark", "Run ID:         Wrong run"),
        ("Prepare input", "Wrong parent title"),
        ("Revision:       1", "Revision:       2"),
        ("Sequence:       1", "Sequence:       2"),
        ("worker", "observer"),
        ("running", "blocked"),
        ("start", "resume"),
        ("In progress", "Completed"),
    ],
)
def test_terminal_reader_rejects_wrong_identity_or_mode(
    original: str, replacement: str
) -> None:
    """Never accept a row from Work or with mismatched detail fields."""
    report = _reports()[0]
    observation = _screen(report, original=original, replacement=replacement)
    assert not observation._workflow_task_matches(report, RUN_NAME)


@pytest.mark.parametrize("suffix", ["", "f"])
def test_wrapped_attempt_requires_exact_value(suffix: str) -> None:
    """Reject extra continuation text after an otherwise matching UUID."""
    assignment = _reports()[0].assignment_id
    lines = [
        f"│          Attempt: {assignment[:18]} │",
        f"│                  {assignment[18:]}▄ │",
    ]
    if suffix:
        lines.append(f"│                  {suffix} │")
    lines.append("│            Owner: worker │")
    assert reader._detail_matches(lines, "Attempt", assignment) is (not suffix)


@pytest.mark.parametrize("all_done", [False, True])
def test_headless_reader_agrees_with_hierarchical_seed(
    tmp_path: pathlib.Path, all_done: bool
) -> None:
    """Check manifest grouping and every report in an untimed real reader."""
    root = tmp_path / "state"
    store = storage.StateStore(root)
    with store.writer() as owner:
        reports = run._seed(root, 8, owner=owner)
        manifest = monitor_support.saved_manifest(store, reader.RUN_ID)
        assert manifest is not None
        assert [parent.parent_id for parent in manifest.parents] == list(
            reader.PARENT_TITLES
        )
        assert all(len(parent.tasks) == 2 for parent in manifest.parents)
        if all_done:
            for index in range(len(reports)):
                run._finish(reports, index, owner=owner)
        else:
            run._finish(reports, 0, owner=owner)
            run._finish(reports, 1, owner=owner)
            run._update(reports, 2, owner=owner)

    observation = reader.Observation(root, headless=True)
    try:
        observation.await_state(lambda: observation.matches(reports))
        assert run._disk_matches(root, reports)
        assert observation.verify_final_rows(reports)
        changed = list(reports)
        changed[0] = dataclasses.replace(
            changed[0], parent_id=reports[2].parent_id
        )
        assert not observation.verify_final_rows(changed)
        assert not observation.verify_final_rows(reports[:-1])
    finally:
        observation.close()


@pytest.mark.parametrize(
    ("level", "field", "value", "matches"),
    [
        ("snapshot", "runs", None, False),
        ("snapshot", "runs", {"run_id": "benchmark"}, False),
        ("snapshot", "runs", [None], False),
        ("run", "revision", 2, False),
        ("run", "revision", True, False),
        ("run", "revision", 1.0, False),
        ("run", "counts", {"running": 8}, False),
        ("run", "counts", [], False),
        ("run", "tasks", None, False),
        ("run", "tasks", [None] * 8, False),
        ("run", "parents", {}, True),
        ("task", "title", "Wrong title", False),
        ("task", "owner", "observer", False),
        ("task", "revision", True, False),
        ("task", "report", None, False),
        ("task", "report", [], False),
        ("task", "report", {}, False),
        ("report", "sequence", True, False),
        ("report", "revision", True, True),
        ("report", "evidence", None, True),
        ("parent", "title", "Wrong title", True),
        ("parent", "total", 2.0, True),
    ],
)
def test_headless_reader_rejects_wrong_or_malformed_fields(
    tmp_path: pathlib.Path,
    level: str,
    field: str,
    value: object,
    matches: bool,
) -> None:
    """Reject changed assignments and malformed JSON without crashing."""
    root = tmp_path / "state"
    with storage.StateStore(root).writer() as owner:
        reports = run._seed(root, 8, owner=owner)
    snapshot = backend.Monitor(root).scan().snapshot
    observation = reader.Observation.__new__(reader.Observation)
    observation.headless = True
    observation.snapshot = records._object(
        json.loads(json.dumps(dataclasses.asdict(snapshot)))
    )
    assert observation.matches(reports)
    assert observation.verify_final_rows(reports)
    run_record = observation._runs()[0]
    task_record = reader._objects(run_record["tasks"])[0]
    parent_record = reader._objects(run_record["parents"])[0]
    record = {
        "snapshot": observation.snapshot,
        "run": run_record,
        "task": task_record,
        "report": records._object(task_record["report"]),
        "parent": parent_record,
    }[level]
    record[field] = value
    assert observation.matches(reports) is matches
    assert not observation.verify_final_rows(reports)


def test_disk_reader_rejects_manifest_revision_change(
    tmp_path: pathlib.Path,
) -> None:
    """Reject a valid new manifest revision with unchanged reports."""
    root = tmp_path / "state"
    store = storage.StateStore(root)
    with store.writer() as owner:
        reports = run._seed(root, 8, owner=owner)
        assert run._disk_matches(root, reports)
        manifest = monitor_support.saved_manifest(store, reader.RUN_ID)
        assert manifest is not None
        owner.write_manifest(dataclasses.replace(manifest, revision=2))
        assert not run._disk_matches(root, reports)


@pytest.mark.parametrize("field", ["title", "owner", "order", "parent_title"])
def test_disk_reader_rejects_different_ordered_assignments(
    tmp_path: pathlib.Path, field: str
) -> None:
    """Reject matching committed reports with different manifest metadata."""
    root = tmp_path / "seed"
    store = storage.StateStore(root)
    with store.writer() as owner:
        reports = run._seed(root, 8, owner=owner)
    manifest = monitor_support.saved_manifest(store, reader.RUN_ID)
    assert manifest is not None
    first, *rest = manifest.parents
    task, *other_tasks = first.tasks
    if field == "parent_title":
        first = dataclasses.replace(first, title="Wrong parent title")
    elif field == "order":
        first = dataclasses.replace(first, tasks=first.tasks[::-1])
    else:
        task = (
            dataclasses.replace(task, title="Wrong title")
            if field == "title"
            else dataclasses.replace(task, owner="Wrong owner")
        )
        first = dataclasses.replace(first, tasks=(task, *other_tasks))
    changed = dataclasses.replace(manifest, parents=(first, *rest))
    candidate = tmp_path / "candidate"
    with storage.StateStore(candidate).writer() as owner:
        owner.write_manifest(changed)
        owner.commit_batch(tuple(reports))
    assert not run._disk_matches(candidate, reports)


@pytest.mark.parametrize("payload", [b"null\n", b"[]\n", b"123\n", b"\n"])
def test_headless_reader_records_invalid_json_root(payload: bytes) -> None:
    """Treat non-object snapshots as reader failures."""
    observation = reader.Observation.__new__(reader.Observation)
    observation.headless = True
    observation.pending = b""
    observation.stopped = threading.Event()
    observation.condition = threading.Condition()
    observation.error = None
    observation.fd, producer = os.pipe()
    try:
        os.write(producer, payload)
    finally:
        os.close(producer)
    try:
        observation._read()
        assert isinstance(observation.error, ValueError)
    finally:
        os.close(observation.fd)

"""Exercise benchmark reader acceptance without running timed trials."""

import dataclasses
import pathlib
from typing import TYPE_CHECKING

import pyte
import pytest

from workflow_monitor import state
from workflow_monitor import storage

if TYPE_CHECKING:
    import run


@pytest.fixture(autouse=True)
def _benchmark_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(
        str(pathlib.Path(__file__).resolve().parents[2] / "benchmarks")
    )


def _reports() -> list[state.Report]:
    running = state.Report(
        "benchmark",
        "prepare",
        "task-0000",
        "00000000-0000-4000-8000-000000000001",
        1,
        1,
        state.Progress.RUNNING,
        state.Event.START,
        "2026-12-21T00:00:00+00:00",
    )
    blocked = dataclasses.replace(
        running,
        parent_id="capture",
        task_id="task-0001",
        assignment_id="00000000-0000-4000-8000-000000000002",
        progress=state.Progress.BLOCKED,
        event=state.Event.BLOCK,
    )
    done = dataclasses.replace(
        running,
        parent_id="verify",
        task_id="task-0002",
        assignment_id="00000000-0000-4000-8000-000000000003",
        progress=state.Progress.DONE,
        event=state.Event.HANDOFF,
        handoff=state.Handoff.COMPLETED,
        summary="Completed fixture",
        evidence=("Fixture result",),
    )
    return [running, blocked, done]


def _screen(
    report: state.Report, *, original: str = "", replacement: str = ""
) -> run.Observation:
    import run

    progress = (
        "⚙ running"
        if report.progress == state.Progress.RUNNING
        else report.progress
    )
    labels = (
        ("Task:", report.task_id),
        ("Progress:", progress),
        ("Run:", report.run_id),
        ("Parent:", report.parent_id),
        ("Attempt:", report.assignment_id),
        ("Revision:", str(report.revision)),
        ("Sequence:", str(report.sequence)),
        ("Owner:", "worker"),
        ("Latest event:", report.event),
        ("Handoff:", report.handoff or "Unknown"),
    )
    left = (
        "│ Run  Planned Running Blocked Done Total │",
        "│ benchmark  0    1    1    1    3         │",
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
    observation = run.Observation.__new__(run.Observation)
    observation.headless = False
    observation.screen = pyte.Screen(run.WIDTH, run.HEIGHT)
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
    assert observation._workflow_task_matches(reports[index])
    assert not observation._workflow_task_matches(reports[(index + 1) % 3])


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("Done Total", "Done"),
        ("Done Total", "Total Done"),
        ("1    3 ", "1    2 "),
        ("1    3 ", "1    30 "),
        ("1    3 ", "2    3 "),
        ("1    3 ", "1    3 4 "),
        ("│ benchmark", "│ benchmark-other"),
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
        ("Revision:       1", "Revision:       2"),
        ("Sequence:       1", "Sequence:       2"),
        ("worker", "observer"),
        ("running", "blocked"),
        ("start", "resume"),
        ("Unknown", "Completed"),
    ],
)
def test_terminal_reader_rejects_wrong_identity_or_mode(
    original: str, replacement: str
) -> None:
    """Never accept a row from Work or with mismatched detail fields."""
    report = _reports()[0]
    observation = _screen(report, original=original, replacement=replacement)
    assert not observation._workflow_task_matches(report)


@pytest.mark.parametrize("suffix", ["", "f"])
def test_wrapped_attempt_requires_exact_value(suffix: str) -> None:
    """Reject extra continuation text after an otherwise matching UUID."""
    import run

    assignment = _reports()[0].assignment_id
    lines = [
        f"│          Attempt: {assignment[:18]} │",
        f"│                  {assignment[18:]} │",
    ]
    if suffix:
        lines.append(f"│                  {suffix} │")
    lines.append("│            Owner: worker │")
    assert run._detail_matches(lines, "Attempt", assignment) is (not suffix)


@pytest.mark.parametrize("all_done", [False, True])
def test_headless_reader_agrees_with_hierarchical_seed(
    tmp_path: pathlib.Path, all_done: bool
) -> None:
    """Check manifest grouping and every report in an untimed real reader."""
    import run

    root = tmp_path / "state"
    store = storage.StateStore(root)
    with store.writer() as owner:
        reports = run._seed(root, 8, owner=owner)
        manifest = store.read_manifest(run.RUN_ID)
        assert manifest is not None
        assert [parent.parent_id for parent in manifest.parents] == list(
            run.PARENT_TITLES
        )
        assert all(len(parent.tasks) == 2 for parent in manifest.parents)
        if all_done:
            for index in range(len(reports)):
                run._finish(reports, index, owner=owner)
        else:
            run._finish(reports, 0, owner=owner)
            run._finish(reports, 1, owner=owner)
            run._update(reports, 2, owner=owner)

    observation = run.Observation(root, headless=True)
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

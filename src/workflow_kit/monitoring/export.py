"""Export named runs as the progress data that the shared page reads."""

from collections.abc import Sequence
import dataclasses
import datetime
import hashlib
import json
import os
import pathlib
import shlex
import sys

from workflow_kit.monitoring import backend
from workflow_kit.monitoring import export_folder
from workflow_kit.monitoring import names
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_FORMAT = "workflow-kit-progress"
_VERSION = 1
_DATA_NAME = "data.json"
_PAGE = pathlib.Path(__file__).with_name("web")
_PUBLISHED_PAGE_NAMES = (
    "address.js",
    "age.js",
    "app.js",
    "data.js",
    "frame.js",
    "groups.js",
    "index.html",
    "lit-html-license.txt",
    "lit-html.js",
    "marks.js",
    "navigation.js",
    "order.js",
    "problem.js",
    "report.js",
    "runs.js",
    "style.css",
    "tasks.js",
    "words.js",
)
_KEY_LENGTH = 12
_READABLE_INDENT = 2


# These classes list everything that leaves the computer. Never export a
# snapshot itself, which holds details, evidence, owners and saved IDs.
@dataclasses.dataclass(frozen=True)
class _Task:
    key: str
    title: str
    progress: models.Progress
    event: models.Event | None
    handoff: models.Handoff | None
    updated_at: str | None
    summary: str
    blockers: tuple[str, ...]
    state: decisions.State | None
    approval: bool
    covers: str


@dataclasses.dataclass(frozen=True)
class _Run:
    key: str
    title: str
    tasks: tuple[_Task, ...]


@dataclasses.dataclass(frozen=True)
class _Document:
    format: str
    version: int
    saved_at: str
    runs: tuple[_Run, ...]


def _key(*saved_ids: str) -> str:
    # A saved ID cannot hold "/", so no two lists of IDs join to the same text.
    joined = "/".join(saved_ids).encode()
    return hashlib.sha256(joined).hexdigest()[:_KEY_LENGTH]


def _task(run_id: str, task: backend.TaskSnapshot) -> _Task:
    report = task.report
    approval = task.kind is models.Kind.APPROVAL
    # An approval has no worker, so its saved step is all that happened to it.
    step = task.decision if approval else None
    updated_at = report.updated_at if report else None
    return _Task(
        key=_key(run_id, task.task_id),
        title=names.title_label(task.title),
        progress=task.progress,
        event=report.event if report else None,
        handoff=report.handoff if report else None,
        updated_at=step.decided_at if step else updated_at,
        summary=report.summary if report else "",
        blockers=report.blockers if report else (),
        state=task.state,
        approval=approval,
        covers=(step.covers or "") if step else "",
    )


def _run(run: backend.RunSnapshot) -> _Run:
    return _Run(
        key=_key(run.run_id),
        title=names.run_name(run),
        tasks=tuple(_task(run.run_id, task) for task in run.tasks),
    )


def _check_keys(runs: tuple[_Run, ...]) -> None:
    keys = [run.key for run in runs]
    keys += [task.key for run in runs for task in run.tasks]
    if len(set(keys)) != len(keys):
        raise export_folder.RefusedError(
            "Cannot export: two runs or tasks have the same key, so one "
            "address would show both. Export fewer runs."
        )


def _check_command(root: pathlib.Path, run_name: str) -> str:
    # The script beside the interpreter runs even when it is not on PATH.
    program = pathlib.Path(sys.executable).with_name("workflow-monitor-report")
    return shlex.join(
        [str(program), "--root", str(root), "show", "--run", run_name]
    )


def _selected(
    monitor: backend.Monitor, run_names: Sequence[str]
) -> tuple[backend.RunSnapshot, ...]:
    snapshot = monitor.scan(force=True).snapshot
    saved = {run.run_id: run for run in snapshot.runs}
    # The monitor leaves out a damaged run as if it did not exist.
    if missing := [name for name in run_names if name not in saved]:
        root = records.safe_text(str(monitor.root))
        checks = "".join(
            f"\n  {_check_command(monitor.root, records.safe_text(name))}"
            for name in missing
        )
        listed = ", ".join(f"'{records.safe_text(name)}'" for name in missing)
        raise export_folder.RefusedError(
            f"Cannot export {listed}: unknown or unreadable in {root}. Check "
            "--root and each name. With the writer running, check with:"
            f"{checks}"
        )
    return tuple(saved[name] for name in run_names)


def _is_export(raw: bytes) -> bool:
    try:
        value: object = json.loads(raw)
    except ValueError, RecursionError:
        return False
    return isinstance(value, dict) and value.get("format") == _FORMAT


def _page_files() -> dict[str, bytes]:
    return {name: (_PAGE / name).read_bytes() for name in _PUBLISHED_PAGE_NAMES}


def export(
    root: pathlib.Path,
    run_names: Sequence[str],
    folder: pathlib.Path,
    *,
    saved_at: datetime.datetime,
) -> tuple[pathlib.Path, ...]:
    """Write the page and the progress of the named runs to a folder.

    The data holds no other run. Everything is read and checked before
    anything is written.

    Args:
        root: The state root that holds the saved runs.
        run_names: The runs to export, in the order to show them.
        folder: A new, empty or earlier export folder.
        saved_at: When the runs are read, with a UTC offset.

    Returns:
        The path of each file to publish.

    Raises:
        RefusedError: No run is named, a run or the folder cannot be used, or
            a write failed.
        InvalidRecordError: The state root is inside a Git checkout.
    """
    if not run_names:
        raise export_folder.RefusedError(
            "Name each run to export with --run NAME. To check a run, use "
            "workflow-monitor-report show --run NAME."
        )
    monitor = backend.Monitor(root)
    selected = _selected(monitor, tuple(dict.fromkeys(run_names)))
    document = _Document(
        format=_FORMAT,
        version=_VERSION,
        saved_at=saved_at.isoformat(),
        runs=tuple(_run(run) for run in selected),
    )
    _check_keys(document.runs)
    target = pathlib.Path(os.path.abspath(folder.expanduser()))
    # A new folder there would read as a damaged run and stop the writer.
    if target.is_relative_to(monitor.root):
        raise export_folder.RefusedError(
            f"Cannot export to {records.safe_text(str(target))}: it is inside "
            "the state root. Give a folder outside it."
        )
    data = json.dumps(
        dataclasses.asdict(document),
        ensure_ascii=True,
        indent=_READABLE_INDENT,
    )
    return export_folder.write(
        target,
        {_DATA_NAME: data.encode("ascii"), **_page_files()},
        marker=_DATA_NAME,
        is_earlier=_is_export,
    )

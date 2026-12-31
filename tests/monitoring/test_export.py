"""Test the progress export of named runs, using made-up runs."""

from collections.abc import Callable
import dataclasses
import datetime
import json
import os
import pathlib
import shutil
import uuid

import pytest

from workflow_kit.monitoring import cli
from workflow_kit.monitoring import export
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models

_TIME = "2026-01-02T03:04:05+00:00"
_WEB = pathlib.Path(export.__file__).with_name("web")
_PAGE = (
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
_PAGE_TOOLS = (
    "biome.json",
    "node_modules",
    "package-lock.json",
    "package.json",
)


def _assignment(task_id: str, title: str) -> models.Assignment:
    return models.Assignment(
        task_id, title, str(uuid.uuid4()), 1, f"owner-{task_id}"
    )


def _manifest(run_id: str, *task_ids: str) -> models.Manifest:
    tasks = tuple(
        _assignment(task_id, f"{run_id} {task_id}") for task_id in task_ids
    )
    parent = models.Parent("work", f"Title of {run_id}", tasks)
    return models.Manifest(run_id, 1, (parent,))


def _report(
    manifest: models.Manifest, task_id: str, event: models.Event
) -> models.Report:
    parent, task = next(
        item for item in manifest.iter_tasks() if item[1].task_id == task_id
    )
    return models.Report(
        run_id=manifest.run_id,
        parent_id=parent.parent_id,
        task_id=task_id,
        assignment_id=task.assignment_id,
        revision=task.revision,
        sequence=1,
        progress=models.PROGRESS_AFTER.get(event, models.Progress.DONE),
        event=event,
        updated_at=_TIME,
    )


def _save(root: pathlib.Path, *updates: storage.Update) -> None:
    with storage.StateStore(root).writer() as writer:
        for update in updates:
            if isinstance(update, models.Manifest):
                writer.write_manifest(update)
            else:
                writer.write_report(update)


def _export(root: pathlib.Path, folder: pathlib.Path, *runs: str) -> None:
    arguments = ["--root", str(root), "--export", str(folder)]
    for run in runs:
        arguments += ["--run", run]
    cli.main(arguments)


def _refusal(
    capsys: pytest.CaptureFixture[str],
    root: pathlib.Path,
    folder: pathlib.Path,
    *runs: str,
) -> str:
    with pytest.raises(SystemExit) as stopped:
        _export(root, folder, *runs)
    assert stopped.value.code == 1
    output = capsys.readouterr()
    assert not output.out
    return output.err


def _exported(folder: pathlib.Path) -> dict[str, object]:
    value: dict[str, object] = json.loads((folder / "data.json").read_bytes())
    return value


def _contents(root: pathlib.Path) -> dict[pathlib.Path, tuple[bytes, int]]:
    return {
        path: (
            path.read_bytes() if path.is_file() else b"",
            path.stat().st_mtime_ns,
        )
        for path in (root, *root.rglob("*"))
    }


def _keys(folder: pathlib.Path) -> dict[str, str]:
    """Map each run and task title in an export to its key.

    Returns:
        The key of each title.
    """
    keys: dict[str, str] = {}
    data = json.loads((folder / "data.json").read_bytes())
    for run in data["runs"]:
        for item in (run, *run["tasks"]):
            keys[item["title"]] = item["key"]
    return keys


@pytest.fixture
def root(tmp_path: pathlib.Path) -> pathlib.Path:
    """Save three made-up runs.

    Returns:
        The state root that holds them.
    """
    state = tmp_path / "state"
    one = _manifest("one", "plan", "build", "check")
    planned = dataclasses.replace(
        _report(one, "plan", models.Event.HANDOFF),
        handoff=models.Handoff.COMPLETED,
        summary="Planned it",
        evidence=("notes",),
    )
    blocked = dataclasses.replace(
        _report(one, "build", models.Event.BLOCK), blockers=("A", "B")
    )
    _save(
        state,
        one,
        planned,
        blocked,
        _manifest("two", "write"),
        _manifest("three", "secret"),
    )
    return state


def test_named_runs_follow_the_contract(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The data holds the named runs in order, and saved runs do not change."""
    folder = tmp_path / "new" / "out"
    saved = _contents(root)
    before = datetime.datetime.now(datetime.UTC)

    _export(root, folder, "two", "one", "two")

    assert _contents(root) == saved
    published = [pathlib.Path(line) for line in capsys.readouterr().out.split()]
    assert published[0] == folder / "data.json"
    assert sorted(published) == sorted(folder.iterdir())
    assert {path.name for path in published} == {"data.json", *_PAGE}
    for name in _PAGE:
        assert (folder / name).read_bytes() == (_WEB / name).read_bytes()
    data = _exported(folder)
    saved_at = datetime.datetime.fromisoformat(str(data.pop("saved_at")))
    assert before <= saved_at <= datetime.datetime.now(datetime.UTC)
    keys = _keys(folder)
    planned: dict[str, object] = {
        "progress": "planned",
        "event": None,
        "handoff": None,
        "updated_at": None,
        "summary": "",
        "blockers": [],
    }
    stateless: dict[str, object] = {
        "state": None,
        "approval": False,
        "covers": "",
    }
    planned |= stateless
    assert data == {
        "format": "workflow-kit-progress",
        "version": 1,
        "runs": [
            {
                "key": keys["Title of two"],
                "title": "Title of two",
                "tasks": [
                    {"key": keys["two write"], "title": "two write", **planned}
                ],
            },
            {
                "key": keys["Title of one"],
                "title": "Title of one",
                "tasks": [
                    {
                        "key": keys["one plan"],
                        "title": "one plan",
                        "progress": "done",
                        "event": "handoff",
                        "handoff": "Completed",
                        "updated_at": _TIME,
                        "summary": "Planned it",
                        "blockers": [],
                        **stateless,
                    },
                    {
                        "key": keys["one build"],
                        "title": "one build",
                        "progress": "blocked",
                        "event": "block",
                        "handoff": None,
                        "updated_at": _TIME,
                        "summary": "",
                        "blockers": ["A", "B"],
                        **stateless,
                    },
                    {
                        "key": keys["one check"],
                        "title": "one check",
                        **planned,
                    },
                ],
            },
        ],
    }


def test_page_folder_holds_only_the_page() -> None:
    """A new page file is added to the export."""
    found = {path.name for path in _WEB.iterdir()}
    assert sorted(found - set(_PAGE_TOOLS)) == sorted(_PAGE)


def test_stray_page_files_are_not_exported(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Other files in the page folder never leave, nor replace the data."""
    page = tmp_path / "web"
    shutil.copytree(_WEB, page, ignore=shutil.ignore_patterns("node_modules"))
    (page / "node_modules").mkdir()
    (page / "node_modules" / "tool.js").write_text("tool")
    (page / "data.json").write_text('{"runs": "another run"}')
    (page / ".notes.swp").write_text("private")
    monkeypatch.setattr(export, "_PAGE", page)
    folder = tmp_path / "out"

    _export(root, folder, "one")

    assert {path.name for path in folder.iterdir()} == {"data.json", *_PAGE}
    assert set(_keys(folder)) >= {"Title of one", "one plan"}
    assert "another run" not in (folder / "data.json").read_text()


def test_data_has_one_field_on_each_line(
    tmp_path: pathlib.Path, root: pathlib.Path
) -> None:
    """A large export can be read in full before it is published."""
    _export(root, tmp_path / "out", "one")

    text = (tmp_path / "out" / "data.json").read_text()
    lines = [line.strip() for line in text.splitlines()]
    assert '"title": "one plan",' in lines
    assert '"summary": "Planned it",' in lines


def test_only_listed_fields_leave(tmp_path: pathlib.Path) -> None:
    """No other saved value appears in any exported file."""
    assignment = models.Assignment(
        "mark-task-id",
        "mark-title",
        str(uuid.uuid4()),
        987654321,
        "mark-owner",
    )
    manifest = models.Manifest(
        "mark-run-id",
        876543219,
        (
            models.Parent("mark-parent-id", "mark-run-title", (assignment,)),
            models.Parent(
                "mark-other-id",
                "mark-other-title",
                (_assignment("other", "plain"),),
            ),
        ),
    )
    report = dataclasses.replace(
        _report(manifest, "mark-task-id", models.Event.HANDOFF),
        progress=models.Progress.BLOCKED,
        handoff=models.Handoff.NEEDS_DECISION,
        summary="mark-summary",
        blockers=("mark-blocker",),
        evidence=("mark-evidence",),
        details="mark-details",
    )
    root = tmp_path / "state"
    _save(root, manifest, report)

    _export(root, tmp_path / "out", "mark-run-id")

    written = b"".join(
        path.read_bytes() for path in (tmp_path / "out").iterdir()
    ).decode()
    for listed in ("run-title + 1 more", "title", "summary", "blocker"):
        assert f"mark-{listed}" in written
    for private in (
        "mark-run-id",
        "mark-task-id",
        "mark-parent-id",
        "mark-other",
        "mark-owner",
        "mark-evidence",
        "mark-details",
        assignment.assignment_id,
        "987654321",
        "876543219",
    ):
        assert private not in written


@pytest.mark.parametrize(
    "runs", [(), ("one", "absent"), ("one", "two")], ids=["none", "gone", "bad"]
)
def test_unusable_run_writes_nothing(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    runs: tuple[str, ...],
) -> None:
    """A missing or damaged run is named, with how to check it."""
    (root / "two" / models.STATE_NAME).write_text("damaged")
    folder = tmp_path / "out"

    error = _refusal(capsys, root, folder, *runs)

    assert not folder.exists()
    assert "show --run" in error
    if runs:
        assert f"'{runs[1]}'" in error
        assert f"--root {root} show --run {runs[1]}" in error
        assert "'one'" not in error


def test_earlier_export_is_replaced_and_private(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The folder and files open only to their owner, also when reused."""
    folder = tmp_path / "out"
    _export(root, folder, "one")
    (folder / "data.json").chmod(0o644)
    _export(root, folder, "two")

    assert folder.stat().st_mode & 0o777 == 0o700
    assert (folder / "data.json").stat().st_mode & 0o777 == 0o600
    assert set(_keys(folder)) == {"Title of two", "two write"}
    saved = _contents(folder)
    capsys.readouterr()
    assert "'absent'" in _refusal(capsys, root, folder, "absent")
    assert _contents(folder) == saved


def test_existing_empty_private_folder_is_used(
    tmp_path: pathlib.Path, root: pathlib.Path
) -> None:
    """A host may make the folder first."""
    folder = tmp_path / "out"
    folder.mkdir(mode=0o700)

    _export(root, folder, "one")

    assert (folder / "data.json").is_file()


def _other_file(folder: pathlib.Path) -> None:
    (folder / "notes.txt").write_text("mine")


def _other_data(folder: pathlib.Path) -> None:
    (folder / "data.json").write_text('{"format": "mine"}')


def _broken_data(folder: pathlib.Path) -> None:
    (folder / "data.json").write_bytes(b"\xff")


def _export_and_file(folder: pathlib.Path) -> None:
    (folder / "data.json").write_text('{"format": "workflow-kit-progress"}')
    _other_file(folder)


def _linked_data(folder: pathlib.Path) -> None:
    target = folder.parent / "target.json"
    target.write_text('{"format": "workflow-kit-progress"}')
    (folder / "data.json").symlink_to(target)


def _folder_as_data(folder: pathlib.Path) -> None:
    (folder / "data.json").mkdir()


def _open_to_others(folder: pathlib.Path) -> None:
    folder.chmod(0o750)


def _checkout(folder: pathlib.Path) -> None:
    (folder.parent / ".git").mkdir()
    (folder.parent / ".git" / "HEAD").write_text("ref: refs/heads/main")


@pytest.mark.parametrize(
    ("prepare", "reason"),
    [
        (_other_file, "do not belong to this export: notes.txt"),
        (_other_data, "do not belong to this export: data.json"),
        (_broken_data, "do not belong to this export: data.json"),
        (_export_and_file, "do not belong to this export: notes.txt"),
        (_linked_data, "do not belong to this export: data.json"),
        (_folder_as_data, "do not belong to this export: data.json"),
        (_open_to_others, "mode 0700"),
        (_checkout, "inside a Git checkout"),
    ],
)
def test_unsafe_folder_is_left_alone(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    prepare: Callable[[pathlib.Path], None],
    reason: str,
) -> None:
    """A folder that is shared or holds other files is not written."""
    folder = tmp_path / "parent" / "out"
    folder.mkdir(mode=0o700, parents=True)
    prepare(folder)
    saved = _contents(folder.parent)
    mode = folder.stat().st_mode

    assert reason in _refusal(capsys, root, folder, "one")

    assert _contents(folder.parent) == saved
    assert folder.stat().st_mode == mode


@pytest.mark.parametrize("below", ["", "inner"])
def test_linked_folder_is_refused(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    below: str,
) -> None:
    """Neither the folder nor a parent may be a link."""
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)

    error = _refusal(capsys, root, link / below, "one")

    assert "a path without links" in error
    assert not list(real.iterdir())


@pytest.mark.parametrize("below", ["", "new", "one/new"])
def test_state_root_is_never_written(
    root: pathlib.Path, capsys: pytest.CaptureFixture[str], below: str
) -> None:
    """An export folder cannot become part of the saved runs."""
    saved = _contents(root)

    error = _refusal(capsys, root, root / below, "one")

    assert "inside the state root" in error
    assert _contents(root) == saved


def test_failed_write_leaves_no_partial_file(
    tmp_path: pathlib.Path,
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A write that fails reports why and removes its temporary file."""

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("disk is full")

    folder = tmp_path / "out"
    monkeypatch.setattr(os, "replace", fail)

    error = _refusal(capsys, root, folder, "one")

    assert "disk is full" in error
    assert "links" not in error
    assert not list(folder.iterdir())


def test_keys_stay_with_their_run_and_task(tmp_path: pathlib.Path) -> None:
    """A new task, a new attempt and another run order keep every key."""
    root = tmp_path / "state"
    one = _manifest("one", "plan", "check")
    two = _manifest("two", "plan")
    _save(root, one, two)
    _export(root, tmp_path / "out", "one", "two")
    first = _keys(tmp_path / "out")
    parent = one.parents[0]
    plan, check = parent.tasks
    retried = dataclasses.replace(
        check, assignment_id=str(uuid.uuid4()), revision=2
    )
    tasks = (_assignment("added", "added"), plan, retried)
    _save(
        root,
        dataclasses.replace(
            one,
            revision=2,
            parents=(dataclasses.replace(parent, tasks=tasks),),
        ),
    )

    _export(root, tmp_path / "out", "two", "one")

    second = _keys(tmp_path / "out")
    assert {title: second[title] for title in first} == first
    assert len(set(second.values())) == len(second) == 6
    assert all(len(key) == 12 for key in second.values())


def test_published_addresses_keep_their_key_derivation(
    tmp_path: pathlib.Path, root: pathlib.Path
) -> None:
    """A changed derivation would break the addresses in published pages."""
    _export(root, tmp_path / "out", "one")

    keys = _keys(tmp_path / "out")
    assert keys["Title of one"] == "7692c3ad3540"
    assert keys["one plan"] == "a02c4f12f29c"


def test_matching_keys_fail(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One address never stands for two tasks."""
    root = tmp_path / "state"
    one_hex_digit_values = 16
    tasks = (f"task{number}" for number in range(one_hex_digit_values))
    _save(root, _manifest("one", *tasks))
    monkeypatch.setattr(export, "_KEY_LENGTH", 1)

    error = _refusal(capsys, root, tmp_path / "out", "one")

    assert "same key" in error
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "arguments",
    [
        ["--run", "one"],
        ["--export", "unused", "--run", "one", "--once"],
        ["--export", "unused", "--run", "one", "--headless"],
    ],
)
def test_options_that_do_not_combine(
    root: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    arguments: list[str],
) -> None:
    """The command does not ignore an export option without saying so."""
    monkeypatch.chdir(root.parent)

    with pytest.raises(SystemExit) as stopped:
        cli.main(["--root", str(root), *arguments])

    assert stopped.value.code == 2
    assert "--export" in capsys.readouterr().err
    assert not (root.parent / "unused").exists()

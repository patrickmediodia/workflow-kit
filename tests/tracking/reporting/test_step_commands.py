"""Save steps with the commands and the real writer, and by raw requests."""

import dataclasses
import json
import pathlib
import stat
import tempfile

import pytest

from tests import monitor_support
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.persistence import switch
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models

_COMPLETED = ["--outcome=Completed", "--summary=Done", "--evidence=check"]
_ACCEPT = ["--covers=Commit 1", "--update=2"]


def _run(store: storage.StateStore, *args: str) -> None:
    assert named_support.run(store, *args) == 0


def _refused(
    store: storage.StateStore,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    reason: str,
) -> None:
    before = _image(store)
    capsys.readouterr()
    assert named_support.run(store, *args) == 1
    assert reason in capsys.readouterr().err
    assert _image(store) == before


def _image(store: storage.StateStore) -> bytes:
    path = store.root / "r" / models.STATE_NAME
    return path.read_bytes() if path.exists() else b""


def _finish(store: storage.StateStore, task: str) -> None:
    _run(store, *named_support.on("record start", task))
    _run(store, *named_support.on("record handoff", task), *_COMPLETED)


def _ticket(store: storage.StateStore) -> None:
    _run(store, *named_support.new("create", "build"))
    _run(
        store,
        *named_support.new("add", "review"),
        "--kind=review",
        "--depends-on=build",
    )
    _run(
        store,
        *named_support.new("add", "approve"),
        "--kind=approval",
        "--depends-on=review",
    )


def _show(
    store: storage.StateStore,
    capsys: pytest.CaptureFixture[str],
    *args: str,
) -> str:
    capsys.readouterr()
    _run(store, "show", "--run=r", *args)
    return capsys.readouterr().out


def test_a_ticket_from_build_to_approval(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each command saves its step, and show says what is saved."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        output = _show(store, capsys)
        assert "attempt 1, planned, attempt ID" in output
        assert "  Depends on: nothing saved\n" in output
        assert "  Depends on: build (planned)\n  Waits for: build\n" in output
        _refused(
            store,
            capsys,
            named_support.on("record start", "review"),
            "waits for build",
        )
        _finish(store, "build")
        _refused(
            store,
            capsys,
            [*named_support.on("accept", "build"), "--covers=x", "--update=1"],
            "Not saved: build: the saved update number is another one",
        )
        _run(store, *named_support.on("accept", "build"), *_ACCEPT)
        assert "attempt 1, ready, attempt ID" in _show(
            store, capsys, "--task=review"
        )
        _finish(store, "review")
        _refused(
            store,
            capsys,
            [*named_support.on("accept", "review"), *_ACCEPT],
            "--verdict",
        )
        _run(
            store,
            *named_support.on("accept", "review"),
            *_ACCEPT,
            "--verdict=approved",
        )
        _refused(
            store,
            capsys,
            [
                *named_support.on("answer", "approve"),
                "approved",
                "--by=human",
                "--record=reply",
            ],
            "Run request first",
        )
        _run(
            store,
            *named_support.on("request", "approve"),
            "--covers=Commit 1",
            "--record=https://example.test/1",
        )
        assert "waiting for approval" in _show(store, capsys)
        _run(
            store,
            *named_support.on("answer", "approve"),
            "approved",
            "--by=human",
            "--record=https://example.test/2",
        )
        record = "  Record: https://example.test/2\n"
        assert record in _show(store, capsys)
        output = _show(store, capsys, "--task=approve")
        assert "attempt 1, approved (as recorded), attempt ID" in output
        step = json.loads(output.partition("Saved step:\n")[2])
        assert step["covers"] == "Commit 1"
        assert step["by"] == "human"
        assert step["record"] == "https://example.test/2"


def _approved(store: storage.StateStore) -> None:
    _ticket(store)
    _finish(store, "build")
    _run(store, *named_support.on("accept", "build"), *_ACCEPT)
    _finish(store, "review")
    _run(
        store,
        *named_support.on("accept", "review"),
        *_ACCEPT,
        "--verdict=approved",
    )
    _run(
        store,
        *named_support.on("request", "approve"),
        "--covers=c",
        "--record=r",
    )


@pytest.mark.parametrize(
    ("command", "listed"),
    [
        (named_support.on("retry", "build"), "review, approve"),
        (named_support.on("withdraw", "build"), "review, approve"),
        (named_support.on("withdraw", "review"), "approve"),
        (named_support.on("set-dependencies", "review"), "review, approve"),
    ],
)
def test_the_command_lists_what_it_made_out_of_date(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    listed: str,
) -> None:
    """Each cause names every later step."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _approved(store)
        capsys.readouterr()
        _run(store, *command)
        assert f"Out of date: {listed}. " in capsys.readouterr().out


def test_show_marks_every_approval_as_only_recorded(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Also an early one, and where another task depends on it."""
    store = named_support.state_store(tmp_path)
    answer = named_support.on("answer", "approve")
    with monitor_support.server(store):
        _approved(store)
        _run(
            store,
            *named_support.new("add", "publish"),
            "--depends-on=approve",
        )
        _run(
            store,
            *named_support.on("request", "approve"),
            "--covers=c",
            "--record=r",
            "--early",
        )
        _run(store, *answer, "approved", "--by=human", "--record=early")
        output = _show(store, capsys)
        assert "approved early (as recorded)," in output
        assert "  Record: early\n" in output
        assert "approve (approved early (as recorded))" in output
        _refused(
            store,
            capsys,
            [*answer, "approved", "--by=human", "--record=early"],
            "needs --covers",
        )


def test_resend_lists_what_is_out_of_date(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A step that was not confirmed still names every later step."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _approved(store)
        with support.lost_acknowledgment():
            assert (
                named_support.run(store, *named_support.on("withdraw", "build"))
                == 1
            )
        line = named_support.printed_command(capsys.readouterr().err)
        result = named_support.paste(line)
        assert result.returncode == 0, result.stderr
        assert "Out of date: review, approve. " in result.stdout


def test_dependencies_are_replaced_and_cleared(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without names the list is cleared."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        _run(
            store,
            *named_support.on("set-dependencies", "approve"),
            "--depends-on=build",
            "--depends-on=review",
        )
        run = named_support.saved(store)
        assert dict(run.manifest.dependencies)["approve"] == ("build", "review")
        _run(store, *named_support.on("set-dependencies", "approve"))
        run = named_support.saved(store)
        assert "approve" not in dict(run.manifest.dependencies)
        capsys.readouterr()
        _run(store, *named_support.new("add", "other"))
        assert "Depends on: nothing saved" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("names", "reason"),
    [
        (["nothing"], "unknown task nothing. Add it first."),
        (["build"], "cannot depend on itself"),
        (["review", "review"], "names a dependency twice"),
        (["review"], "Circle of dependencies between build and review"),
        (["approve"], "Circle of dependencies between"),
    ],
)
def test_wrong_dependencies_are_refused(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    names: list[str],
    reason: str,
) -> None:
    """The command and a raw request to the writer both refuse them."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        options = [f"--depends-on={name}" for name in names]
        args = [*named_support.on("set-dependencies", "build"), *options]
        _refused(store, capsys, args, reason)
        run = named_support.saved(store)
        raw = steps.set_dependencies(run, "build", names)
        before = _image(store)
        with pytest.raises(models.InvalidRecordError, match=reason[:20]):
            writer.publish(store, raw)
        assert _image(store) == before


def test_raw_requests_cannot_skip_a_rule(tmp_path: pathlib.Path) -> None:
    """The writer refuses them for good and saves nothing."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        run = named_support.saved(store)
        said = steps.Said(covers="c", record="r", by=models.Approver.HUMAN)
        early = dataclasses.replace(said, by=None)
        forged = [
            steps.answer(run, "approve", said),
            steps.request(run, "approve", early),
            steps.accept(run, "build", steps.Said(covers="c", update=1)),
            steps.cancel(run, "build", steps.Said(record="r")),
        ]
        before = _image(store)
        for manifest in forged[:3]:
            with pytest.raises(models.RefusedError):
                writer.publish(store, manifest)
            assert _image(store) == before
        writer.publish(store, forged[3])
        assert named_support.saved(store).manifest == forged[3]


def test_raw_requests_cannot_turn_an_early_or_old_step_into_more(
    tmp_path: pathlib.Path,
) -> None:
    """The writer refuses a new verdict and a full answer to an early one."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _approved(store)
        _run(
            store,
            *named_support.on("request", "approve"),
            "--covers=c",
            "--record=r",
            "--early",
        )
        said = steps.Said(record="r", by=models.Approver.HUMAN)
        early = steps.answer(named_support.saved(store), "approve", said)
        saved_steps = dict(early.decisions)
        saved_steps["approve"] = dataclasses.replace(
            saved_steps["approve"], result=models.Result.APPROVED
        )
        full = dataclasses.replace(
            early, decisions=tuple(sorted(saved_steps.items()))
        )
        _refused_raw(store, full, "saved as early")
        _run(store, *named_support.on("withdraw", "build"))
        _run(store, *named_support.on("accept", "build"), *_ACCEPT)
        said = steps.Said(
            covers="c", note="n", update=2, verdict=models.Verdict.PENDING
        )
        _refused_raw(
            store,
            steps.accept(named_support.saved(store), "review", said),
            "run retry",
        )


def _refused_raw(
    store: storage.StateStore, manifest: models.Manifest, reason: str
) -> None:
    before = _image(store)
    with pytest.raises(models.RefusedError, match=reason):
        writer.publish(store, manifest)
    assert _image(store) == before


def test_raw_requests_cannot_turn_a_review_into_work(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Neither the command nor the writer changes its kind."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        args = [*named_support.on("retry", "review"), "--kind=work"]
        _refused(store, capsys, args, "then add another")
        run = named_support.saved(store)
        parent = run.manifest.parents[0]
        build, review, approve = parent.tasks
        changed = dataclasses.replace(
            review,
            assignment_id="f617b3d3-61ef-41a2-a7c9-6ef81fa5b956",
            revision=2,
            kind=models.Kind.WORK,
        )
        raw = dataclasses.replace(
            run.manifest,
            revision=run.manifest.revision + 1,
            parents=(
                dataclasses.replace(parent, tasks=(build, changed, approve)),
            ),
        )
        _refused_raw(store, raw, "then add another")


def test_a_lost_confirmation_saves_a_step_once(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resending confirms the step, and show says which state holds."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _ticket(store)
        _finish(store, "build")
        with support.lost_acknowledgment():
            assert (
                named_support.run(
                    store, *named_support.on("accept", "build"), *_ACCEPT
                )
                == 1
            )
        saved = _image(store)
        line = named_support.printed_command(capsys.readouterr().err)
        result = named_support.paste(line)
        assert result.returncode == 0, result.stderr
        assert "accepted, update 2" in result.stdout
        assert _image(store) == saved


def test_commands_on_the_task_kind(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The --kind option corrects a task, and an approval has no worker."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _run(store, *named_support.new("create", "build"))
        _run(store, *named_support.on("retry", "build"), "--kind=approval")
        _refused(
            store,
            capsys,
            named_support.on("record start", "build"),
            "no worker",
        )
        _refused(
            store,
            capsys,
            named_support.on("withdraw", "build"),
            "Nothing to withdraw",
        )
        _run(store, *named_support.on("cancel", "build"), "--record=r")
        _refused(
            store,
            capsys,
            [*named_support.on("retry", "build"), "--owner=other"],
            "cancelled. Run withdraw first",
        )


def _old_folder(store: storage.StateStore) -> None:
    """Make a folder whose run was saved without the marker."""
    _run(store, *named_support.new("create", "build"))
    (store.root / ".states-on").unlink()


def test_a_folder_without_runs_starts_with_states_on(
    tmp_path: pathlib.Path,
) -> None:
    """The writer keeps them on once the folder has runs."""
    store = named_support.state_store(tmp_path)
    assert store.states_on()
    with monitor_support.server(store):
        assert store.states_on()
        _run(store, *named_support.new("create", "build"))
    marker = store.root / ".states-on"
    assert stat.S_IMODE(marker.stat().st_mode) == 0o600
    assert marker.read_bytes() == b""
    assert store.states_on()


@pytest.mark.parametrize(
    "args",
    [
        [*named_support.new("add", "review"), "--kind=review"],
        [*named_support.new("add", "other"), "--depends-on=build"],
        [*named_support.new("create", "a", "new"), "--kind=approval"],
        [*named_support.on("retry", "build"), "--kind=review"],
        [*named_support.on("record start", "build"), "--early=why"],
        [*named_support.on("accept", "build"), *_ACCEPT],
        [*named_support.on("request", "build"), "--covers=c", "--record=r"],
        [
            *named_support.on("answer", "build"),
            "approved",
            "--by=human",
            "--record=r",
        ],
        [*named_support.on("cancel", "build"), "--record=r"],
        named_support.on("withdraw", "build"),
        named_support.on("set-dependencies", "build"),
    ],
)
def test_states_off_refuses_each_new_option_and_step(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
) -> None:
    """The message says to upgrade first."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _old_folder(store)
        _refused(store, capsys, args, switch.OFF_MESSAGE)


def test_states_off_the_writer_saves_nothing_older_versions_cannot_read(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Raw requests are refused too, until turn-on-states."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _old_folder(store)
        run = named_support.saved(store)
        kind, _ = named.next_attempt(run, "build", None, models.Kind.REVIEW)
        added = named.added_task(
            run, named.new_task("d", None, "b", "B", "o"), ("build",)
        )
        raw = [
            kind,
            added,
            steps.cancel(run, "build", steps.Said(record="r")),
            dataclasses.replace(
                support.new_manifest("new"), parents=kind.parents
            ),
        ]
        before = _image(store)
        for manifest in raw:
            with pytest.raises(models.RefusedError, match="States are off"):
                writer.publish(store, manifest)
        assert _image(store) == before
        assert not (store.root / "new").exists()
        _finish(store, "build")
        _run(store, *named_support.new("add", "plain"))
        capsys.readouterr()
        _run(store, "turn-on-states")
        output = capsys.readouterr().out
        assert "upgraded" in output
        assert "cannot see which versions you have" in output
        assert f"States are on: {store.root}\n" in output
        _run(store, *named_support.on("accept", "build"), *_ACCEPT)


def test_a_run_without_states_is_saved_as_before(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No kind, dependency or step appears in the file or in show."""
    store = named_support.state_store(tmp_path)
    with monitor_support.server(store):
        _run(store, *named_support.new("create", "build"))
        _finish(store, "build")
        output = _show(store, capsys)
    assert "Depends on" not in output
    record = json.loads(_image(store))
    assert list(record) == ["manifest", "retired_ids", "reports"]
    assert list(record["manifest"]) == ["run_id", "revision", "parents"]
    (task,) = record["manifest"]["parents"][0]["tasks"]
    assert list(task) == [
        "task_id",
        "title",
        "assignment_id",
        "revision",
        "owner",
    ]


def test_a_kept_task_list_without_states_can_be_sent(
    tmp_path: pathlib.Path,
) -> None:
    """A file with the fields of an older version is sent as it is."""
    store = named_support.state_store(tmp_path)
    manifest = support.new_manifest()
    data = dataclasses.asdict(manifest)
    del data["dependencies"], data["decisions"]
    for task in data["parents"][0]["tasks"]:
        del task["kind"]
    kept = tmp_path / "kept.json"
    kept.write_text(json.dumps(data | {"last": None}))
    with monitor_support.server(store):
        _run(store, "resend", str(kept))

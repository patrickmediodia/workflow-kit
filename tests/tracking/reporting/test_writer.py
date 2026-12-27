"""Private writer lifecycle, transport and host delivery tests."""

from collections.abc import Sequence
import concurrent.futures
import dataclasses
import datetime
import functools
import importlib.metadata
import json
import os
import pathlib
import queue
import select
import socket
import stat
import subprocess
import sys
import threading
import time
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions


def _manifest(run_id: str = "run", count: int = 1) -> models.Manifest:
    tasks = tuple(
        models.Assignment(
            f"task{i}", f"Task {i}", str(uuid.uuid4()), 1, "worker"
        )
        for i in range(count)
    )
    return models.Manifest(
        run_id, 1, (models.Parent("parent", "Parent", tasks),)
    )


def _report(manifest: models.Manifest, index: int = 0) -> models.Report:
    parent = manifest.parents[0]
    task = parent.tasks[index]
    return models.Report(
        manifest.run_id,
        parent.parent_id,
        task.task_id,
        task.assignment_id,
        task.revision,
        1,
        models.Progress.DONE,
        models.Event.HANDOFF,
        "2026-12-20T12:00:00+00:00",
        summary="Checked work",
        handoff=models.Handoff.COMPLETED,
        evidence=("check output",),
    )


def _command(
    root: pathlib.Path, *args: str, bin_dir: pathlib.Path | None = None
) -> list[str]:
    if bin_dir is None:
        bin_dir = pathlib.Path(sys.executable).parent
    return [
        str(bin_dir / "workflow-monitor-report"),
        "--root",
        str(root),
        *args,
    ]


def _cli(
    root: pathlib.Path, *args: str, bin_dir: pathlib.Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _command(root, *args, bin_dir=bin_dir),
        cwd=root.parent if bin_dir is not None else None,
        env=_outside_environment() if bin_dir is not None else None,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def _outside_environment() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    return env


@pytest.fixture(scope="module", params=("wheel", "sdist"))
def installed_bin(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> pathlib.Path:
    """Install each distribution artifact in a private headless environment.

    Returns:
        The directory containing the environment's installed executables.
    """
    repo = pathlib.Path(__file__).resolve().parents[3]
    artifact_type = request.param
    directory = tmp_path_factory.mktemp(f"monitor-{artifact_type}")
    environment = directory / "env"
    bin_dir = environment / "bin"
    subprocess.run(
        [
            "uv",
            "build",
            "--offline",
            f"--{artifact_type}",
            "--python",
            sys.executable,
            "--out-dir",
            str(directory),
        ],
        cwd=repo,
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "uv",
            "sync",
            "--offline",
            "--locked",
            "--no-default-groups",
            "--no-install-project",
            "--python",
            sys.executable,
        ],
        cwd=repo,
        env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(environment)},
        check=True,
        timeout=60,
    )
    pattern = "*.whl" if artifact_type == "wheel" else "*.tar.gz"
    (artifact,) = directory.glob(pattern)
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--offline",
            "--no-deps",
            "--python",
            str(bin_dir / "python"),
            str(artifact),
        ],
        cwd=directory,
        check=True,
        timeout=60,
    )
    return bin_dir


def _ready(process: subprocess.Popen[str]) -> None:
    assert process.stdout is not None
    assert select.select([process.stdout], [], [], 10)[0]
    assert json.loads(process.stdout.readline()) == {"ready": True}


def test_cli_writer_required_and_exclusive(
    tmp_path: pathlib.Path, installed_bin: pathlib.Path
) -> None:
    """CLI processes share a writer; read-only verification survives it."""
    cli = functools.partial(_cli, bin_dir=installed_bin)
    root = tmp_path / "root"
    manifest = _manifest()
    report = _report(manifest)
    input_file = tmp_path / "request.json"
    input_file.write_text(json.dumps(records.manifest_data(manifest)))
    assert cli(root, "manifest", str(input_file)).returncode == 1
    assert not root.exists()
    with subprocess.Popen(
        _command(root, "serve", bin_dir=installed_bin),
        cwd=tmp_path,
        env=_outside_environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            _ready(process)
            assert cli(root, "serve").returncode != 0
            result = cli(root, "manifest", str(input_file))
            assert result.returncode == 0, result.stderr
            assert records.parse_manifest(json.loads(result.stdout)) == manifest
            input_file.write_text(json.dumps(records.report_data(report)))
            saved = cli(root, "publish", str(input_file))
            assert saved.returncode == 0, saved.stderr
            assert records.parse_report(json.loads(saved.stdout)) == report
            input_file.write_text("{}")
            invalid = cli(root, "publish", str(input_file))
            assert invalid.returncode == 1
            assert invalid.stdout == ""
            assert invalid.stderr == "Unexpected or missing record fields\n"
            input_file.write_text(json.dumps(records.report_data(report)))
            # Only the next writer may remove the socket after a crash.
            process.kill()
            process.wait(timeout=10)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    assert (root / ".writer.sock").is_socket()
    assert cli(root, "publish", str(input_file)).returncode == 1
    verified = cli(
        root,
        "verify",
        "--run-id",
        report.run_id,
        "--parent-id",
        report.parent_id,
        "--task-id",
        report.task_id,
        "--assignment-id",
        report.assignment_id,
        "--revision",
        "1",
        "--sequence",
        "1",
    )
    assert verified.returncode == 0, verified.stderr
    assert records.parse_report(json.loads(verified.stdout)) == report
    assert (
        verified.stderr
        == "Acceptance remains pending host evidence verification.\n"
    )
    invalid = cli(root, "verify")
    assert invalid.returncode == 2
    assert invalid.stdout == ""
    assert "required" in invalid.stderr
    with monitor_support.server(storage.StateStore(root)):
        replay = cli(root, "publish", str(input_file))
        assert replay.returncode == 0, replay.stderr
        assert replay.stdout == saved.stdout
    assert not (root / ".writer.sock").exists()


def test_installed_monitor_interfaces(
    tmp_path: pathlib.Path, installed_bin: pathlib.Path
) -> None:
    """Verify installed package contents and canonical Python entry points."""
    root = tmp_path / "state"
    with storage.StateStore(root).writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(fixtures.START)
    environment = _outside_environment()
    environment["WORKFLOW_MONITOR_ROOT"] = str(root)
    environment["HOME"] = str(tmp_path / "home")
    probe = subprocess.run(
        [
            str(installed_bin / "python"),
            "-I",
            "-c",
            """
import importlib.metadata
import importlib.util
import os
import pathlib
import sys
from workflow_kit.tracking import state
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli as reporting_cli
from workflow_kit.tracking.reporting import host, verify, writer
from workflow_kit.tracking.state import models, records, transitions

assert 'watchfiles' not in sys.modules and 'textual' not in sys.modules
assert 'workflow_kit.monitoring' not in sys.modules
assert importlib.util.find_spec('textual') is None
assert importlib.util.find_spec('workflow_monitor') is None
distribution = importlib.metadata.distribution('workflow-kit')
assert distribution.metadata['Name'] == 'workflow-kit'
files = {str(path) for path in distribution.files}
expected = (
    '__init__.py', 'py.typed',
    'manager/__init__.py', 'manager/catalog.py', 'manager/checkout.py',
    'manager/cli.py', 'manager/conflicts.py', 'manager/contents.py',
    'manager/folders.py', 'manager/gitignore.py', 'manager/ignores.py',
    'manager/manifest.py', 'manager/permissions.py', 'manager/project.py',
    'manager/releases.py', 'manager/roles.py', 'manager/skills.py',
    'manager/transaction.py',
    'tracking/__init__.py', 'tracking/state/__init__.py',
    'tracking/state/models.py', 'tracking/state/records.py',
    'tracking/state/transitions.py', 'tracking/persistence/__init__.py',
    'tracking/persistence/storage.py', 'tracking/reporting/__init__.py',
    'tracking/reporting/host.py', 'tracking/reporting/attempts.py',
    'tracking/reporting/writer.py',
    'tracking/reporting/cli.py', 'tracking/reporting/verify.py',
    'monitoring/__init__.py', 'monitoring/backend.py', 'monitoring/cli.py',
    'monitoring/tui/__init__.py', 'monitoring/tui/app.py',
    'monitoring/tui/content.py', 'monitoring/tui/panes.py',
    'monitoring/tui/tree.py',
    'monitoring/tui/narrative.py',
)
assert {f'workflow_kit/{path}' for path in expected} == {
    path for path in files if path.startswith('workflow_kit/')
}
assert all(path.startswith(('workflow_kit/', 'workflow_kit-',
                            '../../')) for path in files)
assert {ep.name: ep.value for ep in distribution.entry_points} == {
    'workflow-kit': 'workflow_kit.manager.cli:main',
    'workflow-monitor': 'workflow_kit.monitoring.cli:main',
    'workflow-monitor-report': 'workflow_kit.tracking.reporting.cli:main',
}
for module in (state, storage, reporting_cli, host, verify, writer,
               models, records, transitions):
    assert pathlib.Path(module.__file__).is_relative_to(sys.prefix)
record = host.ManifestRecord('run1')
assert host.parse_manifest_record(host.manifest_record_data(record)) == record
binding = host.Binding('session', 'run1', 'parent1', 'task1',
                       '2034bfc9-0e38-497e-b976-d5d7cf0d0c74', 1,
                       owner='worker')
attempt = host.AttemptRecord(binding)
assert host.parse_record(host.record_data(attempt)) == attempt
assert all(callable(function) for function in (
    host.Observation, host.HandoffObservation, host.HandoffFacts,
    host.CriterionEvidence, host.Verdict, host.CriterionResult,
    host.report_event, host.publish_manifest,
    host.reconcile, host.verify_saved_handoff, verify.verify_handoff,
    writer.serve, writer.publish,
))
from workflow_kit.monitoring import backend, cli
assert 'textual' not in sys.modules
for module in (backend, cli):
    assert pathlib.Path(module.__file__).is_relative_to(sys.prefix)
store = storage.StateStore(storage.default_root())
manifest = store.read_run('run1').manifest
assert records.parse_manifest(records.manifest_data(manifest)) == manifest
snapshot = backend.Monitor(store.root).scan().snapshot
assert snapshot.runs[0].tasks[0].progress == models.Progress.RUNNING
del os.environ['WORKFLOW_MONITOR_ROOT']
assert storage.default_root() == (
    pathlib.Path.home() / '.local/state/workflow-monitor'
)
""",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert probe.returncode == 0, probe.stderr

    def invoke(
        command: list[str], *args: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*command, *args],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    for command in (
        [
            str(installed_bin / "python"),
            "-I",
            "-m",
            "workflow_kit.monitoring.cli",
        ],
        [str(installed_bin / "workflow-monitor")],
    ):
        populated = invoke(command, "--once")
        assert populated.returncode == 0, populated.stderr
        assert populated.stderr == ""
        runs = json.loads(populated.stdout)["runs"]
        assert runs[0]["run_id"] == "run1"
        assert runs[0]["counts"] == {
            "planned": 0,
            "running": 1,
            "blocked": 0,
            "done": 0,
        }
        empty = invoke(command, "--once", "--root", str(tmp_path / "missing"))
        assert (empty.returncode, empty.stdout, empty.stderr) == (
            0,
            '{"runs": []}\n',
            "",
        )
        invalid = invoke(command, "--invalid")
        assert invalid.returncode == 2
        assert invalid.stdout == ""
        assert "unrecognized arguments: --invalid" in invalid.stderr

    manager_command = [str(installed_bin / "workflow-kit")]
    version = invoke(manager_command, "--version")
    expected_version = importlib.metadata.version("workflow-kit")
    assert version.returncode == 0, version.stderr
    assert version.stdout == f"workflow-kit {expected_version}\n"
    assert version.stderr == ""
    help_result = invoke(manager_command, "--help")
    assert help_result.returncode == 0, help_result.stderr
    assert help_result.stderr == ""
    for command_name in (
        "versions",
        "init",
        "upgrade",
        "use",
        "rollback",
        "uninstall",
        "eject",
        "status",
        "recover",
    ):
        assert command_name in help_result.stdout


def test_same_run_batch_and_isolated_outcomes(tmp_path: pathlib.Path) -> None:
    """A queued burst shares replacements and isolates invalid updates."""
    store = storage.StateStore(tmp_path / "root")
    left, right = _manifest(count=3), _manifest("peer")
    requests = [
        _report(left, 0),
        _report(left, 1),
        dataclasses.replace(_report(left, 2), sequence=2),
        _report(right),
    ]
    with store.writer() as owner:
        owner.write_manifest(left)
        owner.write_manifest(right)
        pending: queue.Queue[writer._Request] = queue.Queue()
        queued = [writer._Request(report) for report in requests]
        for request in queued:
            pending.put(request)
        pending.shutdown()
        with mock.patch.object(
            storage, "_publish_json", wraps=storage._publish_json
        ) as replace:
            writer._consume(owner, pending)
            assert replace.call_count == 2
        assert queued[0].receipt.result() == requests[0]
        assert queued[1].receipt.result() == requests[1]
        assert isinstance(queued[2].receipt.result(), models.InvalidRecordError)
        assert queued[3].receipt.result() == requests[3]
    assert (
        store.read_current_report(left.run_id, requests[0].assignment_id)
        == requests[0]
    )
    assert (
        store.read_current_report(right.run_id, requests[3].assignment_id)
        == requests[3]
    )


def test_shutdown_drains_disconnect(tmp_path: pathlib.Path) -> None:
    """Stop waits for an accepted update even if its client disappears."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    with store.writer() as owner:
        owner.write_manifest(manifest)
    report = _report(manifest)
    accepted, release = threading.Event(), threading.Event()
    original = storage.StateWriter.commit_batch

    def paused(
        owner: storage.StateWriter, updates: Sequence[writer.Update]
    ) -> tuple[writer.Outcome, ...]:
        accepted.set()
        assert release.wait(5)
        return original(owner, updates)

    with (
        mock.patch.object(storage.StateWriter, "commit_batch", paused),
        monitor_support.server(store) as stop,
    ):
        with store.open_root() as fd, socket.socket(socket.AF_UNIX) as sock:
            sock.connect(writer._socket_path(fd))
            writer._send(
                sock,
                {"command": "publish", "record": records.report_data(report)},
                time.monotonic() + 5,
            )
            assert accepted.wait(5)
        stop.set()
        release.set()
    assert (
        store.read_current_report(report.run_id, report.assignment_id) == report
    )


def test_invalid_frame_and_client_saturation(tmp_path: pathlib.Path) -> None:
    """Bound connection capacity and reject oversized frames promptly."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    with (
        mock.patch.object(writer, "_MAX_CLIENTS", 1),
        monitor_support.server(store),
        store.open_root() as fd,
        socket.socket(socket.AF_UNIX) as sock,
    ):
        sock.connect(writer._socket_path(fd))
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(writer.publish, store, manifest)
            # The first connection must finish before the next is served.
            sock.sendall(writer._FRAME_HEADER.pack(writer._MAX_FRAME_BYTES + 1))
            result = writer._receive(sock, time.monotonic() + 5)
            assert "error" in result
            assert records.parse_manifest(task.result(timeout=5)) == manifest


def test_host_pending_replay_and_evidence(tmp_path: pathlib.Path) -> None:
    """Restart reconciles a lost ack and rejects obsolete messages."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    task = manifest.parents[0].tasks[0]
    binding = host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        1,
        owner=task.owner,
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        with work.open("w") as destination:
            json.dump(host.record_data(record), destination)
            destination.flush()
            os.fsync(destination.fileno())

    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    original = writer.publish

    def lose_ack(
        store: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        assert (
            host.parse_record(json.loads(work.read_text())).pending is not None
        )
        original(store, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
    pending = host.parse_record(json.loads(work.read_text()))
    assert pending.pending is not None
    with monitor_support.server(store):
        saved = host.reconcile(store, pending, save_record=save)
        assert saved.saved == pending.pending
        assert (
            host.report_event(store, saved, observation, save_record=save)
            == saved
        )
        with pytest.raises(models.InvalidRecordError):
            host.report_event(
                store,
                saved,
                dataclasses.replace(observation, session_id="detached"),
                save_record=save,
            )
        loose = dataclasses.replace(
            observation,
            event_id="handoff",
            predecessor="start",
            event=models.Event.HANDOFF,
            summary="Finished checks",
            progress=models.Progress.DONE,
            evidence=("current check output",),
        )
        with pytest.raises(
            models.InvalidRecordError,
            match="original prose and interpreted facts",
        ):
            host.report_event(store, saved, loose, save_record=save)
        handoff = host.HandoffObservation(
            "session",
            "handoff",
            "start",
            observation.observed_at,
            "Finished checks.",
            host.HandoffFacts(models.Handoff.COMPLETED, "Finished checks"),
        )
        with pytest.raises(models.InvalidRecordError):
            host.report_event(store, saved, handoff, save_record=save)
        handoff = dataclasses.replace(
            handoff,
            raw_handoff="Finished checks. Evidence: current check output.",
            facts=host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Finished checks",
                evidence=("current check output",),
            ),
        )
        done = host.report_event(store, saved, handoff, save_record=save)
        with pytest.raises(models.InvalidRecordError):
            host.report_event(store, done, observation, save_record=save)
        with pytest.raises(models.InvalidRecordError):
            host.verify_saved_handoff(
                store, done, inspect_evidence=lambda _: False
            )
        assert (
            host.verify_saved_handoff(
                store, done, inspect_evidence=lambda _: True
            ).sequence
            == 2
        )
        retry = dataclasses.replace(
            task, assignment_id=str(uuid.uuid4()), revision=2
        )
        replacement = dataclasses.replace(
            manifest,
            revision=2,
            parents=(dataclasses.replace(manifest.parents[0], tasks=(retry,)),),
        )

        def supersede(report: models.Report) -> bool:
            assert report.sequence == 2
            writer.publish(store, replacement)
            return True

        with pytest.raises(models.InvalidRecordError):
            host.verify_saved_handoff(store, done, inspect_evidence=supersede)


@pytest.mark.parametrize(
    "summary",
    ("x" * models.MAX_REPORT_BYTES, "界" * (models.MAX_REPORT_BYTES // 6)),
    ids=("ascii", "escaped-unicode"),
)
def test_host_oversized_observation_can_be_corrected(
    tmp_path: pathlib.Path, summary: str
) -> None:
    """Reject oversized normalized reports before persisting pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", wraps=writer.publish) as submit,
    ):
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        progress = dataclasses.replace(
            start,
            event_id="progress",
            predecessor=start.event_id,
            event=models.Event.PROGRESS,
            progress=models.Progress.RUNNING,
            summary=summary,
        )
        with pytest.raises(models.InvalidRecordError, match="size limit"):
            host.report_event(store, saved, progress, save_record=save)
        assert submit.call_count == 1
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )

        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        corrected = host.report_event(
            storage.StateStore(store.root),
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert store.read_current_report("run1", fixtures.ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_aggregate_rejection_can_be_corrected(
    tmp_path: pathlib.Path,
) -> None:
    """A definitive socket rejection leaves the prior record resumable."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=models.Event.PROGRESS,
        progress=models.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        limit = (store.root / "run1" / models.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                storage.AggregateSizeRejectedError, match="size limit"
            ),
        ):
            host.report_event(store, saved, progress, save_record=save)
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )

    restarted = storage.StateStore(store.root)
    with (
        mock.patch.object(storage, "MAX_STATE_BYTES", limit),
        monitor_support.server(restarted),
    ):
        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        assert host.reconcile(restarted, reloaded, save_record=save) == saved
        corrected = host.report_event(
            restarted,
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_uncertain_write_retains_intent_on_size_error(
    tmp_path: pathlib.Path,
) -> None:
    """Neither I/O failures nor rejected uncertain retries clear intent."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    records: list[host.AttemptRecord] = []
    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=models.Event.PROGRESS,
        progress=models.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        saved = host.report_event(
            store,
            host.AttemptRecord(binding),
            start,
            save_record=records.append,
        )
        assert saved.saved is not None
        with (
            mock.patch.object(
                storage,
                "_publish_json",
                side_effect=OSError("Record exceeds the size limit"),
            ),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.report_event(
                store, saved, progress, save_record=records.append
            )
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        pending = records[-1]
        assert pending.saved == saved.saved
        assert pending.pending is not None
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )
        limit = (store.root / "run1" / models.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.reconcile(store, pending, save_record=records.append)
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        assert records[-1] == pending
        confirmed = host.reconcile(store, pending, save_record=records.append)
        assert confirmed.saved == pending.pending
        assert confirmed.pending is None


def test_uncertain_directory_sync_replay(tmp_path: pathlib.Path) -> None:
    """A visible image after failed directory sync needs explicit replay."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    report = _report(manifest)
    original = os.fsync

    def fail_directory(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError("Uncertain directory sync")
        original(fd)

    with monitor_support.server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(os, "fsync", fail_directory),
            pytest.raises(models.InvalidRecordError, match="Uncertain"),
        ):
            writer.publish(store, report)
        assert (
            store.read_current_report(report.run_id, report.assignment_id)
            == report
        )
        with mock.patch.object(os, "fsync", wraps=os.fsync) as sync:
            assert records.parse_report(writer.publish(store, report)) == report
            assert sync.call_count >= 1


def test_blocked_handoff_and_proxy_resume(tmp_path: pathlib.Path) -> None:
    """A blocked handoff preserves progress and resumes on demand."""
    store = storage.StateStore(tmp_path / "root")
    manifest = _manifest()
    task = manifest.parents[0].tasks[0]
    binding = host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        1,
        owner=task.owner,
    )
    details = "- Waiting for input\n- Work is preserved"
    blocked = host.HandoffObservation(
        "session",
        "blocked",
        None,
        datetime.datetime.now(datetime.UTC),
        "Blocked on a decision. " + details,
        host.HandoffFacts(
            models.Handoff.BLOCKED,
            "Missing input",
            blockers=("Need a decision",),
            details=details,
        ),
    )
    recorded: list[host.AttemptRecord] = []
    with monitor_support.server(store):
        writer.publish(store, manifest)
        record = host.report_event(
            store,
            host.AttemptRecord(binding),
            blocked,
            save_record=recorded.append,
        )
        verified = host.verify_saved_handoff(
            store, record, inspect_evidence=lambda report: bool(report.blockers)
        )
        assert verified.handoff == models.Handoff.BLOCKED
        assert details in verified.details
        resume = host.Observation(
            "session",
            "resume",
            "blocked",
            datetime.datetime.now(datetime.UTC),
            models.Event.RESUME,
            "Input arrived",
        )
        confirmed = host.report_event(
            store, record, resume, save_record=recorded.append
        )
        assert confirmed.saved is not None
        assert confirmed.saved.report.progress == models.Progress.RUNNING
        with pytest.raises(models.InvalidRecordError):
            host.verify_saved_handoff(
                store, confirmed, inspect_evidence=lambda _: True
            )


def test_blocked_progress_preserves_status_until_resume(
    tmp_path: pathlib.Path,
) -> None:
    """Both host and writer reject progress that clears a current blocker."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    saves: list[host.AttemptRecord] = []

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    blocked = dataclasses.replace(
        start,
        event_id="block",
        predecessor="start",
        event=models.Event.BLOCK,
        blockers=("Missing input",),
        summary="Waiting for input",
    )
    progress = dataclasses.replace(
        blocked,
        event_id="progress",
        predecessor="block",
        event=models.Event.PROGRESS,
        progress=models.Progress.BLOCKED,
        summary="Checked again; still waiting",
    )
    with monitor_support.server(store):
        record = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=saves.append
        )
        record = host.report_event(
            store, record, blocked, save_record=saves.append
        )
        assert record.saved is not None
        before = record.saved.report
        saved_count = len(saves)
        for change in (
            {"progress": models.Progress.RUNNING},
            {"blockers": ()},
        ):
            with pytest.raises(
                models.InvalidRecordError, match="must preserve"
            ):
                host.report_event(
                    store,
                    record,
                    dataclasses.replace(progress, **change),
                    save_record=saves.append,
                )
            with pytest.raises(
                models.InvalidRecordError, match="must preserve"
            ):
                writer.publish(
                    store,
                    dataclasses.replace(
                        before,
                        sequence=3,
                        event=models.Event.PROGRESS,
                        **change,
                    ),
                )
            assert len(saves) == saved_count
            assert (
                store.read_current_report("run1", fixtures.ATTEMPT1) == before
            )
        record = host.report_event(
            store, record, progress, save_record=saves.append
        )
        assert record.saved is not None
        saved = record.saved.report
        assert saved.sequence == 3
        assert saved.progress is models.Progress.BLOCKED
        assert saved.blockers == blocked.blockers
        assert (
            host.report_event(store, record, progress, save_record=saves.append)
            == record
        )
        writer.publish(store, saved)
        assert store.read_current_report("run1", fixtures.ATTEMPT1) == saved
        resume = dataclasses.replace(
            progress,
            event_id="resume",
            predecessor="progress",
            event=models.Event.RESUME,
            progress=models.Progress.RUNNING,
            blockers=(),
            summary="Input arrived",
        )
        resumed = host.report_event(
            store, record, resume, save_record=saves.append
        )
        assert resumed.saved is not None
        assert resumed.saved.report.progress is models.Progress.RUNNING
        assert resumed.saved.report.sequence == 4
        assert resumed.saved.report.blockers == ()
        assert (
            host.report_event(store, resumed, resume, save_record=saves.append)
            == resumed
        )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            "Completed. Checked the output in log 測試.",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log 測試",)
            ),
            False,
            (),
        ),
        (
            "Blocked while waiting for input.",
            host.HandoffFacts(
                models.Handoff.BLOCKED, "Waiting", blockers=("Input",)
            ),
            False,
            (),
        ),
        (
            "Please choose a path.\n- Option A\n- Option B",
            host.HandoffFacts(
                models.Handoff.NEEDS_DECISION,
                "Choose a path",
                details="- Option A\n- Option B",
            ),
            False,
            (),
        ),
        (
            (
                "## Review complete\nAC-1 passes; verified output in log.\n"
                "Approved."
            ),
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                details="Review Markdown",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.PASS, "Verified output"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
    ids=("completed", "blocked", "decision", "review"),
)
def test_raw_handoff_direct_proxy_restart(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Direct and proxy delivery persist the exact original prose and facts."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        role="reviewer" if review else "implementer",
        settings="verified settings",
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    direct = storage.StateStore(tmp_path / "direct")
    proxy = storage.StateStore(tmp_path / "proxy")
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    with monitor_support.server(direct):
        writer.publish(direct, fixtures.MANIFEST)
        first = host.report_event(
            direct,
            host.AttemptRecord(binding),
            observation,
            save_record=save,
        )
    assert first.saved is not None
    assert first.saved.facts == facts
    assert first.saved.raw_handoff == raw_handoff
    direct_report = first.saved.report
    assert direct_report.handoff == facts.status
    assert direct_report.summary == facts.summary
    assert direct_report.blockers == facts.blockers
    assert direct_report.details == facts.details
    assert direct_report.evidence == (
        *facts.evidence,
        *(row.evidence for row in facts.criterion_evidence),
    )

    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        publish(destination, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(proxy):
        publish(proxy, fixtures.MANIFEST)
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                proxy,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
        pending = host.parse_record(json.loads(work.read_text()))
        assert pending.pending == first.saved
        with pytest.raises(models.InvalidRecordError, match="confirmed"):
            host.verify_saved_handoff(
                proxy, pending, inspect_evidence=lambda _: True
            )
    with monitor_support.server(storage.StateStore(proxy.root)):
        reloaded = host.parse_record(json.loads(work.read_text()))
        saved = host.report_event(
            proxy, reloaded, observation, save_record=save
        )
        assert saved == first
        restored = host.parse_record(json.loads(work.read_text()))
        assert restored == first
        assert (
            host.verify_saved_handoff(
                proxy,
                restored,
                inspect_evidence=lambda report: report == direct_report,
            )
            == direct_report
        )
        assert (
            host.report_event(proxy, restored, observation, save_record=save)
            == first
        )
        tampered = dataclasses.replace(
            first.saved,
            facts=dataclasses.replace(facts, summary="Different facts"),
        )
        with pytest.raises(models.InvalidRecordError, match="facts mismatch"):
            host.parse_record(
                host.record_data(dataclasses.replace(first, saved=tampered))
            )


@pytest.mark.parametrize("char", ("界", "😀"))
def test_handoff_report_bound(tmp_path: pathlib.Path, char: str) -> None:
    """The normalized report bound holds even for escaped Unicode evidence."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    raw = "Completed. See the evidence reference."
    reference = char * 5000
    facts = host.HandoffFacts(
        models.Handoff.COMPLETED, "Completed", evidence=(reference,)
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw,
        facts,
    )
    store = storage.StateStore(tmp_path / "root")
    saves: list[host.AttemptRecord] = []
    record = host.AttemptRecord(binding)
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        oversized = dataclasses.replace(facts, evidence=(reference * 3,))
        with pytest.raises(models.InvalidRecordError, match="size limit"):
            host.report_event(
                store,
                record,
                dataclasses.replace(observation, facts=oversized),
                save_record=saves.append,
            )
        assert saves == []
        confirmed = host.report_event(
            store, record, observation, save_record=saves.append
        )
    assert confirmed.saved is not None
    assert confirmed.saved.raw_handoff == raw
    assert confirmed.saved.report.evidence == (reference,)
    assert (
        host.parse_record(json.loads(json.dumps(host.record_data(confirmed))))
        == confirmed
    )
    assert (
        host.verify_saved_handoff(
            store,
            confirmed,
            inspect_evidence=lambda report: report.evidence == (reference,),
        )
        == confirmed.saved.report
    )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            " ",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(models.Handoff.COMPLETED, "Checked"),
            False,
            (),
        ),
        (
            "Waiting",
            host.HandoffFacts(models.Handoff.BLOCKED, "Waiting"),
            False,
            (),
        ),
        (
            "Please decide",
            host.HandoffFacts(models.Handoff.NEEDS_DECISION, "   "),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log\x1b",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-2", host.CriterionResult.PASS, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.FAIL, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
)
def test_invalid_handoff_facts_never_persisted(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Missing or invalid interpreted facts cannot become pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    record = host.AttemptRecord(binding)
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    saves: list[host.AttemptRecord] = []
    with pytest.raises(models.InvalidRecordError):
        host.report_event(store, record, observation, save_record=saves.append)
    assert saves == []
    assert store.read_current_report("run1", fixtures.ATTEMPT1) is None


def test_restored_loose_handoff_cannot_be_accepted() -> None:
    """A normalized snapshot alone cannot prove validated worker facts."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    prepared = host.Prepared("handoff", None, _report(fixtures.MANIFEST))
    for record in (
        host.AttemptRecord(binding, saved=prepared),
        host.AttemptRecord(binding, pending=prepared),
    ):
        with pytest.raises(
            models.InvalidRecordError, match="Unvalidated saved handoff"
        ):
            host.parse_record(host.record_data(record))


def _verify_cli(
    root: pathlib.Path, handoff: models.Report
) -> subprocess.CompletedProcess[str]:
    return _cli(
        root,
        "verify",
        "--run-id",
        handoff.run_id,
        "--parent-id",
        handoff.parent_id,
        "--task-id",
        handoff.task_id,
        "--assignment-id",
        handoff.assignment_id,
        "--revision",
        str(handoff.revision),
        "--sequence",
        str(handoff.sequence),
    )


def test_host_proxy_cli(tmp_path: pathlib.Path) -> None:
    """A proxy publishes and confirms full reports with the viewer closed."""
    root = tmp_path / "root"
    input_file = tmp_path / "report-input.json"
    other_task = models.Assignment(
        "task2", "Task two", str(uuid.uuid4()), 1, "other"
    )
    other_parent = models.Parent("parent2", "Parent two", (other_task,))
    manifest = dataclasses.replace(
        fixtures.MANIFEST, parents=(fixtures.PARENT, other_parent)
    )
    with monitor_support.server(storage.StateStore(root)):
        input_file.write_text(json.dumps(records.manifest_data(manifest)))
        saved = _cli(root, "manifest", str(input_file))
        assert saved.returncode == 0, saved.stderr
        assert records.parse_manifest(json.loads(saved.stdout)) == manifest
        assert storage.StateStore(root).read_manifest("run1") == manifest
        reports = (
            fixtures.START,
            dataclasses.replace(
                fixtures.START, sequence=2, event=models.Event.PROGRESS
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=3,
                event=models.Event.BLOCK,
                progress=models.Progress.BLOCKED,
            ),
            dataclasses.replace(
                fixtures.START, sequence=4, event=models.Event.RESUME
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=5,
                event=models.Event.EARLY_EXIT,
                progress=models.Progress.BLOCKED,
                blockers=("worker exited",),
            ),
            dataclasses.replace(
                fixtures.START,
                sequence=6,
                event=models.Event.HANDOFF,
                progress=models.Progress.BLOCKED,
                handoff=models.Handoff.NEEDS_DECISION,
                summary="Decision needed",
                evidence=("host proxy log",),
            ),
        )
        previous = None
        for report in reports:
            wrong = dataclasses.replace(report, parent_id="parent2")
            input_file.write_text(json.dumps(records.report_data(wrong)))
            rejected = _cli(root, "publish", str(input_file))
            assert rejected.returncode == 1
            assert not rejected.stdout
            assert "current assignment" in rejected.stderr
            restarted = storage.StateStore(root)
            assert (
                restarted.read_current_report("run1", fixtures.ATTEMPT1)
                == previous
            )
            input_file.write_text(json.dumps(records.report_data(report)))
            saved = _cli(root, "publish", str(input_file))
            assert saved.returncode == 0, saved.stderr
            confirmed = records.parse_report(json.loads(saved.stdout))
            # A worker acknowledges a proxy confirmation only when the full
            # normalized report matches the one it requested.
            assert confirmed == report
            wrong_confirmation = records.report_data(confirmed)
            wrong_confirmation["parent_id"] = wrong.parent_id
            received = records.parse_report(
                json.loads(json.dumps(wrong_confirmation))
            )
            assert received == wrong
            assert received != report
            assert not transitions.match_report(
                manifest, fixtures.PARENT, fixtures.ASSIGNMENT, received
            )
            assert (
                restarted.read_current_report("run1", fixtures.ATTEMPT1)
                == confirmed
            )
            previous = report
        replay = _cli(root, "publish", str(input_file))
        assert replay.returncode == 0
        assert records.parse_report(json.loads(replay.stdout)) == reports[-1]
        conflict = dataclasses.replace(
            reports[-1], summary="Conflicting replay"
        )
        input_file.write_text(json.dumps(records.report_data(conflict)))
        rejected = _cli(root, "publish", str(input_file))
        assert rejected.returncode == 1
        assert not rejected.stdout
        assert "sequence" in rejected.stderr

        handoff = reports[-1]
        wrong_handoff = dataclasses.replace(handoff, parent_id="parent2")
        assert _verify_cli(root, wrong_handoff).returncode == 1
        assert _verify_cli(root, reports[-2]).returncode == 1
        verified = _verify_cli(root, handoff)
        assert verified.returncode == 0, verified.stderr
        assert records.parse_report(json.loads(verified.stdout)) == handoff
        assert "Acceptance remains pending" in verified.stderr
        newer = dataclasses.replace(handoff, sequence=handoff.sequence + 1)
        input_file.write_text(json.dumps(records.report_data(newer)))
        assert _cli(root, "publish", str(input_file)).returncode == 0
        # The earlier handoff cannot authorize acceptance.
        assert _verify_cli(root, handoff).returncode == 1
        assert _verify_cli(root, newer).returncode == 0
        retry_task = dataclasses.replace(
            fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
        )
        retry = dataclasses.replace(
            manifest,
            revision=2,
            parents=(
                dataclasses.replace(fixtures.PARENT, tasks=(retry_task,)),
                other_parent,
            ),
        )
        input_file.write_text(json.dumps(records.manifest_data(retry)))
        assert _cli(root, "manifest", str(input_file)).returncode == 0
        assert _verify_cli(root, newer).returncode == 1


def test_handoff_verify_does_not_write(tmp_path: pathlib.Path) -> None:
    """No verification receipt is persisted on success or failure."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(handoff)
    directory = store.root / handoff.run_id
    before = {
        path.name: (
            path.stat().st_ino,
            path.stat().st_mtime_ns,
            path.read_bytes(),
        )
        for path in directory.iterdir()
    }
    assert _verify_cli(store.root, handoff).returncode == 0
    assert (
        _verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )
    after = {
        path.name: (
            path.stat().st_ino,
            path.stat().st_mtime_ns,
            path.read_bytes(),
        )
        for path in directory.iterdir()
    }
    assert before == after


def test_report_lost_confirmation_requires_inspection(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A replacement may succeed despite a failed publishing command."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    handoff = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        progress=models.Progress.DONE,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    source = tmp_path / "handoff.json"
    source.write_text(json.dumps(records.report_data(handoff)))
    replace = os.replace

    def replace_then_fail(
        src: str, dst: str, *, src_dir_fd: int, dst_dir_fd: int
    ) -> None:
        replace(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
        if dst == models.STATE_NAME:
            raise OSError("injected failure after replacement")

    with (
        monitor_support.server(store),
        mock.patch(
            "workflow_kit.tracking.persistence.storage.os.replace",
            side_effect=replace_then_fail,
        ),
    ):
        assert (
            cli.main(["--root", str(store.root), "publish", str(source)]) == 1
        )
    captured = capsys.readouterr()
    assert not captured.out
    assert "injected" in captured.err
    restarted = storage.StateStore(store.root)
    assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == handoff
    with monitor_support.server(restarted):
        retry = _cli(store.root, "publish", str(source))
        assert retry.returncode == 0, retry.stderr
        assert records.parse_report(json.loads(retry.stdout)) == handoff
    assert _verify_cli(store.root, handoff).returncode == 0
    assert (
        _verify_cli(
            store.root, dataclasses.replace(handoff, parent_id="wrong")
        ).returncode
        == 1
    )


@pytest.mark.parametrize("damage", ["missing", "sequence", "digest", "report"])
def test_handoff_without_freshness_is_unverified_after_restart(
    tmp_path: pathlib.Path, damage: str
) -> None:
    """Missing or incomplete committed receipts receive no credit."""
    store = storage.StateStore(tmp_path / "root")
    handoff = dataclasses.replace(
        fixtures.START,
        progress=models.Progress.DONE,
        event=models.Event.HANDOFF,
        handoff=models.Handoff.COMPLETED,
        summary="Checks completed",
        evidence=("revision checks",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(handoff)
    path = store.root / handoff.run_id / models.STATE_NAME
    if damage == "missing":
        path.unlink()
    else:
        data = json.loads(path.read_text())
        del data["reports"][fixtures.ATTEMPT1][damage]
        path.write_text(json.dumps(data))
    result = _verify_cli(store.root, handoff)
    assert result.returncode == 1
    assert not result.stdout


@pytest.mark.parametrize("handoff", list(models.Handoff))
def test_handoff_separate_from_acceptance(
    tmp_path: pathlib.Path, handoff: models.Handoff
) -> None:
    """Verification matches handoff identity without granting gate authority."""
    store = storage.StateStore(tmp_path / "root")
    report = dataclasses.replace(
        fixtures.START,
        event=models.Event.HANDOFF,
        handoff=handoff,
        progress=models.Progress.DONE,
        summary="Outcome reported",
        evidence=("check results",),
        blockers=("missing input",),
    )
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        assert _verify_cli(store.root, report).returncode == 1
        owner.write_report(report)
        newer = dataclasses.replace(report, sequence=2)
        owner.write_report(newer)
    assert _verify_cli(store.root, report).returncode == 1
    result = _verify_cli(store.root, newer)
    assert result.returncode == 0, result.stderr
    assert records.parse_report(json.loads(result.stdout)) == newer
    assert "Acceptance remains pending" in result.stderr
    assert store.read_current_report("run1", fixtures.ATTEMPT1) == newer
    data = records.report_data(newer)
    data["acceptance"] = "approved"
    with pytest.raises(models.InvalidRecordError, match="fields"):
        records.parse_report(data)


def test_manifest_intent_survives_failed_root_sync_after_restart(
    tmp_path: pathlib.Path,
) -> None:
    """A failed manifest replay keeps supersession pending after restart."""
    store = storage.StateStore(tmp_path / "root")
    work = tmp_path / "manifest-intent.json"
    attempt_saves: list[host.AttemptRecord] = []

    def save(record: host.ManifestRecord) -> None:
        work.write_text(json.dumps(host.manifest_record_data(record)))

    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        pending = host.parse_manifest_record(json.loads(work.read_text()))
        assert pending.pending == fixtures.MANIFEST
        publish(destination, update)
        raise TimeoutError("Lost manifest receipt")

    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", lose_ack),
        pytest.raises(TimeoutError),
    ):
        host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            fixtures.MANIFEST,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=attempt_saves.append,
                save_manifest=save,
            ),
        )
    pending = host.parse_manifest_record(json.loads(work.read_text()))
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        fixtures.MANIFEST,
        revision=2,
        parents=(dataclasses.replace(fixtures.PARENT, tasks=(retry,)),),
    )
    root_info = store.root.stat()
    real_fsync = os.fsync

    def fail_root(fd: int) -> None:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) == (root_info.st_dev, root_info.st_ino):
            raise OSError("root sync interrupted")
        real_fsync(fd)

    with monitor_support.server(storage.StateStore(store.root)):
        with (
            mock.patch.object(os, "fsync", fail_root),
            pytest.raises(
                models.InvalidRecordError, match="root sync interrupted"
            ),
        ):
            host.publish_manifest(
                store,
                pending,
                fixtures.MANIFEST,
                attempts={},
                callbacks=host.SaveCallbacks(
                    save_record=attempt_saves.append,
                    save_manifest=save,
                ),
            )
        restored = host.parse_manifest_record(json.loads(work.read_text()))
        assert restored == pending
        with pytest.raises(models.InvalidRecordError, match="pending manifest"):
            host.publish_manifest(
                store,
                restored,
                replacement,
                attempts={},
                callbacks=host.SaveCallbacks(
                    save_record=attempt_saves.append,
                    save_manifest=save,
                ),
            )
        assert store.read_manifest("run1") == fixtures.MANIFEST
        confirmed = host.publish_manifest(
            store,
            restored,
            fixtures.MANIFEST,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=attempt_saves.append,
                save_manifest=save,
            ),
        )
        assert confirmed.pending is None
        with pytest.raises(models.InvalidRecordError, match="every current"):
            host.publish_manifest(
                store,
                confirmed,
                replacement,
                attempts={},
                callbacks=host.SaveCallbacks(
                    save_record=attempt_saves.append,
                    save_manifest=save,
                ),
            )
        updated = host.publish_manifest(
            store,
            confirmed,
            replacement,
            attempts={fixtures.ATTEMPT1: None},
            callbacks=host.SaveCallbacks(
                save_record=attempt_saves.append,
                save_manifest=save,
            ),
        )
        assert updated.saved == replacement
        assert updated.pending is None


def test_manifest_transition_reconciles_pending_attempt_first(
    tmp_path: pathlib.Path,
) -> None:
    """Supersession cannot skip uncertain intent in the host record."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    records: list[host.AttemptRecord] = []
    manifest_saves: list[host.ManifestRecord] = []
    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    retry = dataclasses.replace(
        fixtures.ASSIGNMENT, assignment_id=fixtures.ATTEMPT2, revision=2
    )
    replacement = dataclasses.replace(
        fixtures.MANIFEST,
        revision=2,
        parents=(dataclasses.replace(fixtures.PARENT, tasks=(retry,)),),
    )
    publish = writer.publish

    def lose_ack(
        destination: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        publish(destination, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(store):
        manifest_record = host.publish_manifest(
            store,
            host.ManifestRecord("run1"),
            fixtures.MANIFEST,
            attempts={},
            callbacks=host.SaveCallbacks(
                save_record=records.append,
                save_manifest=manifest_saves.append,
            ),
        )
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                observation,
                save_record=records.append,
            )
    pending = host.parse_record(
        json.loads(json.dumps(host.record_data(records[-1])))
    )
    assert pending.pending is not None
    with monitor_support.server(store):
        with pytest.raises(
            models.InvalidRecordError, match="Missing bound attempt"
        ):
            host.publish_manifest(
                store,
                manifest_record,
                replacement,
                attempts={fixtures.ATTEMPT1: None},
                callbacks=host.SaveCallbacks(
                    save_record=records.append,
                    save_manifest=manifest_saves.append,
                ),
            )
        with (
            mock.patch.object(
                writer, "publish", side_effect=TimeoutError("Still uncertain")
            ),
            pytest.raises(TimeoutError),
        ):
            host.publish_manifest(
                store,
                manifest_record,
                replacement,
                attempts={fixtures.ATTEMPT1: pending},
                callbacks=host.SaveCallbacks(
                    save_record=records.append,
                    save_manifest=manifest_saves.append,
                ),
            )
        assert store.read_manifest("run1") == fixtures.MANIFEST
        assert manifest_saves[-1] == manifest_record
        result = host.publish_manifest(
            store,
            manifest_record,
            replacement,
            attempts={fixtures.ATTEMPT1: pending},
            callbacks=host.SaveCallbacks(
                save_record=records.append,
                save_manifest=manifest_saves.append,
            ),
        )
        assert result.saved == replacement
        assert records[-1].saved == pending.pending
        assert records[-1].pending is None
        assert store.read_current_report("run1", fixtures.ATTEMPT1) is None

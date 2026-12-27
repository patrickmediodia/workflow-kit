"""Tests of the installed package and its commands."""

from collections.abc import Iterator
import contextlib
import functools
import importlib.metadata
import json
import os
import pathlib
import select
import subprocess
import sys

import pytest

from tests import monitor_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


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


@contextlib.contextmanager
def _writer_process(
    root: pathlib.Path, bin_dir: pathlib.Path, directory: pathlib.Path
) -> Iterator[subprocess.Popen[str]]:
    """Run an installed writer until the block ends or the test stops it."""
    with subprocess.Popen(
        support.command(root, "serve", bin_dir=bin_dir),
        cwd=directory,
        env=support.outside_environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            _ready(process)
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


def _assert_writer_saves_records(
    root: pathlib.Path,
    bin_dir: pathlib.Path,
    input_file: pathlib.Path,
    manifest: models.Manifest,
    report: models.Report,
) -> str:
    """Publish through the running writer, which refuses an invalid record.

    Returns:
        The writer's confirmation of the saved report.
    """
    cli = functools.partial(support.run_report, bin_dir=bin_dir)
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
    return saved.stdout


def _assert_verify_reads_without_a_writer(
    root: pathlib.Path, bin_dir: pathlib.Path, report: models.Report
) -> None:
    """Verify a saved handoff, and report a usage error without arguments."""
    cli = functools.partial(support.run_report, bin_dir=bin_dir)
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


def test_cli_writer_required_and_exclusive(
    tmp_path: pathlib.Path, installed_bin: pathlib.Path
) -> None:
    """CLI processes share a writer; read-only verification survives it."""
    cli = functools.partial(support.run_report, bin_dir=installed_bin)
    root = tmp_path / "root"
    manifest = support.new_manifest()
    report = support.handoff_report(manifest)
    input_file = tmp_path / "request.json"
    input_file.write_text(json.dumps(records.manifest_data(manifest)))
    assert cli(root, "manifest", str(input_file)).returncode == 1
    assert not root.exists()
    with _writer_process(root, installed_bin, tmp_path) as process:
        assert cli(root, "serve").returncode != 0
        saved = _assert_writer_saves_records(
            root, installed_bin, input_file, manifest, report
        )
        input_file.write_text(json.dumps(records.report_data(report)))
        # Only the next writer may remove the socket after a crash.
        process.kill()
        process.wait(timeout=10)
    assert (root / ".writer.sock").is_socket()
    assert cli(root, "publish", str(input_file)).returncode == 1
    _assert_verify_reads_without_a_writer(root, installed_bin, report)
    with monitor_support.server(storage.StateStore(root)):
        replay = cli(root, "publish", str(input_file))
        assert replay.returncode == 0, replay.stderr
        assert replay.stdout == saved
    assert not (root / ".writer.sock").exists()


def _invoke(
    directory: pathlib.Path,
    environment: dict[str, str],
    command: list[str],
    *args: str,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*command, *args],
        cwd=directory,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _assert_manager_commands(
    installed_bin: pathlib.Path,
    directory: pathlib.Path,
    environment: dict[str, str],
) -> None:
    """The installed manager reports its version and lists its commands."""
    invoke = functools.partial(_invoke, directory, environment)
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


def test_installed_monitor_interfaces(
    tmp_path: pathlib.Path, installed_bin: pathlib.Path
) -> None:
    """Verify installed package contents and canonical Python entry points."""
    root = tmp_path / "state"
    with storage.StateStore(root).writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
        owner.write_report(fixtures.START)
    environment = support.outside_environment()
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
    'tracking/reporting/commands.py', 'tracking/reporting/named.py',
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
    host.report_event, host.publish_manifest, host.SaveCallbacks,
    verify.HandoffIdentity,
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

    invoke = functools.partial(_invoke, tmp_path, environment)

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

    _assert_manager_commands(installed_bin, tmp_path, environment)

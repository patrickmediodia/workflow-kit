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
from tests.tracking.reporting import named_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage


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
    root: pathlib.Path, bin_dir: pathlib.Path, input_file: pathlib.Path
) -> None:
    """Record through the running writer, which refuses what does not fit."""
    cli = functools.partial(support.run_report, root, bin_dir=bin_dir)
    result = cli(*named_support.new("create"))
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith('Saved: r / T-1 "Title T-1"')
    saved = cli(*named_support.on("record start"))
    assert saved.returncode == 0, saved.stderr
    assert "Recorded start, planned -> running" in saved.stdout
    again = cli(*named_support.on("record start"))
    assert again.returncode == 1
    assert "Cannot record start" in again.stderr
    input_file.write_text("{}")
    invalid = cli("resend", str(input_file))
    assert invalid.returncode == 1
    assert invalid.stdout == ""
    assert "Unexpected or missing record fields" in invalid.stderr


def _assert_commands_need_the_writer(
    root: pathlib.Path, bin_dir: pathlib.Path
) -> str:
    """Leave an update unsaved, and report a usage error without arguments.

    Returns:
        The printed command that sends the update again.
    """
    cli = functools.partial(support.run_report, root, bin_dir=bin_dir)
    lost = cli(*named_support.on("record progress"))
    assert lost.returncode == 1
    assert cli("show", "--run=r").returncode == 1
    invalid = cli("show")
    assert invalid.returncode == 2
    assert invalid.stdout == ""
    assert "required" in invalid.stderr
    line = named_support.printed_command(lost.stderr)
    assert str(bin_dir / "workflow-monitor-report") in line
    return line


def test_cli_writer_required_and_exclusive(
    tmp_path: pathlib.Path,
    installed_bin: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CLI processes share a writer, and a kept update outlives it."""
    # An unconfirmed save keeps its file in this folder.
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    cli = functools.partial(support.run_report, bin_dir=installed_bin)
    root = tmp_path / "root"
    assert cli(root, *named_support.new("create")).returncode == 1
    assert not root.exists()
    with _writer_process(root, installed_bin, tmp_path) as process:
        assert cli(root, "serve").returncode != 0
        _assert_writer_saves_records(
            root, installed_bin, tmp_path / "request.json"
        )
        # Only the next writer may remove the socket after a crash.
        process.kill()
        process.wait(timeout=10)
    assert (root / ".writer.sock").is_socket()
    line = _assert_commands_need_the_writer(root, installed_bin)
    store = storage.StateStore(root)
    with monitor_support.server(store):
        sent = named_support.paste(line)
        assert sent.returncode == 0, sent.stderr
        assert "running, update 2" in sent.stdout
        saved = named_support.saved(store)
        assert named_support.paste(line).returncode == 0
        assert named_support.saved(store) == saved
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
from workflow_kit.tracking.reporting import commands, named, writer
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
    'tracking/state/transitions.py', 'tracking/state/decisions.py',
    'tracking/persistence/__init__.py', 'tracking/persistence/switch.py',
    'tracking/reporting/steps.py', 'tracking/reporting/step_commands.py',
    'tracking/persistence/folders.py',
    'tracking/persistence/storage.py', 'tracking/reporting/__init__.py',
    'tracking/reporting/writer.py',
    'tracking/reporting/cli.py',
    'tracking/reporting/commands.py', 'tracking/reporting/named.py',
    'monitoring/__init__.py', 'monitoring/backend.py', 'monitoring/cli.py',
    'monitoring/export.py', 'monitoring/export_folder.py',
    'monitoring/names.py',
    'monitoring/web/address.js',
    'monitoring/web/age.js',
    'monitoring/web/app.js',
    'monitoring/web/data.js',
    'monitoring/web/frame.js',
    'monitoring/web/groups.js',
    'monitoring/web/index.html',
    'monitoring/web/lit-html-license.txt',
    'monitoring/web/lit-html.js',
    'monitoring/web/marks.js',
    'monitoring/web/navigation.js',
    'monitoring/web/order.js',
    'monitoring/web/problem.js',
    'monitoring/web/report.js',
    'monitoring/web/runs.js',
    'monitoring/web/style.css',
    'monitoring/web/tasks.js',
    'monitoring/web/words.js',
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
for module in (state, storage, reporting_cli, commands, named, writer,
               models, records, transitions):
    assert pathlib.Path(module.__file__).is_relative_to(sys.prefix)
parent = named.new_task('d', 'Deliverable', 'T-1', 'Title', 'worker')
empty = storage.StateStore(pathlib.Path.home() / 'empty')
assert named.new_run(empty, 'r', parent).parents == (parent,)
assert all(callable(function) for function in (
    named.next_report, commands.send, writer.serve, writer.publish,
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
            "cancelled": 0,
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

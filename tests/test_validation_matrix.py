"""Run the versioned ticket fixture matrix through production validation."""

from collections.abc import Callable
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
from zipfile import ZipFile

import pytest
from typer.testing import CliRunner

from workflow_kit.cli import app
from workflow_kit.ticket_validation import validate_planning
from workflow_kit.ticket_validation import validate_ticket

_ROOT = Path(__file__).resolve().parents[1]
_FIXTURES = _ROOT / "tests/fixtures/contracts/v1"
_CASES = json.loads((_FIXTURES / "cases.json").read_bytes())
_STAGES: dict[str, list[str]] = _CASES["stages"]
_RESEARCH = Path("plan/research.json")
_RUNNER = CliRunner()


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(document: object) -> bytes:
    return (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _git(repository: Path, *args: str) -> str:
    return subprocess.check_output(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "user.name=Fixture author",
            "-c",
            "user.email=fixtures@example.org",
            *args,
        ],
        cwd=repository,
        env={
            **os.environ,
            "GIT_AUTHOR_DATE": "2026-01-01T09:00:00Z",
            "GIT_COMMITTER_DATE": "2026-01-01T09:00:00Z",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        },
        text=True,
    ).strip()


def _commit(repository: Path, message: str) -> str:
    _git(repository, "add", ".")
    _git(repository, "commit", "-qm", message)
    return _git(repository, "rev-parse", "HEAD")


def _source_history(repository: Path) -> dict[str, str]:
    repository.mkdir(parents=True, exist_ok=True)
    _git(repository, "init", "-q", "--object-format=sha1")
    policy = _ROOT / "docs/workflow.md"
    _write(repository / "docs/workflow.md", policy.read_bytes())
    base = _commit(repository, "Record trusted policy")
    workflow = _ROOT / "examples/workflow.yaml"
    _write(repository / "examples/workflow.yaml", workflow.read_bytes())
    _write(repository / "ci/run-22.txt", b"CI verified the original handoff.\n")
    handoff = repository / "docs/handoff.md"
    _write(handoff, b"# Original handoff\n")
    first = _commit(repository, "Implement original handoff")
    handoff.write_bytes(b"# Revised handoff\n")
    second = _commit(repository, "Implement revised handoff")
    return {"c" * 40: base, "a" * 40: first, "b" * 40: second}


def _map_strings(value: Any, translate: Callable[[str], str]) -> Any:
    if isinstance(value, str):
        return translate(value)
    if isinstance(value, list):
        return [_map_strings(child, translate) for child in value]
    if isinstance(value, dict):
        return {
            field: _map_strings(child, translate)
            for field, child in value.items()
        }
    return value


def _retain_plan(ticket: Path) -> None:
    retained = ticket / "history/1"
    for path in [ticket / "plan.md", *sorted((ticket / "plan").glob("*.json"))]:
        _write(retained / path.relative_to(ticket), path.read_bytes())


def _record_research_reuse(ticket: Path) -> None:
    metadata = json.loads((ticket / "ticket.json").read_bytes())
    entry = {
        "ticketId": metadata["id"],
        "path": _RESEARCH.as_posix(),
        "sourceRevision": 1,
        "targetRevision": 2,
        "sourceSha256": _digest(
            (ticket / "history/1" / _RESEARCH).read_bytes()
        ),
        "targetSha256": _digest((ticket / _RESEARCH).read_bytes()),
    }
    _write(
        ticket / "history/reuse.json",
        _json_bytes({"schemaVersion": 1, "entries": [entry]}),
    )


def materialize_stage(
    repository: Path,
    stage: str,
    *,
    after: str | None = None,
) -> Path:
    """Overlay the declared stage and turn its illustrative pins into Git IDs.

    Remap digest pins recursively because updating commits in an artifact also
    changes every digest that refers to that artifact. Preserve original bytes
    when there are no replacements.
    """
    if after is None:
        commits = _source_history(repository)
        completed: list[str] = []
    else:
        commits = {
            label * 40: _git(repository, "rev-parse", revision)
            for label, revision in (
                ("c", "HEAD~2"),
                ("a", "HEAD~1"),
                ("b", "HEAD"),
            )
        }
        completed = _STAGES[after]
    overlays: list[str] = _STAGES[stage]
    assert completed == overlays[: len(completed)]
    layers = [
        sorted(path for path in (_FIXTURES / name).rglob("*") if path.is_file())
        for name in overlays
    ]
    root_name = (
        "draft-structured-handoff"
        if stage == "planning-only"
        else "042-structured-handoff"
    )
    ticket = repository / "project/records" / root_name
    original_by_digest = {
        _digest(path.read_bytes()): path for layer in layers for path in layer
    }

    @cache
    def normalized(path: Path) -> bytes:
        original = path.read_bytes()
        if path.suffix != ".json":
            return original
        source = json.loads(original)
        patched = _map_strings(source, translate)
        return _json_bytes(patched) if patched != source else original

    def translate(value: str) -> str:
        if value in commits:
            return commits[value]
        if value in original_by_digest:
            return _digest(normalized(original_by_digest[value]))
        return value

    for name, layer in zip(overlays, layers, strict=True):
        if name in completed:
            continue
        if name == "edit":
            _retain_plan(ticket)
        for path in layer:
            _write(
                ticket / path.relative_to(_FIXTURES / name), normalized(path)
            )
        if name == "edit":
            _record_research_reuse(ticket)
    return ticket


def _file_bytes(directory: Path) -> dict[Path, bytes]:
    return {
        path.relative_to(directory): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def _negative(repository: Path, ticket: Path) -> list[str]:
    before = _file_bytes(repository)
    first = _RUNNER.invoke(app, ["validate", str(ticket)])
    assert first.exit_code == 1, (first.stderr, first.exception)
    assert first.stdout == ""
    assert "Traceback" not in first.stderr
    assert _file_bytes(repository) == before
    second = _RUNNER.invoke(app, ["validate", str(ticket)])
    assert second.exit_code == first.exit_code
    assert second.stderr == first.stderr
    assert _file_bytes(repository) == before
    lines = first.stderr.splitlines()
    assert lines
    assert lines == sorted(lines, key=lambda line: line.split(": ", 1)[0])
    return lines


@pytest.mark.parametrize("stage", _STAGES)
def test_staged_runtime_validation(tmp_path: Path, stage: str) -> None:
    """Accept each stage and leave both the working tree and Git intact."""
    ticket = materialize_stage(tmp_path, stage)
    before = _file_bytes(tmp_path)
    result = _RUNNER.invoke(app, ["validate", str(ticket)])
    assert result.exit_code == 0, (result.stderr, result.exception)
    assert result.stderr == ""
    assert _file_bytes(tmp_path) == before


@pytest.mark.parametrize(
    ("gate", "revision", "relative"),
    [
        ("research-approval", 1, "plan.md"),
        ("plan-approval", 1, "plan/technical-plan.json"),
        ("merge-approval", 1, "plan.md"),
        ("merge-approval", 1, "plan/technical-plan.json"),
        ("pre-action-approval", 1, "plan.md"),
        ("pre-action-approval", 1, "plan/technical-plan.json"),
        ("pre-action-approval", 2, "plan.md"),
        ("pre-action-approval", 2, "plan/technical-plan.json"),
    ],
)
def test_decision_planning_pins_match_declared_revision(
    *, tmp_path: Path, gate: str, revision: int, relative: str
) -> None:
    """Check the exact bytes for every gate, including extra plan inputs."""
    pre_action = gate == "pre-action-approval"
    stage = "review-retried" if pre_action else "explicit-merge-approval"
    ticket = materialize_stage(tmp_path, stage)
    path = ticket / relative
    active = path.read_bytes()
    ticket_file = ticket / "ticket.json"
    document = json.loads(ticket_file.read_bytes())
    revision_root = ticket
    if revision != document["planRevision"]:
        revision_root = ticket / "history" / str(revision)
    if pre_action:
        risk = revision_root / "plan/risk-assessment.json"
        record = json.loads(risk.read_bytes())
        record["humanGates"].append(gate)
        risk.write_bytes(_json_bytes(record))
        alternate = (ticket / "history/1" / relative).read_bytes()
    else:
        alternate = active + b"\n"
    expected = (revision_root / relative).read_bytes()
    assert active != alternate

    active_commit = _commit(tmp_path, "Save active planning inputs")
    path.write_bytes(alternate)
    alternate_commit = _commit(tmp_path, "Save alternate planning bytes")
    path.write_bytes(active)
    exact_commit, wrong_commit = (
        (active_commit, alternate_commit)
        if revision_root == ticket
        else (alternate_commit, active_commit)
    )

    decisions = document["decisions"]
    if pre_action:
        decisions.append(
            {
                **decisions[0],
                "gate": gate,
                "sourceCommit": active_commit,
                "planRevision": revision,
                "inputs": [],
            }
        )
    index = next(i for i, item in enumerate(decisions) if item["gate"] == gate)
    inputs = decisions[index]["inputs"]
    location = f"ticket.json#/decisions/{index}/inputs/{len(inputs)}"
    reference = {"scope": "ticket", "path": relative}
    inputs.append({**reference, "commit": wrong_commit})
    ticket_file.write_bytes(_json_bytes(document))
    lines = _negative(tmp_path, ticket)
    assert f"{location}: pin differs from retained {relative}" in lines

    for pin in ({"commit": exact_commit}, {"sha256": _digest(expected)}):
        inputs[-1] = {**reference, **pin}
        ticket_file.write_bytes(_json_bytes(document))
        result = _RUNNER.invoke(app, ["validate", str(ticket)])
        assert result.exit_code == 0, (result.stderr, result.exception)
        assert result.stderr == ""


def _stage_for_overlay(overlay: str) -> str:
    return next(
        stage for stage, overlays in _STAGES.items() if overlay in overlays
    )


def _structural_id(case: dict[str, Any]) -> str:
    replacement = case.get("replacement", "<missing>")
    return f"{case['path']}:{case['field']}={replacement!r}"


@pytest.mark.parametrize(
    "case", _CASES["structuralFailures"], ids=_structural_id
)
def test_structural_failure_runtime(
    tmp_path: Path,
    case: dict[str, Any],
) -> None:
    """Report the schema keyword and file and field of each invalid record."""
    overlay, relative = case["path"].split("/", 1)
    ticket = materialize_stage(tmp_path, _stage_for_overlay(overlay))
    path = ticket / relative
    artifact = json.loads(path.read_bytes())
    parent = case.get("parent", [])
    node = artifact
    for component in parent:
        node = node[component]
    field = case["field"]
    assert field in node
    if "replacement" in case:
        node[field] = case["replacement"]
    else:
        del node[field]
    path.write_bytes(_json_bytes(artifact))

    lines = _negative(tmp_path, ticket)
    pointer = "".join(f"/{part}" for part in [*parent, field])
    ancestor = pointer.rsplit("/", 1)[0]
    locations = {relative + "#" + pointer}
    if case["expected"] == "required":
        locations.add(relative + "#" + ancestor)
    assert any(
        line.split(": ", 1)[0] in locations
        and case["expected"] in line
        and field in line
        for line in lines
    ), lines


def _semantic_id(case: dict[str, Any]) -> str:
    return f"{case['stage']}:{case['path']}{case.get('pointer', '')}"


@pytest.mark.parametrize("case", _CASES["semanticFailures"], ids=_semantic_id)
def test_semantic_failure_runtime(
    tmp_path: Path,
    case: dict[str, Any],
) -> None:
    """Reject each broken relationship at the changed record or its link."""
    ticket = materialize_stage(tmp_path, case["stage"])
    path = ticket / case["path"]
    if case["op"] == "remove-file":
        path.unlink()
    else:
        artifact = json.loads(path.read_bytes())
        parts = case["pointer"].removeprefix("/").split("/")
        node = artifact
        for component in parts[:-1]:
            node = (
                node[int(component)]
                if isinstance(node, list)
                else node[component]
            )
        value = case["value"]
        if value == "b" * 40:
            # Use the other real source rather than missing illustrative history.
            value = _git(tmp_path, "rev-parse", "HEAD")
        final = parts[-1]
        if case["op"] == "add":
            assert final == "-"
            node.append(value)
        else:
            assert case["op"] == "replace"
            key = int(final) if isinstance(node, list) else final
            assert node[key] != value
            node[key] = value
        path.write_bytes(_json_bytes(artifact))

    lines = _negative(tmp_path, ticket)
    assert _matches_semantic_failure(case, lines), (case["expected"], lines)


def _matches_semantic_failure(
    case: dict[str, Any],
    lines: list[str],
) -> bool:
    path = case["path"]
    pointer = case.get("pointer", "")
    value = str(case.get("value", ""))
    if case["op"] == "remove-file":
        return any(
            line.startswith(f"{path}#") and "missing" in line.lower()
            for line in lines
        )
    targeted = {
        "/issue/approvedPlanRevision": ((pointer,), ("revision",)),
        "/issue/directory": ((pointer,), ("042-structured-handoff",)),
        "/stories/-": (
            ("/stories/1/id", "/stories/1"),
            ("US-001", "duplicate"),
        ),
        "/criteria/-": (("/criteria/1", "/criteria/1/id"), ("AC-002", "task")),
        "/criteria/0/storyIds/0": ((pointer,), (value,)),
        "/results/0/checkId": ((pointer,), (value,)),
        "/checks/1/outcome": (
            ("/checks/1/evidence", "/checks/1", pointer),
            ("evidence",),
        ),
        "/binding/ticketId": ((pointer,), (value,)),
        "/binding/attempt": ((pointer,), ("attempt",)),
        "/binding/planRevision": ((pointer, "/binding/inputs/plan"), ("plan",)),
        "/binding/inputs/sourceCommit": ((pointer,), ("source",)),
    }
    pointers, keywords = targeted[pointer]
    locations = {f"{path}#{part}" for part in pointers}
    return any(
        location in locations
        and all(keyword.lower() in message.lower() for keyword in keywords)
        for location, message in (line.split(": ", 1) for line in lines)
    )


def _run_build(*args: str, cwd: Path, env: dict[str, str]) -> None:
    command = subprocess.run(
        list(args),
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert command.returncode == 0, (
        command.args,
        command.stdout,
        command.stderr,
    )


def _check_wheel_contents(wheel: Path) -> None:
    with ZipFile(wheel) as archive:
        members = set(archive.namelist())
        prefix = "workflow_kit_software_development/"
        expected = {
            "attempts",
            "ticket_approvals",
            "ticket_context",
            "ticket_git",
            "ticket_planning",
        }
        assert {f"{prefix}{name}.py" for name in expected} <= members
        assert (
            not {
                f"workflow_kit/{name}.py"
                for name in expected - {"ticket_approvals", "ticket_context"}
            }
            & members
        )
        schema_dir = _ROOT / "workflows/software-development/schemas/v1"
        schemas = {
            f"{prefix}schemas/v1/{source.name}": source.read_bytes()
            for source in schema_dir.glob("*.schema.json")
        }
        assert len(schemas) == 17
        assert {name for name in members if name.endswith(".schema.json")} == (
            set(schemas)
        )
        assert {name: archive.read(name) for name in schemas} == schemas


@pytest.fixture(scope="module", params=["editable", "wheel", "sdist"])
def installed_cli(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Path:
    """Install the lockfile and project via each supported distribution."""
    root = tmp_path_factory.mktemp("installation")
    source = root / "source"
    source.mkdir()
    for folder in ("src", "workflows"):
        shutil.copytree(
            _ROOT / folder,
            source / folder,
            ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"),
        )
    for name in ("pyproject.toml", "uv.lock", "README.md"):
        shutil.copyfile(_ROOT / name, source / name)

    environment = root / "environment"
    env = {
        **os.environ,
        "UV_PROJECT_ENVIRONMENT": str(environment),
        "UV_NO_ENV_FILE": "1",
    }
    env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONPATH", None)
    mode = request.param
    if mode != "editable":
        build_options = ("--wheel",) if mode == "wheel" else ()
        _run_build(
            "uv",
            "build",
            *build_options,
            "--offline",
            "--out-dir",
            str(root),
            cwd=source,
            env=env,
        )
    sync_options = ("--no-install-project",) if mode != "editable" else ()
    _run_build(
        "uv",
        "sync",
        "--python",
        sys.executable,
        "--offline",
        "--locked",
        "--no-dev",
        *sync_options,
        cwd=source,
        env=env,
    )
    if mode != "editable":
        (wheel,) = root.glob("workflow_kit-*.whl")
        _check_wheel_contents(wheel)
        _run_build(
            "uv",
            "pip",
            "install",
            "--offline",
            "--no-deps",
            "--python",
            str(environment / "bin/python"),
            str(wheel),
            cwd=root,
            env=env,
        )
    return environment / "bin/workflow"


def test_installed_package_through_plan_edit_and_retry(
    installed_cli: Path,
    tmp_path: Path,
) -> None:
    """Exercise the installed CLI and explicit state outside the source tree."""
    repo = tmp_path / "repo"
    ticket = materialize_stage(repo, "council-events-added")
    workflow = repo / "examples/workflow.yaml"
    state = repo / "examples/ticket.json"
    state.write_bytes((_ROOT / "examples/ticket.json").read_bytes())
    guide = repo / "examples/README.md"
    guide.write_bytes((_ROOT / "examples/README.md").read_bytes())
    structured_workflow = repo / "examples/workflow-v3.yaml"
    structured_workflow.write_bytes(
        workflow.read_bytes().replace(b"version: 1\n", b"version: 3\n", 1)
    )
    # Block Python network calls and Git transports in the installed process.
    network_guard = tmp_path / "network-guard"
    _write(
        network_guard / "sitecustomize.py",
        b"import sys\n"
        b"def offline(event, args):\n"
        b"    if event.startswith('socket.'):\n"
        b"        raise RuntimeError(f'Unexpected network attempt: {event}')\n"
        b"sys.addaudithook(offline)\n",
    )
    env = {
        **os.environ,
        "GIT_ALLOW_PROTOCOL": "",
        "PYTHONNOUSERSITE": "1",
        "PYTHONPATH": str(network_guard),
    }

    def run(*args: str, exit_code: int = 0) -> subprocess.CompletedProcess[str]:
        before = _file_bytes(repo)
        command = subprocess.run(
            [str(installed_cli), *args],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert command.returncode == exit_code, (command.args, command.stderr)
        assert _file_bytes(repo) == before
        return command

    def compare_validators() -> None:
        program = (
            "import json, sys; from pathlib import Path; "
            "from workflow_kit.ticket_validation import "
            "validate_planning, validate_ticket; "
            "path = Path(sys.argv[1]); "
            "print(json.dumps([list(map(str, validate(path))) "
            "for validate in (validate_planning, validate_ticket)]))"
        )
        result = subprocess.run(
            [
                str(installed_cli.with_name("python")),
                "-c",
                program,
                str(ticket),
            ],
            cwd=repo,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        assert json.loads(result.stdout) == [
            list(map(str, validate_planning(ticket))),
            list(map(str, validate_ticket(ticket))),
        ]

    def readiness() -> tuple[str, str, str]:
        args = (str(state), "--workflow", str(workflow), "--json")
        status = run("status", *args)
        ready = run("next", *args)
        graph = run("graph", str(workflow), "--output", str(guide), "--check")
        assert status.stderr == ready.stderr == graph.stderr == ""
        return status.stdout, ready.stdout, graph.stdout

    baseline = readiness()
    assert [
        step["step"]
        for step in json.loads(baseline[0])["steps"]
        if step["state"] == "completed"
    ] == ["research", "research-approval"]
    assert json.loads(baseline[1])["ready"] == [
        {"stage": "plan", "step": "user-stories"},
        {"stage": "plan", "step": "technical-exploration"},
    ]

    ticket_state = ticket / "ticket.json"
    structured_args = (
        str(ticket_state),
        "--workflow",
        str(structured_workflow),
        "--json",
    )
    structured_status = run("status", *structured_args)
    explicit = json.loads(ticket_state.read_bytes())["completedSteps"]
    assert [
        step["step"]
        for step in json.loads(structured_status.stdout)["steps"]
        if step["state"] == "completed"
    ] == explicit
    structured_next = run("next", *structured_args)
    assert json.loads(structured_next.stdout)["ready"] == [
        {"stage": "implement", "step": "implementation"},
    ]

    compare_validators()
    assert run("validate", str(ticket)).stderr == ""
    frozen = {
        relative: data
        for relative, data in _file_bytes(ticket).items()
        if "attempt/1" in relative.as_posix()
    }
    assert frozen
    prior = "council-events-added"
    for stage in ("plan-edited", "review-retried"):
        assert materialize_stage(repo, stage, after=prior) == ticket
        compare_validators()
        assert run("validate", str(ticket)).stderr == ""
        assert all(
            (ticket / path).read_bytes() == data
            for path, data in frozen.items()
        )
        prior = stage

    historical = ticket / "history/1/plan.md"
    retained = historical.read_bytes()
    historical.unlink()
    compare_validators()
    bad = run("validate", str(ticket), exit_code=1)
    assert bad.stdout == ""
    assert "history/1/plan.md" in bad.stderr
    historical.write_bytes(retained)
    compare_validators()
    assert run("validate", str(ticket)).stderr == ""
    assert run("validate", exit_code=2).stderr
    assert readiness() == baseline
    assert run("status", *structured_args).stdout == structured_status.stdout
    assert run("next", *structured_args).stdout == structured_next.stdout

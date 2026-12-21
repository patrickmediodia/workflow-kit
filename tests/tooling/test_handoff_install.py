"""Verify the installed monitor ships the authoritative worker result schema."""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_installed_handoff(tmp_path: pathlib.Path) -> None:
    """Validate a worker result using only the installed wheel and stdlib."""
    wheels = tmp_path / "wheels"
    installed = tmp_path / "installed"
    subprocess.run(
        [
            "uv",
            "build",
            "--wheel",
            "--offline",
            "--python",
            sys.executable,
            "--out-dir",
            str(wheels),
        ],
        cwd=ROOT,
        check=True,
    )
    (wheel,) = wheels.glob("*.whl")
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--offline",
            "--no-deps",
            "--target",
            str(installed),
            str(wheel),
        ],
        cwd=tmp_path,
        check=True,
    )
    schema = ROOT / "schemas/handoff.schema.json"
    installed_schema = installed / schema.name
    assert installed_schema.read_bytes() == schema.read_bytes()
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "from workflow_monitor import handoff; "
                "sys.exit(handoff.main(sys.argv[2:]))"
            ),
            str(installed),
            str(ROOT / "examples/handoffs/completed.json"),
            "--assignment-id",
            "8383b201-26be-4c91-8ba6-c824c0f39a90",
            "--task-id",
            "write",
            "--role",
            "implementer",
            "--revision",
            "1",
            "--settings",
            "Unverified",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Created greeting.sh." in result.stdout

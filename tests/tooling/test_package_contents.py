"""Test which files of the source tree go into the built package."""

import pathlib
import shutil
import subprocess
import sys
import tarfile
import zipfile

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_WEB = pathlib.PurePosixPath("src/workflow_kit/monitoring/web")
_PAGE_TOOLS = {
    "biome.json",
    "node_modules",
    "package-lock.json",
    "package.json",
}


def _members(artifact: pathlib.Path) -> list[str]:
    if artifact.suffix == ".whl":
        with zipfile.ZipFile(artifact) as wheel:
            return wheel.namelist()
    with tarfile.open(artifact) as sdist:
        return sdist.getnames()


@pytest.mark.parametrize("kind", ["sdist", "wheel"])
def test_package_leaves_out_the_page_tools(
    tmp_path: pathlib.Path, kind: str
) -> None:
    """Installed tools and their settings stay out of what users install."""
    project = tmp_path / "project"
    shutil.copytree(
        _ROOT / "src",
        project / "src",
        ignore=shutil.ignore_patterns("node_modules"),
    )
    shutil.copy(_ROOT / "pyproject.toml", project)
    installed = project / _WEB / "node_modules/tool"
    installed.mkdir(parents=True)
    (installed / "index.js").write_text("tool")
    subprocess.run(
        [
            "uv",
            "build",
            "--offline",
            f"--{kind}",
            "--python",
            sys.executable,
            "--out-dir",
            str(tmp_path / "dist"),
        ],
        cwd=project,
        check=True,
        timeout=60,
    )

    (artifact,) = (tmp_path / "dist").glob("workflow_kit-*")
    paths = [pathlib.PurePosixPath(name) for name in _members(artifact)]

    assert any(path.match("monitoring/web/app.js") for path in paths)
    assert [path for path in paths if _PAGE_TOOLS & set(path.parts)] == []

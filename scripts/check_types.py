"""Run strict mypy on both packages, the tests, and this script."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def main() -> int:
    """Stage the mapped Python sources under their import name for mypy."""
    root = Path(__file__).resolve().parents[1]
    workflow = root / "workflows/software-development"
    with TemporaryDirectory(prefix="workflow-kit-mypy-") as directory:
        module_path = Path(directory)
        package = module_path / "workflow_kit_software_development"
        for source in workflow.rglob("*.py"):
            target = package / source.relative_to(workflow)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)

        env = os.environ.copy()
        search_path = [str(module_path)]
        if env.get("MYPYPATH"):
            search_path.append(env["MYPYPATH"])
        env["MYPYPATH"] = os.pathsep.join(search_path)
        # Use the current interpreter and fixed arguments with the staged path.
        return subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "mypy",
                "src",
                "tests",
                "scripts/check_types.py",
                str(package),
            ],
            cwd=root,
            env=env,
            check=False,
        ).returncode


if __name__ == "__main__":
    sys.exit(main())

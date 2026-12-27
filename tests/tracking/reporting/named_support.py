"""Help the tests of the commands that take names."""

import pathlib
import subprocess

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli
from workflow_kit.tracking.state import models


def run(store: storage.StateStore, *args: str) -> int:
    """Run the report command in this process.

    Returns:
        Its exit status.
    """
    return cli.main(["--root", str(store.root), *args])


def on(command: str, task: str = "T-1", run_id: str = "r") -> list[str]:
    """Start the arguments of a command about one task.

    Returns:
        The command with its run and task names.
    """
    return [*command.split(), "--run", run_id, "--task", task]


def new(command: str, task: str = "T-1", run_id: str = "r") -> list[str]:
    """Build the arguments that create or add a task.

    Returns:
        The command with a parent, title and owner.
    """
    return [
        *on(command, task, run_id),
        "--parent=d",
        "--parent-title=Deliverable",
        f"--title=Title {task}",
        "--owner=implementer",
    ]


def saved(store: storage.StateStore, run_id: str = "r") -> models.RunState:
    """Read a run that the test expects to be saved.

    Returns:
        The saved run.
    """
    run_state = store.read_run(run_id)
    assert run_state is not None
    return run_state


def printed_command(output: str) -> str:
    """Find the command that the output tells the user to paste.

    Returns:
        The whole line that runs resend.
    """
    (line,) = [
        line.strip()
        for line in output.splitlines()
        if line.startswith("  ") and " resend " in line
    ]
    return line


def paste(line: str) -> subprocess.CompletedProcess[str]:
    """Run a printed command as a user would.

    Returns:
        The finished command.
    """
    return subprocess.run(
        line,
        shell=True,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def printed_show(output: str) -> str:
    """Find the command that the output gives to check what is saved.

    Returns:
        The whole line that runs show.
    """
    (line,) = [
        line.strip()
        for line in output.splitlines()
        if line.startswith("  ") and " --root " in line and " show " in line
    ]
    return line


def follow(output: str) -> str:
    """Do steps 2 and 3 of the message after a failed save.

    Returns:
        "confirmed" or "refused", after which the file is deleted. "open" to
        keep the file and fix the reason, or "show failed" to do what show says.
    """
    resend = printed_command(output)
    result = paste(resend)
    if result.returncode and "Refused for good: " not in result.stderr:
        shown = paste(printed_show(output))
        if shown.returncode and "Unknown run" not in shown.stderr:
            return "show failed"
        result = paste(resend)
    if result.returncode == 0:
        return "confirmed"
    return "refused" if "Refused for good: " in result.stderr else "open"


def state_store(tmp_path: pathlib.Path) -> storage.StateStore:
    """Open a throwaway state folder, with a space in its name.

    Returns:
        The store.
    """
    return storage.StateStore(tmp_path / "state folder")

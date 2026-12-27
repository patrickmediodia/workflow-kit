"""Record a run by its names: the functions, their commands and output."""

import argparse
from collections.abc import Callable
import json
import os
import pathlib
import shlex
import sys
import tempfile

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

NAMES = ("create", "add", "record", "retry", "show", "resend")

type _Handler = Callable[[storage.StateStore, argparse.Namespace], None]
type _Subcommands = argparse._SubParsersAction[argparse.ArgumentParser]


class UnconfirmedError(Exception):
    """A save without a confirmation, explained in several lines."""


def _data(update: storage.Update) -> dict[str, object]:
    if isinstance(update, models.Manifest):
        return records.manifest_data(update)
    return records.report_data(update)


def _command(store: storage.StateStore, *args: str) -> str:
    # Running the module with this interpreter works from any folder.
    program = [sys.executable, "-m", "workflow_kit.tracking.reporting.cli"]
    return shlex.join([*program, "--root", str(store.root), *args])


def _keep(update: storage.Update) -> str:
    # mkstemp creates a file that only this user can read.
    fd, path = tempfile.mkstemp(prefix="workflow-update-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as kept:
            json.dump(_data(update), kept)
    except OSError:
        os.unlink(path)
        raise
    return path


def _start_writer(store: storage.StateStore, error: Exception) -> str:
    if not isinstance(error, (FileNotFoundError, ConnectionRefusedError)):
        return ""
    serve = _command(store, "serve")
    return f"\nThe writer is not running. Start it first: {serve}"


def _unconfirmed(
    store: storage.StateStore,
    update: storage.Update,
    error: Exception,
    path: str | None,
) -> UnconfirmedError:
    first = f"Save not confirmed: {records.safe_text(str(error))}"
    first += _start_writer(store, error)
    try:
        path = path or _keep(update)
    except OSError as failure:
        return UnconfirmedError(
            f"{first}\nThe update could not be kept: "
            f"{records.safe_text(str(failure))}\nRun: "
            f"{_command(store, 'show', '--run', update.run_id)}\nIf the writer "
            "refuses that too, restart it, run show again and record what is "
            "missing."
        )
    return UnconfirmedError(
        f"{first}\nThe update is kept. Send it again before you record "
        f"anything else in this run:\n  {_command(store, 'resend', path)}\n"
        "Delete the file after that command confirms or refuses it."
    )


def _failure(
    store: storage.StateStore,
    update: storage.Update,
    error: Exception,
    path: str | None,
) -> Exception:
    # While one save of a run is uncertain, the writer refuses the run's other
    # updates before it looks at them.
    if "uncertain receipts" in str(error):
        return models.InvalidRecordError(
            "Nothing was saved: an earlier save in this run is unconfirmed. "
            "Run the command that it printed, then try this one again. If you "
            "no longer have it, restart the writer first."
        )
    try:
        run = named.read_run(store, update.run_id)
    except models.InvalidRecordError:
        run = None
    if named.compare(run, update)[1]:
        return models.InvalidRecordError(
            f"Not confirmed: {error}. Something else was saved first, so this "
            "update cannot be sent again. Run: "
            f"{_command(store, 'show', '--run', update.run_id)} . Then record "
            "it again only if it is still missing and still true."
        )
    return _unconfirmed(store, update, error, path)


def _send(
    store: storage.StateStore, update: storage.Update, path: str | None = None
) -> None:
    try:
        writer.publish(store, update)
    except (
        storage.AggregateSizeRejectedError,
        models.ManifestRejectedError,
    ) as error:
        raise models.InvalidRecordError(
            f"Nothing was saved: {error}. Correct the cause and try again."
        ) from error
    except (OSError, models.InvalidRecordError) as error:
        raise _failure(store, update, error, path) from error
    try:
        if not named.compare(named.read_run(store, update.run_id), update)[0]:
            raise models.InvalidRecordError("The saved run does not show it")
    except models.InvalidRecordError as error:
        raise _unconfirmed(store, update, error, path) from error


def _saved_task(
    store: storage.StateStore, manifest: models.Manifest, task_id: str
) -> named.Task:
    _send(store, manifest)
    return named.find(models.RunState(manifest), task_id)


def create(
    store: storage.StateStore, run_id: str, new: named.NewTask
) -> named.Task:
    """Create a run with its first task.

    Returns:
        The saved task.
    """
    return _saved_task(store, named.new_run(store, run_id, new), new.task_id)


def add(
    store: storage.StateStore, run_id: str, new: named.NewTask
) -> named.Task:
    """Add a planned task to a saved run.

    Returns:
        The saved task.
    """
    run = named.saved_run(store, run_id)
    return _saved_task(store, named.added_task(run, new), new.task_id)


def retry(
    store: storage.StateStore,
    run_id: str,
    task_id: str,
    owner: str | None = None,
) -> named.Task:
    """Give a task a new attempt.

    Returns:
        The saved task.
    """
    run = named.saved_run(store, run_id)
    manifest = named.next_attempt(run, task_id, owner)
    return _saved_task(store, manifest, task_id)


def record(
    store: storage.StateStore,
    run_id: str,
    task_id: str,
    event: models.Event,
    facts: named.Facts,
) -> tuple[named.Task, models.Report]:
    """Record what happens to a task now.

    Returns:
        The task as it was, and the saved report.
    """
    run = named.saved_run(store, run_id)
    report = named.next_report(run, task_id, event, facts)
    _send(store, report)
    return named.find(run, task_id), report


def show(
    store: storage.StateStore, run_id: str, task_id: str | None = None
) -> list[named.Task]:
    """Confirm that the writer runs and read the saved tasks.

    Returns:
        The named task, or every task of the run.

    Raises:
        UnconfirmedError: The writer did not confirm the saved task list.
    """
    run = named.saved_run(store, run_id)
    if task_id is not None:
        named.find(run, task_id)
    # The writer confirms an unchanged task list without changing the run.
    try:
        writer.publish(store, run.manifest)
    except (OSError, models.InvalidRecordError) as error:
        hint = _start_writer(store, error) or (
            "\nRun show again. If it still fails, run the command that an "
            "unconfirmed save printed. Without one, restart the writer."
        )
        raise UnconfirmedError(
            "The writer did not confirm the run: "
            f"{records.safe_text(str(error))}{hint}"
        ) from error
    run = named.saved_run(store, run_id)
    if task_id is None:
        return list(named.tasks(run).values())
    return [named.find(run, task_id)]


def _read_kept(path: pathlib.Path) -> storage.Update:
    try:
        data = storage.read_json(path, limit=models.MAX_MANIFEST_BYTES)
        parse: Callable[[object], storage.Update] = records.parse_report
        if isinstance(data, dict) and "parents" in data:
            parse = records.parse_manifest
        update = parse(data)
        if json.loads(json.dumps(_data(update))) != data:
            raise models.InvalidRecordError("It is not in the kept form")
    except (OSError, models.InvalidRecordError) as error:
        raise models.InvalidRecordError(
            f"Nothing was sent: cannot resend {path}: {error}. Give the file "
            "that an unconfirmed save kept, unchanged."
        ) from error
    return update


def resend(store: storage.StateStore, path: pathlib.Path) -> storage.Update:
    """Send a kept update again, exactly as it was saved.

    Returns:
        The confirmed update.
    """
    update = _read_kept(path)
    _send(store, update, str(path.absolute()))
    return update


def _new_task(args: argparse.Namespace) -> named.NewTask:
    return named.NewTask(
        args.task, args.title, args.owner, args.parent, args.parent_title
    )


def _planned(task: named.Task) -> str:
    return f"{task}, planned, attempt ID {task.assignment.assignment_id}"


def _create(store: storage.StateStore, args: argparse.Namespace) -> None:
    task = create(store, args.run, _new_task(args))
    print(f"Created run: {task}, planned")


def _add(store: storage.StateStore, args: argparse.Namespace) -> None:
    print(f"Added: {_planned(add(store, args.run, _new_task(args)))}")


def _retry(store: storage.StateStore, args: argparse.Namespace) -> None:
    task = retry(store, args.run, args.task, args.owner)
    print(f"New attempt: {_planned(task)}")


def _record(store: storage.StateStore, args: argparse.Namespace) -> None:
    facts = named.Facts(
        summary=args.summary,
        details=args.details,
        evidence=tuple(args.evidence),
        blockers=tuple(args.blocker),
        outcome=models.Handoff(args.outcome) if args.outcome else None,
    )
    event = models.Event(args.event)
    task, report = record(store, args.run, args.task, event, facts)
    print(
        f"Recorded {event}, {task.progress} -> {report.progress}: {task}, "
        f"update {report.sequence}"
    )


def _show(store: storage.StateStore, args: argparse.Namespace) -> None:
    for task in show(store, args.run, args.task):
        report = task.report
        latest = (
            f" ({report.event}, update {report.sequence})" if report else ""
        )
        print(
            f"{task}, {task.progress}{latest}, attempt ID "
            f"{task.assignment.assignment_id}"
        )
        if args.task:
            print(
                json.dumps(records.report_data(report), indent=2)
                if report
                else "No report is saved for this attempt."
            )


def _resend(store: storage.StateStore, args: argparse.Namespace) -> None:
    update = resend(store, args.file)
    run = named.saved_run(store, update.run_id)
    if isinstance(update, models.Manifest):
        print(f"Confirmed the task list of {update.run_id}:")
        for task in named.tasks(models.RunState(update)).values():
            print(task)
        return
    print(
        f"Confirmed {update.event}: {named.find(run, update.task_id)}, "
        f"update {update.sequence}"
    )


def _name(value: str) -> str:
    if not records.valid_id(value):
        raise argparse.ArgumentTypeError(
            f"invalid name {value!r}: use 1 to {models.MAX_ID_LENGTH} "
            "letters, digits, '_' or '-', starting with a letter or digit"
        )
    return value


def _parser(
    subcommands: _Subcommands, name: str, handler: _Handler, description: str
) -> argparse.ArgumentParser:
    parser = subcommands.add_parser(
        name,
        help=description.partition(".")[0],
        description=f"{description} Exit status: 0 saved or confirmed, 1 "
        "refused or unconfirmed, 2 wrong options.",
        allow_abbrev=False,
    )
    parser.set_defaults(handler=handler)
    return parser


def _named_parser(
    subcommands: _Subcommands, name: str, handler: _Handler, description: str
) -> argparse.ArgumentParser:
    parser = _parser(subcommands, name, handler, description)
    parser.add_argument("--run", type=_name, required=True, help="run name")
    parser.add_argument(
        "--task", type=_name, required=name != "show", help="task name"
    )
    return parser


def _task_options(parser: argparse.ArgumentParser, *, new_run: bool) -> None:
    parser.add_argument(
        "--parent", type=_name, required=True, help="name of the deliverable"
    )
    parser.add_argument(
        "--parent-title",
        required=new_run,
        help="title of the parent, needed for a new one",
    )
    parser.add_argument("--title", required=True, help="title of the task")
    parser.add_argument(
        "--owner", required=True, help="who does the task, such as a role"
    )


def _record_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "event",
        metavar="EVENT",
        choices=[event.value for event in models.Event],
        help="start (planned task), resume (blocked task), or progress, block, "
        "handoff or early-exit (running or blocked task)",
    )
    parser.add_argument("--summary", default="", help="one line about it")
    parser.add_argument("--details", default="", help="longer text")
    parser.add_argument(
        "--evidence", action="append", default=[], help="repeat for each item"
    )
    parser.add_argument(
        "--blocker", action="append", default=[], help="repeat for each item"
    )
    parser.add_argument(
        "--outcome",
        choices=[outcome.value for outcome in models.Handoff],
        help="for a handoff only, and required there. A handoff needs "
        "--summary, Completed also --evidence, Blocked also --blocker",
    )


def add_commands(subcommands: _Subcommands) -> None:
    """Add the commands that record a run by its names."""
    parser = _named_parser(
        subcommands,
        "create",
        _create,
        "Create a run with its first task. Refused if the run exists.",
    )
    _task_options(parser, new_run=True)
    parser = _named_parser(
        subcommands,
        "add",
        _add,
        "Add a planned task to a saved run. Prints the attempt ID.",
    )
    _task_options(parser, new_run=False)
    parser = _named_parser(
        subcommands,
        "record",
        _record,
        "Record what happens to a task now. Its progress must allow the "
        "event. A recorded handoff does not accept the work.",
    )
    _record_options(parser)
    parser = _named_parser(
        subcommands,
        "retry",
        _retry,
        "Start a new attempt after a handoff or early exit, or name a new "
        "owner for a task that has not started. Prints the attempt ID.",
    )
    parser.add_argument("--owner", help="new owner, the same one if left out")
    _named_parser(
        subcommands,
        "show",
        _show,
        "Confirm that the writer runs and print the saved tasks. With --task, "
        "also print that task's saved report.",
    )
    parser = _parser(
        subcommands,
        "resend",
        _resend,
        "Send an unconfirmed update again, exactly as it was kept. Use it only "
        "for the file that this tool kept, never for a file that you wrote.",
    )
    parser.add_argument("file", metavar="FILE", type=pathlib.Path)


def run(
    store: storage.StateStore,
    args: argparse.Namespace,
    usage_error: Callable[[str], object],
) -> int:
    """Run one of the commands that add_commands defines.

    Returns:
        Zero after a confirmed save, or one if the save is not confirmed.
    """
    if args.command == "record" and (args.event == models.Event.HANDOFF) != (
        args.outcome is not None
    ):
        usage_error("record handoff needs --outcome, and no other event does")
    try:
        args.handler(store, args)
    except UnconfirmedError as error:
        print(error, file=sys.stderr)
        return 1
    return 0

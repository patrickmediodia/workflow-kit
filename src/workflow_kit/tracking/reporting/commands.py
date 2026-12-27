"""Record a run by its names: the commands, sending and output."""

import argparse
import json
import pathlib
import shlex
import sys
import tempfile

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

type _Subcommands = argparse._SubParsersAction[argparse.ArgumentParser]

HELP = {
    "create": "Create a run with its first task.",
    "add": "Add a planned task to a saved run.",
    "record": "Record what happens to a task now.",
    "retry": "Start a new attempt, or change a planned task's owner.",
    "show": "Confirm that the writer runs and print what is saved.",
    "resend": "Send again an update that this tool kept. No other file.",
}


class UnconfirmedError(Exception):
    """The writer did not confirm. The message says what to do next."""


def _data(update: storage.Update) -> dict[str, object]:
    if isinstance(update, models.Manifest):
        return records.manifest_data(update)
    return records.report_data(update)


def _keep(
    store: storage.StateStore, update: storage.Update, path: str | None
) -> str:
    show = f"run show --run {update.run_id}"
    try:
        if path is None:
            # Only this user can read the file.
            with tempfile.NamedTemporaryFile(
                "w", prefix="workflow-update-", suffix=".json", delete=False
            ) as kept:
                json.dump(_data(update), kept)
                path = kept.name
    except OSError as error:
        return (
            f"The update could not be kept: {records.safe_text(str(error))}\n"
            f"Next, {show}. If that fails too, restart the writer first."
        )
    # The script beside the interpreter runs even when it is not on PATH.
    program = pathlib.Path(sys.executable).with_name("workflow-monitor-report")
    again = [str(program), "--root", str(store.root), "resend", path]
    return (
        "The update is kept. Start the writer if it is stopped, then send the "
        "update again before you record anything else in this run:\n  "
        f"{shlex.join(again)}\nIf that is refused, {show} and record only "
        "what is still missing. Delete the file after either answer."
    )


def send(
    store: storage.StateStore, update: storage.Update, path: str | None = None
) -> None:
    """Send a built update. path names a file that already keeps it.

    Raises:
        UnconfirmedError: The save is not confirmed. The update is then kept.
    """
    try:
        writer.publish(store, update)
        run = store.read_run(update.run_id)
        if run and update in (run.manifest, *run.reports):
            return
        reason = "the saved run does not show it"
    except (OSError, models.InvalidRecordError) as error:
        reason = str(error)
    raise UnconfirmedError(
        f"Save not confirmed: {records.safe_text(reason)}\n"
        f"{_keep(store, update, path)}"
    )


def _line(task: named.Task) -> str:
    saved = f", update {task.report.sequence}" if task.report else ""
    return (
        f"{task}, {task.progress}{saved}, attempt ID "
        f"{task.assignment.assignment_id}"
    )


def _save_tasks(store: storage.StateStore, args: argparse.Namespace) -> None:
    if args.command == "retry":
        run = named.saved_run(store, args.run)
        manifest = named.next_attempt(run, args.task, args.owner)
    else:
        new = named.new_task(
            args.parent, args.parent_title, args.task, args.title, args.owner
        )
        manifest = (
            named.new_run(store, args.run, new)
            if args.command == "create"
            else named.added_task(named.saved_run(store, args.run), new)
        )
    send(store, manifest)
    task = named.find(models.RunState(manifest), args.task)
    print(f"Saved: {_line(task)}")


def _record(store: storage.StateStore, args: argparse.Namespace) -> None:
    run = named.saved_run(store, args.run)
    facts = named.Facts(
        summary=args.summary,
        details=args.details,
        evidence=tuple(args.evidence),
        blockers=tuple(args.blocker),
        outcome=args.outcome,
    )
    report = named.next_report(run, args.task, args.event, facts)
    send(store, report)
    task = named.find(run, args.task)
    print(
        f"Recorded {args.event}, {task.progress} -> {report.progress}: {task}, "
        f"update {report.sequence}"
    )


def _show(store: storage.StateStore, args: argparse.Namespace) -> None:
    run = named.saved_run(store, args.run)
    # Confirming the list shows that the writer runs and saved what it had.
    try:
        writer.publish(store, run.manifest)
    except (OSError, models.InvalidRecordError) as error:
        raise models.InvalidRecordError(
            f"The writer did not confirm the run: {error}. If it is stopped, "
            "start it with serve. If not, repeat show, then resend or restart."
        ) from error
    run = named.saved_run(store, args.run)
    every = [task.task_id for _, task in run.manifest.iter_tasks()]
    for name in [args.task] if args.task else every:
        task = named.find(run, name)
        print(_line(task))
    if args.task and task.report:
        print(json.dumps(records.report_data(task.report), indent=2))


def _resend(store: storage.StateStore, args: argparse.Namespace) -> None:
    try:
        data = storage.read_json(args.file, limit=models.MAX_MANIFEST_BYTES)
        update: storage.Update = (
            records.parse_manifest(data)
            if isinstance(data, dict) and "parents" in data
            else records.parse_report(data)
        )
        if json.loads(json.dumps(_data(update))) != data:
            raise models.InvalidRecordError("It is not as the tool kept it")
    except (OSError, models.InvalidRecordError) as error:
        raise models.InvalidRecordError(
            f"Nothing was sent: {error}. Give the file that an unconfirmed "
            "save kept, unchanged."
        ) from error
    send(store, update, str(args.file.absolute()))
    run = named.saved_run(store, update.run_id)
    for _, task in run.manifest.iter_tasks():
        if (
            isinstance(update, models.Manifest)
            or task.task_id == update.task_id
        ):
            print(f"Confirmed: {_line(named.find(run, task.task_id))}")


def _name(value: str) -> str:
    if not records.valid_id(value):
        rule = "use letters, digits, '_' and '-'"
        raise argparse.ArgumentTypeError(f"invalid name {value!r}: {rule}")
    return value


def _task_options(parser: argparse.ArgumentParser, *, new_run: bool) -> None:
    parser.add_argument(
        "--parent", type=_name, required=True, help="name of the deliverable"
    )
    parser.add_argument(
        "--parent-title", required=new_run, help="needed for a new parent"
    )
    parser.add_argument("--title", required=True)
    parser.add_argument("--owner", required=True, help="such as a role")


def _record_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "event",
        metavar="EVENT",
        type=models.Event,
        choices=list(models.Event),
        help="start (planned task), resume (blocked task), or progress, block, "
        "handoff or early-exit (running or blocked task)",
    )
    parser.add_argument("--summary", default="")
    parser.add_argument("--details", default="")
    for option in ("--evidence", "--blocker"):
        parser.add_argument(
            option, action="append", default=[], help="repeat for each item"
        )
    parser.add_argument(
        "--outcome",
        type=models.Handoff,
        choices=list(models.Handoff),
        help="needed for a handoff, with --summary. Completed also needs "
        "--evidence, and Blocked --blocker",
    )


def add_commands(subcommands: _Subcommands) -> None:
    """Add the commands that record a run by its names."""
    for name, text in HELP.items():
        parser = subcommands.add_parser(
            name, help=text, description=text, allow_abbrev=False
        )
        if name == "resend":
            parser.add_argument("file", metavar="FILE", type=pathlib.Path)
            continue
        parser.add_argument("--run", type=_name, required=True)
        parser.add_argument("--task", type=_name, required=name != "show")
        if name in ("create", "add"):
            _task_options(parser, new_run=name == "create")
        elif name == "record":
            _record_options(parser)
        elif name == "retry":
            parser.add_argument("--owner", help="new owner, if it changes")


def run(store: storage.StateStore, args: argparse.Namespace) -> int:
    """Run the command that args name.

    Returns:
        Zero after a confirmation, or one without it.
    """
    handlers = {"record": _record, "show": _show, "resend": _resend}
    try:
        handlers.get(args.command, _save_tasks)(store, args)
    except UnconfirmedError as error:
        print(error, file=sys.stderr)
        return 1
    return 0

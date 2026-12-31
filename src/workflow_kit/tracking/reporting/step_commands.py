"""The commands that save a task's steps, dependencies and the switch."""

import argparse
import dataclasses
import sys

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import commands
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records

_HELP = {
    "accept": "Save that you checked a finished task and accept its result.",
    "request": "Save that you asked the human to approve.",
    "answer": "Save the answer to a request for approval.",
    "cancel": "Save that the user told you to drop a task.",
    "withdraw": "Undo a saved step. The worker's report stays.",
    "set-dependencies": "Replace or clear what a task depends on.",
    "turn-on-states": "For the user: let a folder with runs hold states.",
}
_BUILDERS = {
    "accept": steps.accept,
    "request": steps.request,
    "answer": steps.answer,
    "cancel": steps.cancel,
}
_BEFORE_SWITCHING = (
    "States need every project that shares this folder to be upgraded. An "
    "older version cannot read a run with states, and then refuses new tasks "
    "here. Never start an older writer on this folder again. This command "
    "cannot see which versions you have."
)


def _required(parser: argparse.ArgumentParser, *options: str) -> None:
    for option in options:
        parser.add_argument(option, required=True)


def _accept_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--update",
        type=int,
        required=True,
        help="the update number that you checked",
    )
    _required(parser, "--covers")
    parser.add_argument(
        "--verdict",
        type=models.Verdict,
        choices=list(models.Verdict),
        help="needed for a review",
    )
    parser.add_argument(
        "--note", help="why the evidence still applies, if it is out of date"
    )


def _request_options(parser: argparse.ArgumentParser) -> None:
    _required(parser, "--covers", "--record")
    parser.add_argument(
        "--early", action="store_true", help="ask before the checks finish"
    )


def _answer_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("answer", choices=["approved", "declined"])
    parser.add_argument(
        "--by",
        type=models.Approver,
        choices=list(models.Approver),
        required=True,
    )
    _required(parser, "--record")
    parser.add_argument(
        "--covers",
        help=(
            "needed after an early approval, and with --by orchestrator; "
            "else the request's"
        ),
    )


def _cancel_options(parser: argparse.ArgumentParser) -> None:
    _required(parser, "--record")


def _dependency_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--depends-on",
        action="append",
        default=[],
        type=commands.name,
        help="the full new list, one option for each. Leave out to clear",
    )


_OPTIONS = {
    "accept": _accept_options,
    "request": _request_options,
    "answer": _answer_options,
    "cancel": _cancel_options,
    "set-dependencies": _dependency_options,
}


def add_commands(subcommands: commands.Subcommands) -> None:
    """Add the commands that save steps."""
    for command, text in _HELP.items():
        parser = subcommands.add_parser(
            command, help=text, description=text, allow_abbrev=False
        )
        if command == "turn-on-states":
            continue
        for option in ("--run", "--task"):
            parser.add_argument(option, type=commands.name, required=True)
        if options := _OPTIONS.get(command):
            options(parser)


def _turn_on(store: storage.StateStore) -> None:
    print(_BEFORE_SWITCHING)
    store.turn_on_states()
    print(f"States are on: {records.safe_text(str(store.root))}")


def _said(args: argparse.Namespace) -> steps.Said:
    given = vars(args)
    return steps.Said(
        covers=given.get("covers"),
        record=given.get("record"),
        note=given.get("note"),
        update=given.get("update"),
        verdict=given.get("verdict"),
        by=given.get("by"),
        declined=given.get("answer") == "declined",
        early=given.get("early", False),
    )


def _next(run: models.RunState, args: argparse.Namespace) -> models.Manifest:
    if args.command == "withdraw":
        return steps.withdraw(run, args.task)
    if args.command == "set-dependencies":
        return steps.set_dependencies(run, args.task, args.depends_on)
    return _BUILDERS[args.command](run, args.task, _said(args))


def _explain_refusal(run: models.RunState, manifest: models.Manifest) -> None:
    """Raise why the writer would refuse the task list, before it is sent."""
    decisions.check_changes(run, dataclasses.replace(run, manifest=manifest))


def _save_step(store: storage.StateStore, args: argparse.Namespace) -> None:
    commands.require_states(store)
    run = named.saved_run(store, args.run)
    try:
        manifest = _next(run, args)
        _explain_refusal(run, manifest)
        manifest = records.parse_manifest(records.manifest_data(manifest))
    except models.InvalidRecordError as error:
        raise models.InvalidRecordError(f"Not saved: {error}") from error
    commands.send(store, manifest, None)
    after = named.saved_run(store, args.run)
    print(f"Saved: {commands.line(after, args.task)}")
    commands.print_out_of_date(run, after)


def run(store: storage.StateStore, args: argparse.Namespace) -> int | None:
    """Run the command that args name, if it is one of these.

    Returns:
        Zero after a confirmation, one without it, or None for other commands.
    """
    if args.command not in _HELP:
        return None
    try:
        if args.command == "turn-on-states":
            _turn_on(store)
        else:
            _save_step(store, args)
    except commands.UnconfirmedError as error:
        print(error, file=sys.stderr)
        return 1
    return 0

"""Command-line publishing and handoff report verification."""

import argparse
from collections.abc import Sequence
import json
import pathlib
import signal
import sys
import threading

from workflow_monitor import state
from workflow_monitor import storage
from workflow_monitor import writer


def verify_handoff(
    store: storage.StateStore,
    *,
    run_id: str,
    parent_id: str,
    task_id: str,
    assignment_id: str,
    revision: int,
    sequence: int,
) -> state.Report:
    """Require the exact handoff and evidence references for host inspection.

    This verifies snapshot identity and evidence presence. The orchestrator
    still checks the evidence itself and applies the existing acceptance gates.
    """
    report = store.read_current_report(run_id, assignment_id)
    if report is None:
        raise state.InvalidRecordError("Manifest or report unavailable")
    if (
        report.parent_id != parent_id
        or report.task_id != task_id
        or report.revision != revision
        or report.sequence != sequence
    ):
        raise state.InvalidRecordError("Report does not match current handoff")
    if report.event is not state.Event.HANDOFF or report.handoff is None:
        raise state.InvalidRecordError("Handoff outcome unavailable")
    if report.handoff is state.Handoff.COMPLETED and not any(
        reference.strip() for reference in report.evidence
    ):
        raise state.InvalidRecordError("Handoff evidence unavailable")
    return report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Publish workflow records and inspect matching handoffs."
    )
    parser.add_argument(
        "--root", type=pathlib.Path, default=storage.default_root()
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="Run the exclusive publishing writer")
    manifest = commands.add_parser("manifest", help="Publish a run manifest")
    manifest.add_argument("file", type=pathlib.Path)
    publish = commands.add_parser("publish", help="Publish an attempt report")
    publish.add_argument("file", type=pathlib.Path)
    verify = commands.add_parser("verify", help="Verify handoff identity")
    verify.add_argument("--run-id", required=True)
    verify.add_argument("--parent-id", required=True)
    verify.add_argument("--task-id", required=True)
    verify.add_argument("--assignment-id", required=True)
    verify.add_argument("--revision", type=int, required=True)
    verify.add_argument("--sequence", type=int, required=True)
    return parser


def _serve(store: storage.StateStore) -> None:
    stop = threading.Event()

    def request_stop(signum: int, frame: object) -> None:
        del signum, frame
        stop.set()

    previous = {
        sig: signal.signal(sig, request_stop)
        for sig in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        writer.serve(
            store,
            stop=stop,
            ready=lambda: print(json.dumps({"ready": True}), flush=True),
        )
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def main(argv: Sequence[str] | None = None) -> int:
    """Process a publishing command, returning nonzero if it fails."""
    args = _parser().parse_args(argv)
    try:
        store = storage.StateStore(args.root)
        if args.command == "serve":
            _serve(store)
        elif args.command == "manifest":
            manifest = state.parse_manifest(
                storage.read_json(args.file, limit=state.MAX_MANIFEST_BYTES)
            )
            print(json.dumps(writer.publish(store, manifest)), flush=True)
        elif args.command == "publish":
            report = state.parse_report(
                storage.read_json(args.file, limit=state.MAX_REPORT_BYTES)
            )
            print(json.dumps(writer.publish(store, report)), flush=True)
        else:
            report = verify_handoff(
                store,
                run_id=args.run_id,
                parent_id=args.parent_id,
                task_id=args.task_id,
                assignment_id=args.assignment_id,
                revision=args.revision,
                sequence=args.sequence,
            )
            print(json.dumps(state.report_data(report)), flush=True)
            print(
                "Acceptance remains pending host evidence verification.",
                file=sys.stderr,
            )
    except (OSError, state.InvalidRecordError) as error:
        print(state.safe_text(str(error)), file=sys.stderr)
        return 1
    return 0

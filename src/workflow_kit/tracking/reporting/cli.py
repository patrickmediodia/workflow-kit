"""Command-line publishing and handoff report verification."""

import argparse
from collections.abc import Sequence
import json
import pathlib
import signal
import sys
import threading

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import commands as named_commands
from workflow_kit.tracking.reporting import verify
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records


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
    named_commands.add_commands(commands)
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
    """Process a publishing command, returning nonzero if it fails.

    Returns:
        Zero on success, or one for an I/O or record error or an unconfirmed
        save.
    """
    parser = _parser()
    args, extra = parser.parse_known_args(argv)
    if extra:
        unknown = records.safe_text(" ".join(extra))
        parser.error(f"unrecognized arguments: {unknown}")
    try:
        store = storage.StateStore(args.root)
        if args.command == "serve":
            _serve(store)
        elif args.command == "manifest":
            manifest = records.parse_manifest(
                storage.read_json(args.file, limit=models.MAX_MANIFEST_BYTES)
            )
            print(json.dumps(writer.publish(store, manifest)), flush=True)
        elif args.command == "publish":
            report = records.parse_report(
                storage.read_json(args.file, limit=models.MAX_REPORT_BYTES)
            )
            print(json.dumps(writer.publish(store, report)), flush=True)
        elif args.command in named_commands.NAMES:
            return named_commands.run(store, args, parser.error)
        else:
            identity = verify.HandoffIdentity(
                run_id=args.run_id,
                parent_id=args.parent_id,
                task_id=args.task_id,
                assignment_id=args.assignment_id,
                revision=args.revision,
                sequence=args.sequence,
            )
            report = verify.verify_handoff(store, identity)
            print(json.dumps(records.report_data(report)), flush=True)
            print(
                "Acceptance remains pending host evidence verification.",
                file=sys.stderr,
            )
    except (OSError, models.InvalidRecordError) as error:
        print(records.safe_text(str(error)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Exercise the pilot CLI with script-generated handoffs and host facts."""

from collections.abc import Iterator
import concurrent.futures
import contextlib
import dataclasses
import json
import os
import pathlib
import runpy
import shutil
import signal
import subprocess
import sys
import threading
from unittest import mock

import pytest

from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts/monitor/pilot/run.py"
_FIXTURES = _SCRIPT.parent / "fixtures"
_REJECTIONS = pathlib.Path(__file__).resolve().parent / "fixtures/monitor"
_TIME = "2026-12-21T12:00:00+00:00"


def _call(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.monitor.pilot.run", str(root), *args],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _ok(root: pathlib.Path, *args: str) -> str:
    result = _call(root, *args)
    assert result.returncode == 0, result.stderr
    return result.stdout


@dataclasses.dataclass(frozen=True)
class _Worker:
    """The task that a session reports on."""

    task: str
    session: str


_WRITER = _Worker("write", "writer-session")
_REVIEWER = _Worker("review", "reviewer-session")


def _event(
    root: pathlib.Path,
    worker: _Worker,
    identity: str,
    predecessor: str,
    reply: pathlib.Path,
    *extra: str,
) -> subprocess.CompletedProcess[str]:
    facts = reply.with_suffix(".json")
    raw = reply.with_suffix(".md")
    return _call(
        root,
        "event",
        worker.task,
        worker.session,
        "handoff",
        identity,
        _TIME,
        str(raw),
        "--facts",
        str(facts),
        "--predecessor",
        predecessor,
        *extra,
    )


def _attempt(root: pathlib.Path, task: str) -> host.AttemptRecord:
    record = json.loads((root / "work-record.json").read_text())
    return host.parse_record(record["tasks"][task]["reporting"])


def _start(root: pathlib.Path, task: str, session: str) -> None:
    message = root / f"{task}-start.json"
    message.write_bytes((_FIXTURES / "start.json").read_bytes())
    _ok(root, "bind", task, session, "--settings", "Unverified")
    _ok(
        root,
        "event",
        task,
        session,
        "start",
        f"{task}-start",
        _TIME,
        str(message),
    )


def _snapshot(root: pathlib.Path, name: str) -> pathlib.Path:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "workflow_kit.monitoring.cli",
            "--root",
            str(root / "state"),
            "--once",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    destination = root / name
    destination.write_text(result.stdout)
    return destination


def test_documented_report_matches_manifest() -> None:
    """Parse documentation fixtures with production validators."""
    manifest = records.parse_manifest(
        json.loads((_FIXTURES / "manifest.json").read_text())
    )
    report = records.parse_report(
        json.loads((_FIXTURES / "report.json").read_text())
    )
    parent, assignment = next(manifest.iter_tasks())
    assert transitions.match_report(manifest, parent, assignment, report)


def test_pilot_uses_original_prose_and_host_review_facts(
    tmp_path: pathlib.Path,
) -> None:
    """Reload raw handoffs after uncertain saves and inspect review facts."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _exercise_pilot(root, store)


@contextlib.contextmanager
def _server(store: storage.StateStore) -> Iterator[None]:
    ready, stop = threading.Event(), threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        server = executor.submit(
            writer.serve, store, stop=stop, ready=ready.set
        )
        try:
            assert ready.wait(5)
            yield
        finally:
            stop.set()
            server.result(timeout=10)


@pytest.mark.parametrize("retired", ({}, "", None))
def test_invalid_retired_attempts_array_is_rejected(
    tmp_path: pathlib.Path, retired: object
) -> None:
    """Reject malformed retirement history before any state change."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _ok(root, "publish-manifest")
        before = store.read_run("greeting-pilot")
        record_path = root / "work-record.json"
        record = json.loads(record_path.read_text())
        record["retired"] = retired
        corrupted = json.dumps(record)
        record_path.write_text(corrupted)
        for command in (
            ("check",),
            ("publish-manifest",),
            ("bind", "write", "worker"),
            ("retry", "write"),
        ):
            result = _call(root, *command)
            assert result.returncode == 1
            assert "Expected an array of retired attempts" in result.stderr
            assert record_path.read_text() == corrupted
            assert store.read_run("greeting-pilot") == before


def _settle_with_retired_attempts(root: pathlib.Path) -> None:
    """Settle the pilot after retiring an attempt of each kind.

    One was never dispatched, one saved its review and one stayed silent.
    """
    _ok(root, "publish-manifest")
    _ok(root, "retry", "write")  # Retire an undispatched assignment.
    _start(root, "write", "writer-session")
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    result = _event(
        root,
        _WRITER,
        "write-result",
        "write-start",
        _FIXTURES / "write-completed.json",
    )
    assert result.returncode == 0, result.stderr
    _ok(root, "inspect", "write")
    _start(root, "review", "reviewer-first")
    result = _event(
        root,
        _Worker("review", "reviewer-first"),
        "review-result",
        "review-start",
        _FIXTURES / "review-approved.json",
    )
    assert result.returncode == 0, result.stderr
    _ok(root, "inspect", "review")
    _ok(root, "retry", "review")
    _ok(root, "bind", "review", "reviewer-silent")
    _ok(root, "retry", "review")
    _start(root, "review", "reviewer-current")
    result = _event(
        root,
        _Worker("review", "reviewer-current"),
        "review-result",
        "review-start",
        _FIXTURES / "review-approved.json",
    )
    assert result.returncode == 0, result.stderr
    _ok(root, "check", "--settled")


def _assert_history_is_refused(
    root: pathlib.Path,
    store: storage.StateStore,
    keys: tuple[str | int, ...],
    before: models.RunState,
) -> None:
    """Expect commands to refuse the altered record and change nothing."""
    path = root / "work-record.json"
    malformed = path.read_text()
    for command in (
        ("check", "--settled"),
        ("publish-manifest",),
        ("inspect", "write"),
    ):
        result = _call(root, *command)
        assert result.returncode == 1, (keys, result.stdout)
        assert not result.stdout
        assert path.read_text() == malformed
        assert store.read_run("greeting-pilot") == before


def test_reopened_settled_pilot_validates_retired_history(
    tmp_path: pathlib.Path,
) -> None:
    """Correlate retired identities, sessions and reports before mutations."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _settle_with_retired_attempts(root)

        path = root / "work-record.json"
        original = path.read_bytes()
        record = json.loads(original)
        retired = record["retired"]
        before = store.read_run("greeting-pilot")
        assert before is not None
        assert len(retired) == 3
        assert retired[0]["reporting"] is None
        assert retired[1]["reporting"]["saved"] is not None
        assert retired[2]["reporting"]["saved"] is None
        for keys, value in (
            (("retired",), [*retired, retired[1]]),
            (("retired",), retired[1:]),
            (("retired", 0, "assignment_id"), "not-a-uuid"),
            (
                ("retired", 0, "assignment_id"),
                "954329a9-7b81-478b-b8ff-4f3db85a0ded",
            ),
            (("retired", 0, "revision"), True),
            (("retired", 0, "evidence_verified"), True),
            (("retired", 1, "objective"), "Write greeting"),
            (("retired", 1, "revision"), 2),
            (("retired", 1, "reporting"), "invalid"),
            (
                ("retired", 1, "reporting", "binding", "assignment_id"),
                retired[0]["assignment_id"],
            ),
            (
                ("retired", 1, "reporting", "binding", "settings"),
                "Different settings",
            ),
            (
                ("retired", 1, "reporting", "binding", "session_id"),
                "reviewer-current",
            ),
            (
                ("retired", 2, "reporting", "binding", "session_id"),
                "reviewer-first",
            ),
            (
                ("retired", 1, "reporting", "saved", "facts", "summary"),
                "Altered facts",
            ),
        ):
            corrupted = json.loads(original)
            target = corrupted
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
            path.write_text(json.dumps(corrupted))
            _assert_history_is_refused(root, store, keys, before)
        path.write_bytes(original)
    _ok(root, "check", "--settled")


def test_pilot_distinguishes_unexpected_errors_from_interrupts() -> None:
    """Sanitize unexpected exceptions while preserving Python's SIGINT exit."""
    script = r"""
import runpy
import sys
from unittest import mock

error = KeyboardInterrupt() if sys.argv[2] == "interrupt" else AssertionError(
    "unexpected\n\x1bmessage"
)
with mock.patch("argparse.ArgumentParser.parse_args", side_effect=error):
    runpy.run_path(sys.argv[1], run_name="__main__")
"""
    for mode in ("error", "interrupt"):
        result = subprocess.run(
            [sys.executable, "-c", script, str(_SCRIPT), mode],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert result.stdout == ""
        if mode == "error":
            assert result.returncode == 1
            assert result.stderr == (
                "Pilot action failed: unexpected\ufffd\ufffdmessage\n"
            )
        else:
            assert result.returncode == -signal.SIGINT
            assert "KeyboardInterrupt" in result.stderr
            assert "Pilot action failed" not in result.stderr


def test_rejected_live_reply_diagnostics_escape_worker_control_characters(
    tmp_path: pathlib.Path,
) -> None:
    """Reject malformed host facts without emitting terminal controls."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _ok(root, "publish-manifest")
        _start(root, "write", "writer-session")
        before = _snapshot(root, "before.json")
        reply = root / "invalid.json"
        reply.with_suffix(".md").write_text("Completed the task.\n")
        reply.write_text(r'{"\u001b\nfield":0,"\u001b\nfield":1}')
        result = _event(
            root,
            _WRITER,
            "write-result",
            "write-start",
            reply,
        )
        assert result.returncode == 1
        assert "Malformed JSON record" in result.stderr
        assert "\x1b" not in result.stderr
        assert result.stderr.count("\n") == 1
        assert "Traceback" not in result.stderr
        assert result.stdout == ""
        _ok(root, "check", "--snapshot", str(before))


def _exercise_pilot(root: pathlib.Path, store: storage.StateStore) -> None:
    _publish_checked_plan(root)
    reply = _reject_unusable_write_replies(root)
    _reconcile_lost_write(root, reply)
    _exercise_observation_failure(root, store, reply)
    _start_review_of_unchanged_evidence(root, reply)
    _reject_unusable_reviews(root)
    review = _approve_review(root, store)
    _reject_altered_settled_state(root, review)
    _retry_review_after_lost_evidence(root, review)


def _publish_checked_plan(root: pathlib.Path) -> None:
    """Publish the manifest, refusing an altered record and snapshot."""
    path = root / "work-record.json"
    original = path.read_bytes()
    corrupted = json.loads(original)
    corrupted["tasks"]["write"]["revision"] = 2
    path.write_text(json.dumps(corrupted))
    assert _call(root, "publish-manifest").returncode != 0
    path.write_bytes(original)
    _ok(root, "publish-manifest")
    planned = _snapshot(root, "planned.json")
    _ok(root, "check", "--snapshot", str(planned))
    corrupted = json.loads(planned.read_text())
    corrupted["runs"][0]["counts"]["planned"] = 1
    wrong = root / "wrong-counts.json"
    wrong.write_text(json.dumps(corrupted))
    assert _call(root, "check", "--snapshot", str(wrong)).returncode != 0


def _reject_unusable_write_replies(root: pathlib.Path) -> pathlib.Path:
    """Start the writing and refuse replies that cannot be saved.

    Returns:
        The usable reply, with the facts beside it.
    """
    _start(root, "write", "writer-session")
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    reply = root / "write-reply.md"
    raw = (_FIXTURES / "write-completed.md").read_text()
    reply.write_text(raw)
    shutil.copyfile(
        _FIXTURES / "write-completed.json", reply.with_suffix(".json")
    )
    before = _attempt(root, "write")
    assert (
        _event(
            root,
            _Worker("write", "wrong-session"),
            "write-result",
            "write-start",
            reply,
        ).returncode
        != 0
    )
    unchanged = _snapshot(root, "before-rejection.json")
    for name in (
        "missing-summary.json",
        "missing-evidence.json",
        "missing-blockers.json",
        "duplicate-fields.json",
        "multiple-objects.json",
    ):
        assert (
            _event(
                root,
                _WRITER,
                "write-result",
                "write-start",
                _REJECTIONS / name,
            ).returncode
            != 0
        )
        _ok(root, "check", "--snapshot", str(unchanged))
    assert _attempt(root, "write") == before
    return reply


def _reconcile_lost_write(root: pathlib.Path, reply: pathlib.Path) -> None:
    """Lose the confirmation of a reply, then recover it by reconciling."""
    raw = (_FIXTURES / "write-completed.md").read_text()
    interrupted = _event(
        root,
        _WRITER,
        "write-result",
        "write-start",
        reply,
        "--lose-confirmation",
    )
    assert interrupted.returncode != 0
    pending = _attempt(root, "write").pending
    assert pending is not None and pending.raw_handoff == raw
    assert pending.facts is not None
    assert pending.facts.evidence == ("project/greeting.txt",)
    assert _call(root, "check").returncode != 0
    committed = _snapshot(root, "before-reconcile.json")
    _ok(root, "reconcile", "write")
    _ok(root, "check", "--snapshot", str(committed))
    assert _attempt(root, "write").saved == pending
    assert _attempt(root, "write").pending is None
    _ok(root, "inspect", "write", "--reply", str(reply))


def _start_review_of_unchanged_evidence(
    root: pathlib.Path, reply: pathlib.Path
) -> None:
    """Refuse to bind a reviewer while the written file differs."""
    greeting = root / "project/greeting.txt"
    greeting.write_bytes(b"different\n")
    assert _call(root, "bind", "review", "reviewer-session").returncode != 0
    greeting.write_bytes(b"hello\n")
    _ok(root, "inspect", "write", "--reply", str(reply))
    _start(root, "review", "reviewer-session")


def _reject_unusable_reviews(root: pathlib.Path) -> None:
    """Refuse incomplete reviews, and verdicts that inspection rejects."""
    for name in (
        "review-missing-verdict.json",
        "review-missing-criterion.json",
        "review-wrong-criterion.json",
    ):
        assert (
            _event(
                root,
                _REVIEWER,
                "review-result",
                "review-start",
                _REJECTIONS / name,
            ).returncode
            != 0
        )
    bad_result = _event(
        root,
        _REVIEWER,
        "review-wrong-evidence",
        "review-start",
        _REJECTIONS / "review-wrong-evidence.json",
    )
    assert bad_result.returncode == 0, bad_result.stderr
    assert _call(root, "inspect", "review").returncode != 0
    rejected_verdict = _event(
        root,
        _REVIEWER,
        "review-changes-requested",
        "review-wrong-evidence",
        _FIXTURES / "review-changes-requested.json",
    )
    assert rejected_verdict.returncode == 0, rejected_verdict.stderr
    assert _call(root, "inspect", "review").returncode != 0


def _approve_review(
    root: pathlib.Path, store: storage.StateStore
) -> pathlib.Path:
    """Save an approving review with the host's facts.

    Returns:
        The reply, with the facts beside it.
    """
    review = root / "review-reply.md"
    raw = (_FIXTURES / "review-approved.md").read_text()
    review.write_text(raw)
    shutil.copyfile(
        _FIXTURES / "review-approved.json", review.with_suffix(".json")
    )
    result = _event(
        root,
        _REVIEWER,
        "review-result",
        "review-changes-requested",
        review,
    )
    assert result.returncode == 0, result.stderr
    saved = _attempt(root, "review").saved
    assert saved is not None
    assert saved.raw_handoff == raw
    assert saved.facts is not None
    assert saved.facts.verdict is host.Verdict.APPROVED
    assert saved.facts.criterion_evidence == (
        host.CriterionEvidence(
            "AC-1", host.CriterionResult.PASS, "project/greeting.txt"
        ),
    )
    assert saved.report.handoff is models.Handoff.COMPLETED
    run = store.read_run(saved.report.run_id)
    assert run is not None and saved.report in run.reports
    _ok(root, "inspect", "review", "--reply", str(review))
    return review


def _reject_altered_settled_state(
    root: pathlib.Path, review: pathlib.Path
) -> None:
    """Fail checks of a settled run while a record or reply differs."""
    settled = _snapshot(root, "settled.json")
    _ok(root, "check", "--snapshot", str(settled), "--settled")
    assert (
        _event(
            root,
            _REVIEWER,
            "bad-new-review",
            "review-result",
            _REJECTIONS / "review-missing-verdict.json",
        ).returncode
        != 0
    )
    assert _call(root, "check", "--settled").returncode != 0
    assert _call(root, "inspect", "review").returncode != 0
    _ok(root, "check", "--snapshot", str(settled))
    assert (
        _event(
            root, _REVIEWER, "bad-new-review", "review-result", review
        ).returncode
        == 0
    )
    _ok(root, "check", "--settled")
    path = root / "work-record.json"
    original = path.read_bytes()
    corrupted = json.loads(original)
    corrupted["tasks"]["review"]["reporting"]["saved"]["facts"]["summary"] = (
        "Altered summary"
    )
    path.write_text(json.dumps(corrupted))
    assert _call(root, "check").returncode != 0
    path.write_bytes(original)
    raw = (_FIXTURES / "review-approved.md").read_text()
    review.write_text(raw + "\n")
    assert (
        _call(root, "inspect", "review", "--reply", str(review)).returncode != 0
    )
    review.write_text(raw)
    _ok(root, "inspect", "review", "--reply", str(review))


def _retry_review_after_lost_evidence(
    root: pathlib.Path, review: pathlib.Path
) -> None:
    """Withdraw approval when the file goes, and retry with a new reviewer."""
    (root / "project/greeting.txt").unlink()
    assert _call(root, "check", "--settled").returncode != 0
    assert _call(root, "inspect", "review").returncode != 0
    record = json.loads((root / "work-record.json").read_text())
    assert record["tasks"]["review"]["evidence_verified"] is False
    assert record["human_approval"] == "pending"
    _ok(root, "retry", "review")
    assert _call(root, "bind", "review", "reviewer-session").returncode != 0
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    _ok(root, "inspect", "write")
    _start(root, "review", "reviewer-retry")
    assert (
        _event(
            root, _REVIEWER, "review-result", "review-start", review
        ).returncode
        != 0
    )


def _exercise_observation_failure(
    root: pathlib.Path, store: storage.StateStore, reply: pathlib.Path
) -> None:
    path = root / "work-record.json"
    inspected = path.read_bytes()
    before = _attempt(root, "write")
    invalid = _REJECTIONS / "missing-summary.json"
    for session, identity, predecessor in (
        ("detached", "new", "write-result"),
        ("writer-session", "stale", "write-start"),
        ("writer-session", "write-result", "write-start"),
    ):
        worker = _Worker("write", session)
        assert (
            _event(root, worker, identity, predecessor, invalid).returncode != 0
        )
        assert path.read_bytes() == inspected
    assert _event(root, _WRITER, "new", "write-result", invalid).returncode != 0
    assert _attempt(root, "write") == before
    assert _call(root, "inspect", "write").returncode != 0
    assert _call(root, "bind", "review", "reviewer-session").returncode != 0
    # The previous saved result remains visible, but cannot clear intent.
    assert (
        _event(
            root,
            _WRITER,
            "write-result",
            "write-start",
            reply,
        ).returncode
        == 0
    )
    assert _call(root, "inspect", "write").returncode != 0
    assert _event(root, _WRITER, "new", "write-result", reply).returncode == 0
    _ok(root, "inspect", "write")
    before = _attempt(root, "write")
    large = root / "large-reply.json"
    result = json.loads(reply.with_suffix(".json").read_text())
    result["details"] = "x" * 1024
    large.with_suffix(".md").write_text(reply.read_text())
    large.write_text(json.dumps(result))
    limit = (store.root / "greeting-pilot/state.json").stat().st_size + 128
    with mock.patch.object(storage, "MAX_STATE_BYTES", limit):
        failure = _event(root, _WRITER, "oversize", "new", large)
    assert failure.returncode != 0 and "size limit" in failure.stderr
    assert _attempt(root, "write") == before
    assert _call(root, "inspect", "write").returncode != 0
    assert _call(root, "bind", "review", "reviewer-session").returncode != 0
    assert _event(root, _WRITER, "oversize", "new", reply).returncode == 0
    _ok(root, "inspect", "write")


def _manifest_revision(replacement: bool) -> int:
    return 2 if replacement else 1


@contextlib.contextmanager
def _visible_sync_failure(
    store: storage.StateStore, replacement: bool
) -> Iterator[None]:
    """Fail a directory sync once that manifest revision is visible."""
    run_id = "greeting-pilot"
    original_sync = os.fsync
    revision = _manifest_revision(replacement)

    def fail_visible_directory(fd: int) -> None:
        target = store.root / run_id if replacement else store.root
        if os.path.samestat(os.fstat(fd), target.stat()):
            current = store.read_manifest(run_id)
            if current is not None and current.revision == revision:
                raise OSError("Directory sync interrupted after visibility")
        original_sync(fd)

    with mock.patch.object(os, "fsync", side_effect=fail_visible_directory):
        yield


def _assert_failed_republication_stays_pending(
    root: pathlib.Path,
    store: storage.StateStore,
    replacement: bool,
    pending_bytes: bytes,
) -> None:
    """Keep the record pending while the manifest still cannot be synced."""
    record = root / "work-record.json"
    assert _call(root, "check").returncode != 0
    with _visible_sync_failure(store, replacement):
        assert _call(root, "publish-manifest").returncode != 0
    assert record.read_bytes() == pending_bytes
    assert _call(root, "bind", "write", "worker-session").returncode != 0
    assert _call(root, "retry", "write").returncode != 0


def _assert_only_publication_confirms(
    root: pathlib.Path,
    store: storage.StateStore,
    current: models.Manifest,
    pending_bytes: bytes,
) -> None:
    """Stay pending through a restart until publication gets a receipt."""
    record = root / "work-record.json"
    with _server(storage.StateStore(store.root)):
        assert record.read_bytes() == pending_bytes
        assert _call(root, "check").returncode != 0
        assert _call(root, "bind", "write", "worker-session").returncode != 0
        assert _call(root, "retry", "write").returncode != 0
        _ok(root, "publish-manifest")
        assert store.read_manifest("greeting-pilot") == current
        _ok(root, "check")


@pytest.mark.parametrize("replacement", (False, True))
@pytest.mark.parametrize("lost_receipt", (False, True))
def test_manifest_confirmation_after_visible_failure(
    tmp_path: pathlib.Path, replacement: bool, lost_receipt: bool
) -> None:
    """Neither a visible image nor writer restart substitutes for a receipt."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    run_id = "greeting-pilot"
    revision = _manifest_revision(replacement)

    with _server(store):
        if replacement:
            _ok(root, "publish-manifest")
        command = ("retry", "write") if replacement else ("publish-manifest",)
        interruption = (
            mock.patch.object(
                writer, "_send", side_effect=OSError("Lost receipt")
            )
            if lost_receipt
            else _visible_sync_failure(store, replacement)
        )
        with interruption:
            assert _call(root, *command).returncode != 0
        current = store.read_manifest(run_id)
        assert current is not None and current.revision == revision
        assert _call(root, "check").returncode != 0
        assert _call(root, "bind", "write", "worker-session").returncode != 0
    pending_bytes = (root / "work-record.json").read_bytes()
    with _server(storage.StateStore(store.root)):
        _assert_failed_republication_stays_pending(
            root, store, replacement, pending_bytes
        )
    _assert_only_publication_confirms(root, store, current, pending_bytes)
    shutil.rmtree(store.root / run_id)
    with _server(store):
        assert _call(root, "publish-manifest").returncode != 0
        assert not (store.root / run_id).exists()
        assert _call(root, "bind", "write", "worker-session").returncode != 0


def _printed_attempt(root: pathlib.Path, task: str) -> str:
    return json.dumps(host.record_data(_attempt(root, task)), indent=2) + "\n"


@pytest.fixture
def published(
    tmp_path: pathlib.Path,
) -> Iterator[tuple[pathlib.Path, storage.StateStore]]:
    """Initialize a pilot, publish its manifest and keep a writer serving.

    Yields:
        The pilot root and its state store.
    """
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _ok(root, "publish-manifest")
        yield root, store


def test_commands_print_the_saved_attempt_and_check_result(
    published: tuple[pathlib.Path, storage.StateStore],
) -> None:
    """Event, reconcile and inspect print the attempt, check its result."""
    root, _ = published
    _ok(root, "bind", "write", "writer-session")
    message = str(_FIXTURES / "start.json")
    output = _ok(
        root,
        "event",
        "write",
        "writer-session",
        "start",
        "write-start",
        _TIME,
        message,
    )
    assert output == _printed_attempt(root, "write")
    assert _ok(root, "reconcile", "write") == output
    assert _ok(root, "check") == (
        '{"checked": true, "run_id": "greeting-pilot", "settled": false}\n'
    )
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    result = _event(
        root,
        _WRITER,
        "write-result",
        "write-start",
        _FIXTURES / "write-completed.json",
    )
    assert result.stdout == _printed_attempt(root, "write")
    assert _ok(root, "inspect", "write") == _printed_attempt(root, "write")


def test_pending_observation_stops_every_command_but_reconcile(
    published: tuple[pathlib.Path, storage.StateStore],
) -> None:
    """An unconfirmed report is resolved before anything else."""
    root, _ = published
    _ok(root, "bind", "write", "writer-session")
    message = str(_FIXTURES / "start.json")
    start = ("event", "write", "writer-session", "start", "write-start")
    lost = _call(root, *start, _TIME, message, "--lose-confirmation")
    assert lost.returncode == 1
    record = root / "work-record.json"
    pending = record.read_bytes()
    for command in (
        ("check",),
        ("bind", "review", "reviewer-session"),
        ("retry", "write"),
        ("inspect", "write"),
        (*start, _TIME, message),
    ):
        result = _call(root, *command)
        assert result.returncode == 1, command
        assert "Reconcile the pending run observation first" in result.stderr
        assert record.read_bytes() == pending
    assert _ok(root, "reconcile", "write") == _printed_attempt(root, "write")


@pytest.mark.parametrize(
    "command",
    [("check",), ("bind", "review", "reviewer-session"), ("retry", "review")],
)
def test_unrecorded_report_stops_check_bind_and_retry(
    published: tuple[pathlib.Path, storage.StateStore],
    command: tuple[str, ...],
) -> None:
    """Saved reports must equal the work record before these commands."""
    root, store = published
    _start(root, "write", "writer-session")
    saved = _attempt(root, "write").saved
    assert saved is not None
    writer.publish(
        store,
        dataclasses.replace(
            saved.report, sequence=2, event=models.Event.PROGRESS
        ),
    )
    record = root / "work-record.json"
    before = record.read_bytes()
    result = _call(root, *command)
    assert result.returncode == 1
    assert "Saved run differs from current work record" in result.stderr
    assert record.read_bytes() == before


def test_settled_check_reads_the_reports_again_after_inspection(
    published: tuple[pathlib.Path, storage.StateStore],
) -> None:
    """A report saved during the inspections fails the settled check."""
    root, store = published
    _settle(root)
    saved = _attempt(root, "review").saved
    assert saved is not None
    inspected = []

    def inspect(
        _: storage.StateStore, attempt: host.AttemptRecord, **__: object
    ) -> None:
        inspected.append(attempt.binding.task_id)
        if len(inspected) == 2:
            writer.publish(
                store,
                dataclasses.replace(
                    saved.report,
                    sequence=saved.report.sequence + 1,
                    event=models.Event.PROGRESS,
                ),
            )

    with (
        mock.patch.object(host, "verify_saved_handoff", inspect),
        pytest.raises(ValueError, match="Saved run differs"),
    ):
        _invoke(root, "check", "--settled")
    assert inspected == ["write", "review"]


def test_bad_snapshot_is_refused_before_evidence_is_inspected(
    published: tuple[pathlib.Path, storage.StateStore],
) -> None:
    """A refused snapshot leaves the recorded evidence untouched."""
    root, _ = published
    _settle(root)
    (root / "project/greeting.txt").write_bytes(b"changed\n")
    snapshot = root / "other.json"
    snapshot.write_text("{}")
    record = root / "work-record.json"
    before = record.read_bytes()
    result = _call(root, "check", "--settled", "--snapshot", str(snapshot))
    assert result.returncode == 1
    assert "Headless snapshot differs" in result.stderr
    assert record.read_bytes() == before


def _settle(root: pathlib.Path) -> None:
    """Complete the writing and the review with inspected evidence."""
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    for task, session, reply in (
        ("write", "writer-session", "write-completed.json"),
        ("review", "reviewer-session", "review-approved.json"),
    ):
        _start(root, task, session)
        result = _event(
            root,
            _Worker(task, session),
            f"{task}-result",
            f"{task}-start",
            _FIXTURES / reply,
        )
        assert result.returncode == 0, result.stderr
        _ok(root, "inspect", task)


def test_retry_is_saved_before_its_publication(
    published: tuple[pathlib.Path, storage.StateStore],
) -> None:
    """The new attempt is kept even if publication never starts."""
    root, store = published
    published_run = store.read_run("greeting-pilot")
    path = root / "work-record.json"
    read_run = storage.StateStore.read_run

    def fail_after_retry(
        reader: storage.StateStore, run_id: str
    ) -> models.RunState | None:
        if json.loads(path.read_text())["tasks"]["write"]["revision"] == 2:
            raise OSError("state unreadable")
        return read_run(reader, run_id)

    with (
        mock.patch.object(
            storage.StateStore,
            "read_run",
            autospec=True,
            side_effect=fail_after_retry,
        ),
        pytest.raises(OSError, match="state unreadable"),
    ):
        _invoke(root, "retry", "write")
    record = json.loads(path.read_text())
    assert record["tasks"]["write"]["revision"] == 2
    assert store.read_run("greeting-pilot") == published_run


@pytest.mark.parametrize(
    ("message", "unresolved"),
    [
        ("Resolve the newer observation before inspecting evidence", True),
        ("Original reply differs from the saved handoff", False),
    ],
)
def test_refused_inspection_names_its_reason(
    published: tuple[pathlib.Path, storage.StateStore],
    message: str,
    unresolved: bool,
) -> None:
    """A newer observation, or another reply, stops the inspection."""
    root, _ = published
    _start(root, "write", "writer-session")
    (root / "project/greeting.txt").write_bytes(b"hello\n")
    result = _event(
        root,
        _WRITER,
        "write-result",
        "write-start",
        _FIXTURES / "write-completed.json",
    )
    assert result.returncode == 0, result.stderr
    other = root / "other.md"
    other.write_text("Another reply\n")
    reply = ("--reply", str(other))
    if unresolved:
        path = root / "work-record.json"
        record = json.loads(path.read_text())
        record["tasks"]["write"]["unresolved_observation"] = "newer"
        path.write_text(json.dumps(record))
    refused = _call(root, "inspect", "write", *reply)
    assert refused.returncode == 1
    assert message in refused.stderr


def _invoke(root: pathlib.Path, *args: str) -> None:
    with mock.patch.object(sys, "argv", [str(_SCRIPT), str(root), *args]):
        runpy.run_path(str(_SCRIPT))["main"]()


def _assert_unsynced_intent_is_not_sent(
    root: pathlib.Path, store: storage.StateStore, send: mock.MagicMock
) -> None:
    """Fail each sync of the host record that holds a pending report."""
    original_sync = os.fsync
    before = store.read_run("greeting-pilot")

    def fail_pending_directory(fd: int) -> None:
        if os.path.samestat(os.fstat(fd), root.stat()):
            attempt = _attempt(root, "write")
            if attempt.pending is not None or attempt.saved is not None:
                raise OSError("Host directory sync interrupted")
        original_sync(fd)

    with mock.patch.object(os, "fsync", side_effect=fail_pending_directory):
        with pytest.raises(OSError, match="Host directory sync interrupted"):
            _invoke(
                root,
                "event",
                "write",
                "worker",
                "start",
                "start-id",
                _TIME,
                str(_FIXTURES / "start.json"),
            )
        pending = _attempt(root, "write").pending
        assert pending is not None
        send.assert_not_called()
        with pytest.raises(OSError, match="Host directory sync interrupted"):
            _invoke(root, "reconcile", "write")
        send.assert_not_called()
        assert _attempt(root, "write").pending == pending
        assert store.read_run("greeting-pilot") == before


def test_reconcile_requires_durable_host_pending_intent(
    tmp_path: pathlib.Path,
) -> None:
    """A visible but unsynced pending record cannot authorize publication."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")

    with _server(store):
        _ok(root, "publish-manifest")
        _ok(root, "bind", "write", "worker")
        before = store.read_run("greeting-pilot")
        assert before is not None and not before.reports
        with mock.patch.object(writer, "publish", wraps=writer.publish) as send:
            _assert_unsynced_intent_is_not_sent(root, store, send)
            pending = _attempt(root, "write").pending
            assert pending is not None
            _invoke(root, "reconcile", "write")
            send.assert_called_once_with(mock.ANY, pending.report)
        confirmed = _attempt(root, "write")
        assert confirmed.saved == pending and confirmed.pending is None
        current = store.read_run("greeting-pilot")
        assert current is not None and current.reports == (pending.report,)
        _ok(root, "check")


def test_ordinary_progress_preserves_blocked_status(
    tmp_path: pathlib.Path,
) -> None:
    """Only an observed resume changes blocked progress back to running."""
    root = tmp_path / "pilot"
    root.mkdir(mode=0o700)
    _ok(root, "init")
    store = storage.StateStore(root / "state")
    with _server(store):
        _ok(root, "publish-manifest")
        _start(root, "write", "writer-session")
        predecessor = "write-start"
        for event, message, expected in (
            (
                "block",
                {"summary": "Waiting", "blockers": ["Need input"]},
                models.Progress.BLOCKED,
            ),
            ("progress", {"summary": "Still waiting"}, models.Progress.BLOCKED),
            ("resume", {"summary": "Input supplied"}, models.Progress.RUNNING),
        ):
            path = root / f"{event}.json"
            path.write_text(json.dumps(message))
            command = (
                "event",
                "write",
                "writer-session",
                event,
                event,
                _TIME,
                str(path),
                "--predecessor",
                predecessor,
            )
            _ok(root, *command)
            confirmed = _attempt(root, "write").saved
            assert (
                confirmed is not None and confirmed.report.progress is expected
            )
            if expected is models.Progress.BLOCKED:
                assert confirmed.report.blockers == ("Need input",)
            snapshot = _snapshot(root, f"{event}-snapshot.json")
            _ok(root, "check", "--snapshot", str(snapshot))
            counts = json.loads(snapshot.read_text())["runs"][0]["counts"]
            assert counts[expected] == 1
            _ok(root, *command)
            assert _attempt(root, "write").saved == confirmed
            predecessor = event

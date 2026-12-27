"""Tests of delivering a host's observations and handoffs."""

from collections.abc import Callable
import dataclasses
import datetime
import inspect
import json
import pathlib
from unittest import mock
import uuid

import pytest

from tests import monitor_support
from tests.tracking.reporting import support
from tests.tracking.state import fixtures
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import attempts
from workflow_kit.tracking.reporting import host
from workflow_kit.tracking.reporting import writer
from workflow_kit.tracking.state import models


def _bind_first_task(manifest: models.Manifest) -> host.Binding:
    task = manifest.parents[0].tasks[0]
    return host.Binding(
        "session",
        manifest.run_id,
        "parent",
        task.task_id,
        task.assignment_id,
        1,
        owner=task.owner,
    )


def _assert_unproven_handoffs_are_refused(
    store: storage.StateStore,
    saved: host.AttemptRecord,
    observation: host.Observation,
    handoff: host.HandoffObservation,
    save: Callable[[host.AttemptRecord], None],
) -> None:
    """Refuse a handoff without original prose or without evidence."""
    loose = dataclasses.replace(
        observation,
        event_id=handoff.event_id,
        predecessor=handoff.predecessor,
        event=models.Event.HANDOFF,
        summary="Finished checks",
        progress=models.Progress.DONE,
        evidence=("current check output",),
    )
    with pytest.raises(
        models.InvalidRecordError,
        match="original prose and interpreted facts",
    ):
        host.report_event(store, saved, loose, save_record=save)
    unproven = dataclasses.replace(
        handoff,
        raw_handoff="Finished checks.",
        facts=host.HandoffFacts(models.Handoff.COMPLETED, "Finished checks"),
    )
    with pytest.raises(models.InvalidRecordError):
        host.report_event(store, saved, unproven, save_record=save)


def _verify_then_supersede_during_inspection(
    store: storage.StateStore,
    done: host.AttemptRecord,
    manifest: models.Manifest,
) -> None:
    """Accept only inspected evidence, then retry the task mid-inspection.

    Publishes the retry, so the handoff is no longer current afterwards.
    """
    with pytest.raises(models.InvalidRecordError):
        host.verify_saved_handoff(store, done, inspect_evidence=lambda _: False)
    assert (
        host.verify_saved_handoff(
            store, done, inspect_evidence=lambda _: True
        ).sequence
        == 2
    )
    retry = dataclasses.replace(
        manifest.parents[0].tasks[0],
        assignment_id=str(uuid.uuid4()),
        revision=2,
    )
    replacement = dataclasses.replace(
        manifest,
        revision=2,
        parents=(dataclasses.replace(manifest.parents[0], tasks=(retry,)),),
    )

    def supersede(report: models.Report) -> bool:
        assert report.sequence == 2
        writer.publish(store, replacement)
        return True

    with pytest.raises(models.InvalidRecordError):
        host.verify_saved_handoff(store, done, inspect_evidence=supersede)


def test_host_pending_replay_and_evidence(tmp_path: pathlib.Path) -> None:
    """Restart reconciles a lost ack and rejects obsolete messages."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    binding = _bind_first_task(manifest)
    work = tmp_path / "work-record.json"
    save = support.synced_save(work)
    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    original = writer.publish

    def lose_ack(
        store: storage.StateStore, update: writer.Update
    ) -> dict[str, object]:
        assert (
            host.parse_record(json.loads(work.read_text())).pending is not None
        )
        original(store, update)
        raise TimeoutError("Lost acknowledgment")

    with monitor_support.server(store):
        writer.publish(store, manifest)
        with (
            mock.patch.object(writer, "publish", lose_ack),
            pytest.raises(TimeoutError),
        ):
            host.report_event(
                store,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
    pending = host.parse_record(json.loads(work.read_text()))
    assert pending.pending is not None
    with monitor_support.server(store):
        saved = host.reconcile(store, pending, save_record=save)
        assert saved.saved == pending.pending
        assert (
            host.report_event(store, saved, observation, save_record=save)
            == saved
        )
        with pytest.raises(models.InvalidRecordError):
            host.report_event(
                store,
                saved,
                dataclasses.replace(observation, session_id="detached"),
                save_record=save,
            )
        handoff = host.HandoffObservation(
            "session",
            "handoff",
            "start",
            observation.observed_at,
            "Finished checks. Evidence: current check output.",
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Finished checks",
                evidence=("current check output",),
            ),
        )
        _assert_unproven_handoffs_are_refused(
            store, saved, observation, handoff, save
        )
        done = host.report_event(store, saved, handoff, save_record=save)
        with pytest.raises(models.InvalidRecordError):
            host.report_event(store, done, observation, save_record=save)
        _verify_then_supersede_during_inspection(store, done, manifest)


def test_replayed_observation_is_not_saved_again(
    tmp_path: pathlib.Path,
) -> None:
    """An acknowledged observation leaves the host's record unwritten."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    observation = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    saves: list[host.AttemptRecord] = []
    with monitor_support.server(store):
        writer.publish(store, manifest)
        saved = host.report_event(
            store,
            host.AttemptRecord(_bind_first_task(manifest)),
            observation,
            save_record=saves.append,
        )
        saves.clear()
        assert (
            host.report_event(
                store, saved, observation, save_record=saves.append
            )
            == saved
        )
    assert not saves


@pytest.mark.parametrize(
    "summary",
    ("x" * models.MAX_REPORT_BYTES, "界" * (models.MAX_REPORT_BYTES // 6)),
    ids=("ascii", "escaped-unicode"),
)
def test_host_oversized_observation_can_be_corrected(
    tmp_path: pathlib.Path, summary: str
) -> None:
    """Reject oversized normalized reports before persisting pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    with (
        monitor_support.server(store),
        mock.patch.object(writer, "publish", wraps=writer.publish) as submit,
    ):
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        progress = dataclasses.replace(
            start,
            event_id="progress",
            predecessor=start.event_id,
            event=models.Event.PROGRESS,
            progress=models.Progress.RUNNING,
            summary=summary,
        )
        with pytest.raises(models.InvalidRecordError, match="size limit"):
            host.report_event(store, saved, progress, save_record=save)
        assert submit.call_count == 1
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )

        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        corrected = host.report_event(
            storage.StateStore(store.root),
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert store.read_current_report("run1", fixtures.ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_aggregate_rejection_can_be_corrected(
    tmp_path: pathlib.Path,
) -> None:
    """A definitive socket rejection leaves the prior record resumable."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    work = tmp_path / "work-record.json"

    def save(record: host.AttemptRecord) -> None:
        work.write_text(json.dumps(host.record_data(record)))

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=models.Event.PROGRESS,
        progress=models.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        saved = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=save
        )
        assert saved.saved is not None
        acknowledged = work.read_bytes()
        limit = (store.root / "run1" / models.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                storage.AggregateSizeRejectedError, match="size limit"
            ),
        ):
            host.report_event(store, saved, progress, save_record=save)
        assert work.read_bytes() == acknowledged
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )

    restarted = storage.StateStore(store.root)
    with (
        mock.patch.object(storage, "MAX_STATE_BYTES", limit),
        monitor_support.server(restarted),
    ):
        reloaded = host.parse_record(json.loads(work.read_text()))
        assert reloaded == saved
        assert host.reconcile(restarted, reloaded, save_record=save) == saved
        corrected = host.report_event(
            restarted,
            reloaded,
            dataclasses.replace(progress, summary="Progress made"),
            save_record=save,
        )
        assert corrected.pending is None
        assert corrected.saved is not None
        assert corrected.saved.event_id == progress.event_id
        assert corrected.saved.report.sequence == 2
        assert restarted.read_current_report("run1", fixtures.ATTEMPT1) == (
            corrected.saved.report
        )
        assert host.parse_record(json.loads(work.read_text())) == corrected


def test_host_uncertain_write_retains_intent_on_size_error(
    tmp_path: pathlib.Path,
) -> None:
    """Neither I/O failures nor rejected uncertain retries clear intent."""
    store = storage.StateStore(tmp_path / "root")
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    records: list[host.AttemptRecord] = []
    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    progress = dataclasses.replace(
        start,
        event_id="progress",
        predecessor=start.event_id,
        event=models.Event.PROGRESS,
        progress=models.Progress.RUNNING,
        summary="x" * 1024,
    )
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        saved = host.report_event(
            store,
            host.AttemptRecord(binding),
            start,
            save_record=records.append,
        )
        assert saved.saved is not None
        with (
            mock.patch.object(
                storage,
                "_publish_json",
                side_effect=OSError("Record exceeds the size limit"),
            ),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.report_event(
                store, saved, progress, save_record=records.append
            )
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        pending = records[-1]
        assert pending.saved == saved.saved
        assert pending.pending is not None
        assert (
            store.read_current_report("run1", fixtures.ATTEMPT1)
            == saved.saved.report
        )
        limit = (store.root / "run1" / models.STATE_NAME).stat().st_size + 128
        with (
            mock.patch.object(storage, "MAX_STATE_BYTES", limit),
            pytest.raises(
                models.InvalidRecordError, match="size limit"
            ) as error,
        ):
            host.reconcile(store, pending, save_record=records.append)
        assert not isinstance(error.value, storage.AggregateSizeRejectedError)
        assert records[-1] == pending
        confirmed = host.reconcile(store, pending, save_record=records.append)
        assert confirmed.saved == pending.pending
        assert confirmed.pending is None


def test_blocked_handoff_and_proxy_resume(tmp_path: pathlib.Path) -> None:
    """A blocked handoff preserves progress and resumes on demand."""
    store = storage.StateStore(tmp_path / "root")
    manifest = support.new_manifest()
    binding = _bind_first_task(manifest)
    details = "- Waiting for input\n- Work is preserved"
    blocked = host.HandoffObservation(
        "session",
        "blocked",
        None,
        datetime.datetime.now(datetime.UTC),
        "Blocked on a decision. " + details,
        host.HandoffFacts(
            models.Handoff.BLOCKED,
            "Missing input",
            blockers=("Need a decision",),
            details=details,
        ),
    )
    recorded: list[host.AttemptRecord] = []
    with monitor_support.server(store):
        writer.publish(store, manifest)
        record = host.report_event(
            store,
            host.AttemptRecord(binding),
            blocked,
            save_record=recorded.append,
        )
        verified = host.verify_saved_handoff(
            store, record, inspect_evidence=lambda report: bool(report.blockers)
        )
        assert verified.handoff == models.Handoff.BLOCKED
        assert details in verified.details
        resume = host.Observation(
            "session",
            "resume",
            "blocked",
            datetime.datetime.now(datetime.UTC),
            models.Event.RESUME,
            "Input arrived",
        )
        confirmed = host.report_event(
            store, record, resume, save_record=recorded.append
        )
        assert confirmed.saved is not None
        assert confirmed.saved.report.progress == models.Progress.RUNNING
        with pytest.raises(models.InvalidRecordError):
            host.verify_saved_handoff(
                store, confirmed, inspect_evidence=lambda _: True
            )


def _assert_progress_keeps_the_blocker(
    store: storage.StateStore,
    record: host.AttemptRecord,
    progress: host.Observation,
    saves: list[host.AttemptRecord],
) -> None:
    """Host and writer refuse to clear the blocker, and neither saves."""
    assert record.saved is not None
    before = record.saved.report
    saved_count = len(saves)
    for change in (
        {"progress": models.Progress.RUNNING},
        {"blockers": ()},
    ):
        with pytest.raises(models.InvalidRecordError, match="must preserve"):
            host.report_event(
                store,
                record,
                dataclasses.replace(progress, **change),
                save_record=saves.append,
            )
        with pytest.raises(models.InvalidRecordError, match="must preserve"):
            writer.publish(
                store,
                dataclasses.replace(
                    before,
                    sequence=3,
                    event=models.Event.PROGRESS,
                    **change,
                ),
            )
        assert len(saves) == saved_count
        assert store.read_current_report("run1", fixtures.ATTEMPT1) == before


def test_blocked_progress_preserves_status_until_resume(
    tmp_path: pathlib.Path,
) -> None:
    """Both host and writer reject progress that clears a current blocker."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    saves: list[host.AttemptRecord] = []

    start = host.Observation(
        "session",
        "start",
        None,
        datetime.datetime.now(datetime.UTC),
        models.Event.START,
        "Started",
    )
    blocked = dataclasses.replace(
        start,
        event_id="block",
        predecessor="start",
        event=models.Event.BLOCK,
        blockers=("Missing input",),
        summary="Waiting for input",
    )
    progress = dataclasses.replace(
        blocked,
        event_id="progress",
        predecessor="block",
        event=models.Event.PROGRESS,
        progress=models.Progress.BLOCKED,
        summary="Checked again; still waiting",
    )
    with monitor_support.server(store):
        record = host.report_event(
            store, host.AttemptRecord(binding), start, save_record=saves.append
        )
        record = host.report_event(
            store, record, blocked, save_record=saves.append
        )
        _assert_progress_keeps_the_blocker(store, record, progress, saves)
        record = host.report_event(
            store, record, progress, save_record=saves.append
        )
        assert record.saved is not None
        saved = record.saved.report
        assert saved.sequence == 3
        assert saved.progress is models.Progress.BLOCKED
        assert saved.blockers == blocked.blockers
        assert (
            host.report_event(store, record, progress, save_record=saves.append)
            == record
        )
        writer.publish(store, saved)
        assert store.read_current_report("run1", fixtures.ATTEMPT1) == saved
        resume = dataclasses.replace(
            progress,
            event_id="resume",
            predecessor="progress",
            event=models.Event.RESUME,
            progress=models.Progress.RUNNING,
            blockers=(),
            summary="Input arrived",
        )
        resumed = host.report_event(
            store, record, resume, save_record=saves.append
        )
        assert resumed.saved is not None
        assert resumed.saved.report.progress is models.Progress.RUNNING
        assert resumed.saved.report.sequence == 4
        assert resumed.saved.report.blockers == ()
        assert (
            host.report_event(store, resumed, resume, save_record=saves.append)
            == resumed
        )


def _assert_report_carries_the_facts(
    prepared: host.Prepared, raw_handoff: str, facts: host.HandoffFacts
) -> None:
    """The prepared update keeps the prose, the facts and their evidence."""
    assert prepared.facts == facts
    assert prepared.raw_handoff == raw_handoff
    report = prepared.report
    assert report.handoff == facts.status
    assert report.summary == facts.summary
    assert report.blockers == facts.blockers
    assert report.details == facts.details
    assert report.evidence == (
        *facts.evidence,
        *(row.evidence for row in facts.criterion_evidence),
    )


def _assert_altered_facts_are_refused(
    record: host.AttemptRecord, facts: host.HandoffFacts
) -> None:
    """A saved record whose facts no longer match its report is refused."""
    assert record.saved is not None
    tampered = dataclasses.replace(
        record.saved,
        facts=dataclasses.replace(facts, summary="Different facts"),
    )
    with pytest.raises(models.InvalidRecordError, match="facts mismatch"):
        host.parse_record(
            host.record_data(dataclasses.replace(record, saved=tampered))
        )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            "Completed. Checked the output in log 測試.",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log 測試",)
            ),
            False,
            (),
        ),
        (
            "Blocked while waiting for input.",
            host.HandoffFacts(
                models.Handoff.BLOCKED, "Waiting", blockers=("Input",)
            ),
            False,
            (),
        ),
        (
            "Please choose a path.\n- Option A\n- Option B",
            host.HandoffFacts(
                models.Handoff.NEEDS_DECISION,
                "Choose a path",
                details="- Option A\n- Option B",
            ),
            False,
            (),
        ),
        (
            (
                "## Review complete\nAC-1 passes; verified output in log.\n"
                "Approved."
            ),
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                details="Review Markdown",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.PASS, "Verified output"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
    ids=("completed", "blocked", "decision", "review"),
)
def test_raw_handoff_direct_proxy_restart(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Direct and proxy delivery persist the exact original prose and facts."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        role="reviewer" if review else "implementer",
        settings="verified settings",
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    direct = storage.StateStore(tmp_path / "direct")
    proxy = storage.StateStore(tmp_path / "proxy")
    work = tmp_path / "work-record.json"

    save = support.synced_save(work)

    with monitor_support.server(direct):
        writer.publish(direct, fixtures.MANIFEST)
        first = host.report_event(
            direct,
            host.AttemptRecord(binding),
            observation,
            save_record=save,
        )
    assert first.saved is not None
    _assert_report_carries_the_facts(first.saved, raw_handoff, facts)
    direct_report = first.saved.report

    with monitor_support.server(proxy):
        writer.publish(proxy, fixtures.MANIFEST)
        with support.lost_acknowledgment(), pytest.raises(TimeoutError):
            host.report_event(
                proxy,
                host.AttemptRecord(binding),
                observation,
                save_record=save,
            )
        pending = host.parse_record(json.loads(work.read_text()))
        assert pending.pending == first.saved
        with pytest.raises(models.InvalidRecordError, match="confirmed"):
            host.verify_saved_handoff(
                proxy, pending, inspect_evidence=lambda _: True
            )
    with monitor_support.server(storage.StateStore(proxy.root)):
        reloaded = host.parse_record(json.loads(work.read_text()))
        saved = host.report_event(
            proxy, reloaded, observation, save_record=save
        )
        assert saved == first
        restored = host.parse_record(json.loads(work.read_text()))
        assert restored == first
        assert (
            host.verify_saved_handoff(
                proxy,
                restored,
                inspect_evidence=lambda report: report == direct_report,
            )
            == direct_report
        )
        assert (
            host.report_event(proxy, restored, observation, save_record=save)
            == first
        )
        _assert_altered_facts_are_refused(first, facts)


@pytest.mark.parametrize("char", ("界", "😀"))
def test_handoff_report_bound(tmp_path: pathlib.Path, char: str) -> None:
    """The normalized report bound holds even for escaped Unicode evidence."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    raw = "Completed. See the evidence reference."
    reference = char * 5000
    facts = host.HandoffFacts(
        models.Handoff.COMPLETED, "Completed", evidence=(reference,)
    )
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw,
        facts,
    )
    store = storage.StateStore(tmp_path / "root")
    saves: list[host.AttemptRecord] = []
    record = host.AttemptRecord(binding)
    with monitor_support.server(store):
        writer.publish(store, fixtures.MANIFEST)
        oversized = dataclasses.replace(facts, evidence=(reference * 3,))
        with pytest.raises(models.InvalidRecordError, match="size limit"):
            host.report_event(
                store,
                record,
                dataclasses.replace(observation, facts=oversized),
                save_record=saves.append,
            )
        assert saves == []
        confirmed = host.report_event(
            store, record, observation, save_record=saves.append
        )
    assert confirmed.saved is not None
    assert confirmed.saved.raw_handoff == raw
    assert confirmed.saved.report.evidence == (reference,)
    assert (
        host.parse_record(json.loads(json.dumps(host.record_data(confirmed))))
        == confirmed
    )
    assert (
        host.verify_saved_handoff(
            store,
            confirmed,
            inspect_evidence=lambda report: report.evidence == (reference,),
        )
        == confirmed.saved.report
    )


@pytest.mark.parametrize(
    "raw_handoff,facts,review,criteria",
    (
        (
            " ",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(models.Handoff.COMPLETED, "Checked"),
            False,
            (),
        ),
        (
            "Waiting",
            host.HandoffFacts(models.Handoff.BLOCKED, "Waiting"),
            False,
            (),
        ),
        (
            "Please decide",
            host.HandoffFacts(models.Handoff.NEEDS_DECISION, "   "),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log\x1b",)
            ),
            False,
            (),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED, "Checked", evidence=("log",)
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-2", host.CriterionResult.PASS, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
        (
            "Checked",
            host.HandoffFacts(
                models.Handoff.COMPLETED,
                "Reviewed",
                verdict=host.Verdict.APPROVED,
                criterion_evidence=(
                    host.CriterionEvidence(
                        "AC-1", host.CriterionResult.FAIL, "log"
                    ),
                ),
            ),
            True,
            ("AC-1",),
        ),
    ),
)
def test_invalid_handoff_facts_never_persisted(
    tmp_path: pathlib.Path,
    raw_handoff: str,
    facts: host.HandoffFacts,
    review: bool,
    criteria: tuple[str, ...],
) -> None:
    """Missing or invalid interpreted facts cannot become pending intent."""
    store = storage.StateStore(tmp_path / "root")
    with store.writer() as owner:
        owner.write_manifest(fixtures.MANIFEST)
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
        review=review,
        expected_criteria=criteria,
    )
    record = host.AttemptRecord(binding)
    observation = host.HandoffObservation(
        "session",
        "handoff",
        None,
        datetime.datetime.now(datetime.UTC),
        raw_handoff,
        facts,
    )
    saves: list[host.AttemptRecord] = []
    with pytest.raises(models.InvalidRecordError):
        host.report_event(store, record, observation, save_record=saves.append)
    assert saves == []
    assert store.read_current_report("run1", fixtures.ATTEMPT1) is None


def test_restored_loose_handoff_cannot_be_accepted() -> None:
    """A normalized snapshot alone cannot prove validated worker facts."""
    binding = host.Binding(
        "session",
        "run1",
        "parent1",
        "task1",
        fixtures.ATTEMPT1,
        1,
        owner="worker",
    )
    prepared = host.Prepared(
        "handoff", None, support.handoff_report(fixtures.MANIFEST)
    )
    for record in (
        host.AttemptRecord(binding, saved=prepared),
        host.AttemptRecord(binding, pending=prepared),
    ):
        with pytest.raises(
            models.InvalidRecordError, match="Unvalidated saved handoff"
        ):
            host.parse_record(host.record_data(record))


def test_star_import_lists_every_public_class_and_function() -> None:
    """A name missing from __all__ drops out of help() and star imports."""
    public = {
        name
        for name, value in vars(host).items()
        if not name.startswith("_")
        and (inspect.isclass(value) or inspect.isfunction(value))
        and value.__module__ in (host.__name__, attempts.__name__)
    }
    assert sorted(host.__all__) == sorted(public)


def test_save_callbacks_take_keyword_arguments_only() -> None:
    """The two save functions cannot be swapped by position."""
    parameters = inspect.signature(host.SaveCallbacks).parameters.values()
    assert {parameter.kind for parameter in parameters} == {
        inspect.Parameter.KEYWORD_ONLY
    }

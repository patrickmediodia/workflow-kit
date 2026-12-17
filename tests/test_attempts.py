"""Check review and implementation relationships with retained v1 inputs."""

from collections.abc import Callable
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from tests.test_validation_matrix import materialize_stage
from workflow_kit.ticket_validation import validate_ticket

_IMPLEMENT = "implement/attempt/1"
_REVIEW = "review/attempt/1"


def _json(path: Path) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(path.read_bytes())
    return document


def _write(path: Path, document: dict[str, Any]) -> None:
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def _change(
    ticket: Path, path: str, change: Callable[[dict[str, Any]], object]
) -> None:
    document = _json(ticket / path)
    change(document)
    _write(ticket / path, document)


def _pin(ticket: Path, path: str) -> dict[str, str]:
    return {
        "scope": "ticket",
        "path": path,
        "sha256": sha256((ticket / path).read_bytes()).hexdigest(),
    }


def _diagnostic(
    ticket: Path,
    path: str,
    pointer: str,
    *,
    message: str,
) -> None:
    found = validate_ticket(ticket)
    assert any(
        item.path == path
        and item.pointer == pointer
        and message in item.message
        for item in found
    ), found


def test_skipped_implementation_attempt(tmp_path: Path) -> None:
    """Detect a missing stage-local attempt even with later records present."""
    ticket = materialize_stage(tmp_path, "review-retried")
    (ticket / "implement/attempt/2").rename(ticket / "implement/attempt/3")
    _diagnostic(ticket, "implement/attempt/3", "", message="skips 2")


def test_retry_cannot_reuse_a_stale_plan_pin(tmp_path: Path) -> None:
    """A valid digest from an earlier plan is stale for a revised attempt."""
    ticket = materialize_stage(tmp_path, "review-retried")
    path = "implement/attempt/2/summary.json"
    stale = sha256((ticket / "history/1/plan.md").read_bytes()).hexdigest()
    _change(
        ticket,
        path,
        lambda doc: doc["binding"]["inputs"]["plan"].update(sha256=stale),
    )
    _diagnostic(ticket, path, "/binding/inputs/plan", message="SHA-256")


@pytest.mark.parametrize(
    ("revision", "declined"),
    [(1, "withdrawn"), (2, "withdrawn"), (2, "rejected")],
)
def test_plan_approval_requires_research_effective_at_decision(
    tmp_path: Path, revision: int, declined: str
) -> None:
    """A later research approval cannot authorize the earlier plan decision."""
    ticket = materialize_stage(tmp_path, "review-retried")
    path = ticket / "ticket.json"
    document = _json(path)
    origin, original_plan, revised_plan = document["decisions"]
    research = (
        origin
        if revision == 1
        else {
            **origin,
            "planRevision": 2,
            "inputs": [_pin(ticket, "plan/research.json")],
        }
    )
    document["decisions"] = [
        origin,
        original_plan,
        {**research, "decision": declined},
        revised_plan,
        research,
    ]
    _write(path, document)
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/3",
        message="must precede plan approval",
    )
    _diagnostic(
        ticket,
        "implement/attempt/2/summary.json",
        "/binding/planRevision",
        message="effective plan approval",
    )

    document["decisions"].append(revised_plan)
    _write(path, document)
    assert not validate_ticket(ticket)


def test_later_research_withdrawal_keeps_the_order_of_earlier_decisions(
    tmp_path: Path,
) -> None:
    """A later withdrawal blocks current reuse after a valid plan approval."""
    ticket = materialize_stage(tmp_path, "review-retried")
    path = ticket / "ticket.json"
    document = _json(path)
    origin = document["decisions"][0]
    document["decisions"].append({**origin, "decision": "withdrawn"})
    _write(path, document)
    found = validate_ticket(ticket)
    assert any(
        item.path == "history/reuse.json"
        and "lacks effective original research approval" in item.message
        for item in found
    )
    assert not any(
        "must precede plan approval" in item.message for item in found
    )


def test_check_results_are_required_for_cited_ids(tmp_path: Path) -> None:
    """A planned check ID cannot stand in for a result in self-review."""
    ticket = materialize_stage(tmp_path, "independent")
    _change(
        ticket, f"{_IMPLEMENT}/checks.json", lambda doc: doc["results"].pop(0)
    )
    _diagnostic(
        ticket, f"{_IMPLEMENT}/self-review.json", "/checks/0", message="V-001"
    )


def test_documented_check_failure_is_valid(tmp_path: Path) -> None:
    """A failed result is valid data when the record retains evidence."""
    ticket = materialize_stage(tmp_path, "independent")
    path = f"{_IMPLEMENT}/checks.json"
    _change(ticket, path, lambda doc: doc["results"][0].update(outcome="fail"))
    assert not validate_ticket(ticket)
    _change(ticket, path, lambda doc: doc["results"][0].pop("evidence"))
    _diagnostic(ticket, path, "/results/0", message="evidence")


def test_duplicate_results_with_different_outcomes(tmp_path: Path) -> None:
    """Distinct JSON rows still collide when their planned check IDs match."""
    ticket = materialize_stage(tmp_path, "independent")
    path = f"{_IMPLEMENT}/checks.json"

    def add_failure(doc: dict[str, Any]) -> None:
        duplicate = deepcopy(doc["results"][0])
        duplicate["outcome"] = "fail"
        doc["results"].append(duplicate)

    _change(ticket, path, add_failure)
    _diagnostic(ticket, path, "/results/2/checkId", message="duplicate V-001")


def test_self_review_route(tmp_path: Path) -> None:
    """A self-only review and classification use the implementation self-review."""
    ticket = materialize_stage(tmp_path, "independent")
    (ticket / f"{_REVIEW}/independent.json").unlink()
    _change(
        ticket,
        "plan/risk-assessment.json",
        lambda doc: doc.update(profile="lightweight", reviewRoute="self"),
    )
    _change(
        ticket,
        f"{_REVIEW}/classification/1.json",
        lambda doc: doc.update(
            approvedProfile="lightweight",
            assessedProfile="lightweight",
            route="self",
            reviewEvidence=[_pin(ticket, f"{_IMPLEMENT}/self-review.json")],
        ),
    )
    assert not validate_ticket(ticket)


def test_partial_council_dispatch(tmp_path: Path) -> None:
    """A frozen brief can be handed off before reports are available."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    for path in (ticket / _REVIEW).glob("*.json"):
        if path.name != "brief.json":
            path.unlink()
    assert not validate_ticket(ticket)


def test_review_must_pin_its_own_brief(tmp_path: Path) -> None:
    """A valid digest for a different path does not bind the frozen brief."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    other = f"{_REVIEW}/other-brief.json"
    (ticket / other).write_bytes(
        (ticket / f"{_REVIEW}/brief.json").read_bytes()
    )
    path = f"{_REVIEW}/council-b.json"
    _change(
        ticket,
        path,
        lambda doc: doc["binding"]["inputs"].update(brief=_pin(ticket, other)),
    )
    _diagnostic(ticket, path, "/binding/inputs/brief", message="brief.json")


def test_council_reviewers_must_be_distinct(tmp_path: Path) -> None:
    """Two reports cannot count as independent seats from one reviewer."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    path = f"{_REVIEW}/council-b.json"
    _change(ticket, path, lambda doc: doc["reviewer"].update(id="council-a"))
    _diagnostic(
        ticket, path, "/reviewer/id", message="repeated reviewer council-a"
    )


def test_synthesis_requires_specialist_report(tmp_path: Path) -> None:
    """Three valid council reports do not replace a required specialist report."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    (ticket / f"{_REVIEW}/specialist-portability.json").unlink()
    _diagnostic(
        ticket,
        f"{_REVIEW}/synthesis.json",
        "/reports",
        message="specialist-portability",
    )


@pytest.mark.parametrize(
    ("worker_path", "role", "message"),
    [
        (
            f"{_IMPLEMENT}/summary.json",
            "implementer",
            "synthesizer is the implementer",
        ),
        (f"{_REVIEW}/council-a.json", "reviewer", "synthesizer is a reviewer"),
        (
            f"{_REVIEW}/specialist-portability.json",
            "reviewer",
            "synthesizer is a reviewer",
        ),
    ],
)
def test_synthesis_requires_separate_worker(
    *, tmp_path: Path, worker_path: str, role: str, message: str
) -> None:
    """The implementation and the reports use workers separate from synthesis."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    worker = _json(ticket / worker_path)[role]
    path = f"{_REVIEW}/synthesis.json"
    _change(ticket, path, lambda doc: doc.update(synthesizer=worker))
    _diagnostic(ticket, path, "/synthesizer/id", message=message)


def test_later_ci_preserves_frozen_review(tmp_path: Path) -> None:
    """Later CI leaves review bytes and existing gaps intact."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    frozen = {
        path: path.read_bytes() for path in (ticket / _REVIEW).glob("*.json")
    }
    materialize_stage(tmp_path, "council-events-added", after="council-frozen")
    assert not validate_ticket(ticket)
    assert all(path.read_bytes() == data for path, data in frozen.items())
    synthesis = _json(ticket / f"{_REVIEW}/synthesis.json")
    assert synthesis["checks"][1]["outcome"] == "pending"
    assert synthesis["resolutions"][0]["disposition"] == "open"


@pytest.mark.parametrize(
    ("change", "pointer", "message"),
    [
        (
            lambda doc: doc["classifier"].update(id="independent"),
            "/classifier/id",
            "fresh",
        ),
        (lambda doc: doc.pop("retryReason"), "/retryReason", "reason"),
        (
            lambda doc: doc.update(headCommit=doc["baseCommit"]),
            "/headCommit",
            "reviewed source",
        ),
        (
            lambda doc: doc["reviewEvidence"].pop(0),
            "/reviewEvidence",
            "independent.json",
        ),
    ],
)
def test_invalid_classification_retry(
    *,
    tmp_path: Path,
    change: Callable[[dict[str, Any]], object],
    pointer: str,
    message: str,
) -> None:
    """Invalid retry inputs prevent classification from representing current evidence."""
    ticket = materialize_stage(tmp_path, "independent-published")
    path = f"{_REVIEW}/classification/2.json"
    _change(ticket, path, change)
    _diagnostic(ticket, path, pointer, message=message)


def test_ci_and_publication_must_apply_to_reviewed_source(
    tmp_path: Path,
) -> None:
    """A real local commit still fails when it targets another source."""
    ticket = materialize_stage(tmp_path, "independent-published")
    classification = _json(ticket / f"{_REVIEW}/classification/2.json")
    different_commit = classification["baseCommit"]
    ci = f"{_REVIEW}/ci.json"
    publication = f"{_REVIEW}/publication.json"
    _change(
        ticket,
        ci,
        lambda doc: doc["binding"]["inputs"].update(
            sourceCommit=different_commit
        ),
    )
    _change(
        ticket, publication, lambda doc: doc.update(headCommit=different_commit)
    )
    _diagnostic(
        ticket, ci, "/binding/inputs/sourceCommit", message="expected source"
    )
    _diagnostic(ticket, publication, "/headCommit", message="reviewed source")


def test_merge_approval_stays_explicit(tmp_path: Path) -> None:
    """A passing CI run and publication leave the human merge decision pending."""
    ticket = materialize_stage(tmp_path, "independent-published")
    original = (ticket / "ticket.json").read_bytes()
    assert not validate_ticket(ticket)
    assert (ticket / "ticket.json").read_bytes() == original
    assert all(
        decision["gate"] != "merge-approval"
        for decision in json.loads(original)["decisions"]
    )


def _change_review_outcome(document: dict[str, Any], outcome: str) -> None:
    if outcome in {"fail", "unverified"}:
        criterion = document["criteria"][0]
        criterion["outcome"] = outcome
        if outcome == "unverified":
            criterion["gap"] = "Criterion still needs verification."
    elif outcome == "changes-requested":
        document["verdict"] = outcome
    elif outcome in {"revise", "hold"}:
        document["recommendation"] = outcome
    else:
        document["findings"].append(
            {
                "id": "F-001",
                "criteriaIds": ["AC-001"],
                "description": "The criterion has an outstanding finding.",
                "severity": outcome,
                "evidence": document["criteria"][0]["evidence"],
            }
        )


def _refresh_evidence_pins(ticket: Path, path: str) -> None:
    pin = _pin(ticket, path)
    for file in sorted((ticket / _REVIEW / "classification").glob("*.json")):
        document = _json(file)
        evidence = document["reviewEvidence"]
        if any(ref["path"] == path for ref in evidence):
            document["reviewEvidence"] = [
                pin if ref["path"] == path else ref for ref in evidence
            ]
            _write(file, document)
    record = _json(ticket / "ticket.json")
    decision = record["decisions"][-1]
    decision["inputs"] = [
        _pin(ticket, ref["path"])
        if ref["path"] == path or "/classification/" in ref["path"]
        else ref
        for ref in decision["inputs"]
    ]
    _write(ticket / "ticket.json", record)


@pytest.mark.parametrize(
    ("path", "outcome", "message"),
    [
        (f"{_REVIEW}/independent.json", "fail", "fail for AC-001"),
        (f"{_REVIEW}/independent.json", "unverified", "unverified for AC-001"),
        (f"{_REVIEW}/independent.json", "blocking", "blocking finding F-001"),
        (f"{_REVIEW}/independent.json", "hold", "hold recommendation"),
        (
            f"{_IMPLEMENT}/self-review.json",
            "changes-requested",
            "changes-requested",
        ),
        (
            f"{_IMPLEMENT}/self-review.json",
            "unverified",
            "unverified for AC-001",
        ),
        (
            f"{_IMPLEMENT}/self-review.json",
            "blocking",
            "blocking finding F-001",
        ),
    ],
)
def test_independent_merge_checks_required_review_evidence(
    *, tmp_path: Path, path: str, outcome: str, message: str
) -> None:
    """A current review blocker prevents approval but remains valid evidence."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    _change(ticket, path, lambda doc: _change_review_outcome(doc, outcome))
    _refresh_evidence_pins(ticket, path)
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message=f"{message} in {path}",
    )

    _change(ticket, "ticket.json", lambda doc: doc["decisions"].pop())
    assert not validate_ticket(ticket)


def test_self_route_merge_checks_required_review_evidence(
    tmp_path: Path,
) -> None:
    """A self-only route needs verified criterion coverage before approval."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    (ticket / f"{_REVIEW}/independent.json").unlink()
    _change(
        ticket,
        "plan/risk-assessment.json",
        lambda doc: doc.update(profile="lightweight", reviewRoute="self"),
    )
    path = f"{_IMPLEMENT}/self-review.json"
    first = f"{_REVIEW}/classification/1.json"
    second = f"{_REVIEW}/classification/2.json"
    for classification in (first, second):
        document = _json(ticket / classification)
        document.update(
            approvedProfile="lightweight",
            assessedProfile="lightweight",
            route="self",
        )
        document["reviewEvidence"][0] = _pin(ticket, path)
        _write(ticket / classification, document)
    decision_doc = _json(ticket / "ticket.json")
    decision_doc["decisions"][-1]["inputs"][0] = _pin(ticket, path)
    _write(ticket / "ticket.json", decision_doc)
    _refresh_evidence_pins(ticket, path)
    assert not validate_ticket(ticket)

    _change(ticket, path, lambda doc: _change_review_outcome(doc, "unverified"))
    _refresh_evidence_pins(ticket, path)
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message=f"unverified for AC-001 in {path}",
    )


@pytest.mark.parametrize("outcome", ["fail", "pending"])
def test_cited_ci_outcome_overrides_implementation_pass(
    tmp_path: Path, outcome: str
) -> None:
    """An approved merge requires its cited CI to cover the check successfully."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    ci = f"{_REVIEW}/ci.json"
    classification = f"{_REVIEW}/classification/2.json"

    def update_ci(document: dict[str, Any]) -> None:
        result = {
            "checkId": "V-001",
            "outcome": outcome,
            **(
                {"evidence": document["results"][0]["evidence"]}
                if outcome == "fail"
                else {"gap": "Current run is still in progress."}
            ),
        }
        document["results"].append(result)

    _change(ticket, ci, update_ci)
    ci_pin = _pin(ticket, ci)
    classification_doc = _json(ticket / classification)
    classification_doc["reviewEvidence"][1] = ci_pin
    _write(ticket / classification, classification_doc)
    path = ticket / "ticket.json"
    document = _json(path)
    merge = document["decisions"][-1]
    merge["inputs"][1:] = [_pin(ticket, classification), ci_pin]
    _write(path, document)
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message=f"{outcome} for V-001 in {ci}",
    )

    merge["decision"] = "rejected"
    _write(path, document)
    assert not validate_ticket(ticket)
    document["decisions"].pop()
    _write(path, document)
    assert not validate_ticket(ticket)


def test_later_cited_pass_can_supersede_implementation_failure(
    tmp_path: Path,
) -> None:
    """The approved merge can rely on a passing applicable rerun."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    checks = f"{_IMPLEMENT}/checks.json"
    result = _json(ticket / f"{_REVIEW}/ci.json")["results"][0]
    document = _json(ticket / checks)
    document["results"][1] = {**result, "outcome": "fail"}
    _write(ticket / checks, document)
    assert not validate_ticket(ticket)


def test_review_checks_and_ci_must_agree_when_both_are_cited(
    tmp_path: Path,
) -> None:
    """A current CI pass cannot hide a contradictory review check."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    ci = _json(ticket / f"{_REVIEW}/ci.json")
    checks = f"{_REVIEW}/checks.json"
    _write(
        ticket / checks,
        {
            "schemaVersion": 1,
            "binding": ci["binding"],
            "results": [{**ci["results"][0], "outcome": "fail"}],
        },
    )
    assert not validate_ticket(ticket)

    _change(
        ticket,
        "ticket.json",
        lambda doc: doc["decisions"][-1]["inputs"].append(_pin(ticket, checks)),
    )
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message=f"fail for V-002 in {checks}",
    )


def _council_merge(ticket: Path, *, include_ci: bool) -> None:
    report = f"{_REVIEW}/council-b.json"
    approved = _json(ticket / f"{_REVIEW}/council-a.json")
    _change(
        ticket,
        report,
        lambda doc: doc.update(
            verdict="approved", criteria=approved["criteria"], gaps=[]
        ),
    )
    path = f"{_REVIEW}/synthesis.json"
    synthesis = _json(ticket / path)
    synthesis["reports"][1] = _pin(ticket, report)
    synthesis.update(
        criteria=approved["criteria"],
        recommendation="merge",
        resolutions=[],
        dissent=[],
    )
    _write(ticket / path, synthesis)
    first = f"{_REVIEW}/classification/1.json"
    _change(
        ticket,
        first,
        lambda doc: doc.update(reviewEvidence=[_pin(ticket, path)]),
    )
    final = _json(ticket / first)
    final["classifier"]["id"] = "council-classifier-2"
    final.update(outcome="classified", retryReason="CI finished.", gaps=[])
    if include_ci:
        final["reviewEvidence"].append(_pin(ticket, f"{_REVIEW}/ci.json"))
    second = f"{_REVIEW}/classification/2.json"
    _write(ticket / second, final)
    decision = {
        "gate": "merge-approval",
        "decision": "approved",
        "actor": "Example product owner",
        "at": "2026-01-01T17:00:00Z",
        "planRevision": 1,
        "inputs": [_pin(ticket, second)],
        "sourceCommit": final["headCommit"],
    }
    _change(
        ticket, "ticket.json", lambda doc: doc["decisions"].append(decision)
    )


def test_cited_ci_can_satisfy_a_frozen_pending_check(tmp_path: Path) -> None:
    """CI can cover the outstanding check without rewriting council evidence."""
    ticket = materialize_stage(tmp_path, "council-events-added")
    _council_merge(ticket, include_ci=False)
    path = f"{_REVIEW}/synthesis.json"
    frozen = (ticket / path).read_bytes()
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message="pending for V-002",
    )

    second = f"{_REVIEW}/classification/2.json"
    ci = _pin(ticket, f"{_REVIEW}/ci.json")
    _change(ticket, second, lambda doc: doc["reviewEvidence"].append(ci))
    _refresh_evidence_pins(ticket, second)
    assert not validate_ticket(ticket)
    assert (ticket / path).read_bytes() == frozen


@pytest.mark.parametrize(
    ("name", "outcome", "message"),
    [
        ("synthesis.json", "fail", "fail for AC-001"),
        ("synthesis.json", "unverified", "unverified for AC-001"),
        ("synthesis.json", "revise", "revise recommendation"),
        ("synthesis.json", "hold", "hold recommendation"),
        ("council-b.json", "unverified", "unverified for AC-001"),
        ("specialist-portability.json", "fail", "fail for AC-001"),
        (
            "specialist-portability.json",
            "changes-requested",
            "changes-requested",
        ),
    ],
)
def test_council_merge_checks_required_review_evidence(
    *, tmp_path: Path, name: str, outcome: str, message: str
) -> None:
    """Each required council input can prevent explicit merge approval."""
    ticket = materialize_stage(tmp_path, "council-events-added")
    _council_merge(ticket, include_ci=True)
    path = f"{_REVIEW}/{name}"
    synthesis = f"{_REVIEW}/synthesis.json"
    _change(ticket, path, lambda doc: _change_review_outcome(doc, outcome))
    if path != synthesis:
        _change(
            ticket,
            synthesis,
            lambda doc: doc.update(
                reports=[
                    _pin(ticket, path) if ref["path"] == path else ref
                    for ref in doc["reports"]
                ]
            ),
        )
    _refresh_evidence_pins(ticket, synthesis)
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs",
        message=f"{message} in {path}",
    )

    _change(ticket, "ticket.json", lambda doc: doc["decisions"].pop())
    assert not validate_ticket(ticket)


@pytest.mark.parametrize(
    "name", ["council-b.json", "specialist-portability.json"]
)
def test_council_merge_requires_evidenced_report_resolution(
    tmp_path: Path, name: str
) -> None:
    """Only a verified, explicitly resolved blocker permits approval."""
    ticket = materialize_stage(tmp_path, "council-events-added")
    _council_merge(ticket, include_ci=True)
    path = f"{_REVIEW}/{name}"
    _change(ticket, path, lambda doc: _change_review_outcome(doc, "blocking"))
    original = (ticket / path).read_bytes()
    report = _pin(ticket, path)
    synthesis = f"{_REVIEW}/synthesis.json"
    document = _json(ticket / synthesis)
    document["reports"] = [
        report if ref["path"] == path else ref for ref in document["reports"]
    ]
    resolution = {
        "reports": [report],
        "disposition": "open",
        "reason": "The specialist or council member's issue was reproduced.",
        "evidence": document["criteria"][0]["evidence"],
    }
    for resolutions in (
        [],
        [resolution],
        [{**resolution, "disposition": "resolved", "evidence": []}],
        [
            {
                **resolution,
                "disposition": "resolved",
                "reports": [_pin(ticket, f"{_REVIEW}/council-c.json")],
            }
        ],
    ):
        document["resolutions"] = resolutions
        _write(ticket / synthesis, document)
        _refresh_evidence_pins(ticket, synthesis)
        _diagnostic(
            ticket,
            "ticket.json",
            "/decisions/2/inputs",
            message=f"blocking finding F-001 in {path}",
        )

    document["resolutions"] = [
        {
            **resolution,
            "disposition": "resolved",
            "reason": "Evidence clears the issue.",
        }
    ]
    _write(ticket / synthesis, document)
    _refresh_evidence_pins(ticket, synthesis)
    assert not validate_ticket(ticket)
    assert (ticket / path).read_bytes() == original


def test_decision_cannot_be_reassigned_to_another_gate(tmp_path: Path) -> None:
    """A decision for reviewed merge inputs cannot also approve pre-action."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    _change(
        ticket,
        "ticket.json",
        lambda doc: doc["decisions"][-1].update(gate="pre-action-approval"),
    )
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/gate",
        message="pre-action-approval",
    )


def test_self_review_covers_the_revised_criterion_list(tmp_path: Path) -> None:
    """Self-review must include every applicable criterion from the plan."""
    ticket = materialize_stage(tmp_path, "independent")
    _change(
        ticket,
        "plan/acceptance-criteria.json",
        lambda doc: doc["criteria"].append(
            {**doc["criteria"][0], "id": "AC-002"}
        ),
    )
    _change(
        ticket,
        "plan/technical-plan.json",
        lambda doc: [
            item["criteriaIds"].append("AC-002")
            for item in (doc["tasks"][0], doc["plannedChecks"][0])
        ],
    )
    _diagnostic(
        ticket, f"{_IMPLEMENT}/self-review.json", "/criteria", message="AC-002"
    )


def test_retry_needs_a_different_classification_worker(tmp_path: Path) -> None:
    """An independent worker must be fresh for each classification assessment."""
    ticket = materialize_stage(tmp_path, "independent-published")
    path = f"{_REVIEW}/classification/2.json"
    prior = _json(ticket / f"{_REVIEW}/classification/1.json")
    _change(
        ticket, path, lambda doc: doc.update(classifier=prior["classifier"])
    )
    _diagnostic(
        ticket, path, "/classifier/id", message="independent-classifier-1"
    )


def test_pending_classification_can_require_a_stronger_route(
    tmp_path: Path,
) -> None:
    """An independent review can hand off to a council before stronger approval."""
    ticket = materialize_stage(tmp_path, "independent")
    path = f"{_REVIEW}/classification/1.json"
    _change(
        ticket,
        path,
        lambda doc: doc.update(
            assessedProfile="elevated",
            route="council",
            outcome="pending",
            gaps=["Council review is required."],
        ),
    )
    independent = _json(ticket / f"{_REVIEW}/independent.json")
    _write(
        ticket / f"{_REVIEW}/brief.json",
        {
            "schemaVersion": 1,
            "binding": independent["binding"],
            "route": "council",
            "criteriaIds": ["AC-001"],
            "requiredCheckIds": ["V-001", "V-002"],
            "requiredSpecialists": [],
            "diagramInputs": [],
            "gaps": [],
        },
    )
    assert not validate_ticket(ticket)


def test_merge_decision_cannot_mix_implementation_attempts(
    tmp_path: Path,
) -> None:
    """Separate attempts may review the same source without sharing the decision."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    retry = "implement/attempt/2/summary.json"
    (ticket / retry).parent.mkdir()
    summary = _json(ticket / f"{_IMPLEMENT}/summary.json")
    summary["binding"]["attempt"] = 2
    _write(ticket / retry, summary)
    _change(
        ticket,
        "ticket.json",
        lambda doc: doc["decisions"][-1]["inputs"].append(_pin(ticket, retry)),
    )
    _diagnostic(
        ticket,
        "ticket.json",
        "/decisions/2/inputs/3",
        message="another implementation",
    )


def test_classification_retry_reports_all_failures_in_order(
    tmp_path: Path,
) -> None:
    """Keep worker, retry, revision, and route failures independently visible."""
    ticket = materialize_stage(tmp_path, "independent-published")
    path = f"{_REVIEW}/classification/2.json"

    def invalidate(doc: dict[str, Any]) -> None:
        doc["classifier"]["id"] = "independent"
        doc.pop("retryReason")
        doc["headCommit"] = doc["baseCommit"]
        doc["reviewEvidence"].pop(0)

    _change(ticket, path, invalidate)
    before = (ticket / path).read_bytes()
    independent = f"{_REVIEW}/independent.json"
    assert list(map(str, validate_ticket(ticket))) == [
        f"{path}#/classifier/id: classifier independent must be fresh",
        f"{path}#/headCommit: head differs from reviewed source",
        f"{path}#/retryReason: classification retry requires a reason",
        f"{path}#/reviewEvidence: missing final review evidence: {independent}",
        f"{path}#/reviewEvidence: missing routed review evidence: {independent}",
    ]
    assert (ticket / path).read_bytes() == before

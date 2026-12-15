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
    _diagnostic(ticket, "implement/attempt/3", "", "skips 2")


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
    _diagnostic(ticket, path, "/binding/inputs/plan", "SHA-256")


def test_check_results_are_required_for_cited_ids(tmp_path: Path) -> None:
    """A planned check ID cannot stand in for a result in self-review."""
    ticket = materialize_stage(tmp_path, "independent")
    _change(
        ticket, f"{_IMPLEMENT}/checks.json", lambda doc: doc["results"].pop(0)
    )
    _diagnostic(ticket, f"{_IMPLEMENT}/self-review.json", "/checks/0", "V-001")


def test_documented_check_failure_is_valid(tmp_path: Path) -> None:
    """A failed result is valid data when the record retains evidence."""
    ticket = materialize_stage(tmp_path, "independent")
    path = f"{_IMPLEMENT}/checks.json"
    _change(ticket, path, lambda doc: doc["results"][0].update(outcome="fail"))
    assert not validate_ticket(ticket)
    _change(ticket, path, lambda doc: doc["results"][0].pop("evidence"))
    _diagnostic(ticket, path, "/results/0", "evidence")


def test_duplicate_results_with_different_outcomes(tmp_path: Path) -> None:
    """Distinct JSON rows still collide when their planned check IDs match."""
    ticket = materialize_stage(tmp_path, "independent")
    path = f"{_IMPLEMENT}/checks.json"

    def add_failure(doc: dict[str, Any]) -> None:
        duplicate = deepcopy(doc["results"][0])
        duplicate["outcome"] = "fail"
        doc["results"].append(duplicate)

    _change(ticket, path, add_failure)
    _diagnostic(ticket, path, "/results/2/checkId", "duplicate V-001")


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
    _diagnostic(ticket, path, "/binding/inputs/brief", "brief.json")


def test_council_reviewers_must_be_distinct(tmp_path: Path) -> None:
    """Two reports cannot count as independent seats from one reviewer."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    path = f"{_REVIEW}/council-b.json"
    _change(ticket, path, lambda doc: doc["reviewer"].update(id="council-a"))
    _diagnostic(ticket, path, "/reviewer/id", "repeated reviewer council-a")


def test_synthesis_requires_specialist_report(tmp_path: Path) -> None:
    """Three valid council reports do not replace a required specialist report."""
    ticket = materialize_stage(tmp_path, "council-frozen")
    (ticket / f"{_REVIEW}/specialist-portability.json").unlink()
    _diagnostic(
        ticket,
        f"{_REVIEW}/synthesis.json",
        "/reports",
        "specialist-portability",
    )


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
    tmp_path: Path,
    change: Callable[[dict[str, Any]], object],
    pointer: str,
    message: str,
) -> None:
    """Invalid retry inputs prevent classification from representing current evidence."""
    ticket = materialize_stage(tmp_path, "independent-published")
    path = f"{_REVIEW}/classification/2.json"
    _change(ticket, path, change)
    _diagnostic(ticket, path, pointer, message)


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
    _diagnostic(ticket, ci, "/binding/inputs/sourceCommit", "expected source")
    _diagnostic(ticket, publication, "/headCommit", "reviewed source")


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


def test_decision_cannot_be_reassigned_to_another_gate(tmp_path: Path) -> None:
    """A decision for reviewed merge inputs cannot also approve pre-action."""
    ticket = materialize_stage(tmp_path, "explicit-merge-approval")
    _change(
        ticket,
        "ticket.json",
        lambda doc: doc["decisions"][-1].update(gate="pre-action-approval"),
    )
    _diagnostic(
        ticket, "ticket.json", "/decisions/2/gate", "pre-action-approval"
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
    _diagnostic(ticket, f"{_IMPLEMENT}/self-review.json", "/criteria", "AC-002")


def test_retry_needs_a_different_classification_worker(tmp_path: Path) -> None:
    """An independent worker must be fresh for each classification assessment."""
    ticket = materialize_stage(tmp_path, "independent-published")
    path = f"{_REVIEW}/classification/2.json"
    prior = _json(ticket / f"{_REVIEW}/classification/1.json")
    _change(
        ticket, path, lambda doc: doc.update(classifier=prior["classifier"])
    )
    _diagnostic(ticket, path, "/classifier/id", "independent-classifier-1")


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
        ticket, "ticket.json", "/decisions/2/inputs/3", "another implementation"
    )

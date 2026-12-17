"""Replay planning decisions and verify the original issue binding."""

from hashlib import sha256
import re
from typing import Any

from workflow_kit_software_development.ticket_context import TicketContext

from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import strict_json

_RESEARCH = "plan/research.json"
_PLAN = "plan.md"
_APPROVAL_INPUTS = {"research-approval": _RESEARCH, "plan-approval": _PLAN}
_REUSE = "history/reuse.json"
_REUSE_FIELDS = {
    "ticketId",
    "path",
    "sourceRevision",
    "targetRevision",
    "sourceSha256",
    "targetSha256",
}

type _DecisionKey = tuple[str, int, tuple[tuple[str, str, str], ...]]
type _Approvals = dict[_DecisionKey, list[tuple[int, dict[str, Any]]]]


def _retained_revisions(ctx: TicketContext) -> set[int]:
    revisions = {ctx.active_revision}
    for name in ctx.children("history"):
        if name == "reuse.json":
            continue
        path = f"history/{name}"
        if re.fullmatch(r"[1-9][0-9]{0,4299}", name) is None:
            ctx.add(
                path,
                "",
                "retained revision must use a positive unpadded number",
            )
            continue
        revision = int(name)
        if revision >= ctx.active_revision:
            ctx.add(path, "", "retained revision must precede the active plan")
        else:
            revisions.add(revision)
    return revisions


def _approval_pins(
    ctx: TicketContext,
    pointer: str,
    decision: dict[str, Any],
    *,
    expected_path: str,
) -> tuple[tuple[tuple[str, str, str], ...], dict[str, Any]] | None:
    revision = decision["planRevision"]
    gate = decision["gate"]
    if "sourceCommit" in decision:
        ctx.require_commit(
            "ticket.json",
            f"{pointer}/sourceCommit",
            decision["sourceCommit"],
        )
    primary = []
    inputs = []
    for j, reference in enumerate(decision["inputs"]):
        location = f"{pointer}/inputs/{j}"
        content = ctx.pin("ticket.json", location, reference, revision=revision)
        if content is None:
            continue
        inputs.append(
            (
                reference["scope"],
                reference["path"],
                sha256(content).hexdigest(),
            )
        )
        if (
            reference["scope"] == "ticket"
            and reference["path"] == expected_path
        ):
            primary.append(reference)
    if len(primary) != 1:
        ctx.add(
            "ticket.json",
            f"{pointer}/inputs",
            f"{gate} must name one exact {expected_path} input for plan revision {revision}",
        )
    if len(primary) != 1 or len(inputs) != len(decision["inputs"]):
        return None
    return tuple(sorted(inputs)), primary[0]


def _replay(
    ctx: TicketContext, revisions: set[int]
) -> tuple[_Approvals, dict[int, tuple[set[int], bool]], set[int]]:
    effective: _Approvals = {}
    research_at_plan: dict[int, tuple[set[int], bool]] = {}
    declined_reuse: set[int] = set()
    for i, decision in enumerate(ctx.ticket["decisions"]):
        pointer = f"/decisions/{i}"
        gate = decision["gate"]
        revision = decision["planRevision"]
        if revision > ctx.active_revision:
            ctx.add(
                "ticket.json",
                f"{pointer}/planRevision",
                f"unknown plan revision {revision}",
            )
        else:
            revisions.add(revision)
        expected_path = _APPROVAL_INPUTS.get(gate)
        if expected_path is None:
            ctx.check_pins("ticket.json", pointer, decision, revision)
            continue
        pins = _approval_pins(
            ctx, pointer, decision, expected_path=expected_path
        )
        if pins is None:
            continue
        inputs, primary = pins
        key = (gate, revision, inputs)
        approved = decision["decision"] == "approved"
        if gate == "research-approval" and len(inputs) == 1:
            # A decision against the exact reused research applies to this
            # target revision even when the source decision stays approved.
            if approved:
                declined_reuse.discard(revision)
            else:
                declined_reuse.add(revision)
        if approved:
            if gate == "plan-approval":
                research_at_plan[i] = (
                    {
                        rev
                        for current_gate, rev, _ in effective
                        if current_gate == "research-approval"
                    },
                    revision in declined_reuse,
                )
            effective.setdefault(key, []).append((i, primary))
        else:
            effective.pop(key, None)

    return effective, research_at_plan, declined_reuse


def _reuse_revisions(
    ctx: TicketContext, pointer: str, entry: dict[str, Any]
) -> tuple[int, int] | None:
    if entry["ticketId"] != ctx.ticket_id:
        ctx.add(
            _REUSE,
            f"{pointer}/ticketId",
            f"expected ticket ID {ctx.ticket_id!r}",
        )
        return None
    if entry["path"] != _RESEARCH:
        ctx.add(
            _REUSE,
            f"{pointer}/path",
            f"research reuse requires path {_RESEARCH}",
        )
        return None
    source, target = entry["sourceRevision"], entry["targetRevision"]
    if (
        type(source) is not int
        or type(target) is not int
        or not 1 <= source < target <= ctx.active_revision
    ):
        ctx.add(
            _REUSE,
            pointer,
            "expected source revision before target without a future revision",
        )
        return None
    return source, target


def _reuse_entry(
    ctx: TicketContext,
    pointer: str,
    entry: object,
    *,
    approved_research: set[int],
) -> tuple[int, int] | None:
    if not isinstance(entry, dict) or entry.keys() != _REUSE_FIELDS:
        ctx.add(
            _REUSE,
            pointer,
            "expected ticket, path, revisions and both SHA-256 digests",
        )
        return None
    revisions = _reuse_revisions(ctx, pointer, entry)
    if revisions is None:
        return None
    source, target = revisions

    source_path = ctx.plan_file(source, _RESEARCH)
    target_path = ctx.plan_file(target, _RESEARCH)
    old = ctx.record(source_path, "research", required=True)
    new = ctx.record(target_path, "research", required=True)
    if old is None or new is None:
        ctx.add(
            _REUSE,
            pointer,
            "research reuse requires both retained research records",
        )
        return None

    matching_bytes = True
    for path, field in (
        (source_path, "sourceSha256"),
        (target_path, "targetSha256"),
    ):
        content = ctx.bytes_at(path)
        if content is None or sha256(content).hexdigest() != entry[field]:
            ctx.add(
                _REUSE, f"{pointer}/{field}", f"SHA-256 does not match {path}"
            )
            matching_bytes = False
    if (old["ticketId"], old["planRevision"]) != (ctx.ticket_id, source) or (
        new["ticketId"],
        new["planRevision"],
    ) != (ctx.ticket_id, target):
        ctx.add(
            _REUSE,
            pointer,
            "research records do not identify the cited ticket and revisions",
        )
        return None
    if {**old, "planRevision": target} != new:
        ctx.add(
            _REUSE, pointer, "research differs beyond top-level planRevision"
        )
        return None
    if source not in approved_research:
        ctx.add(
            _REUSE,
            f"{pointer}/sourceRevision",
            f"revision {source} lacks effective original research approval",
        )
    return (target, source) if matching_bytes else None


def _research_reuse(
    ctx: TicketContext, approved_research: set[int]
) -> dict[int, int]:
    data = ctx.bytes_at(_REUSE, required=False)
    if data is None:
        return {}
    try:
        record = strict_json(data)
    except JsonError as error:
        ctx.add(_REUSE, error.pointer, str(error))
        return {}
    if (
        not isinstance(record, dict)
        or record.keys() != {"schemaVersion", "entries"}
        or type(record["schemaVersion"]) is not int
        or record["schemaVersion"] != 1
        or not isinstance(record["entries"], list)
    ):
        ctx.add(_REUSE, "", "expected schemaVersion 1 and an entries array")
        return {}

    reused: dict[int, int] = {}
    seen: set[int] = set()
    for i, entry in enumerate(record["entries"]):
        pointer = f"/entries/{i}"
        valid = _reuse_entry(
            ctx, pointer, entry, approved_research=approved_research
        )
        if valid is None:
            continue
        target, origin = valid
        if target in seen:
            ctx.add(
                _REUSE,
                pointer,
                f"ambiguous research reuse for revision {target}",
            )
            reused.pop(target, None)
        else:
            reused[target] = origin
            seen.add(target)
    return reused


def check_planning(ctx: TicketContext) -> None:
    """Check active and retained planning provenance and issue identity."""
    revisions = _retained_revisions(ctx)
    approvals, research_at_plan, declined_reuse = _replay(ctx, revisions)
    approved_research = {
        revision
        for gate, revision, _ in approvals
        if gate == "research-approval"
    }
    reuse = _research_reuse(ctx, approved_research)
    issue = ctx.ticket.get("issue")
    if (
        issue is not None
        and issue["approvedPlanRevision"] <= ctx.active_revision
    ):
        revisions.add(issue["approvedPlanRevision"])
    for revision in sorted(revisions):
        ctx.plan(revision)
        if revision not in approved_research and (
            reuse.get(revision) not in approved_research
            or revision in declined_reuse
        ):
            ctx.add(
                ctx.plan_file(revision, _RESEARCH),
                "",
                f"plan revision {revision} lacks effective research approval",
            )
    _check_plan_approvals(ctx, approvals, research_at_plan, reuse=reuse)
    if issue is not None:
        _check_issue(ctx, issue)


def _check_plan_approvals(
    ctx: TicketContext,
    approvals: _Approvals,
    research_at_plan: dict[int, tuple[set[int], bool]],
    *,
    reuse: dict[int, int],
) -> None:
    for (gate, revision, _), decisions in approvals.items():
        if gate != "plan-approval":
            continue
        valid_pins = []
        for decision_index, approved_plan in decisions:
            available_research, reuse_declined = research_at_plan[
                decision_index
            ]
            if revision in available_research or (
                not reuse_declined and reuse.get(revision) in available_research
            ):
                valid_pins.append(approved_plan)
        if valid_pins:
            # A fresh approval can authorize the same inputs while the
            # earlier decision remains in the record.
            ctx.approved_plans.setdefault(revision, []).extend(valid_pins)
        else:
            for decision_index, _ in decisions:
                ctx.add(
                    "ticket.json",
                    f"/decisions/{decision_index}",
                    "effective research approval must precede plan approval",
                )


def _check_issue(ctx: TicketContext, issue: dict[str, Any]) -> None:
    expected = f"{issue['number']:03d}-{ctx.ticket['slug']}"
    if issue["directory"] != expected or ctx.directory.name != expected:
        ctx.add(
            "ticket.json",
            "/issue/directory",
            f"published directory basename must be {expected!r}",
        )
    if issue["draftId"] != ctx.ticket_id:
        ctx.add(
            "ticket.json",
            "/issue/draftId",
            f"expected original draft ID {ctx.ticket_id!r}",
        )
    revision = issue["approvedPlanRevision"]
    ctx.pin(
        "ticket.json",
        "/issue/approvedPlan",
        issue["approvedPlan"],
        revision=revision,
    )
    if revision not in ctx.approved_plans:
        ctx.add(
            "ticket.json",
            "/issue/approvedPlanRevision",
            f"publication revision {revision} lacks effective plan approval",
        )
    elif issue["approvedPlan"] not in ctx.approved_plans[revision]:
        ctx.add(
            "ticket.json",
            "/issue/approvedPlan",
            "issue must retain the original approved plan.md pin",
        )

"""Validate the relationships between v1 attempt records and their inputs."""

from dataclasses import dataclass
import re
from typing import Any

from workflow_kit_software_development.ticket_context import TicketContext
from workflow_kit_software_development.ticket_planning import PlanningIndex

_COUNCIL = {"council-a.json", "council-b.json", "council-c.json"}
_NUMBER = re.compile(r"[1-9][0-9]*")
_PROFILES = ("lightweight", "standard", "elevated", "critical")
_ROUTES = ("self", "independent", "council")
_PROFILE_ROUTES = ("self", "independent", "council", "council")


@dataclass(frozen=True)
class _Record:
    path: str
    data: dict[str, Any]

    @property
    def revision(self) -> int:
        return int(self.data["binding"]["planRevision"])

    @property
    def inputs(self) -> dict[str, Any]:
        inputs: dict[str, Any] = self.data["binding"]["inputs"]
        return inputs

    @property
    def source(self) -> str:
        return str(self.inputs["sourceCommit"])


def _load(
    ctx: TicketContext, folder: str, *, name: str, schema: str
) -> _Record | None:
    path = f"{folder}/{name}"
    data = ctx.record(path, schema)
    if data is None:
        return None
    binding = data["binding"]
    stage, _, number = folder.split("/")
    for field, expected in (
        ("ticketId", ctx.ticket_id),
        ("stage", stage),
        ("attempt", int(number)),
    ):
        if binding[field] != expected:
            ctx.add(
                path,
                f"/binding/{field}",
                f"expected {field} {expected}, found {binding[field]}",
            )
    record = _Record(path, data)
    plan = ctx.plan(record.revision)
    if plan is None:
        ctx.add(
            path,
            "/binding/planRevision",
            f"no verified planning inputs for revision {record.revision}",
        )
    _match_pin(
        ctx,
        record,
        "/binding/inputs/plan",
        reference=record.inputs["plan"],
        expected_path="plan.md",
        expected_bytes=plan.rendered if plan else None,
        revision=record.revision,
    )
    return record


def _match_pin(
    ctx: TicketContext,
    record: _Record,
    pointer: str,
    *,
    reference: dict[str, Any],
    expected_path: str,
    expected_bytes: bytes | None,
    revision: int | None = None,
) -> None:
    if reference["scope"] != "ticket" or reference["path"] != expected_path:
        ctx.add(
            record.path, pointer, f"expected ticket pin for {expected_path}"
        )
        return
    content = ctx.pin(record.path, pointer, reference, revision=revision)
    if content is not None and content != expected_bytes:
        ctx.add(
            record.path, pointer, f"pin differs from retained {expected_path}"
        )


def _pin_record(
    ctx: TicketContext,
    record: _Record,
    pointer: str,
    *,
    reference: dict[str, Any],
    target: _Record,
) -> None:
    _match_pin(
        ctx,
        record,
        pointer,
        reference=reference,
        expected_path=target.path,
        expected_bytes=ctx.bytes_at(target.path),
    )


def _same_source(ctx: TicketContext, record: _Record, anchor: _Record) -> None:
    if record.revision != anchor.revision:
        ctx.add(
            record.path,
            "/binding/planRevision",
            f"expected plan revision {anchor.revision} from {anchor.path}",
        )
    if record.source != anchor.source:
        ctx.add(
            record.path,
            "/binding/inputs/sourceCommit",
            f"expected source {anchor.source} from {anchor.path}",
        )


def _numbered(
    ctx: TicketContext, paths: list[str], *, suffix: str = ""
) -> list[str]:
    numbered = []
    for path in paths:
        name = path.rsplit("/", 1)[-1]
        number = name.removesuffix(suffix)
        if not name.endswith(suffix) or not _NUMBER.fullmatch(number):
            ctx.add(path, "", "expected a canonical positive attempt number")
            continue
        numbered.append((int(number), path))
    for expected, (number_value, path) in enumerate(sorted(numbered), 1):
        if number_value != expected:
            ctx.add(path, "", f"attempt numbering skips {expected}")
            break
    return [path for _, path in sorted(numbered)]


def _id_rows(
    ctx: TicketContext,
    record: _Record,
    field: str,
    *,
    key: str,
    allowed: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(record.data[field]):
        identifier: str = row[key]
        pointer = f"/{field}/{index}/{key}"
        if identifier in rows:
            ctx.add(record.path, pointer, f"duplicate {identifier}")
        if allowed is not None and identifier not in allowed:
            ctx.add(record.path, pointer, f"unplanned {identifier}")
        rows[identifier] = row
    return rows


def _coverage(
    ctx: TicketContext,
    record: _Record,
    field: str,
    *,
    expected: set[str],
    actual: set[str],
) -> None:
    for identifier in sorted(expected - actual):
        ctx.add(record.path, f"/{field}", f"missing coverage for {identifier}")


def _references(
    ctx: TicketContext,
    record: _Record,
    field: str,
    *,
    identifiers: list[str],
    allowed: set[str],
) -> None:
    for index, identifier in enumerate(identifiers):
        if identifier not in allowed:
            ctx.add(record.path, f"{field}/{index}", f"unexpected {identifier}")


def _criterion_outcomes(
    ctx: TicketContext,
    report: _Record,
    plan: PlanningIndex,
    *,
    require_all: bool = True,
) -> None:
    criteria = set(plan.criteria)
    rows = _id_rows(
        ctx, report, "criteria", key="criterionId", allowed=criteria
    )
    if require_all:
        _coverage(ctx, report, "criteria", expected=criteria, actual=set(rows))
    for index, finding in enumerate(report.data.get("findings", [])):
        _references(
            ctx,
            report,
            f"/findings/{index}/criteriaIds",
            identifiers=finding["criteriaIds"],
            allowed=criteria,
        )
    if "findings" in report.data:
        _id_rows(ctx, report, "findings", key="id")


@dataclass(frozen=True)
class _Implementation:
    summary: _Record
    checks: _Record | None
    self_review: _Record | None


def _check_self_review(
    ctx: TicketContext,
    self_review: _Record,
    summary: _Record,
    *,
    plan: PlanningIndex | None,
    checks: _Record | None,
) -> None:
    if self_review.data["reviewer"]["id"] != summary.data["implementer"]["id"]:
        ctx.add(
            self_review.path,
            "/reviewer/id",
            "self-review must identify the implementer",
        )
    if plan is not None:
        _criterion_outcomes(ctx, self_review, plan)
    results = (
        {row["checkId"] for row in checks.data["results"]} if checks else set()
    )
    for index, check_id in enumerate(self_review.data["checks"]):
        if check_id not in results:
            ctx.add(
                self_review.path,
                f"/checks/{index}",
                f"no check result for {check_id}",
            )


def _implementation(ctx: TicketContext, folder: str) -> _Implementation | None:
    summary = _load(
        ctx, folder, name="summary.json", schema="implementation-summary"
    )
    checks = _load(ctx, folder, name="checks.json", schema="checks")
    self_review = _load(
        ctx, folder, name="self-review.json", schema="self-review"
    )
    if summary is None:
        if checks or self_review:
            ctx.add(
                f"{folder}/summary.json", "", "implementation summary required"
            )
        return None
    ctx.require_plan_approval(
        summary.path,
        "/binding/planRevision",
        summary.revision,
    )
    for record in (checks, self_review):
        if record is None:
            continue
        _same_source(ctx, record, summary)
        if "implementation" in record.inputs:
            _pin_record(
                ctx,
                record,
                "/binding/inputs/implementation",
                reference=record.inputs["implementation"],
                target=summary,
            )
    plan = ctx.plan(summary.revision)
    if plan is not None:
        _references(
            ctx,
            summary,
            "/completedTaskIds",
            identifiers=summary.data["completedTaskIds"],
            allowed=set(plan.tasks),
        )
    if self_review is not None:
        _check_self_review(ctx, self_review, summary, plan=plan, checks=checks)
    if checks is not None:
        check_plan = ctx.plan(checks.revision)
        _id_rows(
            ctx,
            checks,
            "results",
            key="checkId",
            allowed=set(check_plan.checks) if check_plan else None,
        )
    return _Implementation(summary, checks, self_review)


@dataclass(frozen=True)
class _Review:
    folder: str
    records: dict[str, _Record]
    classifications: list[_Record]


def _load_review(ctx: TicketContext, folder: str) -> _Review:
    files = {
        "brief.json": "review-brief",
        "checks.json": "checks",
        "ci.json": "ci",
        "independent.json": "review-report",
        "publication.json": "publication",
        "synthesis.json": "synthesis",
    }
    files.update(dict.fromkeys(_COUNCIL, "review-report"))
    for name in ctx.children(folder):
        if name.startswith("specialist-") and name.endswith(".json"):
            files[name] = "review-report"
        if (
            name.startswith("council-")
            and name.endswith(".json")
            and name not in _COUNCIL
        ):
            ctx.add(f"{folder}/{name}", "", "unexpected council report path")
    records = {}
    for name, schema in sorted(files.items()):
        record = _load(ctx, folder, name=name, schema=schema)
        if record is not None:
            records[name] = record
    classification_dir = f"{folder}/classification"
    paths = [
        f"{classification_dir}/{name}"
        for name in ctx.children(classification_dir)
    ]
    classifications = []
    for path in _numbered(ctx, paths, suffix=".json"):
        name = path.removeprefix(f"{folder}/")
        record = _load(ctx, folder, name=name, schema="classification")
        if record is not None:
            classifications.append(record)
    return _Review(folder, records, classifications)


def _review_implementation(
    ctx: TicketContext,
    record: _Record,
    implementations: dict[str, _Implementation],
    *,
    anchor: _Record | None,
) -> _Implementation | None:
    ref = record.inputs.get("implementation")
    if ref is None and anchor is not None:
        ref = anchor.inputs.get("implementation")
    if ref is not None:
        implementation = implementations.get(ref["path"])
        if implementation is None or ref["scope"] != "ticket":
            ctx.add(
                record.path,
                "/binding/inputs/implementation",
                f"expected an implementation summary pin, got {ref['path']}",
            )
            return None
        _pin_record(
            ctx,
            record,
            "/binding/inputs/implementation",
            reference=ref,
            target=implementation.summary,
        )
    else:
        matches = [
            item
            for item in implementations.values()
            if (item.summary.revision, item.summary.source)
            == (record.revision, record.source)
        ]
        if len(matches) != 1:
            ctx.add(
                record.path,
                "/binding/inputs/implementation",
                "review record requires an unambiguous implementation summary",
            )
            return None
        implementation = matches[0]
    _same_source(ctx, record, implementation.summary)
    if implementation.self_review is None:
        ctx.add(
            record.path,
            "/binding/inputs/implementation",
            f"missing self-review for {implementation.summary.path}",
        )
    return implementation


def _report(
    ctx: TicketContext,
    report: _Record,
    *,
    role: str,
    implementation: _Implementation | None,
    plan: PlanningIndex,
) -> None:
    if report.data["role"] != role:
        ctx.add(report.path, "/role", f"expected {role} report")
    if implementation is not None:
        implementer = implementation.summary.data["implementer"]["id"]
        if report.data["reviewer"]["id"] == implementer:
            ctx.add(report.path, "/reviewer/id", "reviewer is the implementer")
    _criterion_outcomes(ctx, report, plan, require_all=role != "specialist")


def _report_pin(
    ctx: TicketContext,
    synthesis: _Record,
    pointer: str,
    *,
    reference: dict[str, Any],
    reports: dict[str, _Record],
) -> None:
    report = reports.get(reference["path"])
    if report is None or reference["scope"] != "ticket":
        ctx.add(
            synthesis.path, pointer, f"unexpected report {reference['path']}"
        )
    else:
        _pin_record(ctx, synthesis, pointer, reference=reference, target=report)


def _specialists(review: _Review, plan: PlanningIndex) -> set[str]:
    roles = set(plan.risk["requiredSpecialists"])
    brief = review.records.get("brief.json")
    if brief:
        roles.update(brief.data["requiredSpecialists"])
    return roles


def _synthesis(
    ctx: TicketContext,
    synthesis: _Record,
    *,
    review: _Review,
    plan: PlanningIndex,
    implementation: _Implementation | None,
) -> None:
    _criterion_outcomes(ctx, synthesis, plan)
    rows = _id_rows(
        ctx, synthesis, "checks", key="checkId", allowed=set(plan.checks)
    )
    _coverage(
        ctx, synthesis, "checks", expected=set(plan.checks), actual=set(rows)
    )
    expected_names = _COUNCIL | {
        f"specialist-{role}.json" for role in _specialists(review, plan)
    }
    expected = {f"{review.folder}/{name}" for name in expected_names}
    reports = {
        record.path: record
        for name, record in review.records.items()
        if name in expected_names
    }
    linked: dict[str, _Record] = {}
    for index, ref in enumerate(synthesis.data["reports"]):
        _report_pin(
            ctx, synthesis, f"/reports/{index}", reference=ref, reports=reports
        )
        if ref["path"] in linked:
            ctx.add(
                synthesis.path,
                f"/reports/{index}",
                f"duplicate report {ref['path']}",
            )
        if ref["scope"] == "ticket" and ref["path"] in reports:
            linked[ref["path"]] = reports[ref["path"]]
    _coverage(ctx, synthesis, "reports", expected=expected, actual=set(linked))
    for index, item in enumerate(synthesis.data["dissent"]):
        _report_pin(
            ctx,
            synthesis,
            f"/dissent/{index}/report",
            reference=item["report"],
            reports=linked,
        )
    for index, item in enumerate(synthesis.data["resolutions"]):
        for ref_index, ref in enumerate(item["reports"]):
            _report_pin(
                ctx,
                synthesis,
                f"/resolutions/{index}/reports/{ref_index}",
                reference=ref,
                reports=linked,
            )
    reviewer_ids = {record.data["reviewer"]["id"] for record in linked.values()}
    identifier = synthesis.data["synthesizer"]["id"]
    if identifier in reviewer_ids:
        ctx.add(synthesis.path, "/synthesizer/id", "synthesizer is a reviewer")
    if (
        implementation is not None
        and identifier == implementation.summary.data["implementer"]["id"]
    ):
        ctx.add(
            synthesis.path, "/synthesizer/id", "synthesizer is the implementer"
        )


def _classification(
    ctx: TicketContext,
    record: _Record,
    *,
    review: _Review,
    plan: PlanningIndex,
    implementation: _Implementation | None,
) -> None:
    data = record.data
    if data["headCommit"] != record.source:
        ctx.add(record.path, "/headCommit", "head differs from reviewed source")
    if data["approvedProfile"] != plan.risk["profile"]:
        ctx.add(
            record.path,
            "/approvedProfile",
            "profile differs from the approved plan",
        )
    for index, ref in enumerate(data["policy"]):
        if (
            ref["scope"] != "repository"
            or ref.get("commit") != data["baseCommit"]
        ):
            ctx.add(
                record.path,
                f"/policy/{index}",
                "policy must be pinned at baseCommit",
            )
    minimum_route = max(
        _ROUTES.index(plan.risk["reviewRoute"]),
        *(
            _ROUTES.index(_PROFILE_ROUTES[_PROFILES.index(data[field])])
            for field in ("approvedProfile", "assessedProfile")
        ),
    )
    if _ROUTES.index(data["route"]) < minimum_route:
        ctx.add(
            record.path, "/route", f"minimum route is {_ROUTES[minimum_route]}"
        )
    if data["outcome"] == "pending" and not data["gaps"]:
        ctx.add(record.path, "/gaps", "pending classification requires a gap")
    if (
        record.path.rsplit("/", 1)[-1] != "1.json"
        and not data.get("retryReason", "").strip()
    ):
        ctx.add(
            record.path,
            "/retryReason",
            "classification retry requires a reason",
        )

    _classification_evidence(
        ctx, record, review, plan=plan, implementation=implementation
    )


def _classification_evidence(
    ctx: TicketContext,
    record: _Record,
    review: _Review,
    *,
    plan: PlanningIndex,
    implementation: _Implementation | None,
) -> None:
    data = record.data
    evidence = {
        item.path: item
        for name, item in review.records.items()
        if name not in {"brief.json", "publication.json"}
    }
    if implementation is not None:
        for candidate in (implementation.self_review, implementation.checks):
            if candidate is not None:
                evidence[candidate.path] = candidate
    route_required = {
        "self": implementation.self_review.path
        if implementation and implementation.self_review
        else None,
        "independent": f"{review.folder}/independent.json",
        "council": f"{review.folder}/synthesis.json",
    }
    cited = set()
    for index, ref in enumerate(data["reviewEvidence"]):
        pointer = f"/reviewEvidence/{index}"
        item = evidence.get(ref["path"])
        if item is not None and ref["scope"] == "ticket":
            _pin_record(ctx, record, pointer, reference=ref, target=item)
            _same_source(ctx, record, item)
            cited.add(item.path)
        elif ref["scope"] == "ticket" and _is_attempt_path(ref["path"]):
            ctx.add(
                record.path,
                pointer,
                f"evidence is outside this review: {ref['path']}",
            )
    required = route_required[plan.risk["reviewRoute"]]
    classified = route_required[data["route"]]
    if required not in cited and classified not in cited:
        ctx.add(
            record.path,
            "/reviewEvidence",
            f"missing routed review evidence: {required}",
        )
    if data["outcome"] == "classified" and (
        classified is None or classified not in cited
    ):
        ctx.add(
            record.path,
            "/reviewEvidence",
            f"missing final review evidence: {classified}",
        )


def _is_attempt_path(path: str) -> bool:
    return path.startswith(("implement/attempt/", "review/attempt/"))


def _publication(ctx: TicketContext, record: _Record) -> None:
    if record.data["headCommit"] != record.source:
        ctx.add(record.path, "/headCommit", "head differs from reviewed source")
    artifact = record.data.get("artifact")
    if artifact is not None and (
        artifact["scope"] != "ticket" or artifact["path"] != "review.md"
    ):
        ctx.add(record.path, "/artifact", "expected a ticket pin for review.md")


def _review_binding(
    ctx: TicketContext,
    record: _Record,
    anchor: _Record,
    *,
    implementations: dict[str, _Implementation],
    selected: _Implementation | None,
    brief: _Record | None,
) -> None:
    if record is not anchor:
        _same_source(ctx, record, anchor)
        used = _review_implementation(
            ctx, record, implementations, anchor=anchor
        )
        if selected is not None and used is not None and used != selected:
            ctx.add(
                record.path,
                "/binding/inputs/implementation",
                f"expected the implementation summary used by {anchor.path}",
            )
    if "brief" in record.inputs:
        if brief is None or record is brief:
            ctx.add(
                record.path,
                "/binding/inputs/brief",
                "no frozen brief for this pin",
            )
        else:
            _pin_record(
                ctx,
                record,
                "/binding/inputs/brief",
                reference=record.inputs["brief"],
                target=brief,
            )


def _review(
    ctx: TicketContext,
    review: _Review,
    implementations: dict[str, _Implementation],
) -> _Implementation | None:
    brief = review.records.get("brief.json")
    records = [*review.records.values(), *review.classifications]
    anchor = (
        brief
        or review.records.get("independent.json")
        or next(iter(records), None)
    )
    if anchor is None:
        return None
    selected = _review_implementation(ctx, anchor, implementations, anchor=None)
    reviewers: set[str] = set()
    providers: set[str] = set()
    for record in records:
        name = record.path.removeprefix(f"{review.folder}/")
        _review_binding(
            ctx,
            record,
            anchor,
            implementations=implementations,
            selected=selected,
            brief=brief,
        )
        plan = ctx.plan(record.revision)
        if plan is None:
            continue
        routes = {plan.risk["reviewRoute"]} | {
            item.data["route"]
            for item in review.classifications
            if (item.revision, item.source) == (record.revision, record.source)
        }
        if name in {"ci.json", "checks.json"}:
            _id_rows(
                ctx, record, "results", key="checkId", allowed=set(plan.checks)
            )
        elif name == "publication.json":
            _publication(ctx, record)
        elif name == "independent.json":
            if "independent" not in routes:
                ctx.add(
                    record.path,
                    "/role",
                    f"approved plan routes review to {plan.risk['reviewRoute']}",
                )
            _report(
                ctx,
                record,
                role="independent",
                implementation=selected,
                plan=plan,
            )
        elif name.startswith("classification/"):
            _classification(
                ctx, record, review=review, plan=plan, implementation=selected
            )
        else:
            if "council" not in routes:
                ctx.add(
                    record.path, "", "no council route declared for this review"
                )
            _council_record(
                ctx,
                record,
                name=name,
                review=review,
                implementation=selected,
                plan=plan,
                reviewers=reviewers,
                providers=providers,
            )
    return selected


def _council_record(
    ctx: TicketContext,
    record: _Record,
    *,
    name: str,
    review: _Review,
    implementation: _Implementation | None,
    plan: PlanningIndex,
    reviewers: set[str],
    providers: set[str],
) -> None:
    if name == "brief.json":
        for field, required in (
            ("criteriaIds", set(plan.criteria)),
            ("requiredCheckIds", set(plan.checks)),
        ):
            _references(
                ctx,
                record,
                f"/{field}",
                identifiers=record.data[field],
                allowed=required,
            )
            _coverage(
                ctx,
                record,
                field,
                expected=required,
                actual=set(record.data[field]),
            )
        _coverage(
            ctx,
            record,
            "requiredSpecialists",
            expected=set(plan.risk["requiredSpecialists"]),
            actual=set(record.data["requiredSpecialists"]),
        )
        return
    if name == "synthesis.json":
        _synthesis(
            ctx, record, review=review, plan=plan, implementation=implementation
        )
        return
    role = "council" if name in _COUNCIL else "specialist"
    _report(ctx, record, role=role, implementation=implementation, plan=plan)
    if role == "specialist":
        specialty = name.removeprefix("specialist-").removesuffix(".json")
        if record.data.get("specialty") != specialty:
            ctx.add(
                record.path, "/specialty", f"expected specialty {specialty}"
            )
        if specialty not in _specialists(review, plan):
            ctx.add(
                record.path, "/specialty", f"unplanned specialist {specialty}"
            )
    reviewer = record.data["reviewer"]
    if reviewer["id"] in reviewers:
        ctx.add(
            record.path, "/reviewer/id", f"repeated reviewer {reviewer['id']}"
        )
    reviewers.add(reviewer["id"])
    if providers and reviewer["provider"] not in providers:
        ctx.add(
            record.path,
            "/reviewer/provider",
            "review providers differ in council attempt",
        )
    providers.add(reviewer["provider"])


def _classifier_identities(
    ctx: TicketContext,
    implementations: dict[str, _Implementation],
    reviews: list[_Review],
) -> None:
    workers = {
        item.summary.data["implementer"]["id"]
        for item in implementations.values()
    }
    workers.update(
        record.data[role]["id"]
        for review in reviews
        for record in review.records.values()
        for role in ("reviewer", "synthesizer")
        if role in record.data
    )
    classifiers: set[str] = set()
    for review in reviews:
        for record in review.classifications:
            identifier: str = record.data["classifier"]["id"]
            if identifier in workers or identifier in classifiers:
                ctx.add(
                    record.path,
                    "/classifier/id",
                    f"classifier {identifier} must be fresh",
                )
            classifiers.add(identifier)


def _merge_report(
    ctx: TicketContext,
    pointer: str,
    report: _Record,
    *,
    blockers_resolved: bool = False,
) -> None:
    data = report.data
    path = report.path
    verdict = data.get("verdict")
    if verdict is not None and verdict != "approved":
        ctx.add(
            "ticket.json", pointer, f"merge approval cites {verdict} in {path}"
        )
    recommendation = data.get("recommendation")
    if recommendation is not None and recommendation != "merge":
        ctx.add(
            "ticket.json",
            pointer,
            f"merge approval cites {recommendation} recommendation in {path}",
        )
    for criterion in data["criteria"]:
        outcome = criterion["outcome"]
        if outcome != "pass":
            identifier = criterion["criterionId"]
            ctx.add(
                "ticket.json",
                pointer,
                f"merge approval cites {outcome} for {identifier} in {path}",
            )
    for finding in data.get("findings", []):
        if finding["severity"] == "blocking" and not blockers_resolved:
            identifier = finding["id"]
            ctx.add(
                "ticket.json",
                pointer,
                f"merge approval cites unresolved blocking finding "
                f"{identifier} in {path}",
            )


def _merge_resolutions(
    ctx: TicketContext, pointer: str, synthesis: _Record | None
) -> set[str]:
    if synthesis is None:
        ctx.add("ticket.json", pointer, "merge approval requires synthesis")
        return set()
    _merge_report(ctx, pointer, synthesis)
    resolutions = synthesis.data["resolutions"]
    if any(resolution["disposition"] == "open" for resolution in resolutions):
        ctx.add(
            "ticket.json",
            pointer,
            "merge approval cites unresolved synthesis",
        )
    # v1 dispositions reference pinned reports. For approvals, a report
    # with blocking findings needs an explicit resolution with evidence.
    return {
        ref["path"]
        for resolution in resolutions
        if resolution["disposition"] == "resolved" and resolution["evidence"]
        for ref in resolution["reports"]
        if ref["scope"] == "ticket"
    }


def _merge_reviews(
    ctx: TicketContext,
    pointer: str,
    *,
    folder: str,
    route: str,
    candidates: dict[str, _Record],
    linked: dict[str, _Record],
    plan: PlanningIndex,
    implementation: _Implementation | None,
) -> None:
    self_review = implementation.self_review if implementation else None
    if self_review is None:
        ctx.add("ticket.json", pointer, "merge approval requires self-review")
    else:
        _merge_report(ctx, pointer, self_review)

    if route == "independent":
        independent = linked.get(f"{folder}/independent.json")
        if independent is None:
            ctx.add(
                "ticket.json",
                pointer,
                "merge approval requires independent review",
            )
        else:
            _merge_report(ctx, pointer, independent)
    if route != "council":
        return

    synthesis = linked.get(f"{folder}/synthesis.json")
    resolved = _merge_resolutions(ctx, pointer, synthesis)
    brief = candidates.get(f"{folder}/brief.json")
    roles = set(plan.risk["requiredSpecialists"])
    if brief is not None:
        roles.update(brief.data["requiredSpecialists"])
    required = _COUNCIL | {f"specialist-{role}.json" for role in roles}
    for name in sorted(required):
        report = candidates.get(f"{folder}/{name}")
        if report is None:
            ctx.add("ticket.json", pointer, f"merge approval requires {name}")
        else:
            _merge_report(
                ctx, pointer, report, blockers_resolved=report.path in resolved
            )


def _merge_coverage(
    ctx: TicketContext,
    pointer: str,
    *,
    classification: _Record,
    candidates: dict[str, _Record],
    refs: list[dict[str, Any]],
    plan: PlanningIndex,
    implementation: _Implementation | None,
) -> None:
    folder = classification.path.split("/classification/")[0]
    linked = {
        ref["path"]: candidates[ref["path"]]
        for ref in [*refs, *classification.data["reviewEvidence"]]
        if ref["scope"] == "ticket" and ref["path"] in candidates
    }
    _merge_reviews(
        ctx,
        pointer,
        folder=folder,
        route=classification.data["route"],
        candidates=candidates,
        linked=linked,
        plan=plan,
        implementation=implementation,
    )

    # Review results can update an implementation result or a frozen
    # synthesis. The contract supplies no ordering between review checks
    # and CI, so a pass cannot mask a conflicting outcome in either record.
    check_groups = (
        (implementation.checks if implementation is not None else None,),
        (linked.get(f"{folder}/synthesis.json"),),
        (linked.get(f"{folder}/checks.json"), linked.get(f"{folder}/ci.json")),
    )
    current: dict[str, list[tuple[str, str]]] = {}
    for group in check_groups:
        outcomes: dict[str, list[tuple[str, str]]] = {}
        for record in group:
            if record is None:
                continue
            field = (
                "checks"
                if record.path.endswith("/synthesis.json")
                else "results"
            )
            for result in record.data[field]:
                outcomes.setdefault(result["checkId"], []).append(
                    (result["outcome"], record.path)
                )
        current.update(outcomes)
    for identifier in sorted(plan.checks):
        results = current.get(identifier, [])
        if not results:
            ctx.add(
                "ticket.json",
                pointer,
                f"merge approval lacks a passing result for {identifier}",
            )
        for outcome, path in results:
            if outcome != "pass":
                ctx.add(
                    "ticket.json",
                    pointer,
                    f"merge approval cites {outcome} for {identifier} in {path}",
                )


def _action_decisions(
    ctx: TicketContext,
    records: dict[str, _Record],
    reviewed: dict[str, _Implementation | None],
) -> None:
    for index, decision in enumerate(ctx.ticket["decisions"]):
        gate = decision["gate"]
        if gate not in {"pre-action-approval", "merge-approval"}:
            continue
        pointer = f"/decisions/{index}"
        plan = ctx.plan(decision["planRevision"])
        if plan is None:
            ctx.add(
                "ticket.json",
                f"{pointer}/planRevision",
                "decision has no verified plan",
            )
            continue
        if gate not in plan.risk["humanGates"]:
            ctx.add(
                "ticket.json",
                f"{pointer}/gate",
                f"plan does not declare {gate}",
            )
        _check_action_decision(
            ctx,
            pointer,
            decision,
            plan=plan,
            records=records,
            reviewed=reviewed,
        )


def _check_action_decision(
    ctx: TicketContext,
    pointer: str,
    decision: dict[str, Any],
    *,
    plan: PlanningIndex,
    records: dict[str, _Record],
    reviewed: dict[str, _Implementation | None],
) -> None:
    classifications: list[_Record] = []
    folders: set[str] = set()
    for ref_index, ref in enumerate(decision["inputs"]):
        _decision_input(
            ctx,
            decision,
            f"{pointer}/inputs/{ref_index}",
            ref=ref,
            records=records,
            classifications=classifications,
            folders=folders,
        )
    if decision["gate"] != "merge-approval":
        return
    _check_merge_decision(
        ctx,
        pointer,
        decision,
        plan=plan,
        records=records,
        reviewed=reviewed,
        classifications=classifications,
        folders=folders,
    )


def _check_merge_decision(
    ctx: TicketContext,
    pointer: str,
    decision: dict[str, Any],
    *,
    plan: PlanningIndex,
    records: dict[str, _Record],
    reviewed: dict[str, _Implementation | None],
    classifications: list[_Record],
    folders: set[str],
) -> None:
    if len(classifications) != 1:
        ctx.add(
            "ticket.json",
            f"{pointer}/inputs",
            "merge decision requires one classification",
        )
        return
    if len(folders) != 1:
        ctx.add(
            "ticket.json",
            f"{pointer}/inputs",
            "merge decision mixes review attempts",
        )
    classification = classifications[0]
    folder = classification.path.split("/classification/")[0]
    implementation = reviewed[folder]
    if implementation is not None:
        allowed = {
            record.path
            for record in (
                implementation.summary,
                implementation.checks,
                implementation.self_review,
            )
            if record is not None
        }
        for ref_index, ref in enumerate(decision["inputs"]):
            if (
                ref["scope"] == "ticket"
                and ref["path"].startswith("implement/attempt/")
                and ref["path"] not in allowed
            ):
                ctx.add(
                    "ticket.json",
                    f"{pointer}/inputs/{ref_index}",
                    "merge decision cites another implementation attempt",
                )
    if decision["decision"] == "approved":
        if classification.data["outcome"] != "classified":
            ctx.add(
                "ticket.json",
                f"{pointer}/inputs",
                "merge approval cites pending classification",
            )
        _merge_coverage(
            ctx,
            f"{pointer}/inputs",
            classification=classification,
            candidates=records,
            refs=decision["inputs"],
            plan=plan,
            implementation=implementation,
        )


def _decision_input(
    ctx: TicketContext,
    decision: dict[str, Any],
    pointer: str,
    *,
    ref: dict[str, Any],
    records: dict[str, _Record],
    classifications: list[_Record],
    folders: set[str],
) -> None:
    path = ref["path"]
    if ref["scope"] != "ticket" or not _is_attempt_path(path):
        return
    target = records.get(path)
    if target is None:
        ctx.add("ticket.json", pointer, f"no verified attempt input at {path}")
        return
    content = ctx.pin(
        "ticket.json", pointer, ref, revision=decision["planRevision"]
    )
    if content is not None and content != ctx.bytes_at(target.path):
        ctx.add("ticket.json", pointer, f"pin differs from retained {path}")
    if (
        target.revision != decision["planRevision"]
        or target.source != decision["sourceCommit"]
    ):
        ctx.add(
            "ticket.json",
            pointer,
            f"decision revision or source differs from {path}",
        )
    if "/classification/" in path:
        classifications.append(target)
    if path.startswith("review/attempt/"):
        folders.add("/".join(path.split("/")[:3]))
        if decision["gate"] == "pre-action-approval":
            ctx.add(
                "ticket.json",
                pointer,
                "pre-action decision cites later review evidence",
            )


def validate_attempts(ctx: TicketContext) -> None:
    """Check implementation, review, and recorded action-decision inputs."""
    implementations: dict[str, _Implementation] = {}
    for folder in _numbered(ctx, ctx.attempt_paths("implement")):
        item = _implementation(ctx, folder)
        if item is not None:
            implementations[item.summary.path] = item
    reviews = [
        _load_review(ctx, folder)
        for folder in _numbered(ctx, ctx.attempt_paths("review"))
    ]
    records = {
        record.path: record
        for item in implementations.values()
        for record in (item.summary, item.checks, item.self_review)
        if record is not None
    }
    reviewed = {}
    for review in reviews:
        reviewed[review.folder] = _review(ctx, review, implementations)
        records.update(
            (item.path, item)
            for item in [*review.records.values(), *review.classifications]
        )
    _classifier_identities(ctx, implementations, reviews)
    _action_decisions(ctx, records, reviewed)

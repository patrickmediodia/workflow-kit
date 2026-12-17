"""Planning identity and coverage for a single structured ticket revision."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from workflow_kit_software_development.ticket_context import TicketContext


@dataclass(frozen=True)
class PlanningIndex:
    """Validated planning records and their ID indexes."""

    criteria: dict[str, dict[str, Any]]
    tasks: dict[str, dict[str, Any]]
    checks: dict[str, dict[str, Any]]
    risk: dict[str, Any]
    research: dict[str, Any]
    rendered: bytes | None


_PLANNING_FILES = (
    "problem-statement",
    "research",
    "user-stories",
    "acceptance-criteria",
    "risk-assessment",
    "technical-plan",
)


def index_plan(ctx: TicketContext, revision: int) -> PlanningIndex | None:
    """Check planning records and coverage in this revision alone."""
    records: dict[str, dict[str, Any]] = {}
    paths: dict[str, str] = {}
    for name in _PLANNING_FILES:
        path = ctx.plan_file(revision, f"plan/{name}.json")
        paths[name] = path
        record = ctx.record(path, name, required=True)
        if record is None:
            continue
        if record["ticketId"] != ctx.ticket_id:
            ctx.add(path, "/ticketId", f"expected ticket ID {ctx.ticket_id!r}")
        if record["planRevision"] != revision:
            ctx.add(path, "/planRevision", f"expected plan revision {revision}")
        records[name] = record

    rendered = ctx.bytes_at(
        ctx.plan_file(revision, "plan.md"),
        required=ctx.require_rendered,
    )
    if len(records) != len(_PLANNING_FILES):
        return None

    stories = _index(
        ctx, records["user-stories"], "stories", path=paths["user-stories"]
    )
    criteria = _index(
        ctx,
        records["acceptance-criteria"],
        "criteria",
        path=paths["acceptance-criteria"],
    )
    tasks = _index(
        ctx, records["technical-plan"], "tasks", path=paths["technical-plan"]
    )
    checks = _index(
        ctx,
        records["technical-plan"],
        "plannedChecks",
        path=paths["technical-plan"],
    )

    _check_story_coverage(ctx, records, paths, stories=stories)
    _check_technical_coverage(
        ctx, records, paths, criteria=criteria, checks=checks
    )

    return PlanningIndex(
        criteria=criteria,
        tasks=tasks,
        checks=checks,
        risk=records["risk-assessment"],
        research=records["research"],
        rendered=rendered,
    )


def _index(
    ctx: TicketContext, record: dict[str, Any], field: str, *, path: str
) -> dict[str, dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    for i, item in enumerate(record[field]):
        identifier = item["id"]
        if identifier in items:
            ctx.add(
                path,
                f"/{field}/{i}/id",
                f"duplicate ID {identifier}",
            )
        items.setdefault(identifier, item)
    return items


def _links(
    ctx: TicketContext,
    pointer: str,
    item: dict[str, Any],
    *,
    field: str,
    targets: dict[str, dict[str, Any]],
    path: str,
) -> set[str]:
    valid = set()
    for i, target in enumerate(item[field]):
        if target not in targets:
            ctx.add(
                path,
                f"{pointer}/{field}/{i}",
                f"{item['id']} has unknown ID {target} in this plan revision",
            )
        else:
            valid.add(target)
    return valid


def _check_story_coverage(
    ctx: TicketContext,
    records: dict[str, dict[str, Any]],
    paths: dict[str, str],
    *,
    stories: dict[str, dict[str, Any]],
) -> None:
    story_coverage: set[str] = set()
    criteria_path = paths["acceptance-criteria"]
    for i, criterion in enumerate(records["acceptance-criteria"]["criteria"]):
        story_coverage.update(
            _links(
                ctx,
                f"/criteria/{i}",
                criterion,
                field="storyIds",
                targets=stories,
                path=criteria_path,
            )
        )
    for i, item in enumerate(records["user-stories"]["stories"]):
        story = item["id"]
        if story not in story_coverage:
            ctx.add(
                paths["user-stories"],
                f"/stories/{i}",
                f"{story} has no criterion",
            )


def _check_technical_coverage(
    ctx: TicketContext,
    records: dict[str, dict[str, Any]],
    paths: dict[str, str],
    *,
    criteria: dict[str, dict[str, Any]],
    checks: dict[str, dict[str, Any]],
) -> None:
    criteria_path = paths["acceptance-criteria"]
    technical_path = paths["technical-plan"]
    check_coverage = {
        check["id"]: _links(
            ctx,
            f"/plannedChecks/{i}",
            check,
            field="criteriaIds",
            targets=criteria,
            path=technical_path,
        )
        for i, check in enumerate(records["technical-plan"]["plannedChecks"])
    }
    checked = set().union(*check_coverage.values())
    tasked: set[str] = set()
    for i, task in enumerate(records["technical-plan"]["tasks"]):
        pointer = f"/tasks/{i}"
        target_criteria = _links(
            ctx,
            pointer,
            task,
            field="criteriaIds",
            targets=criteria,
            path=technical_path,
        )
        target_checks = _links(
            ctx,
            pointer,
            task,
            field="checkIds",
            targets=checks,
            path=technical_path,
        )
        tasked.update(target_criteria)
        covered = set().union(
            *(check_coverage[check] for check in target_checks)
        )
        for missing in sorted(target_criteria - covered):
            ctx.add(
                technical_path,
                f"{pointer}/checkIds",
                f"{task['id']} linked checks do not cover {missing}",
            )
    for i, item in enumerate(records["acceptance-criteria"]["criteria"]):
        criterion_id = item["id"]
        if criterion_id not in tasked:
            ctx.add(
                criteria_path, f"/criteria/{i}", f"{criterion_id} has no task"
            )
        if criterion_id not in checked:
            ctx.add(
                criteria_path,
                f"/criteria/{i}",
                f"{criterion_id} has no planned check",
            )

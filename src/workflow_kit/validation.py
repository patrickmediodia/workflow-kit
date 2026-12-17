"""Read and validate workflow definitions and ticket completion state."""

from dataclasses import dataclass
import enum
import graphlib
import json
from pathlib import Path
from typing import Never

from ruamel.yaml import YAML
from ruamel.yaml import tokens
from ruamel.yaml.constructor import DuplicateKeyError
from ruamel.yaml.error import MarkedYAMLError
from ruamel.yaml.error import YAMLError


class ValidationError(ValueError):
    """A workflow or ticket could not be read or validated."""


class Actor(enum.StrEnum):
    """Declared responsibility for display in workflow diagrams."""

    HUMAN = "human"
    AGENT = "agent"
    ORCHESTRATOR = "orchestrator"


@dataclass(frozen=True)
class Step:
    """An explicitly declared step and its direct prerequisites."""

    id: str
    stage: str
    requires: tuple[str, ...]
    actor: Actor | None = None


@dataclass(frozen=True)
class Workflow:
    """A validated acyclic workflow in declaration order."""

    name: str
    version: int
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Ticket:
    """The execution state needed to evaluate a ticket."""

    id: str
    completed_steps: frozenset[str]


def _identifier(value: object, field: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or not value.isprintable()
    ):
        raise ValueError(f"{field} must be a nonempty printable string")
    return value


def _identifiers(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise TypeError(f"{field} must be a list")
    names = tuple(_identifier(item, field) for item in value)
    if len(names) != len(set(names)):
        raise ValueError(f"duplicate entries in {field}")
    return names


def _mapping(
    value: object, field: str, allowed: tuple[str, ...] | None = None
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"{field} must be a mapping")
    for key in value:
        _identifier(key, f"{field} key")
        if allowed is not None and key not in allowed:
            raise ValueError(f"unsupported field {key!r} in {field}")
    return value


def _version(value: object, field: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


# TODO(#34): refactor existing validation control flow.
def _steps(stages: object) -> tuple[Step, ...]:  # noqa: C901
    steps: dict[str, Step] = {}
    # TODO(#34): refactor existing nested validation.
    for stage, body in _mapping(stages, "stages").items():  # noqa: PLR1702
        config = _mapping(body, stage, ("steps",))
        items = _mapping(config.get("steps"), f"{stage}.steps")
        if not items:
            raise ValueError(f"{stage}.steps cannot be empty")
        for name, item in items.items():
            if name in steps:
                raise ValueError(f"duplicate step ID {name!r}")
            fields = _mapping(item, name, ("requires", "actor"))
            requires = _identifiers(
                fields.get("requires", []), f"{name}.requires"
            )
            actor = None
            if "actor" in fields:
                try:
                    actor = Actor(_identifier(fields["actor"], f"{name}.actor"))
                except ValueError as exc:
                    raise ValueError(
                        f"{name}.actor must be human, agent or orchestrator"
                    ) from exc
            steps[name] = Step(name, stage, requires, actor)
    if not steps:
        raise ValueError("stages cannot be empty")
    for step in steps.values():
        for required in step.requires:
            if required not in steps:
                raise ValueError(
                    f"{step.id}: unknown prerequisite {required!r}"
                )
    graph = {name: step.requires for name, step in steps.items()}
    try:
        graphlib.TopologicalSorter(graph).prepare()
    except graphlib.CycleError as exc:
        raise ValueError(
            f"dependency cycle: {' -> '.join(exc.args[1])}"
        ) from exc
    return tuple(steps.values())


def _read_yaml(text: str) -> object:
    # Keep definitions literal. Aliases and merge keys can expand during
    # construction or silently shadow duplicate fields.
    yaml = YAML(typ="safe", pure=True)
    yaml.max_depth = 16
    for token in yaml.scan(text):
        if isinstance(
            token, (tokens.AnchorToken, tokens.AliasToken, tokens.TagToken)
        ):
            raise TypeError("YAML anchors, aliases and tags are unsupported")
        if isinstance(token, tokens.DirectiveToken) and token.value != (1, 2):
            raise ValueError("only YAML 1.2 is supported")
        if (
            isinstance(token, tokens.ScalarToken)
            and token.plain
            and token.value == "<<"
        ):
            raise ValueError("YAML merge keys are unsupported")
    return yaml.load(text)


def load_workflow(path: Path) -> Workflow:
    """Load a workflow, raising ValidationError for invalid files or graphs."""
    try:
        data = _read_yaml(path.read_text(encoding="utf-8"))
        root = _mapping(data, "workflow", ("name", "version", "stages"))
        return Workflow(
            _identifier(root.get("name"), "name"),
            _version(root.get("version"), "version"),
            _steps(root.get("stages")),
        )
    except MarkedYAMLError as exc:
        # Parser diagnostics can include decoded secrets or terminal escapes.
        reason = (
            "duplicate key"
            if isinstance(exc, DuplicateKeyError)
            else "invalid YAML"
        )
        mark = exc.problem_mark
        if mark:
            reason += f" at line {mark.line + 1}, column {mark.column + 1}"
        raise ValidationError(f"{path}: invalid workflow: {reason}") from exc
    except (
        OSError,
        ValueError,
        YAMLError,
        LookupError,
        TypeError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ValidationError(f"{path}: invalid workflow: {exc}") from exc


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(token: str) -> Never:
    raise ValueError(f"invalid JSON number {token!r}")


def load_ticket(path: Path, workflow: Workflow) -> Ticket:
    """Load ticket state, raising ValidationError for inconsistent completions."""
    # TODO(#34): refactor existing nested validation.
    try:  # noqa: PLR1702
        data = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_constant,
        )
        root = _mapping(data, "ticket")
        ticket_id = _identifier(root.get("id"), "id")
        if "completedSteps" not in root:
            raise ValueError(
                "missing completedSteps; explicit ticket state is required"
            )
        if root.get("workflow") != workflow.name:
            raise ValueError(f"workflow must match {workflow.name!r}")
        version = _version(root.get("workflowVersion"), "workflowVersion")
        if version != workflow.version:
            raise ValueError(f"workflowVersion must match {workflow.version}")
        names = _identifiers(root["completedSteps"], "completedSteps")
        steps = {step.id: step for step in workflow.steps}
        completed = frozenset(names)
        for name in names:
            if name not in steps:
                raise ValueError(f"unknown completed step {name!r}")
            for required in steps[name].requires:
                if required not in completed:
                    raise ValueError(
                        f"completed step {name!r} requires {required!r}"
                    )
        return Ticket(ticket_id, completed)
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        raise ValidationError(f"{path}: invalid ticket: {exc}") from exc

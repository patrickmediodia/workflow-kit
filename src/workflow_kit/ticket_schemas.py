"""Strict ticket JSON and the bundled v1 schema registry."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from decimal import DecimalException
from functools import cache
from importlib.resources import files
import json
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry
from referencing import Resource
from referencing import exceptions

_MAX_JSON_INTEGER_DIGITS = 4300


@dataclass(frozen=True, order=True)
class Diagnostic:
    """A validation failure at a ticket-relative JSON Pointer."""

    path: str
    pointer: str
    message: str

    def __str__(self) -> str:
        """Display the location and reason on one line."""
        return f"{self.path}#{self.pointer}: {self.message}"


def child_pointer(pointer: str, key: object) -> str:
    """Append a key or index using JSON Pointer escaping."""
    return f"{pointer}/{str(key).replace('~', '~0').replace('/', '~1')}"


class JsonError(ValueError):
    """An input decoding failure with its location, when available."""

    def __init__(self, message: str, pointer: str = "") -> None:
        """Record the failure and its location."""
        super().__init__(message)
        self.pointer = pointer


@dataclass(frozen=True)
class _Pairs:
    fields: list[tuple[str, object]]


# TODO(#34): refactor existing validation control flow.
def strict_json(data: bytes) -> object:  # noqa: C901
    """Decode UTF-8 JSON, rejecting duplicate names and nonfinite numbers."""

    def normalize(value: object, pointer: str) -> object:
        if isinstance(value, _Pairs):
            result: dict[str, object] = {}
            for key, item in value.fields:
                location = child_pointer(pointer, key)
                if key in result:
                    raise JsonError(f"duplicate JSON key {key!r}", location)
                result[key] = normalize(item, location)
            return result
        if isinstance(value, list):
            return [
                normalize(item, child_pointer(pointer, i))
                for i, item in enumerate(value)
            ]
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise JsonError("nonfinite JSON number", pointer)
            if value == value.to_integral_value():
                if value.adjusted() >= _MAX_JSON_INTEGER_DIGITS:
                    raise JsonError(
                        "JSON number exceeds supported precision", pointer
                    )
                return int(value)
        return value

    try:
        decoded = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_Pairs,
            parse_float=Decimal,
            parse_constant=Decimal,
        )
        return normalize(decoded, "")
    except JsonError:
        raise
    except UnicodeDecodeError as error:
        raise JsonError(f"invalid UTF-8 at byte {error.start}") from error
    except (DecimalException, ValueError, RecursionError) as error:
        raise JsonError(f"invalid JSON: {error}") from error


@cache
def _validators() -> dict[str, Draft202012Validator]:
    resources: dict[str, dict[str, Any]] = {}
    for file in files("workflow_kit").joinpath("schemas", "v1").iterdir():
        if file.name.endswith(".schema.json"):
            resources[file.name.removesuffix(".schema.json")] = json.loads(
                file.read_text(encoding="utf-8")
            )
    registry: Registry[bool | Mapping[str, Any]] = Registry()
    registry = registry.with_resources(
        (schema["$id"], Resource.from_contents(schema))
        for schema in resources.values()
    )

    return {
        name: Draft202012Validator(
            schema,
            registry=registry,
            format_checker=Draft202012Validator.FORMAT_CHECKER,
        )
        for name, schema in resources.items()
    }


def schema_diagnostics(
    name: str, path: str, record: object
) -> tuple[Diagnostic, ...]:
    """Check an instance using only the registered package resources."""
    try:
        errors = []
        for error in _validators()[name].iter_errors(record):
            pointer = ""
            for key in error.absolute_path:
                pointer = child_pointer(pointer, key)
            errors.append(
                Diagnostic(path, pointer, f"{error.validator}: {error.message}")
            )
        return tuple(sorted(errors))
    except exceptions.Unresolvable as error:
        return (Diagnostic(path, "", f"unresolved schema reference: {error}"),)
    except RecursionError:
        return (Diagnostic(path, "", "JSON nesting exceeds schema limits"),)

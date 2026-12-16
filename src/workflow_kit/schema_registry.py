"""Strict JSON decoding and offline Draft 2020-12 schema registries."""

from collections import Counter
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from decimal import DecimalException
from importlib.resources.abc import Traversable
import json
from types import MappingProxyType
from urllib.parse import unquote
from urllib.parse import urldefrag
from urllib.parse import urljoin
from urllib.parse import urlsplit
from zipfile import BadZipFile

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing import exceptions as reference_errors
from referencing.jsonschema import DRAFT202012
from referencing.jsonschema import Schema


@dataclass(frozen=True, order=True)
class Diagnostic:
    """A validation failure at a relative path and JSON Pointer."""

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


def strict_json(data: bytes) -> object:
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
                if value.adjusted() >= 4300:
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


_DIALECT = "https://json-schema.org/draft/2020-12/schema"
_SCHEMA_VALUES = frozenset(
    {
        "additionalProperties",
        "contains",
        "contentSchema",
        "else",
        "if",
        "items",
        "not",
        "propertyNames",
        "then",
        "unevaluatedItems",
        "unevaluatedProperties",
    }
)
_SCHEMA_ARRAYS = frozenset({"allOf", "anyOf", "oneOf", "prefixItems"})
_SCHEMA_MAPS = frozenset(
    {
        "$defs",
        "definitions",
        "dependentSchemas",
        "patternProperties",
        "properties",
    }
)


def _pointer(keys: Iterable[object]) -> str:
    pointer = ""
    for key in keys:
        pointer = child_pointer(pointer, key)
    return pointer


def _inventory(
    directory: Traversable,
    expected: Mapping[str, tuple[str, str]],
    diagnostics: set[Diagnostic],
) -> dict[str, dict[str, object]]:
    """Read and check schema files by their installed basenames."""
    filenames = Counter(filename for filename, _ in expected.values())
    entries: dict[str, Traversable] = {}
    duplicates = {
        filename for filename, count in filenames.items() if count > 1
    }
    try:
        for entry in directory.iterdir():
            filename = entry.name
            if filename not in filenames and not filename.endswith(
                ".schema.json"
            ):
                continue
            if filename in entries:
                duplicates.add(filename)
            entries[filename] = entry
    except OSError, BadZipFile, ValueError:
        diagnostics.add(Diagnostic(".", "", "cannot list schema directory"))
        return {}

    for filename in duplicates:
        diagnostics.add(Diagnostic(filename, "", "duplicate schema file"))
    for filename in entries.keys() - filenames.keys():
        diagnostics.add(Diagnostic(filename, "", "unexpected schema file"))

    documents = {}
    for name, (filename, expected_id) in expected.items():
        if filename in duplicates:
            continue
        if filename not in entries:
            diagnostics.add(Diagnostic(filename, "", "missing schema file"))
            continue
        document = _read_schema(entries[filename], filename, diagnostics)
        if document is None:
            continue
        schema_id = document.get("$id")
        if schema_id is None:
            diagnostics.add(Diagnostic(filename, "/$id", "missing schema ID"))
        elif schema_id != expected_id:
            diagnostics.add(
                Diagnostic(filename, "/$id", "unexpected schema ID")
            )
        documents[name] = document
    return documents


def _read_schema(
    entry: Traversable, path: str, diagnostics: set[Diagnostic]
) -> dict[str, object] | None:
    try:
        if not entry.is_file():
            raise OSError
        document = strict_json(entry.read_bytes())
    except OSError, BadZipFile:
        diagnostics.add(Diagnostic(path, "", "cannot read schema file"))
        return None
    except JsonError as error:
        diagnostics.add(Diagnostic(path, error.pointer, str(error)))
        return None
    if not isinstance(document, dict):
        diagnostics.add(
            Diagnostic(path, "", "schema document must be a JSON object")
        )
        return None
    if document.get("$schema") not in (_DIALECT, f"{_DIALECT}#"):
        diagnostics.add(
            Diagnostic(path, "/$schema", "expected Draft 2020-12 schema")
        )
    try:
        Draft202012Validator.check_schema(document)
    except SchemaError as error:
        diagnostics.add(
            Diagnostic(
                path, _pointer(error.path), f"invalid schema: {error.message}"
            )
        )
        return None
    except RecursionError:
        diagnostics.add(
            Diagnostic(path, "", "schema nesting exceeds validation limits")
        )
        return None
    except (DecimalException, OverflowError, ValueError) as error:
        diagnostics.add(Diagnostic(path, "", f"invalid schema: {error}"))
        return None
    return document


def _subschemas(schema: Mapping[str, object]) -> Iterator[tuple[str, Schema]]:
    for key, value in schema.items():
        pointer = child_pointer("", key)
        # The meta-schema has already checked the keyword container types.
        if key in _SCHEMA_VALUES and isinstance(value, (bool, dict)):
            yield pointer, value
        elif key in _SCHEMA_MAPS and isinstance(value, dict):
            for child, subschema in value.items():
                yield child_pointer(pointer, child), subschema
        elif key in _SCHEMA_ARRAYS and isinstance(value, list):
            for index, subschema in enumerate(value):
                yield child_pointer(pointer, index), subschema


@dataclass(frozen=True)
class _Location:
    path: str
    pointer: str

    def child(self, key: object) -> _Location:
        return _Location(self.path, child_pointer(self.pointer, key))

    def diagnostic(self, message: str) -> Diagnostic:
        return Diagnostic(self.path, self.pointer, message)


def _schema_base(
    schema: Mapping[str, object],
    parent: str,
    position: _Location,
    ids: dict[str, _Location],
    diagnostics: set[Diagnostic],
) -> str:
    identifier = schema.get("$id")
    if not isinstance(identifier, str):
        return parent
    try:
        base, fragment = urldefrag(urljoin(parent, identifier))
        if fragment or not urlsplit(base).scheme:
            raise ValueError
    except ValueError:
        diagnostics.add(position.child("$id").diagnostic("invalid schema ID"))
        return parent
    if base in ids:
        for location in (ids[base], position):
            diagnostics.add(
                location.child("$id").diagnostic("duplicate schema ID")
            )
    else:
        ids[base] = position
    return base


def _normalize_reference(reference: str) -> str:
    uri, separator, fragment = reference.partition("#")
    if not separator or fragment.startswith("/"):
        return reference
    # Referencing decodes pointer segments after identifying the fragment type.
    if fragment[:3].lower() == "%2f":
        return f"{uri}#/{fragment[3:]}"
    return f"{uri}#{unquote(fragment, errors='strict')}"


def _schema_locations(
    documents: Iterable[tuple[str, Schema]], diagnostics: set[Diagnostic]
) -> tuple[
    dict[str, _Location], set[_Location], list[tuple[_Location, str, str]]
]:
    ids: dict[str, _Location] = {}
    anchors: dict[tuple[str, str], _Location] = {}
    positions: set[_Location] = set()
    references: list[tuple[_Location, str, str]] = []
    pending = [(_Location(path, ""), "", schema) for path, schema in documents]
    while pending:
        position, parent, schema = pending.pop()
        positions.add(position)
        if not isinstance(schema, dict):
            continue
        base = _schema_base(schema, parent, position, ids, diagnostics)
        if "$id" in schema:
            # Use absolute IDs so entering dynamic anchors cannot reapply a
            # relative ID to its own already-resolved base.
            schema["$id"] = base
        if "$schema" in schema and schema["$schema"] not in (
            _DIALECT,
            f"{_DIALECT}#",
        ):
            diagnostics.add(
                position.child("$schema").diagnostic(
                    "expected Draft 2020-12 schema"
                )
            )
        for keyword in ("$anchor", "$dynamicAnchor"):
            if keyword in schema:
                location = position.child(keyword)
                anchor = (base, schema[keyword])
                if anchor in anchors:
                    for duplicate in (anchors[anchor], location):
                        diagnostics.add(
                            duplicate.diagnostic("duplicate schema anchor")
                        )
                else:
                    anchors[anchor] = location
        for keyword in ("$ref", "$dynamicRef"):
            if keyword in schema:
                location = position.child(keyword)
                try:
                    reference = _normalize_reference(schema[keyword])
                except UnicodeDecodeError:
                    diagnostics.add(
                        location.diagnostic("invalid schema reference fragment")
                    )
                else:
                    schema[keyword] = reference
                    references.append((location, base, reference))
        pending.extend(
            (_Location(position.path, position.pointer + pointer), base, child)
            for pointer, child in _subschemas(schema)
        )
    return ids, positions, references


def _reference_problem(
    registry: Registry[Schema],
    base: str,
    reference: str,
    ids: Mapping[str, _Location],
    positions: set[_Location],
) -> str | None:
    try:
        if reference.startswith("#"):
            uri, fragment = base, reference[1:]
        else:
            uri, fragment = urldefrag(urljoin(base, reference))
        root = ids.get(uri)
        if root is None:
            return "unresolved schema reference"
        registry.resolver(base).lookup(reference)
        if fragment.startswith("/"):
            pointer = root.pointer + unquote(fragment, errors="strict")
            if _Location(root.path, pointer) not in positions:
                return "schema reference does not target a schema"
    except reference_errors.Unresolvable, ValueError, TypeError:
        return "unresolved schema reference"
    return None


@dataclass(frozen=True)
class SchemaRegistry:
    """A verified set of local Draft 2020-12 schemas, or installation failures."""

    diagnostics: tuple[Diagnostic, ...]
    _validators: Mapping[str, Draft202012Validator]

    @classmethod
    def load(
        cls,
        resource_dir: Traversable,
        expected: Mapping[str, tuple[str, str]],
        formats: Iterable[str],
    ) -> SchemaRegistry:
        """Check the named (filename, ID) inventory and required formats."""
        diagnostics: set[Diagnostic] = set()
        checker = Draft202012Validator.FORMAT_CHECKER
        for name in set(formats).difference(checker.checkers):
            diagnostics.add(
                Diagnostic(".", "", f"unavailable schema format {name!r}")
            )
        documents = _inventory(resource_dir, expected, diagnostics)
        by_path = {
            expected[name][0]: schema for name, schema in documents.items()
        }
        ids, positions, references = _schema_locations(
            by_path.items(), diagnostics
        )
        if diagnostics:
            return cls(tuple(sorted(diagnostics)), MappingProxyType({}))

        registry: Registry[Schema] = Registry()
        registry = registry.with_resources(
            (expected[name][1], DRAFT202012.create_resource(schema))
            for name, schema in documents.items()
        ).crawl()
        for position, base, reference in references:
            problem = _reference_problem(
                registry, base, reference, ids, positions
            )
            if problem is not None:
                diagnostics.add(position.diagnostic(problem))
        if diagnostics:
            return cls(tuple(sorted(diagnostics)), MappingProxyType({}))

        validators = {
            name: Draft202012Validator(
                schema, registry=registry, format_checker=checker
            )
            for name, schema in documents.items()
        }
        return cls((), MappingProxyType(validators))

    def check(
        self, name: str, path: str, record: object
    ) -> tuple[Diagnostic, ...]:
        """Return sorted installation or instance diagnostics."""
        if self.diagnostics:
            return self.diagnostics
        try:
            errors = (
                Diagnostic(
                    path,
                    _pointer(error.absolute_path),
                    f"{error.validator}: {error.message}",
                )
                for error in self._validators[name].iter_errors(record)
            )
            return tuple(sorted(errors))
        except reference_errors.Unresolvable as error:
            return (
                Diagnostic(path, "", f"unresolved schema reference: {error}"),
            )
        except RecursionError:
            return (Diagnostic(path, "", "JSON nesting exceeds schema limits"),)

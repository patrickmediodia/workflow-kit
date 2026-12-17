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
from math import gcd
from types import MappingProxyType
from typing import Self
from typing import cast
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urlsplit
from zipfile import BadZipFile
from zipfile import Path as ZipPath
import zlib

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from jsonschema.exceptions import ValidationError
from jsonschema.protocols import Validator
from jsonschema.validators import extend
from referencing import Registry
from referencing import exceptions as reference_errors
from referencing.jsonschema import DRAFT202012
from referencing.jsonschema import Schema

_MAX_JSON_INTEGER_DIGITS = 4300

_RESOURCE_READ_ERRORS: tuple[type[Exception], ...] = (
    OSError,
    BadZipFile,
    zlib.error,
    NotImplementedError,
)

# These optional CPython modules may be absent on some installations.
# In that case zipfile reports the unavailable codec with RuntimeError.
try:
    from compression.zstd import ZstdError
except ImportError:
    pass
else:
    _RESOURCE_READ_ERRORS += (ZstdError,)
try:
    from lzma import LZMAError
except ImportError:
    pass
else:
    _RESOURCE_READ_ERRORS += (LZMAError,)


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


def _decimal_parts(value: Decimal) -> tuple[int, int]:
    """Return the magnitude as a coefficient without trailing zeros and a power."""
    _, digits, exponent = value.as_tuple()
    if not isinstance(exponent, int):
        raise TypeError("expected a finite decimal")
    end = len(digits)
    while end and digits[end - 1] == 0:
        end -= 1
    return int(Decimal((0, digits[:end], 0))), exponent + len(digits) - end


def _is_multiple(value: Decimal, divisor: Decimal) -> bool:
    if not value.is_finite():
        return False
    if value.is_zero():
        return True
    numerator, exponent = _decimal_parts(value)
    denominator, divisor_exponent = _decimal_parts(divisor)
    difference = exponent - divisor_exponent
    if difference < 0:
        # The numerator has no factor of ten left to cancel.
        return False
    denominator //= gcd(numerator, denominator)
    return pow(10, difference, denominator) == 0


def _multiple_of(
    _validator: Validator,
    divisor: int | Decimal,
    instance: object,
    _schema: Schema,
) -> Iterator[ValidationError]:
    if isinstance(instance, bool) or not isinstance(
        instance, (int, Decimal, float)
    ):
        return
    # A native float represents the decimal spelling JSON would use for it.
    value = (
        Decimal(str(instance))
        if isinstance(instance, float)
        else Decimal(instance)
    )
    if not _is_multiple(value, Decimal(divisor)):
        yield ValidationError(f"{instance!r} is not a multiple of {divisor}")


_ExactValidator = cast(
    type[Draft202012Validator],
    extend(  # type: ignore[no-untyped-call]
        Draft202012Validator, {"multipleOf": _multiple_of}
    ),
)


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


def _schema_entries(
    directory: Traversable, filenames: Counter[str]
) -> tuple[dict[str, Traversable], set[str]]:
    """Collect schema directory entries and identify duplicate basenames."""
    entries: dict[str, Traversable] = {}
    duplicates = {
        filename for filename, count in filenames.items() if count > 1
    }
    for entry in directory.iterdir():
        filename = entry.name
        if filename not in filenames and not filename.endswith(".schema.json"):
            continue
        if filename in entries:
            duplicates.add(filename)
        entries[filename] = entry
    return entries, duplicates


def _inventory(
    directory: Traversable,
    expected: Mapping[str, tuple[str, str]],
    diagnostics: set[Diagnostic],
) -> dict[str, dict[str, object]]:
    """Read and check schema files by their installed basenames."""
    filenames = Counter(filename for filename, _ in expected.values())
    try:
        entries, duplicates = _schema_entries(directory, filenames)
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
    read_errors = _RESOURCE_READ_ERRORS
    if isinstance(entry, ZipPath):
        # ZIP reads can be interrupted or require unavailable codecs or passwords.
        read_errors += (EOFError, RuntimeError)
    try:
        if not entry.is_file():
            raise OSError
        data = entry.read_bytes()
    except read_errors:
        diagnostics.add(Diagnostic(path, "", "cannot read schema file"))
        return None
    try:
        document = strict_json(data)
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
        return document
    except SchemaError as error:
        diagnostics.add(
            Diagnostic(
                path, _pointer(error.path), f"invalid schema: {error.message}"
            )
        )
    except RecursionError:
        diagnostics.add(
            Diagnostic(path, "", "schema nesting exceeds validation limits")
        )
    except (DecimalException, OverflowError, ValueError) as error:
        diagnostics.add(Diagnostic(path, "", f"invalid schema: {error}"))
    return None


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


@dataclass(frozen=True)
class _Uri:
    scheme: str
    authority: str | None
    path: str
    query: str | None

    @classmethod
    def split(cls, uri: str) -> _Uri:
        parts = urlsplit(uri)
        scheme = parts.scheme
        hierarchy = uri[len(scheme) + 1 :] if scheme else uri
        # Empty authorities and queries differ from absent ones in RFC 3986.
        authority = parts.netloc if hierarchy.startswith("//") else None
        query = parts.query if "?" in hierarchy else None
        return cls(scheme, authority, parts.path, query)

    def __str__(self) -> str:
        scheme = f"{self.scheme}:" if self.scheme else ""
        authority = f"//{self.authority}" if self.authority is not None else ""
        query = f"?{self.query}" if self.query is not None else ""
        return f"{scheme}{authority}{self.path}{query}"


def _remove_dot_segments(path: str) -> str:
    """Apply RFC 3986 section 5.2.4, preserving ordinary empty segments."""
    segments: list[str] = []
    offset = 0
    while offset < len(path):
        has_slash = path[offset] == "/"
        start = offset + 1 if has_slash else offset
        end = path.find("/", start)
        if end == -1:
            end = len(path)
        segment = path[start:end]
        if segment in (".", ".."):
            if not has_slash:
                offset = end + 1
                continue
            if segment == ".." and segments:
                segments.pop()
            if end == len(path):
                segments.append("/")
        else:
            segments.append(path[offset:end])
        offset = end
    return "".join(segments)


def _resolve_uri(base: str, reference: str) -> tuple[_Uri, str]:
    """Resolve the URI and fragment using the generic syntax of RFC 3986."""
    address, _, fragment = reference.partition("#")
    target = _Uri.split(address)
    path = target.path
    if target.scheme:
        return _Uri(
            target.scheme,
            target.authority,
            _remove_dot_segments(path),
            target.query,
        ), fragment
    parent = _Uri.split(base)
    if target.authority is not None:
        return _Uri(
            parent.scheme,
            target.authority,
            _remove_dot_segments(path),
            target.query,
        ), fragment
    if not path:
        query = target.query if target.query is not None else parent.query
        return _Uri(
            parent.scheme, parent.authority, parent.path, query
        ), fragment
    if not path.startswith("/"):
        if parent.authority is not None and not parent.path:
            path = f"/{path}"
        else:
            prefix, slash, _ = parent.path.rpartition("/")
            path = f"{prefix}{slash}{path}"
    return _Uri(
        parent.scheme,
        parent.authority,
        _remove_dot_segments(path),
        target.query,
    ), fragment


def _schema_base(
    schema: Mapping[str, object],
    parent: str,
    position: _Location,
    *,
    ids: dict[str, _Location],
    diagnostics: set[Diagnostic],
) -> str:
    identifier = schema.get("$id")
    if not isinstance(identifier, str):
        return parent
    try:
        resolved, fragment = _resolve_uri(parent, identifier)
        if fragment or not resolved.scheme:
            raise ValueError
        base = str(resolved)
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


def _static_fragment(
    uri: str,
    fragment: str,
    ids: Mapping[str, _Location],
    *,
    anchors: Mapping[tuple[str, str], _Location],
) -> str:
    """Address a dynamic anchor by its static JSON Pointer for $ref."""
    anchor = anchors.get((uri, fragment))
    root = ids.get(uri)
    if (
        root is None
        or anchor is None
        or not anchor.pointer.endswith("/$dynamicAnchor")
    ):
        return fragment
    target = anchor.pointer.removesuffix("/$dynamicAnchor")
    return quote(target.removeprefix(root.pointer), safe="/~")


def _resource_key(uri: str) -> str:
    """Represent a resolved URI with an opaque key for referencing."""
    # referencing joins absolute IDs and references again. Its urljoin can
    # inherit a named file authority when the target explicitly has none.
    # Encode every URI so caller-supplied IDs cannot collide with these keys.
    return (
        f"urn:workflow-kit:{uri.encode('utf-8', errors='surrogatepass').hex()}"
    )


class _WorkingSchemaUri(str):
    """Keep opaque lookup keys while showing public URIs in schema diagnostics."""

    _public_uri: str

    def __new__(cls, uri: str, fragment: str = "") -> Self:
        suffix = f"#{fragment}" if fragment else ""
        value = super().__new__(cls, _resource_key(uri) + suffix)
        value._public_uri = uri + suffix
        return value

    def __repr__(self) -> str:
        return repr(self._public_uri)


def _check_declarations(
    schema: dict[str, object],
    position: _Location,
    diagnostics: set[Diagnostic],
) -> None:
    """Check dialect declarations and remove the working copy's $schema."""
    if "$schema" in schema:
        # The registry uses one verified dialect. Removing the declaration
        # from the working schema keeps jsonschema on the exact validator
        # when it evolves into a referenced or embedded resource.
        dialect = schema.pop("$schema")
        if position.pointer and "$id" not in schema:
            diagnostics.add(
                position.child("$schema").diagnostic(
                    "$schema must appear at a schema resource root"
                )
            )
        if dialect not in (_DIALECT, f"{_DIALECT}#"):
            diagnostics.add(
                position.child("$schema").diagnostic(
                    "expected Draft 2020-12 schema"
                )
            )
    if "$vocabulary" in schema and position.pointer:
        diagnostics.add(
            position.child("$vocabulary").diagnostic(
                "$vocabulary must appear at a schema document root"
            )
        )


def _record_anchors(
    schema: Mapping[str, object],
    base: str,
    position: _Location,
    *,
    anchors: dict[tuple[str, str], _Location],
    diagnostics: set[Diagnostic],
) -> None:
    """Record anchor locations, including both sides of a duplicate."""
    for keyword in ("$anchor", "$dynamicAnchor"):
        if keyword not in schema:
            continue
        location = position.child(keyword)
        # The meta-schema has already checked the anchor's type.
        anchor = (base, cast(str, schema[keyword]))
        if anchor in anchors:
            for duplicate in (anchors[anchor], location):
                diagnostics.add(duplicate.diagnostic("duplicate schema anchor"))
        else:
            anchors[anchor] = location


_ReferenceSite = tuple[_Location, str, str, dict[str, object]]


def _schema_locations(
    documents: Iterable[tuple[str, Schema]], diagnostics: set[Diagnostic]
) -> tuple[
    dict[str, _Location], set[_Location], list[tuple[_Location, str, str]]
]:
    ids: dict[str, _Location] = {}
    anchors: dict[tuple[str, str], _Location] = {}
    positions: set[_Location] = set()
    reference_sites: list[_ReferenceSite] = []
    pending = [(_Location(path, ""), "", schema) for path, schema in documents]
    while pending:
        position, parent, schema = pending.pop()
        positions.add(position)
        if not isinstance(schema, dict):
            continue
        base = _schema_base(
            schema, parent, position, ids=ids, diagnostics=diagnostics
        )
        if "$id" in schema:
            schema["$id"] = _WorkingSchemaUri(base)
        _check_declarations(schema, position, diagnostics)
        _record_anchors(
            schema, base, position, anchors=anchors, diagnostics=diagnostics
        )
        for keyword in ("$ref", "$dynamicRef"):
            if keyword in schema:
                reference_sites.append(
                    (position.child(keyword), base, keyword, schema)
                )
        pending.extend(
            (_Location(position.path, position.pointer + pointer), base, child)
            for pointer, child in _subschemas(schema)
        )
    references = _resolve_schema_references(
        reference_sites, ids, anchors, diagnostics=diagnostics
    )
    return ids, positions, references


def _resolve_schema_references(
    reference_sites: Iterable[_ReferenceSite],
    ids: Mapping[str, _Location],
    anchors: Mapping[tuple[str, str], _Location],
    *,
    diagnostics: set[Diagnostic],
) -> list[tuple[_Location, str, str]]:
    """Resolve collected references and update their working schema keys."""
    references = []
    for location, base, keyword, schema in reference_sites:
        raw = schema[keyword]
        if not isinstance(raw, str):
            raise TypeError("expected a schema reference string")
        try:
            resolved, fragment = _resolve_uri(base, _normalize_reference(raw))
            uri = str(resolved)
            if keyword == "$ref":
                fragment = _static_fragment(uri, fragment, ids, anchors=anchors)
        except UnicodeError:
            diagnostics.add(
                location.diagnostic("invalid schema reference fragment")
            )
            continue
        except ValueError:
            diagnostics.add(location.diagnostic("invalid schema reference URI"))
            continue
        # Keep the lexical base even when annotation traversal or a dynamic
        # override visits the schema with a resolver from a different resource.
        # Dynamic fragments remain intact for the resolver's caller selection.
        schema[keyword] = _WorkingSchemaUri(uri, fragment)
        references.append((location, uri, fragment))
    return references


def _reference_problem(
    registry: Registry[Schema],
    uri: str,
    fragment: str,
    *,
    ids: Mapping[str, _Location],
    positions: set[_Location],
) -> str | None:
    try:
        root = ids.get(uri)
        if root is None:
            return "unresolved schema reference"
        registry.resolver(_resource_key(uri)).lookup(f"#{fragment}")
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
    def unavailable(cls, diagnostics: Iterable[Diagnostic]) -> SchemaRegistry:
        """Return installation errors with no active validators."""
        return cls(tuple(sorted(set(diagnostics))), MappingProxyType({}))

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
            return cls.unavailable(diagnostics)

        registry: Registry[Schema] = Registry()
        registry = registry.with_resources(
            (cast(str, schema["$id"]), DRAFT202012.create_resource(schema))
            for schema in documents.values()
        ).crawl()
        for position, uri, fragment in references:
            problem = _reference_problem(
                registry, uri, fragment, ids=ids, positions=positions
            )
            if problem is not None:
                diagnostics.add(position.diagnostic(problem))
        if diagnostics:
            return cls.unavailable(diagnostics)

        validators = {
            name: _ExactValidator(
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
        except reference_errors.Unresolvable:
            return (Diagnostic(path, "", "unresolved schema reference"),)
        except RecursionError:
            return (Diagnostic(path, "", "JSON nesting exceeds schema limits"),)

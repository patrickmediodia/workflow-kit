"""Locate numbered tickets in the software development workflow."""

from collections.abc import Callable
from pathlib import Path
import re
from typing import Protocol
from urllib.parse import urlsplit

from jsonschema import FormatChecker

from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import strict_json

_TICKETS = Path("tickets")
_METADATA_NAME = "ticket.json"
_ISSUE_WIDTH = 3
_TICKET_SCHEMA_VERSION = 1
_SLUG_PATTERN = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_DOMAIN_PATTERN = re.compile(rf"(?=[a-z]){_SLUG_PATTERN}")
_SLUG = re.compile(_SLUG_PATTERN)
_ISSUE_URL_PATH = re.compile(r"/[^/]+/[^/]+/issues/([0-9]+)/?")
_URL_CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_URI_FORMAT = "uri"
_URI_FORMAT_CHECKER = FormatChecker(formats=(_URI_FORMAT,))


class TicketLookupError(ValueError):
    """A lookup input or repository layout problem."""


class _Directories(Protocol):
    def __call__(self, *, root: Path, path: Path) -> list[str]: ...


class _ReadMetadata(Protocol):
    def __call__(self, *, root: Path, path: Path) -> bytes | None: ...


def issue_number(argument: str) -> str:
    """Return the positive ASCII issue number without leading zeros."""
    number = argument.lstrip("0")
    if not number or re.fullmatch(r"[0-9]+", number) is None:
        raise TicketLookupError(
            "expected a positive ASCII decimal issue number"
        )
    return number


def _scan(directories: _Directories, *, root: Path, path: Path) -> list[str]:
    try:
        return directories(root=root, path=path)
    except (OSError, ValueError) as error:
        reason = error.strerror if isinstance(error, OSError) else None
        raise TicketLookupError(
            f"cannot scan {path.as_posix()}: {reason or error}"
        ) from error


def _domain(name: str) -> bool:
    return not name.startswith("draft-") and bool(
        _DOMAIN_PATTERN.fullmatch(name)
    )


def _candidates(
    number: str, *, root: Path, directories: _Directories
) -> list[Path]:
    prefix = f"{number.zfill(_ISSUE_WIDTH)}-"
    flat_names = _scan(directories, root=root, path=_TICKETS)
    entries = [_TICKETS / name for name in flat_names]
    for domain in (_TICKETS / name for name in flat_names if _domain(name)):
        entries.extend(
            domain / name for name in _scan(directories, root=root, path=domain)
        )
    return [
        entry
        for entry in entries
        if entry.name.startswith(prefix)
        and _SLUG.fullmatch(entry.name[len(prefix) :])
    ]


def _number_text(value: object) -> str:
    if type(value) is int or isinstance(value, str):
        return issue_number(str(value))
    raise TicketLookupError("expected a positive issue number")


def _url_number(value: object) -> str:
    if (
        not isinstance(value, str)
        or _URL_CONTROLS.search(value)
        or any(char.isspace() for char in value)
    ):
        raise TicketLookupError("expected an absolute issue URL")
    if not _URI_FORMAT_CHECKER.conforms(value, _URI_FORMAT):
        raise TicketLookupError("expected a valid URI")
    url = urlsplit(value)
    port = url.port
    if url.netloc.endswith(":") or port == 0:
        raise TicketLookupError("expected a valid URL authority and port")
    match = _ISSUE_URL_PATH.fullmatch(url.path)
    if url.scheme not in {"http", "https"} or not url.hostname or not match:
        raise TicketLookupError(
            "expected an absolute issue URL ending in /issues/NUMBER"
        )
    return issue_number(match[1])


def _check_number(
    value: object, number: str, *, field: str, parse: Callable[[object], str]
) -> None:
    try:
        found = parse(value)
    except ValueError as error:
        raise TicketLookupError(
            f"malformed metadata field {field}: {error}"
        ) from error
    if found != number:
        raise TicketLookupError(
            f"conflicting issue binding in {field}: issue {found}, expected {number}"
        )


def _check_text(
    value: object, expected: str, *, field: str, pattern: re.Pattern[str]
) -> None:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise TicketLookupError(f"malformed metadata field {field}")
    if value != expected:
        raise TicketLookupError(
            f"conflicting issue binding in {field}: {value!r}, expected {expected!r}"
        )


def _check_v1(record: dict[str, object], candidate: Path, number: str) -> None:
    _check_text(
        record.get("publication"),
        "published",
        field="publication",
        pattern=re.compile(r"draft|published"),
    )
    _, _, slug = candidate.name.partition("-")
    _check_text(record.get("slug"), slug, field="slug", pattern=_SLUG)
    issue = record.get("issue")
    if not isinstance(issue, dict):
        raise TicketLookupError(
            "malformed metadata field issue: expected an object"
        )
    if type(issue.get("number")) is not int:
        raise TicketLookupError(
            "malformed metadata field issue.number: expected an integer"
        )
    _check_number(
        issue["number"], number, field="issue.number", parse=_number_text
    )
    _check_text(
        issue.get("directory"),
        candidate.name,
        field="issue.directory",
        pattern=re.compile(rf"[0-9]{{{_ISSUE_WIDTH},}}-{_SLUG_PATTERN}"),
    )


def _check_binding(data: bytes, candidate: Path, number: str) -> None:
    try:
        record = strict_json(data)
    except JsonError as error:
        raise TicketLookupError(f"malformed metadata: {error}") from error
    if not isinstance(record, dict):
        raise TicketLookupError("malformed metadata: expected an object")
    if "schemaVersion" in record:
        version = record["schemaVersion"]
        if type(version) is not int or version != _TICKET_SCHEMA_VERSION:
            raise TicketLookupError(
                "unsupported metadata schemaVersion: expected 1"
            )
        _check_v1(record, candidate, number)
        return
    if "id" in record:
        _check_number(record["id"], number, field="id", parse=_number_text)
    if "issueUrl" in record:
        _check_number(
            record["issueUrl"], number, field="issueUrl", parse=_url_number
        )


def find_ticket(
    *,
    number: str,
    root: Path,
    directories: _Directories,
    read_metadata: _ReadMetadata,
) -> Path:
    """Find one consistent issue directory after a complete offline scan."""
    candidates = _candidates(number, root=root, directories=directories)
    if not candidates:
        raise TicketLookupError(
            f"no ticket directory found for issue {number} under tickets"
        )
    if len(candidates) > 1:
        paths = ", ".join(sorted(path.as_posix() for path in candidates))
        raise TicketLookupError(
            f"multiple ticket directories for issue {number}: {paths}"
        )
    candidate = candidates[0]
    path = candidate / _METADATA_NAME
    try:
        data = read_metadata(root=root, path=path)
    except (OSError, ValueError) as error:
        raise TicketLookupError(
            f"cannot read metadata {path.as_posix()}: {error}"
        ) from error
    if data is not None:
        try:
            _check_binding(data, candidate, number)
        except ValueError as error:
            raise TicketLookupError(f"{path.as_posix()}: {error}") from error
    return candidate

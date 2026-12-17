"""Ticket-relative file access and retained inputs for offline validation."""

from hashlib import sha256
from pathlib import Path
from pathlib import PurePosixPath
import re
import stat
from typing import Any
from typing import NoReturn
from typing import TypedDict
from typing import Unpack

from workflow_kit import ticket_planning
from workflow_kit.schema_registry import Diagnostic
from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import child_pointer
from workflow_kit.schema_registry import strict_json
from workflow_kit.ticket_git import LocalGit
from workflow_kit.ticket_schemas import schema_diagnostics

# Used by attempt validation as well as planning validation.
PlanningIndex = ticket_planning.PlanningIndex


class _PinKeywords(TypedDict, total=False):
    revision: int | None


def _raise_pin_argument_error(
    revisions: tuple[int | None, ...], *, keywords: _PinKeywords
) -> NoReturn:
    # Process keywords in call order before checking positional arity.
    for key in keywords:
        if key != "revision":
            raise TypeError(
                "TicketContext.check_pins() got an unexpected keyword "
                f"argument '{key}'"
            )
        if revisions:
            raise TypeError(
                "TicketContext.check_pins() got multiple values for "
                "argument 'revision'"
            )
    given = len(revisions) + 4
    raise TypeError(
        "TicketContext.check_pins() takes from 4 to 5 positional "
        f"arguments but {given} were given"
    )


class TicketContext:
    """Hold input caches and diagnostics for one ticket validation."""

    def __init__(
        self, directory: Path, *, require_rendered: bool = True
    ) -> None:
        """Select a directory and open the v1 ticket record."""
        self.directory = directory.absolute()
        self.git = LocalGit(self.directory)
        self.require_rendered = require_rendered
        self.diagnostics: set[Diagnostic] = set()
        self._files: dict[Path, bytes] = {}
        self._records: dict[tuple[str, str], dict[str, Any] | None] = {}
        self._plans: dict[int, PlanningIndex | None] = {}
        self.ticket = self.record("ticket.json", "ticket", required=True) or {}
        self.ticket_id: str = self.ticket.get("id", "")
        self.active_revision: int = self.ticket.get("planRevision", 0)
        self.approved_plans: dict[int, list[dict[str, Any]]] = {}

    def add(self, path: str, pointer: str, message: str) -> None:
        """Record a validation failure."""
        self.diagnostics.add(Diagnostic(path, pointer, message))

    def _contained_path(self, root: Path, path: str) -> Path:
        relative = PurePosixPath(path)
        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
            or "\\" in path
        ):
            raise ValueError(f"path {path!r} escapes its root")
        resolved_root = root.resolve()
        resolved = (resolved_root / relative).resolve()
        if not resolved.is_relative_to(resolved_root):
            raise ValueError(
                f"path {path!r} escapes its root through a symlink"
            )
        return resolved

    def _read(self, root: Path, path: str) -> bytes:
        resolved = self._contained_path(root, path)
        if resolved not in self._files:
            if not stat.S_ISREG(resolved.stat().st_mode):
                raise ValueError(f"{path!r} is not a regular file")
            self._files[resolved] = resolved.read_bytes()
        return self._files[resolved]

    def _read_ticket(self, path: str) -> bytes:
        historical = re.fullmatch(r"(history/[1-9][0-9]*)/(.+)", path)
        if historical:
            folder, relative = historical.groups()
            root = self._contained_path(self.directory, folder)
            if root != self.directory.resolve() / folder:
                raise ValueError(f"{folder!r} must be a retained directory")
            return self._read(root, relative)
        return self._read(self.directory, path)

    def bytes_at(self, path: str, *, required: bool = True) -> bytes | None:
        """Read a regular ticket file without leaving the ticket root."""
        try:
            return self._read_ticket(path)
        except FileNotFoundError:
            if required:
                self.add(path, "", "required file is missing")
        except (OSError, RuntimeError, ValueError) as error:
            self.add(path, "", f"cannot read file: {error}")
        return None

    def record(
        self, path: str, schema: str, *, required: bool = False
    ) -> dict[str, Any] | None:
        """Check a v1 record and the local availability of its pinned inputs."""
        key = (path, schema)
        if key not in self._records:
            data = self.bytes_at(path, required=required)
            if data is None:
                return None
            self._records[key] = None
            try:
                document = strict_json(data)
            except JsonError as error:
                self.add(path, error.pointer, str(error))
                return None
            diagnostics = schema_diagnostics(schema, path, document)
            self.diagnostics.update(diagnostics)
            if isinstance(document, dict) and not diagnostics:
                self._records[key] = document
                if schema != "ticket":
                    self.check_pins(path, "", document)
        return self._records[key]

    def check_pins(
        self,
        origin: str,
        pointer: str,
        value: object,
        *positional_revision: int | None,
        **keywords: Unpack[_PinKeywords],
    ) -> None:
        """Check ArtifactRefs and source, base or head commits in a record.

        Supply origin, pointer and value by position or name. Revision can
        be omitted or passed as the fourth argument or by its name. An
        omitted revision and an explicit None both use the active plan
        unless the record selects a revision.
        """
        # Resolve valid calls here so recursive traversal uses the same depth.
        if len(positional_revision) + len(keywords) > 1 or (
            keywords and "revision" not in keywords
        ):
            _raise_pin_argument_error(positional_revision, keywords=keywords)
        selected_revision = (
            positional_revision[0]
            if positional_revision
            else keywords.get("revision")
        )
        if isinstance(value, list):
            for i, item in enumerate(value):
                self.check_pins(
                    origin,
                    child_pointer(pointer, i),
                    item,
                    selected_revision,
                )
        if not isinstance(value, dict):
            return
        plan_revision = value.get("planRevision")
        binding = value.get("binding")
        if isinstance(binding, dict):
            plan_revision = binding.get("planRevision")
        if isinstance(plan_revision, int):
            selected_revision = plan_revision
        if (
            "scope" in value
            and "path" in value
            and ("sha256" in value or "commit" in value)
        ):
            self.pin(origin, pointer, value, revision=selected_revision)
            return
        for key, item in value.items():
            location = child_pointer(pointer, key)
            if key in {"sourceCommit", "baseCommit", "headCommit"}:
                self.require_commit(origin, location, item)
            else:
                self.check_pins(origin, location, item, selected_revision)

    def plan_file(self, revision: int, path: str) -> str:
        """Locate a planning file in the active or retained revision."""
        if revision == self.active_revision:
            return path
        return f"history/{revision}/{path}"

    def plan(self, revision: int) -> PlanningIndex | None:
        """Index planning artifacts at the selected revision."""
        if revision < 1 or revision > self.active_revision:
            return None
        if revision not in self._plans:
            self._plans[revision] = ticket_planning.index_plan(self, revision)
        return self._plans[revision]

    def pin(
        self,
        path: str,
        pointer: str,
        reference: dict[str, Any],
        *,
        revision: int | None = None,
    ) -> bytes | None:
        """Resolve exact bytes and bind planning inputs to the cited revision."""
        relative = reference["path"]
        retained = None
        if (
            revision is not None
            and reference["scope"] == "ticket"
            and (relative == "plan.md" or relative.startswith("plan/"))
        ):
            retained = self.plan_file(revision, relative)
        try:
            if "commit" in reference:
                data = self.git.read_pin(reference, self.ticket_id)
                if retained is not None and data != self._read_ticket(retained):
                    self.add(
                        path, pointer, f"pin differs from retained {relative}"
                    )
                    return None
                return data
            if reference["scope"] == "repository":
                root = self.git.root
                if root is None:
                    raise ValueError("repository root is unavailable")
                data = self._read(root, relative)
            else:
                data = self._read_ticket(retained or relative)
            if sha256(data).hexdigest() != reference["sha256"]:
                raise ValueError("SHA-256 does not match retained bytes")
            return data
        except FileNotFoundError:
            self.add(
                path,
                pointer,
                f"pinned file {relative!r} is unavailable"
                + (f" for plan revision {revision}" if revision else ""),
            )
        except (OSError, RuntimeError, ValueError) as error:
            self.add(path, pointer, f"pinned file {relative!r}: {error}")
        return None

    def require_commit(self, path: str, pointer: str, commit: str) -> bool:
        """Check that a recorded source commit is available locally."""
        if self.git.has_commit(commit):
            return True
        self.add(path, pointer, f"local commit {commit} is unavailable")
        return False

    def require_plan_approval(
        self, path: str, pointer: str, revision: int
    ) -> None:
        """Check issue binding and the exact effective plan approval."""
        if "issue" not in self.ticket:
            self.add(path, pointer, "implementation requires a published issue")
        if not self.approved_plans.get(revision):
            self.add(
                path,
                pointer,
                f"plan revision {revision} lacks effective plan approval",
            )

    def children(self, path: str) -> list[str]:
        """Return the sorted child names of a contained, optional directory."""
        try:
            folder = self._contained_path(self.directory, path)
            return sorted(child.name for child in folder.iterdir())
        except FileNotFoundError:
            return []
        except (OSError, RuntimeError, ValueError) as error:
            self.add(path, "", f"cannot read directory: {error}")
            return []

    def attempt_paths(self, stage: str) -> list[str]:
        """Return canonical attempt directories for the selected stage."""
        parent = f"{stage}/attempt"
        paths = []
        for name in self.children(parent):
            path = f"{parent}/{name}"
            if re.fullmatch(r"[1-9][0-9]*", name) is None:
                self.add(
                    path,
                    "",
                    "attempt directory must use a positive unpadded number",
                )
                continue
            try:
                folder = self._contained_path(self.directory, path)
                if folder.is_dir():
                    paths.append(path)
                else:
                    self.add(path, "", "attempt path must be a directory")
            except (OSError, RuntimeError, ValueError) as error:
                self.add(path, "", f"cannot access attempt directory: {error}")
        return paths

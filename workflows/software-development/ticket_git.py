"""Resolve ticket artifact pins against local Git objects."""

import os
from pathlib import Path
from typing import Any

from workflow_kit_software_development.contracts import schema_diagnostics

from workflow_kit.local_git import GitInputError
from workflow_kit.local_git import LocalGit
from workflow_kit.schema_registry import JsonError
from workflow_kit.schema_registry import strict_json


class TicketGit:
    """Interpret ticket and repository scopes using local Git reads."""

    def __init__(self, directory: Path) -> None:
        """Anchor pin lookup to the selected working directory."""
        self.local = LocalGit(directory)
        self._roots: dict[tuple[str, str], tuple[bytes, ...]] = {}

    def _read_metadata(self, commit: str, name: bytes) -> bytes:
        try:
            return self.local.read_file(commit, name)
        except GitInputError as error:
            raise GitInputError(
                f"historical ticket metadata {os.fsdecode(name)!r} "
                f"is unavailable at {commit}"
            ) from error

    def _ticket_roots(self, commit: str, ticket_id: str) -> tuple[bytes, ...]:
        key = (commit, ticket_id)
        if key not in self._roots:
            matching = []
            for name in self.local.regular_paths(commit):
                parent, _, file = name.rpartition(b"/")
                if file != b"ticket.json":
                    continue
                raw = self._read_metadata(commit, name)
                try:
                    record = strict_json(raw)
                except JsonError:
                    continue
                if (
                    isinstance(record, dict)
                    and record.get("id") == ticket_id
                    and not schema_diagnostics("ticket", "ticket.json", record)
                ):
                    matching.append(parent)
            self._roots[key] = tuple(matching)
        return self._roots[key]

    def read_pin(self, reference: dict[str, Any], ticket_id: str) -> bytes:
        """Read the exact blob from the commit and its applicable root."""
        commit = reference["commit"]
        path = os.fsencode(reference["path"])
        if reference["scope"] == "ticket":
            roots = self._ticket_roots(commit, ticket_id)
            if len(roots) != 1:
                reason = "ambiguous" if roots else "unavailable"
                raise GitInputError(
                    f"historical root for ticket {ticket_id!r} is {reason} "
                    f"at {commit}"
                )
            if roots[0]:
                path = roots[0] + b"/" + path
        return self.local.read_file(commit, path)

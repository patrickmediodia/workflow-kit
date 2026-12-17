"""Verify the versioned ticket schemas and offline contract examples."""

from collections.abc import Iterator
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
from shutil import copytree
from typing import Any

from jsonschema import Draft202012Validator
import pytest
from referencing import Registry
from referencing import Resource

_ROOT = Path(__file__).resolve().parents[1]
_SCHEMAS = _ROOT / "workflows/software-development/schemas/v1"
_FIXTURES = _ROOT / "tests/fixtures/contracts/v1"
_ISSUE_DIRECTORY = "042-structured-handoff"
_DIALECT = "https://json-schema.org/draft/2020-12/schema"


def _document(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _objects(value: object) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from _objects(child)


_CASES = _document(_FIXTURES / "cases.json")
_DOCUMENTS = {
    path.name.removesuffix(".schema.json"): _document(path)
    for path in sorted(_SCHEMAS.glob("*.schema.json"))
}
_POSITIVE = sorted(_FIXTURES.glob("*/*/**/*.json"))


def _schema_key(path: Path) -> str:
    if path.name == "summary.json":
        return "implementation-summary"
    if path.name == "brief.json":
        return "review-brief"
    if path.stem == "independent" or path.stem.startswith(
        ("council-", "specialist-")
    ):
        return "review-report"
    if path.parent.name == "classification":
        return "classification"
    return path.stem


@pytest.fixture(scope="module")
def registry() -> Registry[bool | Mapping[str, Any]]:
    """Register the local schemas. Registry's default retrieval fails closed."""
    return Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema))
        for schema in _DOCUMENTS.values()
    )


def _validator(
    path: Path, registry: Registry[bool | Mapping[str, Any]]
) -> Draft202012Validator:
    return Draft202012Validator(
        _DOCUMENTS[_schema_key(path)],
        registry=registry,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def _snapshot(stage: str) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for name in _CASES["stages"][stage]:
        layer = _FIXTURES / name
        assert layer.is_dir(), layer
        files.update(
            (path.relative_to(layer).as_posix(), path)
            for path in layer.rglob("*")
            if path.is_file()
        )
    return files


def test_schemas_and_local_references(
    registry: Registry[bool | Mapping[str, Any]],
) -> None:
    """Meta-validate all files and resolve every reference, even unused ones."""
    assert len({schema["$id"] for schema in _DOCUMENTS.values()}) == len(
        _DOCUMENTS
    )
    for schema in _DOCUMENTS.values():
        assert schema["$schema"] == _DIALECT
        Draft202012Validator.check_schema(schema)
        resolver = registry.resolver(schema["$id"])
        for node in _objects(schema):
            if "$ref" in node:
                resolver.lookup(node["$ref"])


@pytest.mark.parametrize(
    "path",
    [*_POSITIVE, *sorted(_FIXTURES.glob("*/ticket.json"))],
    ids=lambda path: str(path.relative_to(_FIXTURES)),
)
def test_positive_artifact(
    path: Path, registry: Registry[bool | Mapping[str, Any]]
) -> None:
    """Every supplied structured artifact satisfies its pinned schema."""
    _validator(path, registry).validate(_document(path))


@pytest.mark.parametrize("case", _CASES["structuralFailures"])
def test_structural_failure(
    case: dict[str, Any], registry: Registry[bool | Mapping[str, Any]]
) -> None:
    """Reject the mutated field at the declared location and keyword."""
    file = _FIXTURES / case["path"]
    artifact = _document(file)
    parent = case.get("parent", [])
    node = artifact
    for component in parent:
        node = node[component]
    field = case["field"]
    assert field in node
    if "replacement" in case:
        node[field] = case["replacement"]
        location = [*parent, field]
    else:
        del node[field]
        location = parent
    errors = list(_validator(file, registry).iter_errors(artifact))
    assert any(
        error.validator == case["expected"]
        and list(error.absolute_path) == location
        and (error.validator != "required" or field in error.validator_value)
        for error in errors
    ), (case, errors)


def test_examples_cover_each_artifact_schema() -> None:
    """Keep a valid example and required-field failure for each artifact."""
    schemas = _DOCUMENTS.keys() - {"common"}
    assert {_schema_key(path) for path in _POSITIVE} | {"ticket"} == schemas
    assert {
        _schema_key(Path(case["path"]))
        for case in _CASES["structuralFailures"]
        if case["expected"] == "required"
    } == schemas


@pytest.mark.parametrize("case", _CASES["semanticFailures"])
def test_semantic_example_is_reproducible(
    case: dict[str, Any], registry: Registry[bool | Mapping[str, Any]]
) -> None:
    """Confirm the example targets the claimed stage and mutation location."""
    path = _snapshot(case["stage"])[case["path"]]
    assert case["expected"]
    if case["op"] == "remove-file":
        assert path.is_file()
        return

    artifact = _document(path)
    parent, field = case["pointer"].removeprefix("/").rsplit("/", 1)
    node: Any = artifact
    for part in parent.split("/"):
        node = node[int(part)] if isinstance(node, list) else node[part]
    if case["op"] == "add":
        assert isinstance(node, list) and field == "-"
        node.append(case["value"])
    else:
        assert case["op"] == "replace"
        key: int | str = int(field) if isinstance(node, list) else field
        assert node[key] != case["value"]
        node[key] = case["value"]

    # Semantic failures remain valid as individual documents unless the
    # missing evidence is also a structural error.
    valid = case["pointer"] != "/checks/1/outcome"
    assert _validator(path, registry).is_valid(artifact) == valid


@pytest.mark.parametrize("stage", _CASES["stages"])
def test_fixture_digest_references(stage: str) -> None:
    """Pins in a staged example identify retained bytes from its own history."""
    historical: dict[str, set[str]] = {}
    for layer in _CASES["stages"][stage]:
        folder = _FIXTURES / layer
        for path in folder.rglob("*"):
            if path.is_file():
                name = path.relative_to(folder).as_posix()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                historical.setdefault(name, set()).add(digest)

    # TODO(#34): refactor existing nested fixture checks.
    for path in _snapshot(stage).values():  # noqa: PLR1702
        if path.suffix == ".json":
            for node in _objects(_document(path)):
                if node.get("scope") == "ticket" and "sha256" in node:
                    assert node["sha256"] in historical[node["path"]], path


def test_publication_identity_and_human_approval() -> None:
    """The issue binds the approved draft. Merge requires a new decision."""
    draft = _document(_snapshot("planning-only")["ticket.json"])
    published = _document(_FIXTURES / "published/ticket.json")
    renamed = _document(_snapshot("published-and-renamed")["ticket.json"])
    before = _document(_snapshot("independent-published")["ticket.json"])
    approved = _document(_snapshot("explicit-merge-approval")["ticket.json"])

    assert draft["schemaVersion"] != draft["workflowVersion"]
    assert "issue" not in draft
    assert renamed["title"] != published["title"]
    assert renamed["issue"] == published["issue"]
    assert (
        renamed["id"] == published["id"]
        and renamed["slug"] == published["slug"]
    )
    assert published["id"] == published["issue"]["draftId"] == draft["id"]
    assert published["slug"] == draft["slug"]
    assert published["issue"]["directory"] == _ISSUE_DIRECTORY
    assert published["issue"]["approvedPlanRevision"] == draft["planRevision"]
    assert (
        published["issue"]["approvedPlan"] in draft["decisions"][-1]["inputs"]
    )
    assert (
        before["decisions"]
        == renamed["decisions"]
        == published["decisions"]
        == draft["decisions"]
    )
    assert approved["decisions"][:-1] == before["decisions"]
    assert approved["decisions"][-1]["gate"] == "merge-approval"
    assert approved["decisions"][-1]["decision"] == "approved"


def test_draft_pins_follow_ticket_root_through_publication(
    tmp_path: Path,
) -> None:
    """Resolve the same approval pins before and after assigning issue 42."""
    draft_root = tmp_path / "drafts" / "draft-structured-handoff"
    copytree(_FIXTURES / "draft", draft_root)
    draft = _document(draft_root / "ticket.json")
    assert "issue" not in draft

    refs = [
        ref for decision in draft["decisions"] for ref in decision["inputs"]
    ]
    assert {ref["path"] for ref in refs} == {"plan.md", "plan/research.json"}
    for ref in refs:
        assert ref["scope"] == "ticket"
        assert (
            hashlib.sha256((draft_root / ref["path"]).read_bytes()).hexdigest()
            == (ref["sha256"])
        )

    published = _document(_FIXTURES / "published/ticket.json")
    published_root = tmp_path / "tickets" / published["issue"]["directory"]
    published_root.parent.mkdir()
    draft_root.rename(published_root)
    assert published["decisions"] == draft["decisions"]
    assert published["issue"]["approvedPlan"] in refs
    for ref in refs:
        assert (
            hashlib.sha256(
                (published_root / ref["path"]).read_bytes()
            ).hexdigest()
            == ref["sha256"]
        )


def test_independent_classification_retry_pins_changed_ci() -> None:
    """Use a fresh classifier for new CI evidence and preserve its predecessor."""
    original = _snapshot("independent")
    later = _snapshot("independent-published")
    first = "review/attempt/1/classification/1.json"
    ci = "review/attempt/1/ci.json"
    assert ci not in original
    assert original[first].read_bytes() == later[first].read_bytes()

    initial = _document(original[first])
    retry = _document(later["review/attempt/1/classification/2.json"])
    assert initial["classifier"]["id"] != retry["classifier"]["id"]
    assert initial["binding"] == retry["binding"]
    assert retry["retryReason"]
    result = _document(later[ci])
    assert retry["binding"] == result["binding"]
    assert result["results"][0]["outcome"] == "pass"
    assert {
        "scope": "ticket",
        "path": ci,
        "sha256": hashlib.sha256(later[ci].read_bytes()).hexdigest(),
    } in retry["reviewEvidence"]


def test_synthesis_and_earlier_attempts_remain_frozen() -> None:
    """Append CI and publication without rewriting pending evidence."""
    original = _snapshot("council-frozen")
    later = _snapshot("council-events-added")
    edited = _snapshot("plan-edited")
    retried = _snapshot("review-retried")
    synthesis = "review/attempt/1/synthesis.json"
    ci = "review/attempt/1/ci.json"
    assert ci not in original
    frozen = original[synthesis].read_bytes()
    assert (
        frozen
        == later[synthesis].read_bytes()
        == edited[synthesis].read_bytes()
    )
    assert frozen == retried[synthesis].read_bytes()
    assert _document(original[synthesis])["checks"][-1]["outcome"] == "pending"
    assert _document(later[ci])["results"][0]["outcome"] == "pass"
    assert _document(later["review/attempt/1/publication.json"])["outcome"] == (
        "published"
    )
    assert all(
        decision["gate"] != "merge-approval"
        for decision in _document(later["ticket.json"])["decisions"]
    )
    before = _document(later["ticket.json"])
    after = _document(edited["ticket.json"])
    assert before["issue"] == after["issue"]
    assert before["decisions"] == after["decisions"][:-1]
    assert after["planRevision"] == 2
    assert "review/attempt/2/brief.json" not in edited
    assert (
        _document(retried["review/attempt/2/brief.json"])["binding"][
            "planRevision"
        ]
        == 2
    )
    for path, source in later.items():
        if "/attempt/1/" in path:
            assert source.read_bytes() == retried[path].read_bytes()

"""Test what the page shows when it cannot use its data."""

from collections.abc import Callable
import json

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from workflow_kit.tracking.state import models

_DAMAGED = (
    "This progress data is damaged.",
    "Ask your session to export and publish it again.",
)
_VERSION = (
    "This page cannot read version 2 of the progress data.",
    "Publish the page and data again from the same Workflow Kit version.",
)
_Break = Callable[[dict[str, object]], object]


def _first_run(data: dict[str, object]) -> dict[str, object]:
    runs = data["runs"]
    assert isinstance(runs, list)
    run: dict[str, object] = runs[0]
    return run


def _first_task(data: dict[str, object]) -> dict[str, object]:
    tasks = _first_run(data)["tasks"]
    assert isinstance(tasks, list)
    task: dict[str, object] = tasks[0]
    return task


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda data: data.update(format="other"), _DAMAGED),
        (lambda data: data.update(version="1"), _DAMAGED),
        (lambda data: data.update(version=2), _VERSION),
        (lambda data: data.update(runs=[]), _DAMAGED),
        (lambda data: data.update(runs={}), _DAMAGED),
        (lambda data: data.pop("saved_at"), _DAMAGED),
        (lambda data: data.update(saved_at="yesterday"), _DAMAGED),
        (lambda data: _first_run(data).pop("title"), _DAMAGED),
        (lambda data: _first_run(data).update(key="../x"), _DAMAGED),
        (lambda data: _first_run(data).update(tasks=[]), _DAMAGED),
        (lambda data: _first_task(data).pop("summary"), _DAMAGED),
        (lambda data: _first_task(data).pop("handoff"), _DAMAGED),
        (lambda data: _first_task(data).update(title=1), _DAMAGED),
        (lambda data: _first_task(data).update(progress="paused"), _DAMAGED),
        (lambda data: _first_task(data).update(event="stop"), _DAMAGED),
        (lambda data: _first_task(data).update(handoff="No"), _DAMAGED),
        (lambda data: _first_task(data).update(updated_at=5), _DAMAGED),
        (lambda data: _first_task(data).update(blockers=[None]), _DAMAGED),
    ],
)
def test_data_that_breaks_the_contract(
    site: conftest.Site,
    new_page: conftest.NewPage,
    damage: _Break,
    message: tuple[str, str],
) -> None:
    """One bad field rejects the whole file, and no run shows."""
    data = site.data
    damage(data)
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page()
    page.goto(site.url)

    _shows_only(page, *message)


def _shows_only(page: sync_api.Page, heading: str, advice: str) -> None:
    sync_api.expect(page.locator("main")).to_have_text(f"{heading} {advice}")
    sync_api.expect(page.locator(".app")).to_have_text(
        f"Progress {heading} {advice}"
    )
    sync_api.expect(page.locator(".mark, .runs, .row")).to_have_count(0)


@pytest.mark.parametrize("text", ["", "{", "null", "[]", '"text"'])
def test_data_that_is_not_an_export(
    site: conftest.Site, new_page: conftest.NewPage, text: str
) -> None:
    """Text that is not the JSON object of an export is damaged."""
    (site.folder / "data.json").write_text(text)
    page = new_page()
    page.goto(site.url)

    _shows_only(page, *_DAMAGED)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *(("progress", value) for value in models.Progress),
        *(("event", value) for value in models.Event),
        *(("handoff", value) for value in models.Handoff),
    ],
)
def test_every_saved_value_is_accepted(
    site: conftest.Site,
    new_page: conftest.NewPage,
    field: str,
    value: str,
) -> None:
    """The page takes each value that an export can hold."""
    data = site.data
    _first_task(data)[field] = value
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page()
    page.goto(site.url)

    sync_api.expect(page.locator(".list h1")).to_contain_text("you")


def test_added_fields_are_ignored(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """Adding a field keeps the version."""
    data = site.data
    data["added"] = "later"
    _first_task(data)["added"] = "later"
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page()
    page.goto(site.url)

    sync_api.expect(page.locator(".list h1")).to_have_text("4 tasks need you")


def test_missing_data(
    site: conftest.Site, new_page: conftest.NewPage, watch: conftest.Watch
) -> None:
    """A page without its data says how to get it back."""
    (site.folder / "data.json").unlink()
    page = new_page()
    page.goto(site.url)

    _shows_only(
        page,
        "No progress data found.",
        "Ask your session to publish it again.",
    )
    assert len(watch.errors) == 1
    assert "404" in watch.errors.pop()


def test_data_still_loading(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A page that waits for its data says so."""
    page = new_page()
    held: list[sync_api.Route] = []
    page.route("**/data.json", held.append)
    page.goto(site.url)

    sync_api.expect(page.locator("main")).to_have_text("Loading progress")
    sync_api.expect(page.locator(".mark, .runs, .row")).to_have_count(0)
    held[0].continue_()
    sync_api.expect(page.locator(".list h1")).to_have_text("4 tasks need you")

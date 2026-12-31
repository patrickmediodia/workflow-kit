"""Test the address of each run and task."""

import http.server
import pathlib

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import samples
from tests.monitoring.web import server
from tests.monitoring.web import support
from workflow_kit.tracking.state import models

_TASK = "Design the address form"
_OVERVIEW = "4 tasks need you"


def test_each_address_opens_directly(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A run or task opens from its address alone."""
    page = new_page(conftest.Viewer(width=390))
    page.goto(site.address(samples.BACKUPS))
    sync_api.expect(page.locator("h1")).to_have_text(samples.BACKUPS)
    sync_api.expect(page).to_have_title(f"{samples.BACKUPS}, Progress")

    page.goto(site.address(_TASK))
    sync_api.expect(page.locator("h1")).to_have_text(_TASK)
    sync_api.expect(page.locator(".pane")).to_have_count(1)


def test_back_returns_to_the_row(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The browser's Back and the back link both return to the list."""
    page = new_page(conftest.Viewer(width=390))
    page.goto(site.url)
    row = page.get_by_role("link", name=_TASK)

    row.click()
    sync_api.expect(page.locator("h1")).to_be_focused()
    page.go_back()
    sync_api.expect(page.locator("h1")).to_have_text(_OVERVIEW)
    sync_api.expect(row).to_be_focused()
    page.go_forward()
    sync_api.expect(page.locator("h1")).to_have_text(_TASK)
    page.locator(".where a").click()
    sync_api.expect(page.locator("h1")).to_have_text(_OVERVIEW)


def test_back_link_returns_to_the_run(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A task opened from a run goes back to that run."""
    page = new_page(conftest.Viewer(width=390))
    page.goto(site.address(samples.BACKUPS))

    page.get_by_role("link", name="Copy the old backups").click()
    sync_api.expect(page.locator(".where a")).to_have_text(samples.BACKUPS)
    page.locator(".where a").click()

    sync_api.expect(page.locator("h1")).to_have_text(samples.BACKUPS)


@pytest.mark.parametrize("width", [768, 1280])
def test_close_returns_to_the_list(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """Close leaves the task's address and the report stays closed."""
    page = new_page(conftest.Viewer(width=width))
    page.goto(site.address(_TASK))

    page.get_by_role("link", name="Close report").click()

    sync_api.expect(page).to_have_url(f"{site.url}#all")
    sync_api.expect(page.locator(".report")).to_have_count(0)
    sync_api.expect(page.get_by_role("link", name=_TASK)).to_be_focused()
    page.go_back()
    sync_api.expect(page.locator(".report h2.title")).to_have_text(_TASK)


def test_resize_keeps_the_task(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The same task stays open as the panes change."""
    page = new_page()
    page.goto(site.address(_TASK))

    for width, panes in ((390, 1), (768, 2), (1280, 3)):
        page.set_viewport_size({"width": width, "height": 800})
        sync_api.expect(page.locator(".pane")).to_have_count(panes)
        sync_api.expect(page.locator(".report .state")).to_have_text(
            "Decision needed"
        )


def test_sandboxed_frame(
    tmp_path: pathlib.Path,
    site: conftest.Site,
    new_page: conftest.NewPage,
    watch: conftest.Watch,
) -> None:
    """Addresses work inside another site's sandboxed frame."""
    host = tmp_path / "host"
    host.mkdir()
    (host / "index.html").write_text(
        '<!DOCTYPE html><link rel="icon" href="data:,">'
        '<iframe style="width:1280px;height:800px" '
        f'sandbox="allow-scripts allow-same-origin" src="{site.url}">'
        "</iframe>"
    )
    page = new_page(conftest.Viewer(width=1300, height=850))
    with server.served(host, http.server.SimpleHTTPRequestHandler) as url:
        watch.hosts.append(url)
        _use_frame(page, url)


def _use_frame(page: sync_api.Page, url: str) -> None:
    page.goto(url)
    inside = page.frame_locator("iframe")

    inside.get_by_role("link", name="Copy the old backups").click()
    sync_api.expect(inside.locator(".report .title")).to_have_text(
        "Copy the old backups"
    )
    inside.get_by_role("link", name="Close report").click()
    sync_api.expect(inside.locator(".report")).to_have_count(0)
    page.evaluate("history.back()")
    sync_api.expect(inside.locator(".report .title")).to_have_text(
        "Copy the old backups"
    )


@pytest.mark.parametrize(
    "address",
    [
        "#run-000000000000",
        "#run-{run}-task-000000000000",
        "#run-000000000000-task-{task}",
        "#run-1-task-2",
        "#/all",
        '#task"]',
        "#run-",
    ],
)
def test_unknown_address_shows_the_overview(
    site: conftest.Site, new_page: conftest.NewPage, address: str
) -> None:
    """An address of nothing shared, opened or followed, is the overview."""
    run, _, task = site.address(_TASK).partition("#run-")[2].partition("-task-")
    address = address.format(run=run, task=task)
    page = new_page(conftest.Viewer(width=390))
    page.goto(f"{site.url}{address}")
    sync_api.expect(page.locator("h1")).to_have_text(_OVERVIEW)

    page.goto(site.address(_TASK))
    sync_api.expect(page.locator("h1")).to_have_text(_TASK)
    page.goto(f"{site.url}{address}")
    sync_api.expect(page.locator("h1")).to_have_text(_OVERVIEW)


@pytest.mark.parametrize("width", [390, 768, 1280])
def test_title_names_only_the_addressed_task(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """A task that opens by itself does not name the tab."""
    page = new_page(conftest.Viewer(width=width))
    page.goto(site.address(_TASK))
    sync_api.expect(page).to_have_title(f"{_TASK}, Progress")

    page.goto(f"{site.address(samples.BACKUPS)}-task-000000000000")

    sync_api.expect(page).to_have_title(f"{_OVERVIEW}, Progress")


def test_addresses_outlast_an_update(
    tmp_path: pathlib.Path, new_page: conftest.NewPage, site: conftest.Site
) -> None:
    """A new task and another run order leave each address as it was."""
    before = {title: site.address(title) for title in (samples.BACKUPS, _TASK)}
    root = tmp_path / "updated"
    samples.save(root, first=(support.Task("Added first", models.Event.START),))
    page = new_page(conftest.Viewer(width=390))
    page.goto(before[_TASK])
    sync_api.expect(page.locator("h1")).to_have_text(_TASK)

    support.export(root, site.folder, "help", "backups", "checkout")
    page.reload()

    sync_api.expect(page.locator("h1")).to_have_text(_TASK)
    assert {title: site.address(title) for title in before} == before
    page.goto(before[samples.BACKUPS])
    sync_api.expect(page.locator("h1")).to_have_text(samples.BACKUPS)

    support.export(root, site.folder, "help", "checkout")
    page.reload()
    sync_api.expect(page.locator("h1")).to_have_text("1 task needs you")

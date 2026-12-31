"""Test that everything works with a keyboard."""

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import samples


def _focused(page: sync_api.Page) -> sync_api.Locator:
    return page.locator(":focus")


@pytest.mark.parametrize("width", [390, 768, 1280])
def test_tab_reaches_every_control(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """Every link takes focus in turn and shows where it is."""
    page = new_page(conftest.Viewer(width=width))
    page.goto(site.address("Design the address form"))
    sync_api.expect(page.locator(".report")).to_be_visible()
    count = page.locator("a:visible").count()

    reached = set()
    for _ in range(count):
        page.keyboard.press("Tab")
        outline = "element => getComputedStyle(element).outlineStyle"
        assert _focused(page).evaluate(outline) == "solid"
        reached.add(
            _focused(page).evaluate(
                "element => [...document.links].indexOf(element)"
            )
        )

    assert len(reached) == count


def test_open_move_and_close_with_keys(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """Arrows move between rows, Enter opens and Escape closes."""
    page = new_page()
    page.goto(site.url)
    rows = page.locator(".list .row")
    rows.first.focus()

    page.keyboard.press("ArrowDown")
    sync_api.expect(rows.nth(1)).to_be_focused()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowUp")
    sync_api.expect(rows.nth(1)).to_be_focused()
    page.keyboard.press("Enter")
    sync_api.expect(page.locator(".report .title")).to_be_focused()
    sync_api.expect(page.locator(".report .title")).to_have_text(
        "Restore last night’s backup"
    )
    page.keyboard.press("Escape")

    sync_api.expect(page.locator(".report")).to_have_count(0)
    sync_api.expect(rows.nth(1)).to_be_focused()


def test_close_with_enter(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The close link of a report that opened by itself keeps the place."""
    page = new_page()
    page.goto(site.url)

    page.get_by_role("link", name="Close report").focus()
    page.keyboard.press("Enter")

    sync_api.expect(page.locator(".report")).to_have_count(0)
    sync_api.expect(page.locator(".list .row").first).to_be_focused()
    assert page.url == site.url
    page.get_by_role("link", name="Overview").click()
    sync_api.expect(page.locator(".report")).to_be_visible()


def test_run_and_overview_with_keys(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A run opens from the side column and its heading takes focus."""
    page = new_page()
    page.goto(site.url)

    page.locator(".side .runs a").nth(1).focus()
    page.keyboard.press("Enter")

    sync_api.expect(page.locator(".list h1")).to_have_text(samples.BACKUPS)
    sync_api.expect(page.locator(".list h1")).to_be_focused()

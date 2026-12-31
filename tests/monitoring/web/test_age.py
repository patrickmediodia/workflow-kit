"""Test how the page shows the age of its data."""

import datetime
import pathlib

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import samples
from tests.monitoring.web import support
from workflow_kit.tracking.state import models

_SECOND = datetime.timedelta(seconds=1)
_HALF_HOUR = datetime.timedelta(minutes=30)


@pytest.mark.parametrize(
    ("passed", "saved", "notice"),
    [
        (datetime.timedelta(minutes=4), "Saved 4 min ago", ""),
        (_HALF_HOUR - _SECOND, "Saved 29 min ago", ""),
        (_HALF_HOUR, "Saved ", "This copy is 30 minutes old."),
        (datetime.timedelta(hours=3), "Saved ", "This copy is 3 hours old."),
        (datetime.timedelta(days=2), "Saved ", "This copy is 2 days old."),
        (-_SECOND, "Saved ", "This copy’s save time is in the future."),
    ],
)
def test_age_of_the_data(
    site: conftest.Site,
    new_page: conftest.NewPage,
    passed: datetime.timedelta,
    saved: str,
    notice: str,
) -> None:
    """Only a copy under 30 minutes old reads as current."""
    page = new_page()
    page.clock.set_fixed_time(site.saved_at + passed)
    page.goto(site.url)

    sync_api.expect(page.locator(".saved")).to_contain_text(saved)
    age = page.locator(".age")
    if notice:
        sync_api.expect(age).to_have_text(
            f"{notice} Work may have moved on since."
        )
        sync_api.expect(page.locator(".app")).to_have_class("app stale")
    else:
        sync_api.expect(age).to_be_empty()
        sync_api.expect(page.locator(".app")).to_have_class("app")


def _sign_colors(page: sync_api.Page) -> set[str]:
    signs = page.locator(".mark").all()
    return {
        str(sign.evaluate("sign => getComputedStyle(sign).color"))
        for sign in signs
    }


@pytest.mark.parametrize(
    "title",
    ["Design the address form", "Restore last night’s backup"],
)
def test_old_data_reads_as_past(
    site: conftest.Site, new_page: conftest.NewPage, title: str
) -> None:
    """Signs turn gray and no status reads as current."""
    page = new_page()
    page.clock.set_fixed_time(site.saved_at + datetime.timedelta(hours=1))
    page.goto(site.url)
    sync_api.expect(page.locator(".list h1")).to_have_text("4 tasks needed you")

    assert len(_sign_colors(page)) == 1
    for current in ("needs you", "need you", "Needs you", "Not started"):
        assert current not in page.inner_text("main")
    sync_api.expect(page.locator(".group h2")).to_have_text(
        ["Needed you4", "Was running1"]
    )
    page.goto(site.address(samples.HELP))
    sync_api.expect(page.locator(".head p")).to_have_text(
        "Had not started, 2 tasks"
    )
    page.goto(site.address(title))
    sync_api.expect(page.locator(".report .state")).to_contain_text("as")
    sync_api.expect(page.locator(".report .label").first).to_have_text(
        "Was waiting for"
    )


def test_age_refreshes_while_open(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The page ages without a reload."""
    page = new_page()
    page.clock.install(time=site.saved_at + datetime.timedelta(minutes=1))
    page.goto(site.url)
    sync_api.expect(page.locator(".saved")).to_have_text("Saved 1 min ago")

    page.clock.run_for("02:00")
    sync_api.expect(page.locator(".saved")).to_have_text("Saved 3 min ago")


def test_returning_to_the_page_redraws_it(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A sleeping device skips timers, so returning shows the true age."""
    page = new_page()
    page.clock.install(time=site.saved_at + datetime.timedelta(minutes=1))
    page.goto(site.url)
    sync_api.expect(page.locator(".saved")).to_have_text("Saved 1 min ago")

    page.clock.set_system_time(site.saved_at + datetime.timedelta(hours=2))
    page.evaluate("dispatchEvent(new Event('visibilitychange'))")
    sync_api.expect(page.locator(".age")).to_contain_text("2 hours old")


def test_passing_minutes_are_not_announced(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The notice is announced once, though the age in it keeps changing."""
    page = new_page()
    page.clock.install(time=site.saved_at + datetime.timedelta(minutes=31))
    page.goto(site.url)
    status = page.get_by_role("status")
    sync_api.expect(page.locator(".age")).to_contain_text("31 minutes old")
    announced = status.inner_text()

    page.clock.run_for("02:00")

    sync_api.expect(page.locator(".age")).to_contain_text("33 minutes old")
    assert announced == "Work may have moved on since."
    sync_api.expect(status).to_have_text(announced)


@pytest.mark.parametrize(
    "case",
    [
        (1, datetime.timedelta(0), "1 running"),
        (2, datetime.timedelta(0), "2 running"),
        (1, datetime.timedelta(hours=1), "1 was running"),
        (2, datetime.timedelta(hours=1), "2 were running"),
    ],
    ids=["one", "several", "one-old", "several-old"],
)
def test_running_count_in_words(
    tmp_path: pathlib.Path,
    site: conftest.Site,
    new_page: conftest.NewPage,
    case: tuple[int, datetime.timedelta, str],
) -> None:
    """The overview and each run word one task and several correctly."""
    running, passed, words = case
    root = tmp_path / "calm"
    tasks = [
        support.Task(f"Task {number}", models.Event.START)
        for number in range(running)
    ]
    support.save_run(root, "calm", "Calm run", tasks)
    support.export(root, site.folder, "calm")
    page = new_page()
    page.clock.set_fixed_time(site.saved_at + passed)
    page.goto(site.url)

    sync_api.expect(page.locator(".list .head p")).to_contain_text(
        f"{words}, last report"
    )
    sync_api.expect(page.locator(".side .runs .sub")).to_have_text(
        f"0 of {running} done, {words}"
    )

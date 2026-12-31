"""Test what the overview, a run and a task show."""

import pathlib

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import samples
from tests.monitoring.web import server
from tests.monitoring.web import support
from workflow_kit.tracking.state import models


def test_overview_lists_every_blocked_task_first(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """Blocked tasks of all runs lead, each with its run and reason."""
    page = new_page()
    page.goto(site.url)

    sync_api.expect(page.locator(".list h1")).to_have_text("4 tasks need you")
    first = page.locator(".list .group").first
    sync_api.expect(first.locator(".row .name")).to_have_text(
        [
            "Design the address form",
            "Restore last night’s backup",
            "Compare the size of backups",
            "Copy the old backups",
        ]
    )
    sync_api.expect(first.locator(".row .note")).to_have_text(
        [
            "Postcode first?",
            "Read access",
            "Stopped early. Sizes match for 60 days.",
            "No free space",
        ]
    )
    sync_api.expect(first.locator(".row .more")).to_have_text(
        ["and 2 more blockers"]
    )
    sync_api.expect(first.locator(".row .run")).to_have_text(
        [samples.CHECKOUT, *[samples.BACKUPS] * 3]
    )
    sync_api.expect(page.locator(".side .runs .sub")).to_have_text(
        [
            "1 needs you, 2 of 5 done",
            "3 need you, 0 of 3 done",
            "Not started",
        ]
    )
    widths = [
        line.get_attribute("width")
        for line in page.locator(".side .track rect").all()
    ]
    assert widths == ["40%", "0%", "0%"]
    sync_api.expect(page.locator(".done-note")).to_contain_text(
        "does not mean that the work was reviewed or approved"
    )
    assert "Done means that the worker finished" in page.inner_text("body")


def test_run_shows_all_its_tasks_by_status(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A run groups its tasks and counts the finished ones."""
    page = new_page()
    page.goto(site.address(samples.CHECKOUT))

    sync_api.expect(page.locator(".list h1")).to_have_text(samples.CHECKOUT)
    sync_api.expect(page.locator(".head p")).to_have_text(
        "2 of 5 done, last report 8 min ago"
    )
    sync_api.expect(page.locator(".group h2")).to_have_text(
        ["Needs you1", "Running1", "Planned1", "Done2"]
    )
    sync_api.expect(page.locator(".list .row .name")).to_have_text(
        [
            "Design the address form",
            "Build the payment step",
            "Write the release note",
            "Remove the sign-in wall",
            "Store the basket",
        ]
    )


def test_task_shows_its_report(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A task shows its state, blockers, summary, run and report time."""
    page = new_page()
    page.goto(site.address("Restore last night’s backup"))
    report = page.locator(".report")

    sync_api.expect(report.locator(".state")).to_have_text("Blocked")
    sync_api.expect(report.locator(".ask")).to_have_text(
        ["Read access", "A test database", "A time slot"]
    )
    sync_api.expect(report.locator(".body")).to_have_text(
        "The restore stopped."
    )
    sync_api.expect(report.locator("dd a")).to_have_text(samples.BACKUPS)
    sync_api.expect(report.locator("dd").nth(1)).to_contain_text("34 min ago")


@pytest.mark.parametrize(
    ("event", "state"),
    [(models.Event.HANDOFF, "Done"), (models.Event.START, "Running")],
)
def test_task_that_is_not_blocked_shows_its_blockers(
    tmp_path: pathlib.Path,
    watch: conftest.Watch,
    browser: sync_api.Browser,
    event: models.Event,
    state: str,
) -> None:
    """A recorded blocker shows in any state, without asking for a reply."""
    root = tmp_path / "state"
    done = event is models.Event.HANDOFF
    task = support.Task(
        "Ship it",
        event,
        models.Handoff.COMPLETED if done else None,
        summary="Shipped.",
        blockers=("No signing key", "No window"),
    )
    support.save_run(root, "calm", "Calm run", [task])
    support.export(root, tmp_path / "out", "calm")
    with server.served(tmp_path / "out") as url:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(conftest.Site(url, tmp_path / "out").address("Ship it"))
        report = page.locator(".report")

        sync_api.expect(report.locator(".state")).to_have_text(state)
        sync_api.expect(report.locator(".label")).to_contain_text(["Blockers"])
        sync_api.expect(report.locator(".blocker")).to_have_text(
            ["No signing key", "No window"]
        )
        sync_api.expect(report.locator(".ask, .hint")).to_have_count(0)
        page.goto(url)
        sync_api.expect(page.locator(".list h1")).to_have_text(
            "Nothing needs you"
        )
        page.close()
    assert not watch.errors


@pytest.mark.parametrize("width", [390, 900, 1280])
@pytest.mark.parametrize(
    "title",
    [
        None,
        samples.CHECKOUT,
        samples.BACKUPS,
        "Design the address form",
        "Build the payment step",
        "Remove the sign-in wall",
    ],
)
def test_done_is_explained_wherever_it_shows(
    site: conftest.Site,
    new_page: conftest.NewPage,
    width: int,
    title: str | None,
) -> None:
    """One note says what "Done" means, unless nothing shown says "Done"."""
    page = new_page(conftest.Viewer(width=width))
    page.goto(site.address(title) if title else site.url)
    sync_api.expect(page.locator(".pane").first).to_be_visible()

    says_done = "done" in page.inner_text("main").lower()

    sync_api.expect(page.locator(".done-note")).to_have_count(int(says_done))
    if says_done:
        sync_api.expect(page.locator(".done-note")).to_be_visible()


@pytest.mark.parametrize("width", [720, 900, 1119])
def test_done_stays_explained_beside_an_open_task(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """The run's list explains "Done" when a report hides the side column."""
    page = new_page(conftest.Viewer(width=width))
    page.goto(site.address(samples.CHECKOUT))

    page.get_by_role("link", name="Build the payment step").click()

    sync_api.expect(page.locator(".report .state")).to_have_text("Running")
    sync_api.expect(page.locator(".side")).to_have_count(0)
    sync_api.expect(page.locator(".list .group h2").last).to_have_text("Done2")
    sync_api.expect(page.locator(".list .done-note")).to_have_count(1)


def test_each_state_is_worded(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """Every progress value and handoff outcome reads as its own state."""
    page = new_page()
    page.goto(site.url)
    states = {
        "Design the address form": "Decision needed",
        "Restore last night’s backup": "Blocked",
        "Compare the size of backups": "Stopped early",
        "Copy the old backups": "Blocked",
        "Build the payment step": "Running",
        "Write the release note": "Planned",
        "Remove the sign-in wall": "Done",
    }

    for title, state in states.items():
        page.goto(site.address(title))
        sync_api.expect(page.locator(".report .state")).to_have_text(state)


def test_blocked_task_without_a_blocker_shows_its_summary(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """There is no question to wait on, so the summary stands in."""
    page = new_page()
    page.goto(site.address("Compare the size of backups"))
    report = page.locator(".report")

    sync_api.expect(report.locator(".label")).to_have_text(["Latest report"])
    sync_api.expect(report.locator(".body")).to_have_text(
        "Sizes match for 60 days."
    )
    sync_api.expect(report.locator(".hint")).to_have_text(
        "Continue in your coding session, not here."
    )


def test_nothing_needs_you(
    tmp_path: pathlib.Path,
    watch: conftest.Watch,
    browser: sync_api.Browser,
) -> None:
    """Without a blocked task the overview says so and opens running work."""
    root = tmp_path / "state"
    support.save_run(
        root,
        "calm",
        "Calm run",
        [support.Task("Keep going", models.Event.START)],
    )
    support.export(root, tmp_path / "out", "calm")
    with server.served(tmp_path / "out") as url:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(url)

        sync_api.expect(page.locator(".list h1")).to_have_text(
            "Nothing needs you"
        )
        sync_api.expect(page.locator(".group h2")).to_have_text(["Running1"])
        sync_api.expect(page.locator(".side .runs .sub")).to_have_text(
            ["0 of 1 done, 1 running"]
        )
        sync_api.expect(page.locator(".report .title")).to_have_text(
            "Keep going"
        )
        page.close()
    assert not watch.errors

"""Test the words, groups and reports of runs with states."""

from collections.abc import Iterator
import json
import pathlib

from playwright import sync_api
import pytest

from tests.monitoring import step_samples
from tests.monitoring.web import conftest
from tests.monitoring.web import measure
from tests.monitoring.web import server
from tests.monitoring.web import support

_NEW_NOTE = (
    "Done means that the worker finished. Accepted means that the session "
    "says it checked the result. Approvals show what the session recorded, "
    "not proof of who answered."
)
_OLD_NOTE = (
    "Done means that the worker finished. It does not mean that the work was "
    "reviewed or approved."
)


@pytest.fixture
def site(
    states_root: pathlib.Path, tmp_path: pathlib.Path
) -> Iterator[conftest.Site]:
    """Export the runs with states, in place of the runs without them."""
    folder = tmp_path / "out"
    support.export(states_root, folder, *step_samples.RUNS)
    with server.served(folder) as url:
        yield conftest.Site(url, folder)


def _open(page: sync_api.Page, address: str) -> None:
    page.goto(address)
    sync_api.expect(page.locator(".pane, .plain").first).to_be_visible()


def _groups(page: sync_api.Page) -> dict[str, dict[str, str]]:
    """Read each group of the list.

    Returns:
        The note of each task, by group heading and task title.
    """
    return {
        group.locator("h2").inner_text().rstrip("0123456789\n "): {
            row.locator(".name").inner_text(): " ".join(
                row.locator(".note").all_inner_texts()
            )
            for row in group.locator(".row").all()
        }
        for group in page.locator(".list .group").all()
    }


_CHECKOUT = {
    "Needs you": {
        "Approve the release to one store": (
            "Your approval: Commit 5a80c21 for the store in Oslo only. Checks "
            "passed and the review has no open findings."
        ),
        "Agree on the words of the payment page": (
            "Which wording should the button have?"
        ),
    },
    "Running": {
        "Check the journey with a screen reader": (
            "The basket is done. Payment is next."
        ),
    },
    "Ready": {"Write the release note": ""},
    "Planned": {"Release guest checkout to one store": ""},
    "Done": {
        "Approve the pilot in one store": "Approved early",
        "Approve paying with a wallet": "Declined",
        "Send receipts to guests by email": "",
    },
    "Accepted": {
        "Plan guest checkout": "",
        "Approve the plan": "Approved",
        "Approve the ticket plan": "Approved by the orchestrator",
    },
    "Cancelled": {
        "Approve a loyalty card": "",
        "Sell gift cards to guests": "",
    },
}
_SEARCH = {
    "Running": {
        "Build the index for products": "Fixing words with accents.",
    },
    "Planned": {"Approve the new results page": "Out of date"},
    "Done": {
        "Measure the size of the index": "Out of date",
        "Review the results page": "Changes requested",
        "Review the speed test": "Review blocked",
        "Review the accented words": "Review pending",
    },
    "Accepted": {"Review the payment step": ""},
}


@pytest.mark.parametrize(
    ("run", "groups", "summary"),
    [
        (step_samples.CHECKOUT, _CHECKOUT, "6 of 13 done"),
        (step_samples.SEARCH, _SEARCH, "5 of 7 done"),
    ],
)
def test_each_task_has_its_group_and_words(
    site: conftest.Site,
    new_page: conftest.NewPage,
    run: str,
    groups: dict[str, dict[str, str]],
    summary: str,
) -> None:
    """Groups come in order, and a state shows where the group omits it."""
    page = new_page(conftest.Viewer(width=900))
    _open(page, site.address(run))

    shown = _groups(page)
    assert list(shown) == list(groups)
    assert shown == groups
    sync_api.expect(page.locator(".list .head p")).to_contain_text(summary)
    sync_api.expect(page.locator(".side .done-note")).to_have_text(_NEW_NOTE)


def test_overview_counts_a_requested_approval(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A requested approval needs the reader."""
    page = new_page()
    _open(page, site.url)

    sync_api.expect(page.locator(".list h1")).to_have_text("2 tasks need you")
    sync_api.expect(page.locator(".list .head p")).to_contain_text("3 running")
    sync_api.expect(page.locator(".side .runs .sub").first).to_contain_text(
        "2 need you, 6 of 13 done"
    )


@pytest.mark.parametrize(
    ("title", "state", "labels"),
    [
        (
            "Approve the release to one store",
            "Waiting for your approval",
            ["Your approval is asked for"],
        ),
        ("Approve the plan", "Approved", ["Covers"]),
        ("Approve paying with a wallet", "Declined", ["Covers"]),
        ("Plan guest checkout", "Accepted", ["Result"]),
        ("Write the release note", "Ready", ["Latest report"]),
        ("Sell gift cards to guests", "Cancelled", ["Latest report"]),
        ("Approve a loyalty card", "Cancelled", []),
        ("Approve the new results page", "Out of date", ["Covers"]),
    ],
)
def test_report_gives_the_state_and_coverage(
    site: conftest.Site,
    new_page: conftest.NewPage,
    title: str,
    state: str,
    labels: list[str],
) -> None:
    """A report names the state, and says what an approval covers."""
    page = new_page(conftest.Viewer(width=390))
    _open(page, site.address(title))

    sync_api.expect(page.locator(".report .state")).to_have_text(state)
    assert page.locator(".report .label").all_text_contents() == labels
    when = page.locator(".report dt").nth(1)
    if title.startswith("Approve"):
        sync_api.expect(when).to_have_text("Recorded")
    else:
        sync_api.expect(when).not_to_have_text(["Recorded"])
    finished = state in ("Approved", "Declined", "Accepted")
    sync_api.expect(page.locator(".report .done-note")).to_have_text(
        [_NEW_NOTE] if finished else []
    )
    hint = page.locator(".report .hint")
    sync_api.expect(hint).to_have_count(int(state.startswith("Waiting")))


_CANCELLED = "Sell gift cards to guests"


def test_old_copy_says_was_waiting(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """Old data does not claim that the session still waits."""
    page = new_page()
    page.clock.set_fixed_time("2999-01-01T00:00:00Z")
    _open(page, site.address("Approve the release to one store"))

    sync_api.expect(page.locator(".report .state")).to_have_text(
        "Was waiting for your approval"
    )
    _open(page, site.address(step_samples.CHECKOUT))
    ready = page.locator(".list h2").filter(has_text="Was ready")
    sync_api.expect(ready).to_have_count(1)


def test_waiting_approval_opens_beside_the_overview(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """What needs the reader opens without leaving the overview."""
    page = new_page(conftest.Viewer(width=900))
    _open(page, site.address("Approve the release to one store"))

    sync_api.expect(page.locator(".list h1")).to_have_text("2 tasks need you")


def test_note_shows_once_beside_an_approved_report(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """The report explains its state, so the list does not repeat it."""
    page = new_page(conftest.Viewer(width=900))
    _open(page, site.address("Approve the plan"))

    sync_api.expect(page.locator(".done-note")).to_have_text([_NEW_NOTE])


@pytest.mark.parametrize("state", ["cancelled", "out of date"])
def test_one_saved_step_is_enough_for_the_new_note(
    states_root: pathlib.Path,
    site: conftest.Site,
    new_page: conftest.NewPage,
    state: str,
) -> None:
    """Such a run is explained, and does not read as if nothing happened."""
    support.export(states_root, site.folder, "help")
    data = json.loads((site.folder / "data.json").read_bytes())
    tasks = data["runs"][0]["tasks"]
    for task in tasks:
        task.update(state="planned", progress="planned")
    tasks[0]["state"] = state
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page(conftest.Viewer(width=900))
    _open(page, site.address(step_samples.HELP))

    sync_api.expect(page.locator(".side .done-note")).to_have_text(_NEW_NOTE)
    sync_api.expect(page.locator(".side .runs .sub")).to_have_text(
        "0 of 3 done"
    )


def test_runs_without_saved_steps_keep_their_note(
    states_root: pathlib.Path,
    site: conftest.Site,
    new_page: conftest.NewPage,
) -> None:
    """A page of runs without states shows what it showed before."""
    support.export(states_root, site.folder, "help")
    page = new_page(conftest.Viewer(width=900))
    _open(page, site.address(step_samples.HELP))

    sync_api.expect(page.locator(".side .done-note")).to_have_text(_OLD_NOTE)
    assert list(_groups(page)) == ["Running", "Planned", "Done"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("state", "finished"),
        ("state", 1),
        ("approval", "yes"),
        ("approval", None),
        ("covers", None),
    ],
)
def test_damaged_values_show_the_message(
    site: conftest.Site,
    new_page: conftest.NewPage,
    field: str,
    value: object,
) -> None:
    """An unknown or wrong value shows nothing from the data."""
    data = json.loads((site.folder / "data.json").read_bytes())
    data["runs"][0]["tasks"][0][field] = value
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page()
    _open(page, site.url)

    sync_api.expect(page.locator(".plain")).to_contain_text("damaged")


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [320, 390, 768, 1280, 1600, 2560])
def test_states_fit_and_pass_axe(
    site: conftest.Site,
    new_page: conftest.NewPage,
    width: int,
    dark: bool,
) -> None:
    """No violation and no sideways scrolling in any new view."""
    page = new_page(conftest.Viewer(width=width, dark=dark, calm=True))
    for title in (
        step_samples.CHECKOUT,
        step_samples.SEARCH,
        "Approve the release to one store",
        "Approve the ticket plan",
    ):
        _open(page, site.address(title))
        assert measure.violations(page) == []
        assert measure.probe(page, "sideways()") == []


@pytest.mark.parametrize("width", [320, 1280])
def test_states_at_200_percent(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """Larger text in a new view means no sideways scrolling."""
    page = new_page(conftest.Viewer(width=width, calm=True))
    session = page.context.new_cdp_session(page)
    session.send("Page.enable")
    session.send("Page.setFontSizes", {"fontSizes": {"standard": 32}})
    for title in (step_samples.CHECKOUT, "Approve the release to one store"):
        _open(page, site.address(title))
        assert measure.probe(page, "sideways()") == []
        assert measure.violations(page) == []


@pytest.mark.parametrize("touch", [False, True])
def test_keyboard_and_targets_in_new_groups(
    site: conftest.Site, new_page: conftest.NewPage, touch: bool
) -> None:
    """Every row of every group takes focus and is large enough."""
    page = new_page(conftest.Viewer(touch=touch))
    _open(page, site.address(step_samples.CHECKOUT))
    assert measure.probe(page, f"small({44 if touch else 24})") == []

    rows = page.locator(".list .row")
    rows.first.focus()
    for number in range(1, rows.count()):
        page.keyboard.press("ArrowDown")
        sync_api.expect(rows.nth(number)).to_be_focused()
    page.keyboard.press("Enter")
    sync_api.expect(page.locator(".report .title")).to_have_text(_CANCELLED)

"""Test screen sizes, larger text and accessibility."""

import json

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import measure
from tests.monitoring.web import samples

_WIDTHS = (320, 390, 768, 1280, 1600, 2560)
_LONG = "Unbroken" * 30


def _stretch(site: conftest.Site) -> None:
    """Give the first run 200 tasks and every text a very long word."""
    data = json.loads((site.folder / "data.json").read_bytes())
    for run in data["runs"]:
        run["title"] = f"{run['title']} {_LONG}"
        for task in run["tasks"]:
            task["title"] = f"{task['title']} {_LONG}"
            task["summary"] = _LONG
            task["blockers"] = [_LONG for _ in task["blockers"]]
    tasks = data["runs"][0]["tasks"]
    data["runs"][0]["tasks"] = [
        {**tasks[number % len(tasks)], "key": f"{number:012x}"}
        for number in range(200)
    ]
    (site.folder / "data.json").write_text(json.dumps(data))


def _open(page: sync_api.Page, address: str) -> None:
    page.goto(address)
    sync_api.expect(page.locator(".pane, .plain").first).to_be_visible()


def _panes(width: int) -> int:
    if width < 720:
        return 1
    return 2 if width < 1120 else 3


@pytest.mark.parametrize("width", _WIDTHS)
def test_panes_fit_the_width(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """One, two or three panes show, and nothing scrolls sideways."""
    _stretch(site)
    page = new_page(conftest.Viewer(width=width))
    _open(page, site.url)

    assert measure.probe(page, "panes()") == _panes(width)
    assert measure.probe(page, "sideways()") == []
    run = site.runs[0]["key"]
    for address in (f"#run-{run}", f"#run-{run}-task-{2:012x}"):
        page.goto(f"{site.url}{address}")
        sync_api.expect(page.locator(".pane").first).to_be_visible()
        assert measure.probe(page, "sideways()") == []
    assert measure.probe(page, "panes()") == _panes(width)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", _WIDTHS)
def test_no_violations_at_any_width(
    site: conftest.Site, new_page: conftest.NewPage, width: int, dark: bool
) -> None:
    """Axe finds nothing on the overview in either theme."""
    page = new_page(conftest.Viewer(width=width, dark=dark))
    _open(page, site.url)

    assert measure.violations(page) == []


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [390, 768, 1280])
@pytest.mark.parametrize(
    "title",
    [samples.CHECKOUT, "Design the address form", "Remove the sign-in wall"],
)
def test_no_violations_in_runs_and_tasks(
    site: conftest.Site,
    new_page: conftest.NewPage,
    title: str,
    viewer: conftest.Viewer,
) -> None:
    """Axe finds nothing on a run or a task."""
    page = new_page(viewer)
    _open(page, site.address(title))

    assert measure.violations(page) == []


@pytest.fixture
def viewer(width: int, dark: bool) -> conftest.Viewer:
    """Combine the width and theme of one test case.

    Returns:
        The reader's device.
    """
    return conftest.Viewer(width=width, dark=dark)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", [390, 1280])
def test_no_violations_on_old_or_damaged_data(
    site: conftest.Site,
    new_page: conftest.NewPage,
    viewer: conftest.Viewer,
) -> None:
    """Axe finds nothing on the age notice or a message screen."""
    page = new_page(viewer)
    page.clock.set_fixed_time("2999-01-01T00:00:00Z")
    _open(page, site.url)
    sync_api.expect(page.locator(".notice")).to_be_visible()
    assert measure.violations(page) == []

    (site.folder / "data.json").write_text("{")
    page.reload()
    sync_api.expect(page.locator(".plain")).to_be_visible()
    assert measure.violations(page) == []


def _double_text(page: sync_api.Page) -> None:
    session = page.context.new_cdp_session(page)
    session.send("Page.enable")
    session.send("Page.setFontSizes", {"fontSizes": {"standard": 32}})


@pytest.mark.parametrize("width", [320, 1280])
def test_text_at_200_percent(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """Larger text means fewer panes, never sideways scrolling."""
    _stretch(site)
    page = new_page(conftest.Viewer(width=width))
    _double_text(page)
    _open(page, site.url)

    root = "getComputedStyle(document.documentElement).fontSize"
    assert page.evaluate(root) == "32px"
    assert measure.probe(page, "panes()") == 1
    assert measure.probe(page, "sideways()") == []
    assert measure.violations(page) == []
    page.goto(f"{site.url}#run-{site.runs[0]['key']}")
    assert measure.probe(page, "sideways()") == []


@pytest.mark.parametrize("width", [320, 1280])
def test_report_at_200_percent(
    site: conftest.Site, new_page: conftest.NewPage, width: int
) -> None:
    """A report and the age notice fit with larger text."""
    page = new_page(conftest.Viewer(width=width))
    _double_text(page)
    page.clock.set_fixed_time("2999-01-01T00:00:00Z")
    _open(page, site.address("Design the address form"))

    sync_api.expect(page.locator(".report .ask")).to_be_visible()
    assert measure.probe(page, "sideways()") == []
    assert measure.violations(page) == []


@pytest.mark.parametrize(
    ("width", "touch", "size"),
    [(1280, False, 24), (390, False, 24), (1280, True, 44), (390, True, 44)],
)
def test_control_size(
    site: conftest.Site,
    new_page: conftest.NewPage,
    width: int,
    touch: bool,
    size: int,
) -> None:
    """Targets are large enough, and larger on touch screens."""
    page = new_page(conftest.Viewer(width=width, touch=touch))
    for title in (samples.CHECKOUT, "Design the address form"):
        _open(page, site.address(title))
        assert measure.probe(page, f"small({size})") == []
    _open(page, site.url)
    assert measure.probe(page, f"small({size})") == []


@pytest.mark.parametrize("calm", [True, False])
def test_motion_stops_when_asked(
    site: conftest.Site, new_page: conftest.NewPage, calm: bool
) -> None:
    """Nothing fades or slides for a reader who asks for less motion."""
    page = new_page(conftest.Viewer(calm=calm))
    _open(page, site.url)
    page.locator(".list .row").nth(1).click()
    sync_api.expect(page.locator(".report .state")).to_have_text("Blocked")

    moving = measure.probe(page, "moving()")
    assert (moving == 0) is calm


def test_each_status_has_its_own_sign_and_words(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """No status is shown by color alone."""
    page = new_page()
    _open(page, site.address(samples.CHECKOUT))

    signs = measure.probe(page, "signs()")
    assert isinstance(signs, dict)
    assert set(signs) == {"blocked", "running", "planned", "done"}
    assert len(set(signs.values())) == 4
    for heading in page.locator(".group h2").all():
        assert heading.locator(".mark").count() == 1
        sync_api.expect(heading).not_to_have_text("")


def test_focus_stays_put_on_load(
    site: conftest.Site, new_page: conftest.NewPage
) -> None:
    """A report that opens by itself does not take the focus."""
    page = new_page()
    _open(page, site.url)

    sync_api.expect(page.locator(".report .title")).to_have_text(
        "Design the address form"
    )
    assert page.evaluate("document.activeElement.tagName") == "BODY"

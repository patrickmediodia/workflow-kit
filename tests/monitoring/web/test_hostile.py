"""Test that report text never becomes more than text."""

import json
import pathlib

from playwright import sync_api
import pytest

from tests.monitoring.web import conftest
from tests.monitoring.web import server
from tests.monitoring.web import support
from workflow_kit.tracking.state import models

_HOSTILE = (
    "<script>alert(1)</script>",
    '<img src="https://example.com/x.png" onerror="alert(2)">',
    '<a href="javascript:alert(3)">open</a>',
    "javascript:alert(4)",
    '"><svg onload=alert(5)>',
    "${alert(6)} <!--lit$--> https://example.com/",
)


@pytest.mark.parametrize("text", _HOSTILE)
def test_hostile_text_shows_as_written(
    tmp_path: pathlib.Path,
    browser: sync_api.Browser,
    new_page: conftest.NewPage,
    site: conftest.Site,
    text: str,
) -> None:
    """Markup, script and links in every text field do nothing."""
    data = site.data
    runs = data["runs"]
    assert isinstance(runs, list)
    for run in runs:
        run["title"] = text
        for task in run["tasks"]:
            task["title"] = text
            task["summary"] = f"{text}\n  second line"
            task["blockers"] = [text, text]
    (site.folder / "data.json").write_text(json.dumps(data))
    page = new_page()
    page.goto(site.url)
    sync_api.expect(page.locator(".list h1")).to_be_visible()

    for locator in (".side .runs .name", ".list .row .name", ".report dd a"):
        assert set(page.locator(locator).all_inner_texts()) == {text}
    assert page.locator(".report .title").inner_text() == text
    assert page.locator(".report .ask").all_inner_texts() == [text, text]
    assert page.locator(".report .body").inner_text() == (
        f"{text}\n  second line"
    )
    page.locator(".report .body").click()
    assert not page.locator("main :is(script, img, iframe)").count()
    links = page.locator("a").evaluate_all(
        "links => links.map(link => link.getAttribute('href'))"
    )
    assert all(str(link).startswith("#") for link in links)


def test_exported_hostile_text(
    tmp_path: pathlib.Path,
    browser: sync_api.Browser,
    watch: conftest.Watch,
) -> None:
    """The real export carries the text to the page unchanged."""
    text = "<b onclick=alert(1)>bold</b> & javascript:alert(2)"
    root = tmp_path / "state"
    support.save_run(
        root,
        "hostile",
        text,
        [
            support.Task(
                text,
                models.Event.BLOCK,
                summary=text,
                blockers=(text,),
            )
        ],
    )
    support.export(root, tmp_path / "out", "hostile")
    with server.served(tmp_path / "out") as url:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.on("dialog", lambda dialog: watch.errors.append(dialog.message))
        page.goto(url)

        for locator in (".side .runs .name", ".row .name", ".report .ask"):
            sync_api.expect(page.locator(locator)).to_have_text(text)
        sync_api.expect(page.locator(".report .body")).to_have_text(text)
        assert not page.locator("main b").count()
        page.close()
    assert not watch.errors

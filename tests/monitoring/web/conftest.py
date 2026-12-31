"""A real browser and pages that may load only their own files."""

from collections.abc import Iterator
import dataclasses
import datetime
import json
import pathlib
import typing

from playwright import sync_api
import pytest

from tests.monitoring.web import samples
from tests.monitoring.web import server
from tests.monitoring.web import support


class Task(typing.TypedDict):
    """The parts of an exported task that the tests read."""

    key: str
    title: str
    summary: str
    blockers: list[str]


class Run(typing.TypedDict):
    """The parts of an exported run that the tests read."""

    key: str
    title: str
    tasks: list[Task]


@dataclasses.dataclass(frozen=True)
class Site:
    """A served export of made-up runs."""

    url: str
    folder: pathlib.Path

    @property
    def data(self) -> dict[str, object]:
        """The exported data."""
        value: dict[str, object] = json.loads(
            (self.folder / "data.json").read_bytes()
        )
        return value

    @property
    def saved_at(self) -> datetime.datetime:
        """When the export read the runs."""
        return datetime.datetime.fromisoformat(str(self.data["saved_at"]))

    @property
    def runs(self) -> list[Run]:
        """The exported runs."""
        runs: list[Run] = json.loads((self.folder / "data.json").read_bytes())[
            "runs"
        ]
        return runs

    def address(self, title: str) -> str:
        """Find the address of the run or task with a title.

        Returns:
            The full address.

        Raises:
            LookupError: No run or task has the title.
        """
        for run in self.runs:
            if run["title"] == title:
                return f"{self.url}#run-{run['key']}"
            for task in run["tasks"]:
                if task["title"] == title:
                    return f"{self.url}#run-{run['key']}-task-{task['key']}"
        raise LookupError(title)


@dataclasses.dataclass(frozen=True)
class Viewer:
    """How one reader's device shows the page."""

    width: int = 1280
    height: int = 800
    dark: bool = False
    touch: bool = False
    calm: bool = False


@pytest.fixture(scope="package")
def browser() -> Iterator[sync_api.Browser]:
    """Start Chromium for the browser tests."""
    with sync_api.sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def site(tmp_path: pathlib.Path) -> Iterator[Site]:
    """Export the made-up runs with the real command and serve them."""
    root = tmp_path / "state"
    folder = tmp_path / "out"
    support.export(root, folder, *samples.save(root))
    with server.served(folder) as url:
        yield Site(url, folder)


@dataclasses.dataclass
class Watch:
    """What the pages of one test did that they should not have."""

    hosts: list[str] = dataclasses.field(default_factory=list)
    outside: list[str] = dataclasses.field(default_factory=list)
    errors: list[str] = dataclasses.field(default_factory=list)


def _watch(page: sync_api.Page, url: str, watch: Watch) -> None:
    def request(sent: sync_api.Request) -> None:
        if not sent.url.startswith((url, *watch.hosts)):
            watch.outside.append(sent.url)

    def console(message: sync_api.ConsoleMessage) -> None:
        if message.type == "error":
            watch.errors.append(message.text)

    page.on("request", request)
    page.on("console", console)
    page.on("pageerror", lambda error: watch.errors.append(str(error)))
    page.on("dialog", lambda dialog: watch.errors.append(dialog.message))


@pytest.fixture
def watch() -> Watch:
    """Collect outside requests and errors, checked after the test.

    Returns:
        The record that the pages of the test write to.
    """
    return Watch()


class NewPage(typing.Protocol):
    """Makes a checked page for one reader."""

    def __call__(self, viewer: Viewer = ...) -> sync_api.Page:
        """Open an empty page."""


@pytest.fixture
def new_page(
    browser: sync_api.Browser, site: Site, watch: Watch
) -> Iterator[NewPage]:
    """Make pages that are checked for outside requests and errors."""
    contexts: list[sync_api.BrowserContext] = []

    def make(viewer: Viewer = Viewer()) -> sync_api.Page:
        context = browser.new_context(
            viewport={"width": viewer.width, "height": viewer.height},
            color_scheme="dark" if viewer.dark else "light",
            has_touch=viewer.touch,
            is_mobile=viewer.touch,
            reduced_motion="reduce" if viewer.calm else "no-preference",
        )
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(5000)
        _watch(page, site.url, watch)
        return page

    yield make
    for context in contexts:
        context.close()
    assert not watch.outside
    assert not watch.errors

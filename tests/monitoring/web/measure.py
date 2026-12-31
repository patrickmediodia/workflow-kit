"""Measure a shown page, with the probes and axe."""

import pathlib

from playwright import sync_api

_HERE = pathlib.Path(__file__).parent
_PROBES = _HERE / "probes.js"
_AXE = _HERE.parents[2] / "node_modules/axe-core/axe.min.js"


def probe(page: sync_api.Page, call: str) -> object:
    """Run one probe on a page.

    Returns:
        What the probe found.
    """
    page.evaluate(_PROBES.read_text())
    result: object = page.evaluate(f"probes.{call}")
    return result


def violations(page: sync_api.Page) -> object:
    """List what axe can detect against WCAG 2.2 level AA.

    Returns:
        One entry for each violated rule.
    """
    assert _AXE.is_file(), "axe-core is missing. Run: npm ci"
    page.evaluate(_AXE.read_text())
    return probe(page, "violations()")

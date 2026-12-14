"""Temporary CI probe."""


def test_probe_fails() -> None:
    """Fail on purpose."""
    assert "actual".upper() == "expected"

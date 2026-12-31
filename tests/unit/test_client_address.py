import pytest

from rolefit.middlewares.request_limits import get_client_address


def make_scope(forwarded: str | None) -> dict:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return {"type": "http", "headers": headers, "client": ("10.0.0.1", 1234)}


@pytest.mark.parametrize(
    ("forwarded", "hops", "expected"),
    [
        ("1.1.1.1", 0, "10.0.0.1"),
        ("spoofed, 2.2.2.2", 1, "2.2.2.2"),
        ("spoofed, 2.2.2.2, 3.3.3.3", 2, "2.2.2.2"),
        ("2.2.2.2", 2, "10.0.0.1"),
        (None, 1, "10.0.0.1"),
    ],
)
def test_only_addresses_added_by_trusted_proxies_are_used(forwarded, hops, expected):
    assert get_client_address(make_scope(forwarded), hops) == expected


def test_missing_client_is_handled():
    scope = {"type": "http", "headers": [], "client": None}

    assert get_client_address(scope, 0) == "unknown"

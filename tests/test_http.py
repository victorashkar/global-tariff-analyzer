import io
import urllib.error

import pytest

from tariffatlas.sources import http


def failing(error, calls):
    def opener(request, timeout):
        calls.append(request.full_url)
        raise error
    return opener


def test_client_errors_are_not_retried():
    calls = []
    error = urllib.error.HTTPError("http://x", 404, "no", {}, None)
    with pytest.raises(http.FetchError, match="404"):
        http.get("http://x", retries=3, opener=failing(error, calls))
    assert len(calls) == 1


def test_network_errors_are_retried_then_reported():
    calls = []
    with pytest.raises(http.FetchError, match="could not be read"):
        http.get("http://x", retries=2, opener=failing(OSError("down"), calls))
    assert len(calls) == 3


def test_success_strips_byte_order_mark():
    text = http.get_text("http://x", opener=lambda r, timeout: io.BytesIO(b"\xef\xbb\xbfok"))
    assert text == "ok"


def test_user_agent_carries_no_personal_details():
    assert "@" not in http.USER_AGENT

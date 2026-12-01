"""Small HTTP helper: a generic user agent, a timeout, retries, and a pause between calls."""
import time
import urllib.error
import urllib.request

USER_AGENT = "global-tariff-analyzer/0.1 (public data refresh)"


class FetchError(Exception):
    """A source could not be read. The message is safe to show to a user."""


def get(url, timeout=60, retries=2, pause=0.0, opener=urllib.request.urlopen):
    """Return the response body as bytes, or raise FetchError.

    4xx answers are not retried: the server understood and refused.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last = None
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(min(2 ** attempt, 8) * (pause or 0.01))
        try:
            with opener(request, timeout=timeout) as response:
                body = response.read()
            if pause:
                time.sleep(pause)
            return body
        except urllib.error.HTTPError as exc:
            last = "HTTP %s" % exc.code
            if 400 <= exc.code < 500 and exc.code != 429:
                break
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = "%s: %s" % (type(exc).__name__, exc)
    raise FetchError("%s could not be read (%s)" % (url, last))


def get_text(url, **kwargs):
    return get(url, **kwargs).decode("utf-8-sig", "replace")

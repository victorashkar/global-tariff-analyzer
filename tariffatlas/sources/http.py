"""Small HTTP helper: a generic user agent, a timeout, retries, and a pause between calls."""
import time
import urllib.error
import urllib.request

USER_AGENT = "global-tariff-analyzer/0.1 (public data refresh)"


class FetchError(Exception):
    """A source could not be read. The message is safe to show to a user."""


def get(url, timeout=60, retries=2, pause=0.0, opener=urllib.request.urlopen, agent=USER_AGENT, headers=None):
    """Return the response body as bytes, or raise FetchError.

    4xx answers are not retried: the server understood and refused. agent=None sends Python's own default user
    agent instead of ours (www.usitc.gov's file archive answers 403 to ours and 200 to that one). headers are sent
    besides (the Publications Office answers a CELEX address with the act's XHTML only when asked for it).
    """
    sent = dict(headers or {})
    if agent:
        sent["User-Agent"] = agent
    request = urllib.request.Request(url, headers=sent)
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


def exists(url, timeout=60, opener=urllib.request.urlopen):
    """True when a HEAD request for url is answered 200, False when it is answered 404 or 403; FetchError when it
    cannot be asked at all, so that a network failure is not taken for a missing file."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
    try:
        with opener(request, timeout=timeout) as response:
            return response.status == 200
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            return False
        raise FetchError("%s could not be asked (HTTP %s)" % (url, exc.code))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise FetchError("%s could not be asked (%s: %s)" % (url, type(exc).__name__, exc))

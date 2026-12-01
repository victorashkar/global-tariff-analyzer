"""Live headlines from free public feeds, each with its own clear state.

States: live (just fetched), cached (fetched a short while ago), stale (the feed failed,
older headlines are shown with their age), error (the feed failed and nothing is cached).
A feed that fails never hides the others and is never filled with sample text.
"""
import datetime
import email.utils
import html
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from defusedxml import ElementTree

from .sources import fedreg, http

FEEDS = (
    {"id": "fedreg", "name": "Federal Register, documents that mention tariffs", "kind": "fedreg",
     "site": "https://www.federalregister.gov/"},
    {"id": "ustr", "name": "Office of the US Trade Representative", "kind": "rss",
     "url": "https://ustr.gov/rss.xml", "site": "https://ustr.gov/"},
    {"id": "wto", "name": "World Trade Organization", "kind": "rss",
     "url": "https://www.wto.org/library/rss/latest_news_e.xml", "site": "https://www.wto.org/"},
)
# No free public feed was found, so these are named and left empty.
STUBS = (
    {"name": "Newswires (Reuters, Bloomberg and others)", "why": "Paid licence; no free feed."},
    {"name": "Company statements on tariffs", "why": "No single free public feed."},
    {"name": "WTO Timeseries and Tariff Download API", "why": "Needs a registered key; this app uses none."},
)
FRESH_SECONDS = 600
TIMEOUT = 8
LIMIT = 12
RELEVANT = re.compile(r"tariff|dut(y|ies)|trade|import|export|customs|section (301|232|122|338)|wto", re.I)


def plain(text, limit=280):
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text or "")))).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def safe_link(url):
    """Only web links are passed to the page; a feed cannot inject javascript: addresses."""
    url = (url or "").strip()
    return url if re.match(r"https?://", url) else ""


def iso_date(text):
    text = (text or "").strip()
    try:
        return email.utils.parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError, IndexError):
        match = re.match(r"\d{4}-\d{2}-\d{2}", text)
        return match.group(0) if match else ""


def parse_rss(text):
    items = []
    for node in ElementTree.fromstring(text).iter("item"):
        def field(name):
            return node.findtext(name) or ""
        items.append({"title": plain(field("title")), "link": safe_link(field("link")),
                      "date": iso_date(field("pubDate")), "summary": plain(field("description"))})
    return [i for i in items if i["title"]]


def parse_fedreg(text):
    results, _ = fedreg.parse_search(text)
    return [{"title": d["title"], "link": safe_link(d["html_url"]), "date": d["publication_date"],
             "summary": plain(d.get("abstract"))} for d in results]


def feed_url(feed, today=None):
    if feed["kind"] == "rss":
        return feed["url"]
    since = ((today or datetime.date.today()) - datetime.timedelta(days=60)).isoformat()
    query = (("conditions[term]", '"tariff" "Harmonized Tariff Schedule"'),)
    return fedreg.search_url(query, per_page=20, since=since)


class NewsDesk:
    def __init__(self, fetch=None, clock=time.time, feeds=FEEDS):
        self._fetch = fetch or (lambda url: http.get_text(url, timeout=TIMEOUT, retries=0))
        self._clock, self._feeds = clock, feeds
        self._cache, self._lock = {}, threading.Lock()

    def _load(self, feed):
        text = self._fetch(feed_url(feed))
        items = parse_rss(text) if feed["kind"] == "rss" else parse_fedreg(text)
        relevant = [i for i in items if RELEVANT.search(i["title"] + " " + i["summary"])]
        # Feeds are not always in date order; undated items go last.
        return sorted(relevant, key=lambda i: i["date"], reverse=True)[:LIMIT]

    def read(self, feed):
        now = self._clock()
        with self._lock:
            saved = self._cache.get(feed["id"])
        base = {"id": feed["id"], "name": feed["name"], "site": feed["site"]}
        if saved and now - saved[0] < FRESH_SECONDS:
            return dict(base, state="cached", items=saved[1], age_minutes=int((now - saved[0]) / 60), error="")
        try:
            items = self._load(feed)
        except Exception as exc:                     # any broken feed must not break the page
            message = "The feed could not be read (%s)." % type(exc).__name__
            if saved:
                return dict(base, state="stale", items=saved[1],
                            age_minutes=int((now - saved[0]) / 60), error=message)
            return dict(base, state="error", items=[], age_minutes=None, error=message)
        with self._lock:
            self._cache[feed["id"]] = (now, items)
        return dict(base, state="live", items=items, age_minutes=0, error="")

    def read_all(self):
        with ThreadPoolExecutor(max_workers=len(self._feeds)) as pool:
            feeds = list(pool.map(self.read, self._feeds))
        failed = [f for f in feeds if f["state"] in ("error", "stale")]
        overall = "offline" if len(failed) == len(feeds) else "partial" if failed else "ok"
        return {"overall": overall, "feeds": feeds, "stubs": list(STUBS)}

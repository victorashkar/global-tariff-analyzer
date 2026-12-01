import json

from tariffatlas import news
from tariffatlas.sources.http import FetchError

RSS = """<rss><channel>
<item><title>New tariff &amp;amp; rule</title><link>https://example.org/a</link>
<pubDate>Tue, 24 Nov 2026 10:00:00 +0000</pubDate><description>&lt;p&gt;On imports&lt;/p&gt;</description></item>
<item><title>Trade talks</title><link>javascript:alert(1)</link><pubDate>bad</pubDate></item>
<item><title>Staff picnic</title><link>https://example.org/c</link></item>
</channel></rss>"""
FR = json.dumps({"results": [{"title": "Tariff notice", "html_url": "https://www.federalregister.gov/x",
                              "publication_date": "2026-11-30", "abstract": None}], "total_pages": 1})


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def fetch_ok(url):
    return FR if "federalregister" in url else RSS


def fetch_down(url):
    raise FetchError("no network")


def test_rss_text_is_cleaned_and_bad_links_dropped():
    first, second, _ = news.parse_rss(RSS)
    assert first == {"title": "New tariff & rule", "link": "https://example.org/a",
                     "date": "2026-11-24", "summary": "On imports"}
    assert second["link"] == "" and second["date"] == ""


def test_off_topic_items_are_filtered_out():
    desk = news.NewsDesk(fetch=fetch_ok)
    feed = desk.read(news.FEEDS[1])
    assert feed["state"] == "live"
    assert [i["title"] for i in feed["items"]] == ["New tariff & rule", "Trade talks"]


def test_second_read_is_cached_and_expires():
    clock, calls = Clock(), []

    def fetch(url):
        calls.append(url)
        return RSS
    desk = news.NewsDesk(fetch=fetch, clock=clock)
    desk.read(news.FEEDS[1])
    clock.now += 120
    again = desk.read(news.FEEDS[1])
    assert again["state"] == "cached" and again["age_minutes"] == 2 and len(calls) == 1
    clock.now += news.FRESH_SECONDS
    assert desk.read(news.FEEDS[1])["state"] == "live" and len(calls) == 2


def test_offline_with_nothing_cached_says_so_and_shows_no_items():
    result = news.NewsDesk(fetch=fetch_down).read_all()
    assert result["overall"] == "offline"
    for feed in result["feeds"]:
        assert feed["state"] == "error" and feed["items"] == [] and feed["error"]


def test_offline_after_a_good_read_shows_old_items_with_their_age():
    clock, up = Clock(), [True]
    desk = news.NewsDesk(fetch=lambda url: fetch_ok(url) if up[0] else fetch_down(url), clock=clock)
    desk.read_all()
    up[0] = False
    clock.now += 3600
    result = desk.read_all()
    assert result["overall"] == "offline"
    assert all(f["state"] == "stale" and f["age_minutes"] == 60 and f["items"] for f in result["feeds"])


def test_one_broken_feed_leaves_the_others_up():
    def fetch(url):
        return "not xml" if "ustr" in url else fetch_ok(url)
    result = news.NewsDesk(fetch=fetch).read_all()
    states = {f["id"]: f["state"] for f in result["feeds"]}
    assert result["overall"] == "partial"
    assert states == {"fedreg": "live", "ustr": "error", "wto": "live"}


def test_sources_without_a_free_feed_are_named_as_stubs():
    assert all(s["why"] for s in news.STUBS)


def test_headlines_are_newest_first_whatever_order_the_feed_uses():
    rss = """<rss><channel>
    <item><title>Old tariff</title><pubDate>Mon, 20 Jul 2009 10:00:00 +0000</pubDate></item>
    <item><title>New tariff</title><pubDate>Tue, 24 Nov 2026 10:00:00 +0000</pubDate></item>
    </channel></rss>"""
    feed = news.NewsDesk(fetch=lambda url: rss).read(news.FEEDS[1])
    assert [i["title"] for i in feed["items"]] == ["New tariff", "Old tariff"]

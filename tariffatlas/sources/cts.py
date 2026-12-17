"""WTO Consolidated Tariff Schedules (CTS): each member's bound rate on every tariff line of its Schedule.

A Schedule of concessions lists, line by line of the member's own nomenclature, the final bound duty: the ceiling
the member has promised not to exceed. WITS publishes only simple averages of the bound rates for all products,
manufactured and primary products (sources/worldbank.py); finer groups and any trade-weighted average need the lines.

The WTO's bulk download of the CTS (ttd.wto.org/en/download/cts) asks for an email address and a captcha, so this
reader takes the same rows from the public pages of the CTS on WTO Tariff & Trade Data, which need no account:
https://ttd.wto.org/en/data/cts/<member>/part1-section1a (Part I, Section I-A: agricultural products as the Agreement
on Agriculture defines them) and .../part1-section2 (Part I, Section II: all other products). The pages load their
table through Livewire, 25 rows a call, so `fetch_part` asks for the first page as the browser does (the lazy load
of the page) and then each next page (`gotoPage`), with a pause between calls. Rows are the chapters, headings and
subheadings as well as the tariff lines; a row is a tariff line when it has the "Show more" button of a line's
details (`showMore(<id>)`), headings never do. Some Schedules print the whole national line in the first column
(Argentina's 01011010); others print the 6-digit code there and the line's own suffix in the column TLS (Japan's
2710.11 with suffixes 04, 05, ...): the line kept is the two together, its 6-digit code the first six digits.

The final bound duty is kept as printed. `bound_duty` reads it as ad valorem (a percentage alone, such as "3.8%" or
"35", or "Free" as 0), "non ad valorem" (a specific, compound or mixed duty: money per unit, "or", "+", "max"; WITS leaves these out
of its averages too unless it has estimates, and this reader does not estimate them) or "unbound" (the line is in the
Schedule without a ceiling: "U", "Unbound", or an empty duty). Lines of the member's nomenclature that the Schedule
does not list at all are unbound as well; they are counted against the codes the member trades in
(tariffatlas/spark/bound_rates.py).
"""
import html
import json
import re
import time
import urllib.request
import http.cookiejar

from . import http as fetching

SITE = "https://ttd.wto.org"
PAGE = SITE + "/en/data/cts/%s/%s"
UPDATE = SITE + "/en/livewire/update"
PARTS = ("part1-section1a", "part1-section2")
PART_NAMES = {"part1-section1a": "Part I Section I-A (agricultural products)",
              "part1-section2": "Part I Section II (other products)"}
# A browser's user agent: the site sits behind Cloudflare, which answers 403 to scripts' default agents.
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
FIELDS = ["schedule", "part", "line", "hs6", "description", "bound_text", "kind", "bound_rate"]
EDITION_FIELDS = ["schedule", "hs_edition", "quote", "url"]
# The head of each CTS page names the HS edition the Schedule is printed in: "Harmonized System version HS 2007".
_EDITION = re.compile(r"Harmonized System version\s+HS\s*(\d{4})")

_ROW = re.compile(r'<tr\s+wire:key="table-(\d+)"[^>]*>(.*?)</tr>', re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_TOTAL = re.compile(r"Showing ([\d,]+) to ([\d,]+) of ([\d,]+) results")
_PERCENT = re.compile(r"^(\d+(?:\.\d+)?)\s*%?$")
UNBOUND = {"", "u", "unbound", "ub", "n/b", "nb", "-", "--", "unb", "unb."}


def _text(cell):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()


def bound_duty(text):
    """(kind, rate) of a final bound duty as printed: ("ad valorem", 3.8) for "3.8%" or "3.8", ("unbound", None)
    for "U", "Unbound" or nothing, ("non ad valorem", None) for anything else (a duty per unit, compound or mixed)."""
    clean = text.strip().replace(",", ".") if re.fullmatch(r"\d+,\d+\s*%?", text.strip()) else text.strip()
    if clean.lower() in UNBOUND:
        return "unbound", None
    if clean.lower() == "free":
        return "ad valorem", 0.0
    match = _PERCENT.match(clean)
    if match:
        return "ad valorem", float(match.group(1))
    return "non ad valorem", None


def parse(answer_html, schedule, part):
    """[{schedule, part, line, hs6, description, bound_text, kind, bound_rate}] of the tariff lines in one page of a
    CTS table (the HTML a Livewire call returns). Headings and subheadings are skipped."""
    out = []
    for row_id, row in _ROW.findall(answer_html):
        if "showMore(%s)" % row_id not in row:
            continue
        cells = [_text(c) for c in _CELL.findall(row)]
        code = re.sub(r"\D", "", cells[0])
        line = code + re.sub(r"\D", "", cells[1])
        if len(code) < 6:
            raise ValueError("tariff line %r of %s is shorter than six digits" % (cells[0], schedule))
        kind, rate = bound_duty(cells[3])
        out.append({"schedule": schedule, "part": part, "line": line, "hs6": code[:6], "description": cells[2],
                    "bound_text": cells[3], "kind": kind, "bound_rate": rate})
    return out


def edition(page_html):
    """(edition, quote) of a CTS page: ("HS2007", "Harmonized System version HS 2007") for Mexico's. The edition is
    the one the Schedule's lines are printed in; US exports by code are in HS2022 (sources/hs_correlation.py)."""
    match = _EDITION.search(_text(page_html))
    if not match:
        raise fetching.FetchError("the CTS page does not say which HS version its Schedule is in")
    return "HS" + match.group(1), match.group(0)


def fetch_edition(member, schedule, pause=1.0, get=fetching.get):
    """{schedule, hs_edition, quote, url} of a member's Schedule, read from the head of its Section II page."""
    url = PAGE % (member, PARTS[1])
    found, quote = edition(get(url, pause=pause, agent=BROWSER).decode("utf-8", "replace"))
    return {"schedule": schedule, "hs_edition": found, "quote": quote, "url": url}


def total_rows(answer_html):
    """The number of rows (headings included) the table says it has, 0 when it says none."""
    match = _TOTAL.search(_text(answer_html))
    if match:
        return int(match.group(3).replace(",", ""))
    if "No results found" in answer_html and "wire:key=\"table-" not in answer_html:
        return 0
    raise ValueError("the page does not say how many rows it has")


class Session:
    """One browser-like session: the cookies and CSRF token of a CTS page, then Livewire calls on its table."""

    def __init__(self, member, part, pause=1.0, opener=None):
        self.member, self.part, self.pause = member, part, pause
        self.opener = opener or urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.url = PAGE % (member, part)
        self.snapshot = self.lazy = self.token = None

    def _open(self, request, timeout=90, retries=3):
        last = None
        for attempt in range(retries + 1):
            if attempt:
                time.sleep(min(2 ** attempt, 30) * max(self.pause, 0.5))
            try:
                with self.opener.open(request, timeout=timeout) as response:
                    body = response.read().decode("utf-8")
                if self.pause:
                    time.sleep(self.pause)
                return body
            except Exception as exc:  # noqa: BLE001 - every failure is retried, then reported
                last = "%s: %s" % (type(exc).__name__, exc)
        raise fetching.FetchError("%s could not be read (%s)" % (request.full_url, last))

    def start(self):
        page = self._open(urllib.request.Request(self.url, headers={"User-Agent": BROWSER}))
        self.token = re.search(r'data-csrf="([^"]+)"', page).group(1)
        match = re.search(r'wire:snapshot="([^"]+)"[^>]*wire:name="cts\.part[^"]*"[^>]*'
                          r"x-intersect=\"\$wire\.__lazyLoad\(&#039;([^&]+)&#039;", page)
        if not match:
            raise fetching.FetchError("%s has no CTS table" % self.url)
        self.snapshot, self.lazy = html.unescape(match.group(1)), match.group(2)
        return self._call("__lazyLoad", [self.lazy])

    def _call(self, method, params):
        body = {"_token": self.token, "components": [
            {"snapshot": self.snapshot, "updates": {}, "calls": [{"path": "", "method": method, "params": params}]}]}
        request = urllib.request.Request(UPDATE, data=json.dumps(body).encode(), headers={
            "User-Agent": BROWSER, "Content-Type": "application/json", "X-Livewire": "1",
            "X-CSRF-TOKEN": self.token, "Referer": self.url, "Origin": SITE})
        component = json.loads(self._open(request))["components"][0]
        self.snapshot = component["snapshot"]
        return component["effects"]["html"]

    def page(self, number):
        return self._call("gotoPage", [number, "page"])


def fetch_part(member, schedule, part, pause=1.0, log=print, session=None, cache=None):
    """Every tariff line of one part of a member's CTS. `cache` (a folder) keeps each page's HTML, so a stopped run
    asks again only for the pages it does not have."""
    import os
    session = session or Session(member, part, pause=pause)
    pages, rows, first = None, [], None

    def cached(number):
        if not cache:
            return None
        path = os.path.join(cache, "%s_%s_%04d.html" % (member, part, number))
        return path, (open(path, encoding="utf-8").read() if os.path.exists(path) else None)

    number = 1
    while pages is None or number <= pages:
        path, text = cached(number) or (None, None)
        if text is None:
            if first is None:
                first = session.start()
                text = first if number == 1 else session.page(number)
            else:
                text = session.page(number)
            if path:
                os.makedirs(cache, exist_ok=True)
                with open(path, "w", encoding="utf-8") as out:
                    out.write(text)
        if pages is None:
            pages = -(-total_rows(text) // 25)
            log("%s %s: %d pages" % (member, part, pages))
        rows.extend(parse(text, schedule, part))
        number += 1
    return rows

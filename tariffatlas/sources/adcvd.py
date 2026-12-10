"""Commerce's antidumping (AD) and countervailing (CVD) duty orders, with the HTS codes their scopes name.

Two public sources, both from the International Trade Administration (ITA):

* The case list behind ITA's AD/CVD search (https://access.trade.gov/adcvd): every case with its
  number, status, country and product. A number starting "A-" is an antidumping case, "C-" a
  countervailing one; status "Open" marks the orders (and the few investigations) still running.
  The list has no HTS codes and no order dates.
* The Federal Register notices ITA publishes for each order. Every order is reviewed every five
  years ("sunset" review), and the notice that continues it, like the order notice itself, prints
  the scope: the written description of the goods, followed by the HTS subheadings under which
  they are "typically imported". Those codes are a guide for customs; the written scope governs.

`fetch` downloads the list and, for each open case, the newest order or continuation notice that
names it, and keeps only the parts `parse` reads (the bracketed case numbers, the scope section and
the background paragraph). `parse` turns the stored list and notices into one row per order.
"""
import gzip
import html
import json
import re
from urllib.parse import urlencode

from . import http

CASES_URL = "https://accessmanagement-apim.azure-api.net/api/public/cases"
SEARCH_PAGE = "https://access.trade.gov/adcvd"
FR_API = "https://www.federalregister.gov/api/v1/documents.json"
FR_FIELDS = ("document_number", "title", "publication_date", "html_url", "raw_text_url")
KINDS = {"A": "antidumping", "C": "countervailing"}
CASE = re.compile(r"\b[AC]-\d{3}-\d{3}\b")
# ITA's country names that differ from the map's.
ALIASES = {"People's Republic of China": "CHN", "Russian Federation": "RUS", "Czech Republic": "CZE",
           "Dominican Republic": "DOM", "Burma": "MMR", "Bosnia and Herzegovina": "BIH"}
# An HTS number as scopes print it: 8202.39.00.00, 8202.39.0000, 7208.10.15 or 7208.10. Headings of four
# digits alone ("headings 8202 to 8205") are not read: they are too wide to point at one good.
HTS = re.compile(r"(?<![\d.])(\d{4}\.\d{2}(?:\.\d{2}(?:\.?\d{2})?|\.\d{4})?)(?![\d])")
# Titles of the notices that print an order's scope. The monthly lists ("Antidumping or Countervailing
# Duty Order, Finding, or Suspended Investigation; ...") name hundreds of cases and print no scope.
SCOPE_TITLE = re.compile(r"Continuation of|(?:Antidumping|Countervailing) Duty Orders?\b|Duty Orders?\b", re.I)
NOT_SCOPE_TITLE = re.compile(r"^Antidumping or Countervailing Duty Order, Finding|Revocation|Rescission|Initiation|"
                             r"Preliminary|Opportunity|Sunset Review|Administrative Review|Court Decision|"
                             r"Circumvention|Scope Ruling|Changed Circumstances|Correction|Extension", re.I)
# Titles of the notice that put the order in place (as against one that continues or amends it).
ORDER_TITLE = re.compile(r"(?:Antidumping|Countervailing) Duty Orders?\b", re.I)
NOT_ORDER_TITLE = re.compile(r"Continuation|Amended Antidumping Duty Order$|Amended Countervailing Duty Order$", re.I)
MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December")
PUBLISHED = re.compile(r"On (%s) (\d{1,2}), (\d{4}), (?:Commerce|the Department(?: of Commerce)?)[^.]{0,80}?"
                       r"published[^.]{0,160}?(?:order|Order)" % MONTHS)
MAX_SCOPE = 20000


def case_kind(number):
    return KINDS[number[0]]


# -- the ITA case list -------------------------------------------------------
def case_list(body):
    """The case list as text. The server sometimes sends it gzip-compressed though it was not asked to."""
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    text = body.decode("utf-8-sig")
    try:
        json.loads(text)
    except ValueError:
        raise http.FetchError("%s did not send JSON" % CASES_URL)
    return text


def open_cases(text):
    """[{case_number, kind, country, product}] of the open AD and CVD cases in ITA's list, in its order."""
    out = []
    for case in json.loads(text):
        number = (case.get("caseNumber") or "").strip()
        if case.get("status") == "Open" and CASE.fullmatch(number):
            out.append({"case_number": number, "kind": case_kind(number), "country": case["country"].strip(),
                        "product": case["product"].strip()})
    return out


def iso3_of(country, names):
    """The map's code for one of ITA's country names; names is {map name: iso3}. None when unknown."""
    return ALIASES.get(country) or names.get(country)


# -- Federal Register notices ------------------------------------------------
def search_url(case_number, page=1):
    params = [("conditions[term]", '"%s"' % case_number),
              ("conditions[agencies][]", "international-trade-administration"),
              ("conditions[type][]", "NOTICE"), ("order", "newest"), ("per_page", 100), ("page", page)]
    return FR_API + "?" + urlencode(params + [("fields[]", f) for f in FR_FIELDS])


def prints_scope(title):
    return bool(SCOPE_TITLE.search(title)) and not NOT_SCOPE_TITLE.search(title)


def is_order_notice(title):
    return bool(ORDER_TITLE.search(title)) and not NOT_ORDER_TITLE.search(title) and not NOT_SCOPE_TITLE.search(title)


def plain_lines(raw):
    """Lines of the Federal Register's fixed-width text, without markup and page markers."""
    body = re.search(r"<pre>(.*?)</pre>", raw, re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", body.group(1) if body else raw))
    return [line.rstrip() for line in re.sub(r"\[\[Page \d+\]\]", "", text).splitlines()]


def _heading(lines, i):
    """A heading is a short unindented line with a blank line before and after it and none of a sentence's end.
    (A list item such as "TR--Identifies tires for service on trucks" is short and unindented too, but the next
    line goes on with its text.)"""
    line = lines[i]
    return (line[:1].isupper() and len(line) < 90 and not line.endswith((".", ",", ";"))
            and not re.search(r"\\\d+\\", line)
            and (i == 0 or not lines[i - 1].strip()) and (i + 1 == len(lines) or not lines[i + 1].strip()))


APPENDIX = re.compile(r"(?i)appendi(?:x|ces)(?: [A-Z]| [IVX]+| \d+)?")
# The sections that follow a scope. A scope may have headings of its own ("CRS From China", "Exclusions"),
# so it runs until one of these.
AFTER_SCOPE = re.compile(r"(?:Continuation|Administrative Protective|Notification|Appendix|Final|Preliminary|Results|"
                         r"Revocation|Instructions|Suspension|Estimated|Cash Deposit|Provisional|International Trade "
                         r"Commission|ITC|(?:Amended )?(?:Antidumping|Countervailing) Duty Order|Amended|Correction|"
                         r"Disclosure|Sunset|Analysis|Background|Legal Authority|Determination|Termination|"
                         r"Methodology|Changes|Conclusion|Rates|Dumping Margins|Subsid|Order|List of|Use of|"
                         r"Discussion|Recommendation|Signed|Dated|Billing)")


def _paragraphs(lines):
    out = []
    for block in re.split(r"\n\s*\n", "\n".join(lines)):
        text = re.sub(r"\s+", " ", block).strip()
        if text and not set(text) <= {"-"}:
            out.append(text)
    return out


def _without_footnotes(lines):
    """Footnotes sit between two rules of dashes and start with their number ("\\1\\ See ..."); drop them, so
    a scope reads as one text. Other rules (under the header) are dropped too."""
    out, inside = [], False
    for i, line in enumerate(lines):
        if line.startswith("-----"):
            following = next((l for l in lines[i + 1:] if l.strip()), "")
            inside = not inside and bool(re.match(r"\s+\\\d+\\", following))
            continue
        if not inside:
            out.append(line)
    return out


def excerpt(raw):
    """{cases, scope, background} of one notice: the case numbers bracketed in its header, the text of its
    scope section(s), and its first background paragraph (which says when the order was published).

    Many notices give a short scope and send the reader to an appendix ("For a complete description of the
    scope of the Orders, see the appendix to this notice"); then the appendices are read as scope too, each
    up to the next appendix or the end.
    """
    lines = _without_footnotes(plain_lines(raw))
    header = "\n".join(lines[:40])
    cases = sorted(set(CASE.findall(" ".join(re.findall(r"\[([AC]-[^\]]*)\]", header)))))
    scope, appendices, background, i = [], [], "", 0
    while i < len(lines):
        title = lines[i].strip()
        if _heading(lines, i) and re.match(r"(?:Appendix\s*)?(?:--\s*)?Scope of the", title):
            j = i + 1
            while j < len(lines) and not (_heading(lines, j) and AFTER_SCOPE.match(lines[j])):
                j += 1
            scope += _paragraphs([line for k, line in enumerate(lines[i + 1:j], i + 1) if not _heading(lines, k)])
            i = j
            continue
        if _heading(lines, i) and APPENDIX.fullmatch(title):
            j = i + 1
            while j < len(lines) and not (_heading(lines, j) and APPENDIX.fullmatch(lines[j].strip())):
                j += 1
            appendices += _paragraphs(lines[i + 1:j])
            i = j
            continue
        if not background and _heading(lines, i) and title == "Background":
            found = _paragraphs(lines[i + 1:i + 40])
            background = found[0] if found else ""
        i += 1
    if appendices and re.search(r"(?i)appendix", " ".join(scope)):
        scope += [p for p in appendices if p not in scope]
    return {"cases": cases, "scope": "\n".join(scope)[:MAX_SCOPE], "background": background}


def hts_numbers(scope):
    """[(printed, digits)] of the HTS numbers a scope names, in order, without repeats."""
    seen, out = set(), []
    for printed in HTS.findall(scope):
        code = printed.replace(".", "")
        if code not in seen:
            seen.add(code)
            out.append((printed, code))
    return out


def published_on(background):
    """The date (YYYY-MM-DD) the background paragraph says the order was published, or ''."""
    match = PUBLISHED.search(background or "")
    if not match:
        return ""
    month = MONTHS.split("|").index(match.group(1)) + 1
    return "%s-%02d-%02d" % (match.group(3), month, int(match.group(2)))


def order_date(document):
    """When the order was published: the notice's own date if it is the order notice, else the date its
    background paragraph gives; '' when neither says."""
    if is_order_notice(document["title"]):
        return document["publication_date"]
    return published_on(document.get("background", ""))


# -- parse: the stored list and notices into orders --------------------------
def parse(cases_text, documents, names):
    """(orders, gaps).

    cases_text: ITA's case list as stored; documents: the stored notices (see `fetch`); names: {map name: iso3}.
    Each order takes the newest stored notice that names its case and prints HTS numbers in its scope.
    orders: [{case_number, kind, country, iso3, product, order_date, document_number, document_title,
    document_date, url, codes: [(printed, digits)]}]. gaps: [{case_number, reason}] for open cases with no
    such notice, which the lookup therefore cannot find: [{case_number, country, iso3, reason}].
    """
    newest = sorted(documents, key=lambda d: (d["publication_date"], d["document_number"]), reverse=True)
    orders, gaps = [], []
    for case in open_cases(cases_text):
        iso3 = iso3_of(case["country"], names)
        document = next((d for d in newest if case["case_number"] in d["cases"] and hts_numbers(d["scope"])), None)
        gap = {"case_number": case["case_number"], "country": case["country"], "iso3": iso3 or ""}
        if iso3 is None:
            gaps.append(dict(gap, reason="the country is not on the map"))
            continue
        if document is None:
            gaps.append(dict(gap, reason="no stored Federal Register notice prints HTS numbers in this order's scope"))
            continue
        dated = next((order_date(d) for d in newest if case["case_number"] in d["cases"] and order_date(d)), "")
        orders.append(dict(case, iso3=iso3, order_date=dated, document_number=document["document_number"],
                           document_title=document["title"], document_date=document["publication_date"],
                           url=document["html_url"], codes=hts_numbers(document["scope"])))
    return orders, gaps


# -- fetch -------------------------------------------------------------------
def notices_for(case_number, **kwargs):
    """[{document_number, title, publication_date, html_url, raw_text_url}] of ITA notices naming a case,
    newest first."""
    found, page, pages = [], 1, 1
    while page <= pages and page <= 5:
        payload = json.loads(http.get_text(search_url(case_number, page), **kwargs))
        found += payload.get("results", [])
        pages = payload.get("total_pages", 1)
        page += 1
    return found


def fetch(log=print, cache=None, **kwargs):
    """(cases_text, documents, failures). documents: the notices kept for `parse`, each with its case numbers,
    scope and background paragraph. cache: a directory for downloaded notice texts, so a run that stops can
    start again without fetching them twice.

    For each open case: the newest notice that prints its scope with HTS numbers (at most four tried), and,
    when that notice does not say when the order was published, the order notice itself. A case named in a
    notice already kept (several countries share one continuation notice) is not searched again.
    """
    cases_text = case_list(http.get(CASES_URL, **kwargs))
    wanted = [c["case_number"] for c in open_cases(cases_text)]
    documents, covered, failures = {}, set(), []

    def keep(notice, number):
        if notice["document_number"] not in documents:
            raw = _cached_text(notice, cache, **kwargs)
            kept = dict({k: notice[k] for k in ("document_number", "title", "publication_date", "html_url")},
                        **excerpt(raw))
            documents[notice["document_number"]] = kept
        kept = documents[notice["document_number"]]
        if number not in kept["cases"]:             # the search found the number in the text, not the header
            kept["cases"] = sorted(set(kept["cases"]) | {number})
        return kept

    for i, number in enumerate(wanted):
        if i % 50 == 0:
            log("adcvd: case %d of %d, %d notices kept" % (i, len(wanted), len(documents)))
        if number in covered:
            continue
        try:
            notices = [n for n in notices_for(number, **kwargs)
                       if prints_scope(n["title"]) and not n["document_number"].startswith("C")]  # C1-: corrections
            found = None
            for notice in notices[:4]:
                kept = keep(notice, number)
                if hts_numbers(kept["scope"]):
                    found = kept
                    break
            order_notices = [n for n in notices if is_order_notice(n["title"])]
            if found and not order_date(found) and order_notices:
                keep(order_notices[-1], number)
        except http.FetchError as exc:
            failures.append({"case_number": number, "reason": str(exc)})
            continue
        if found:
            covered |= set(found["cases"])
    kept = sorted(documents.values(), key=lambda d: (d["publication_date"], d["document_number"]), reverse=True)
    return cases_text, kept, failures


def _cached_text(notice, cache, **kwargs):
    path = cache / ("%s.txt" % notice["document_number"]) if cache else None
    if path and path.exists():
        return path.read_text(encoding="utf-8")
    raw = http.get_text(notice["raw_text_url"], **kwargs)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    return raw

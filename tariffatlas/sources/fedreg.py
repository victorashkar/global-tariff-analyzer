"""Federal Register: the official text of US tariff actions and proposals.

Documents are chosen by three fixed searches (QUERIES), not by hand, so anyone can
see why a document is or is not in the collection.
"""
import html
import json
import re
from urllib.parse import urlencode

from . import http

API = "https://www.federalregister.gov/api/v1/documents.json"
SINCE = "2025-01-20"
FIELDS = ("document_number", "title", "type", "publication_date", "signing_date", "effective_on",
          "action", "abstract", "html_url", "raw_text_url", "citation", "executive_order_number",
          "proclamation_number", "agency_names", "comments_close_on")
QUERIES = {
    "presidential": (("conditions[term]", '"Harmonized Tariff Schedule"'),
                     ("conditions[type][]", "PRESDOCU")),
    "section 301": (("conditions[term]", '"section 301"'),
                    ("conditions[agencies][]", "trade-representative-office-of-united-states")),
    "section 232": (("conditions[term]", '"section 232"'),
                    ("conditions[agencies][]", "industry-and-security-bureau")),
}
# Paperwork notices that match a search but contain no tariff action.
SKIP_TITLES = ("Agency Information Collection", "Firearms License")
# Annexes of tariff codes run to hundreds of pages; keep the legal text that comes first.
MAX_CHARS = 24000


def search_url(query, page=1, per_page=100, since=SINCE, order="newest"):
    params = list(query) + [("conditions[publication_date][gte]", since), ("order", order),
                            ("per_page", per_page), ("page", page)]
    return API + "?" + urlencode(params + [("fields[]", f) for f in FIELDS])


def parse_search(text):
    payload = json.loads(text)
    return payload.get("results", []), payload.get("total_pages", 1)


def keep(document):
    return not any(s in document["title"] for s in SKIP_TITLES)


def clean_text(raw):
    """Plain paragraphs from the Federal Register's fixed-width text."""
    body = re.search(r"<pre>(.*?)</pre>", raw, re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", body.group(1) if body else raw))
    text = re.sub(r"\[\[Page \d+\]\]", "", text)
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if lines:
            paragraphs.append(re.sub(r"\s+", " ", " ".join(lines)))
    return "\n".join(_join_page_breaks(paragraphs))


def _join_page_breaks(paragraphs):
    """A page break splits a sentence into two blocks; put it back together."""
    out = []
    for p in paragraphs:
        if out and p[:1].islower() and out[-1][-1:] not in ".:;!?":
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def truncate(text, limit=MAX_CHARS):
    """(text, was_cut), cut at a paragraph end."""
    if len(text) <= limit:
        return text, False
    return text[:text.rfind("\n", 0, limit)], True


def fetch_collection(log=print, **kwargs):
    """(documents, failures). Each document carries its text and the search that found it."""
    found, failures = {}, []
    for name, query in QUERIES.items():
        page, pages = 1, 1
        while page <= pages:
            results, pages = parse_search(http.get_text(search_url(query, page), **kwargs))
            for doc in results:
                if keep(doc):
                    found.setdefault(doc["document_number"], dict(doc, found_by=name))
            page += 1
        log("%s: %d documents so far" % (name, len(found)))
    for doc in found.values():
        try:
            text, cut = truncate(clean_text(http.get_text(doc["raw_text_url"], **kwargs)))
        except http.FetchError as exc:
            failures.append({"document_number": doc["document_number"], "reason": str(exc)})
            text, cut = "", False
        doc.update(text=text, text_truncated=cut)
    documents = sorted(found.values(), key=lambda d: (d["publication_date"], d["document_number"]),
                       reverse=True)
    return documents, failures

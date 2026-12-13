"""Federal Register: the official text of US tariff actions and proposals.

Documents are chosen by three fixed searches (QUERIES), not by hand, so anyone can
see why a document is or is not in the collection.

Each document is stored whole. Many put their product lists, exemptions and amendments to the schedule in annexes
after the signature, so `split_parts` cuts the text into its body and its annexes by the annex headings printed in
it ("Annex", "Annex I", "Annex A", "Annex V.A: Tariffs on ..."), each part a character range of the stored text.
A proclamation or executive order prints its annexes only as page images: the text holds one "[GRAPHIC] [TIFF
OMITTED]" line per page after the signature, which is kept as one part, "Annex (page images)", whose words
cannot be searched.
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
# A paragraph that is only an annex heading: "Annex", "Annex II", "Annex 1", "Annex V.B: Proposed Tariffs on ...".
# "Annex III, paragraph (d), defines ..." is a sentence about an annex, not a heading.
ANNEX_HEADING = re.compile(r"^(Annex(?: [A-Z0-9]{1,4}(?:\.[A-Z0-9]{1,3})?)?)(?:: .{1,100})?$")
PAGE_IMAGE = "[GRAPHIC] [TIFF OMITTED]"
BODY = "body"
IMAGE_ANNEX = "Annex (page images)"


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


def split_parts(text, presidential=False):
    """[{"part", "heading", "char_start", "char_end", "page_images"}] covering text end to end, in order: the body,
    then each annex from its heading to the next heading (the last to the end of the text). char_start and char_end
    are character offsets, text[char_start:char_end] is the part. A presidential document's page images after its signature are one part."""
    starts, position, signed = [(0, BODY, "")], 0, False
    for paragraph in text.split("\n"):
        heading = ANNEX_HEADING.match(paragraph)
        if heading:
            starts.append((position, heading.group(1), paragraph))
        elif presidential and paragraph.startswith("(Presidential Sig.)"):
            signed = True
        elif signed and paragraph.startswith(PAGE_IMAGE):
            starts.append((position, IMAGE_ANNEX, ""))
            signed = False
        position += len(paragraph) + 1
    if len(starts) > 1 and starts[1][0] == 0:
        starts.pop(0)
    ends = [s[0] for s in starts[1:]] + [len(text)]
    return [{"part": name, "heading": heading, "char_start": start, "char_end": end,
             "page_images": text.count(PAGE_IMAGE, start, end)}
            for (start, name, heading), end in zip(starts, ends)]


def document_parts(document):
    """The parts of one stored document, each with its document number and title, as stored in
    data/federal_register/document_parts.jsonl."""
    return [dict(part, document_number=document["document_number"], title=document["title"],
                 chars=part["char_end"] - part["char_start"])
            for part in split_parts(document["text"], document["type"] == "Presidential Document")]


def part_of(parts, start):
    """The part a character offset falls in."""
    return next(p for p in reversed(parts) if p["char_start"] <= start)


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
            text = clean_text(http.get_text(doc["raw_text_url"], **kwargs))
        except http.FetchError as exc:
            failures.append({"document_number": doc["document_number"], "reason": str(exc)})
            text = ""
        doc.update(text=text, text_chars=len(text))
    documents = sorted(found.values(), key=lambda d: (d["publication_date"], d["document_number"]),
                       reverse=True)
    return documents, failures


def complete_texts(documents, log=print, **kwargs):
    """(documents, failures): the stored documents with the whole text of each read again where an earlier
    collection cut it ("text_truncated"), and its length recorded; the search fields are left as they were."""
    failures, out = [], []
    for doc in documents:
        doc = dict(doc)
        if doc.pop("text_truncated", False):
            try:
                doc["text"] = clean_text(http.get_text(doc["raw_text_url"], **kwargs))
                log("%s: %d characters" % (doc["document_number"], len(doc["text"])))
            except http.FetchError as exc:
                failures.append({"document_number": doc["document_number"], "reason": str(exc)})
                doc["text_truncated"] = True
        doc["text_chars"] = len(doc["text"])
        out.append(doc)
    return out, failures

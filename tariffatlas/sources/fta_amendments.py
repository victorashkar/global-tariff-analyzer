"""Changes to a trade agreement's rule of origin made after USTR printed the annex, read from the documents that made
them, with the date each took effect.

KORUS Article 4.2.3 lets either Party ask to revise the rule of origin of a textile or apparel good when a fiber, yarn
or fabric is not available in the Parties, and Article 4.2.5 says an agreed revision supersedes the old rule once both
Parties approve it. In the United States the rules of origin are law because a proclamation wrote them into the
Harmonized Tariff Schedule (General Note 33 for KORUS), and section 202 of the KORUS Implementation Act lets the
President proclaim changes to them. So a revision reaches the border through three documents, none of which is
USTR's annex, which still prints the old words:

1. the proclamation (Proclamation 10053 of June 29, 2020, 85 FR 39821), which says general note 33 "is modified as
   set forth in Annex VI of Publication 5060" and that the change enters into effect on the date that annex gives;
2. Annex VI of USITC Publication 5060, which prints the new rule of heading 54.08 word for word and makes it
   effective "the first day of the month following" USTR's notice that Korea had done the same;
3. USTR's notice (89 FR 54950, July 2, 2024): Korea completed its procedures on April 19, 2024, so the rule
   applies from August 1, 2024.

The HTSUS General Notes print the rule as amended today (General Note 33(o), Chapter 54, rule 4), which is stored
too, as the fourth check.

What is stored, in data/fta_origin/amendments.jsonl, one record per printed page: the two Federal Register documents
whole (read from the Federal Register API by document number and cut at each "[[Page N]]" mark, so a quote's page
is the page it is printed on), the page of Publication 5060 that prints Annex VI, the page of the General Notes
that prints chapter 54's rules for Korea, and the paragraphs of KORUS Article 4.2 on revising a rule. The amendments
are the dbt seed warehouse/seeds/fta_rule_amendments.csv (one row per amended way), with the quotes that support each
in warehouse/seeds/fta_rule_amendment_quotes.csv; the dbt test fta_rule_amendments_quote_their_sources finds every
quote on its stored page and holds each amended way to its row of fta_origin_rules.
"""
import io
import re

from . import fedreg, fta_rules, http

FR_DOCUMENT_API = "https://www.federalregister.gov/api/v1/documents/%s.json"
FR_FIELDS = ("document_number", "title", "type", "citation", "proclamation_number", "publication_date",
             "signing_date", "start_page", "end_page", "html_url", "raw_text_url")
PUBLICATION_5060 = "https://www.usitc.gov/publications/tariff_affairs/pub5060.pdf"
GENERAL_NOTES = "https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes"
KORUS_CHAPTER_4 = fta_rules.CHAPTER_URLS["KORUS Chapter 4"]
PAGE_MARK = re.compile(r"\[\[Page (\d+)\]\]")
SINGLE_PAGE = re.compile(r"^\[Page (\d+)\]$", re.M)

# The Federal Register documents, by document number: (key, what the document does here).
DOCUMENTS = (
    ("proclamation_10053", "2020-14448"),
    ("ustr_notice_2024_14094", "2024-14094"),
)
# Annex VI of Publication 5060 is printed on one page of the PDF; it is found by its heading, not by its number.
ANNEX_VI_HEADING = "ANNEX VI"
ANNEX_VI_TITLE = "TO MODIFY A CERTAIN RULE OF ORIGIN FOR PURPOSES OF THE UNITED"
# The page of the General Notes that prints chapter 54 of General Note 33(o): its running head is "Korea", and the
# amended rule 4 of chapter 54 is on it.
GENERAL_NOTE_RULE = "4. A change to heading 5408 from subheadings 5403.10, 5403.31 through 5403.32, cuprammonium"
GENERAL_NOTE_PAGE = re.compile(r"GN p\.(\d+)")
EDITION = re.compile(r"Harmonized Tariff Schedule of the United States (Revision \d+ \(\d{4}\)|\(\d{4}\))")
# KORUS Article 4.2, paragraphs 3 to 5 (Consultations): on page 4-3 of USTR's Chapter Four.
ARTICLE_START, ARTICLE_END, ARTICLE_PAGE = "Consultations", "Transitional Procedures", "4-3"

RECORD_FIELDS = ("source", "title", "document_number", "citation", "page", "url", "text")


def tidy(text):
    """One printed line a line, each with single spaces and no blank lines: so the words read the same with the line
    ends taken for spaces (the dbt staging model's flat_text)."""
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def flat(text):
    """The words of a stored page on one line, as quotes are written."""
    return re.sub(r"\s+", " ", text).strip()


def document_url(number):
    return FR_DOCUMENT_API % number + "?" + "&".join("fields[]=%s" % f for f in FR_FIELDS)


def page_texts(raw, first_page):
    """[(page, text)] of a Federal Register document's full text: the text between two "[[Page N]]" marks is page N,
    cleaned as fedreg.clean_text cleans a whole document. A document of one page has no mark: its page is the one
    its header names ("[Page 54950]"), first_page when it names none. In a longer one what comes before the first
    mark is the Government Publishing Office's header ("[Pages 39821-39828]"), stored as the page "header"."""
    body = re.search(r"<pre>(.*?)</pre>", raw, re.S)
    body = body.group(1) if body else raw
    marks = list(PAGE_MARK.finditer(body))
    single = SINGLE_PAGE.search(body)
    first = "header" if marks else int(single.group(1)) if single else first_page
    pages = [(first, body[:marks[0].start() if marks else len(body)])]
    for mark, following in zip(marks, marks[1:] + [None]):
        pages.append((int(mark.group(1)), body[mark.end():following.start() if following else len(body)]))
    out = []
    for page, chunk in pages:
        text = fedreg.clean_text(chunk)
        if text:
            out.append((page, text))
    return out


def document_records(key, meta, raw):
    """The stored records of one Federal Register document, one per printed page."""
    return [{"source": key, "title": meta["title"], "document_number": meta["document_number"],
             "citation": meta["citation"], "page": str(page), "url": meta["html_url"], "text": tidy(text)}
            for page, text in page_texts(raw, meta["start_page"])]


def pdf_pages(data):
    """The text of each page of a PDF (pypdf, used only when refreshing)."""
    from pypdf import PdfReader
    return [page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages]


def annex_vi_record(pages):
    """The page of Publication 5060 that prints Annex VI. ValueError when no page starts with its heading and title."""
    for number, text in enumerate(pages, 1):
        lines = tidy(text).splitlines()
        if lines[:2] == [ANNEX_VI_HEADING, ANNEX_VI_TITLE]:
            return {"source": "usitc_publication_5060", "title": "USITC Publication 5060, Annex VI: To Modify a "
                    "Certain Rule of Origin for Purposes of the United States - Korea Free Trade Agreement",
                    "document_number": "Publication 5060", "citation": "USITC Pub. 5060 (June 2020), Annex VI",
                    "page": "PDF page %d of %d" % (number, len(pages)), "url": PUBLICATION_5060, "text": tidy(text)}
    raise ValueError("Publication 5060: no page prints Annex VI")


def general_note_record(pages):
    """The page of the HTSUS General Notes that prints rule 4 of chapter 54 of General Note 33(o) (Korea). pypdf gives a
    page's running head after its text: the edition, "GN p.676" and "Korea". ValueError when no page prints the rule
    under that head."""
    for text in pages:
        tidied = tidy(text)
        if flat(GENERAL_NOTE_RULE) in flat(tidied) and tidied.splitlines()[-1] == "Korea":
            page, edition = GENERAL_NOTE_PAGE.search(tidied), EDITION.search(tidied)
            return {"source": "hts_general_note_33", "title": "HTSUS General Note 33 (United States-Korea Free Trade "
                    "Agreement), subdivision (o), Chapter 54",
                    "document_number": "General Notes",
                    "citation": "Harmonized Tariff Schedule of the United States %s, General Notes" % edition.group(1),
                    "page": "GN p.%s" % page.group(1), "url": GENERAL_NOTES, "text": tidied}
    raise ValueError("General Notes: no page of General Note 33 prints chapter 54's rule 4")


def article_record(chapter_text):
    """KORUS Article 4.2, paragraphs 3 to 5 (Consultations), as fta_rules.passage cuts a passage."""
    return {"source": "korus_article_4_2", "title": "KORUS Chapter Four (Textiles and Apparel), Article 4.2: Rules of "
            "Origin and Related Matters, paragraphs 3 to 5", "document_number": "KORUS Chapter Four",
            "citation": "KORUS Article 4.2.3 to 4.2.5", "page": ARTICLE_PAGE, "url": KORUS_CHAPTER_4,
            "text": tidy(fta_rules.passage(chapter_text, ARTICLE_START, ARTICLE_END))}


def fetch_records(log=print, **kwargs):
    """Every stored record, fetched: the two Federal Register documents, Annex VI, the General Notes page and the
    article."""
    import json
    records = []
    for key, number in DOCUMENTS:
        meta = json.loads(http.get_text(document_url(number), **kwargs))
        pages = document_records(key, meta, http.get_text(meta["raw_text_url"], **kwargs))
        log("%s (%s): %d pages" % (number, meta["citation"], len(pages)))
        records += pages
    # www.usitc.gov's file archive answers 403 to our user agent and 200 to Python's own (sources/http.py).
    records.append(annex_vi_record(pdf_pages(http.get(PUBLICATION_5060, timeout=180, agent=None, **kwargs))))
    records.append(general_note_record(pdf_pages(http.get(GENERAL_NOTES, timeout=180, agent=None, **kwargs))))
    records.append(article_record(fta_rules.pdf_text(fta_rules.fetch(KORUS_CHAPTER_4, **kwargs))))
    return records


# -- The seeds ----------------------------------------------------------------------------------------------------------

# One row per amended way: the way as USTR's annex prints it (its row of fta_origin_rules) and as amended, read into
# the same columns as fta_origin_rules (shift, except_from, also_from), plus `described_from`: codes a material may come
# from only when it is the good the words describe, matched by `described_word` in the material's name
# ("cuprammonium rayon yarn of subheading 5403.39"; "any other good of subheading 5403.39" stays excepted).
AMENDMENT_FIELDS = ("amendment", "agreement", "passage", "rule", "way", "first", "last", "printed_way_text",
                    "amended_way_text", "shift", "except_from", "also_from", "described_from", "described_as",
                    "described_word", "effective_on", "applies_to_entries")
AMENDMENTS = (
    {"amendment": "korus_5408_2024", "agreement": "KORUS", "passage": "Annex 4-A, Section XI", "rule": "681",
     "way": "1", "first": "5408", "last": "5408",
     "printed_way_text": "A change to heading 54.08 from subheading 5403.10, 5403.31 through 5403.32, 5403.41, or any "
                         "other chapter, except from heading 51.06 through 51.10, 52.05 through 52.06, or 55.09 "
                         "through 55.10.",
     "amended_way_text": "A change to heading 5408 from subheadings 5403.10, 5403.31 through 5403.32, cuprammonium "
                         "rayon yarn of subheading 5403.39, subheading 5403.41 or any other chapter, except from "
                         "headings 5106 through 5110, 5205 through 5206, any other good of subheading 5403.39, or "
                         "5509 through 5510.",
     "shift": "chapter", "except_from": "5106-5110 5205-5206 540339 5509-5510",
     "also_from": "540310 540331-540332 540341", "described_from": "540339",
     "described_as": "cuprammonium rayon yarn of subheading 5403.39", "described_word": "cuprammonium",
     "effective_on": "2024-08-01",
     "applies_to_entries": "goods originating in the territory of Korea entered for consumption, or withdrawn from "
                           "warehouse for consumption, on or after the date"},
)
# The quotes behind each amendment, each found on its stored page by the dbt test. role: what the quote shows.
QUOTE_FIELDS = ("amendment", "role", "source", "document_number", "citation", "page", "quote")
QUOTES = (
    ("korus_5408_2024", "agreement", "korus_article_4_2", "KORUS Chapter Four", "KORUS Article 4.2.3 to 4.2.5", "4-3",
     "3. On the request of either Party, the Parties shall consult to consider whether the rules of origin applicable "
     "to a particular textile or apparel good should be revised to address issues of availability of supply of "
     "fibers, yarns, or fabrics in the territories of the Parties."),
    ("korus_5408_2024", "supersedes", "korus_article_4_2", "KORUS Chapter Four", "KORUS Article 4.2.3 to 4.2.5", "4-3",
     "If the Parties agree in the consultations to revise a rule of origin, the revision shall supersede any prior "
     "rule of origin for such good when approved by the Parties in accordance with Article 24.2 (Amendments)."),
    ("korus_5408_2024", "agreed", "proclamation_10053", "2020-14448", "85 FR 39821", "39824",
     "28. The United States and Korea have agreed to modify a certain rule of origin under the KORUS and to apply "
     "the modified rule to their bilateral trade."),
    ("korus_5408_2024", "proclaimed", "proclamation_10053", "2020-14448", "85 FR 39821", "39827",
     "(19) In order to implement agreed amendments to a textile rule of origin under the KORUS, general note 33 to "
     "the HTS is modified as set forth in Annex VI of Publication 5060."),
    ("korus_5408_2024", "proclaimed_date", "proclamation_10053", "2020-14448", "85 FR 39821", "39827",
     "(20) The modifications to the HTS made by paragraph (19) of this proclamation shall enter into effect on the "
     "date indicated in Annex VI of Publication 5060."),
    ("korus_5408_2024", "rule_text", "usitc_publication_5060", "Publication 5060",
     "USITC Pub. 5060 (June 2020), Annex VI", "PDF page 417 of 421",
     "4. A change to heading 5408 from subheadings 5403.10, 5403.31 through 5403.32, cuprammonium rayon yarn of "
     "subheading 5403.39, subheading 5403.41 or any other chapter, except from headings 5106 through 5110, 5205 "
     "through 5206, any other good of subheading 5403.39, or 5509 through 5510."),
    ("korus_5408_2024", "effective_when", "usitc_publication_5060", "Publication 5060",
     "USITC Pub. 5060 (June 2020), Annex VI", "PDF page 417 of 421",
     "Effective the first day of the month following the date the United States Trade Representative publishes in "
     "the Federal Register a notice that Korea has completed its applicable procedures to give effect to "
     "corresponding modifications to be applied to goods of the United States"),
    ("korus_5408_2024", "effective_date", "ustr_notice_2024_14094", "2024-14094", "89 FR 54950", "54950",
     "Pursuant to Presidential Proclamation 10053 this change takes effect August 1, 2024."),
    ("korus_5408_2024", "schedule_today", "hts_general_note_33", "General Notes",
     "Harmonized Tariff Schedule of the United States Revision 24 (2026), General Notes", "GN p.676",
     "4. A change to heading 5408 from subheadings 5403.10, 5403.31 through 5403.32, cuprammonium rayon yarn of "
     "subheading 5403.39, subheading 5403.41 or any other chapter, except from headings 5106 through 5110, 5205 "
     "through 5206, any other good of subheading 5403.39, or 5509 through 5510."),
)


def amendment_rows():
    return [dict(a) for a in AMENDMENTS]


def quote_rows():
    return [dict(zip(QUOTE_FIELDS, q)) for q in QUOTES]

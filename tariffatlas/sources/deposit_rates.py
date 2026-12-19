"""Cash deposit rates of each producer and exporter under an AD/CVD order, from Commerce's Federal Register notices.

When Commerce puts an order in place it sets a rate for each producer or exporter it examined and an
"all-others" rate for the rest (in a non-market economy such as China or Vietnam, a rate for the
country-wide entity instead). Each year any company may ask for an administrative review of its own
sales; the final results of a review set a new rate for the companies reviewed, and the cash deposit
section of the notice says what everyone else pays:

    (2) for merchandise exported by a producer or exporter not covered in this review but covered in a
    prior segment of the proceeding, the cash deposit rate will continue to be the company-specific
    rate published for the most recently completed segment of this proceeding in which the producer or
    exporter participated; ... (4) the cash deposit rate for all other producers or exporters will
    continue to be 7.10 percent ad valorem, the all-others rate established in the LTFV investigation.

So a company's deposit rate is the one in the newest notice that names it, and a company no notice
names pays the all-others (or country-wide) rate. This module reads both from the notices.

`fetch` keeps, for each order with a stored scope (see `adcvd`), the newest final results of up to three
reviews and the order notice, each cut to the parts `parse` reads: the rate tables (the Federal
Register prints them as fixed-width text between rules of dashes), the paragraph that states the
period of review, the cash deposit paragraph, the paragraphs that state a rate in words, and the lists of the
companies not examined one by one. When an order notice prints no rates and sends the reader to the final
determination ("the rates noted below" over a picture, "as noted in the Final Determination"), that determination is
found among the case's documents and kept too. `parse` turns those into one row per company and notice, each with
the row or sentence it was read from (`quote`) and the heading it is printed under (`paragraph`): a table's rows are
kept under the country printed over them when one notice covers several countries, and a notice's sentences are
read only when its tables give the case nothing. When no country printed over the tables tells them apart, their
blocks of rows are placed by the order the notice's head lists its case numbers (`docket_rows`), checked against the
title and any case number printed beside them.
"""
import html
import json
import re

from . import adcvd, http
from ..tariff_book import company_key

REVIEWS_KEPT = 3
MAX_TABLES = 40000
MONTHS = adcvd.MONTHS
REVIEW_TITLE = re.compile(r"\bFinal Results\b.*\b(?:Administrative|New Shipper) Review", re.I)
NOT_REVIEW_TITLE = re.compile(r"Preliminary|Sunset|Five-Year|Expedited|Changed Circumstances|Correction|"
                              r"Not in Harmony(?!.*Amended)", re.I)
INVESTIGATION_TITLE = re.compile(r"(?:Antidumping|Countervailing) Duty Orders?\b|Final (?:Affirmative )?"
                                 r"(?:Determination|Countervailing Duty Determination)", re.I)
NOT_INVESTIGATION_TITLE = re.compile(r"Continuation|Revocation|Rescission|Initiation|Preliminary|Opportunity|"
                                     r"Sunset|Administrative Review|Court Decision|Circumvention|Scope|"
                                     r"Changed Circumstances|Correction|Extension|Postponement|Finding,", re.I)


def is_review_results(title):
    return bool(REVIEW_TITLE.search(title)) and not NOT_REVIEW_TITLE.search(title)


def is_investigation(title):
    return bool(INVESTIGATION_TITLE.search(title)) and not NOT_INVESTIGATION_TITLE.search(title)


def segment_of(title):
    """'review' for the final results of an administrative or new shipper review, 'investigation' for
    the order or the final determination, '' for any other notice."""
    if is_review_results(title):
        return "review"
    if is_investigation(title):
        return "investigation"
    return ""


def chosen(notices, case_number="", country=""):
    """The notices worth reading for one case, newest first: up to three review results and the newest
    order or final determination, one that names the case's kind of duty (and the case's country, when one
    is given) when there is one. notices: as the Federal Register search returns them."""
    # C1-...: corrections; Z8-... and R1-...: a correction or a reprint of another document, printed again
    usable = [n for n in notices if not n["document_number"].startswith(("C", "Z", "R"))]
    usable.sort(key=lambda n: (n["publication_date"], n["document_number"]), reverse=True)
    reviews = [n for n in usable if segment_of(n["title"]) == "review"][:REVIEWS_KEPT]
    orders = [n for n in usable if segment_of(n["title"]) == "investigation"]
    word = {"A": "Antidumping", "C": "Countervailing"}.get(case_number[:1])
    if word and any(word in n["title"] for n in orders):
        orders = [n for n in orders if word in n["title"]]
    if country:
        # The search finds a case number wherever a notice prints it, even in another order's notice.
        named = re.compile(r"(?i)\b(?:%s)\b" % _words(country))
        if any(named.search(n["title"]) for n in orders):
            orders = [n for n in orders if named.search(n["title"])]
    # An order notice prints the cash deposit rates; a final determination before it may print them too.
    order = next((n for n in orders if adcvd.ORDER_TITLE.search(n["title"])), orders[0] if orders else None)
    return reviews + ([order] if order else [])


# -- fetch -------------------------------------------------------------------
def notices_for(case_number, cache=None, **kwargs):
    """The Federal Register search for one case number (see adcvd.notices_for), kept in the cache folder
    so that a run that stops can start again without asking twice."""
    path = cache / "search" / ("%s.json" % case_number) if cache else None
    if path and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    found = adcvd.notices_for(case_number, **kwargs)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(found), encoding="utf-8")
    return found


def raw_notices(case_numbers, cache, log=print, countries=None, **kwargs):
    """{case_number: [(notice, raw text)]} of the chosen notices of each case, and [{case_number, reason}]
    of the searches or downloads that failed. countries: {case_number: ITA's country name}, to choose the
    order notice that names the case's country."""
    out, failures = {}, []
    for i, number in enumerate(case_numbers):
        if i % 50 == 0:
            log("deposit rates: case %d of %d" % (i, len(case_numbers)))
        try:
            out[number] = [(n, adcvd._cached_text(n, cache, **kwargs))
                           for n in chosen(notices_for(number, cache, **kwargs), number,
                                           (countries or {}).get(number, ""))]
        except http.FetchError as exc:
            failures.append({"case_number": number, "reason": str(exc)})
    return out, failures


# -- excerpt: what parse reads, kept from each notice ------------------------
# A Federal Register table sits between rules of dashes: a rule, the column heads, a rule, the rows, a rule.
# Footnotes are set off by rules of exactly 75 dashes, and the header of the notice by one before the agency.
RULE = re.compile(r"-{40,74}|-{76,240}")              # 75 dashes set off footnotes
PAGE = re.compile(r"\n[ \t]*\n\[\[Page \d+\]\][ \t]*\n(?:[ \t]*\n)*")
HEADS = re.compile(r"(?i)margin|rate|percent|subsid|exporter|producer|manufacturer|company")
PERIOD = re.compile(r"(?i)period of (review|investigation)\W{0,12}(?:\((?:POR|POI)\)\W{0,4})?(?:is |was |of )?"
                    r"(?:from )?((?:%s) \d{1,2}, ?\d{4}),? (?:through|to) ((?:%s) \d{1,2}, ?\d{4})" % (MONTHS, MONTHS))
DEPOSIT_HEAD = re.compile(r"(?i)cash deposit|^(?:continuation of )?suspension of liquidation$")


def _without_page_breaks(raw):
    """The text without the blank lines a page break leaves: GPO's text marks a new page with "[[Page 30000]]"
    between blank lines, which inside a table would end the block of rows that goes on below it."""
    return PAGE.sub("\n", raw)


def tables(lines):
    """[(head lines, body lines, the text above, follows, heading)] of the fixed-width tables in a notice. The text
    above runs back to the previous table (at most 40 lines), so that a country named over a table is kept with it.
    heading: the section heading the table is printed under ("Final Results of Review"), '' when none is found
    in the 80 lines above.
    follows: the table comes right after the previous one, with only a heading between (a notice on several
    countries that starts a new table, with heads of its own, for one of them)."""
    rules = [i for i, line in enumerate(lines) if RULE.fullmatch(line) and i > 12]
    out, k, last_bottom, closing = [], 0, -1, None
    while k + 2 < len(rules):
        top, middle, bottom = rules[k:k + 3]
        head = lines[top + 1:middle]
        # The rule closing one table may also open the next, when the next one's heads follow it after blank
        # lines; heads are then set out in columns, never a paragraph of text.
        heads_only = top != closing or all(re.search(r"\S {3,}\S", h) or len(h) - len(h.lstrip()) >= 8
                                           for h in head if h.strip()) and (any(
            _figures(line) for line in lines[middle + 1:bottom]) or bottom - middle == 2 and _heading_line(lines[middle + 1]))
        if 0 < len([h for h in head if h.strip()]) <= 14 and HEADS.search(" ".join(head)) and bottom - middle > 1 \
                and heads_only:
            # (footnotes left out: a footnote between a heading and its table may name another country)
            before = [line.strip() for line in _without_notes(lines[max(0, top - 40, last_bottom + 1):top])
                      if line.strip()]
            follows = last_bottom >= 0 and top - last_bottom <= 8 and len(before) <= 2
            # Some tables go on in blocks set off by rules, each under a centred country name. A block of rows
            # follows the rule with no blank line; a heading is kept with the table only when rows follow it
            # (with or without blank lines), not when it heads a new table of its own.
            k += 3
            end = bottom
            while k < len(rules) and rules[k] > bottom + 1:
                block = lines[bottom + 1:rules[k]]
                if not all(line.strip() for line in block):
                    break
                after = lines[rules[k] + 1:rules[k + 1]] if k + 1 < len(rules) else lines[rules[k] + 1:]
                contiguous = k + 1 < len(rules) and bool(after) and all(line.strip() for line in after)
                heading = _heading_line(block[-1]) and (len(block) == 1 or any(_figures(x) for x in block))
                if not heading or contiguous and any(_figures(line) for line in after):
                    bottom = end = rules[k]          # rows, or a heading with rows right under its rule
                    k += 1
                    continue
                # A heading whose rows are set off by blank lines, or left without a closing rule at a page
                # break: the rows run to the first blank line after them, and the next rule starts a new table.
                loose = None if contiguous else _rows_end(after)
                if loose is not None:
                    bottom, end = rules[k], rules[k] + 1 + loose
                    k += 1
                elif len(block) > 1:
                    end = rules[k] - 1               # rows, then the heading of the next table: leave it to that one
                break
            heading = next((lines[i].strip() for i in range(top - 1, max(0, top - 80), -1) if adcvd._heading(lines, i)),
                           "")
            out.append((head, lines[middle + 1:end], " ".join(before), follows, heading))
            last_bottom = end if end < len(lines) and RULE.fullmatch(lines[end]) else end - 1
            if rules[k - 1] == end:
                k, closing = k - 1, end
        else:
            k += 1
    return out


def _without_notes(lines):
    """The lines without footnote paragraphs: a paragraph starting "    \\5\\ Merchandise produced ..." runs to the
    next blank line or rule."""
    out, inside = [], False
    for line in lines:
        if re.match(r"\s+\\\d+\\\s", line):
            inside = True
        elif not line.strip() or set(line.strip()) == {"-"}:
            inside = False
        if not inside:
            out.append(line)
    return out


def _heading_line(line):
    """A country (or other) heading centred over the rows below it: no figures, indented, short."""
    return not _figures(line) and len(line) - len(line.lstrip()) >= 10 and len(line.strip()) <= 40


def _rows_end(after):
    """Where the rows set off by blank lines at the start of `after` end (the index of the blank line after
    them), or None when the first lines of text there carry no rates."""
    first = next((i for i, line in enumerate(after) if line.strip()), len(after))
    last = next((i for i in range(first, len(after)) if not after[i].strip()), len(after))
    return last if any(_figures(line) for line in after[first:last]) else None


# The appendix of a review's final results that names the companies not selected for individual examination:
# "Appendix II / Companies Not Selected for Individual Examination", "Non-Examined Companies Receiving a
# Review-Specific Rate", "Non-Selected Exporters/Producers", "Companies Eligible for Separate Rate Status"...
APPENDIX_LINE = re.compile(r"Appendix(?: [IVX]+| [A-Z]| \d+)?\.?(?:\s*--\s*(.*))?")
APPENDIX_LIST = re.compile(r"(?i)not (?:selected|individually examined)|non-?(?:selected|examined|individually)|"
                           r"review-specific|receiving a separate rate|separate rates? (?:status|companies)|"
                           r"eligible for (?:a )?separate rate")
NOT_APPENDIX_LIST = re.compile(r"(?i)-wide|rescind|rescission|no shipments|not (?:be )?eligible|topics|scope")
APPENDIX_END = re.compile(r"\[FR Doc\.|BILLING CODE")


def appendices(lines):
    """[{heading, text}] of the appendices of a notice that list the companies not examined one by one: the
    heading as printed and the lines below it, without footnotes, up to the next appendix or the end."""
    starts = [i for i, line in enumerate(lines) if APPENDIX_LINE.fullmatch(line.strip())
              and (i == 0 or not lines[i - 1].strip())]
    out = []
    for n, i in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        end = next((j for j in range(i, end) if APPENDIX_END.search(lines[j])), end)
        same_line = APPENDIX_LINE.fullmatch(lines[i].strip()).group(1)
        j = i + 1
        while j < end and not lines[j].strip():
            j += 1
        heading = [same_line] if same_line else []
        if not same_line:
            while j < end and lines[j].strip() and len(heading) < 3 and not RULE.fullmatch(lines[j].strip()):
                heading.append(lines[j].strip())
                j += 1
        heading = " ".join(heading)
        if APPENDIX_LIST.search(heading) and not NOT_APPENDIX_LIST.search(heading):
            body = adcvd._without_footnotes(lines[j:end])
            out.append({"heading": heading, "text": "\n".join(line.rstrip() for line in body).strip("\n")})
    return out


def appendix_names(text):
    """The companies of an appendix list, in order: each numbered item ("12. Name ..."), its wrapped lines
    joined. An item that names several companies separated by semicolons (affiliates collapsed into one
    entity, or a company with its trade names) stays one choice, as Commerce treats it."""
    items, open_item = [], False
    for line in (text or "").split("\n"):
        number = re.match(r"\s*\d{1,4}\.\s+(\S.*)", line)
        if number:
            items.append([number.group(1)])
            open_item = True
        elif open_item and line.strip() and not RULE.fullmatch(line.strip()):
            items[-1].append(line.strip())
        else:
            open_item = False
    return [name for name in (_clean(_join(parts)) for parts in items) if name]


# The words of the heads over a two-column appendix list ("Non-individually examined exporters receiving separate
# rates / Producers supplying the non-individually-examined exporters receiving separate rates").
HEAD_WORDS = {"exporter", "exporters", "producer", "producers", "non", "individually", "examined", "receiving",
              "separate", "rate", "rates", "supplying", "the", "selected", "company", "companies", "name", "no",
              "number", "manufacturer", "manufacturers", "and", "or"}
NAME_ENDS = re.compile(r"(?:\.|\)|\b(?:Ltd|Limited|Inc|LLC|LLP|Corp|Corporation|Company|Co|Bhd|GmbH|AB|AG|SpA|S\.A|JSC|"
                       r"PLC|Partnership|Pvt|Group|Industries|Factory)\.?)$", re.I)


def _head_line(line):
    words = re.findall(r"[A-Za-z]+", line)
    return bool(words) and all(w.lower() in HEAD_WORDS for w in words)


# "\6\ The companies not selected for individual examination are: (1) BFN Forgings Private Limited, (2) Echjay
# Industries Pvt. Ltd., and (3) Munish Forge Private Limited (Munish)."
NAMED_LIST = re.compile(r"(?i)(?:companies|respondents|firms|exporters)[^.;:]{0,40}?not (?:selected|individually examined)"
                        r"[^.;:]{0,40}?(?:are|were|include)\s*:?\s*(?=\(1\))")
TEXT_ITEM = re.compile(r"\((\d+)\)\s+(.+?)(?=,?\s+(?:and\s+)?\(\d+\)\s|\.\s+(?!(?:Ltd|Limited|Co|Inc|Bhd|Pvt|S\.A)\b)[A-Z]|"
                       r"\.?\s*$)")


def named_in_text(raw):
    """[{heading, text, in_text}] of the lists of companies not examined one by one that a notice prints in a
    sentence of its text or footnotes, numbered "(1) ..., (2) ..., and (3) ...": heading says where (the
    footnote's mark, or the heading over the paragraph); text is the sentence from the list's first item."""
    out = []
    places = [("footnote %s" % mark, text) for mark, text in footnotes(raw).items()]
    places += [(p["heading"], p["text"]) for p in _paragraphs(adcvd._without_footnotes(adcvd.plain_lines(raw)))]
    for where, text in places:
        found = NAMED_LIST.search(text)
        if found:
            out.append({"heading": where, "text": text[found.end():], "in_text": True})
    return out


def text_entries(text):
    """[(name, '', listed as)] of a numbered list in a sentence: "(1) BFN Forgings Private Limited, (2) Echjay
    Industries Pvt. Ltd., and (3) Munish Forge Private Limited (Munish)". The list ends at the sentence's end."""
    return [(_clean(m.group(2)), "", m.group(0).strip()) for m in TEXT_ITEM.finditer(text) if _clean(m.group(2))]


def appendix_entries(text):
    """[(exporter, producer, listed as)] of an appendix list of companies not examined one by one, however it is
    printed: numbered items ("12. Name", "12.......  Exporter  Producer"), a list without numbers, one company
    a line (a name that runs over two lines is joined when its first line does not end like a company's name:
    "Ltd.", "Inc", a full stop or a bracket), or two columns of exporter and producer pairs under heads naming
    both. producer is '' in a list of one column. listed as: the item as printed, its lines joined."""
    lines = [line.rstrip() for line in (text or "").split("\n")]
    while lines and (not lines[0].strip() or _head_line(lines[0])):
        lines = lines[1:]
    heads = text[:len(text) - len("\n".join(lines))] if lines else text or ""
    pairs = bool(re.search(r"(?i)\bexporters?\b", heads) and re.search(r"(?i)\bproducers?\b", heads))
    numbered = [re.match(r"\s*(\d{1,4})\.(?:\s+|\.{2,}\s*)(?=\S)", line) for line in lines]
    if not pairs and any(numbered):
        return [(name, "", name) for name in appendix_names(text)]
    body = [" " * m.end() + line[m.end():] if m else line for line, m in zip(lines, numbered)]
    if pairs:
        cut = (_boundaries([line[:_figures(line)[0][0]] if _figures(line) else line for line in body], 1) or [0])[0]
        start = min((len(line) - len(line.lstrip()) for line in body if line.strip()), default=0)
        items = []
        for line, number in zip(body, numbered):
            left, right = line[:cut], line[cut:]
            if number or left.strip() and len(left) - len(left.lstrip()) <= start:
                items.append([[left], [right]])
            elif items:
                items[-1][0].append(left)
                items[-1][1].append(right)
        out = []
        for left, right in items:
            exporter, producer = _clean(_join(left)), _clean(_join(right))
            if exporter and producer and not _head_line(exporter):
                out.append((exporter, producer, "%s | %s" % (exporter, producer)))
        return out
    names = []
    for line in body:
        if not line.strip():
            continue
        if names and (not NAME_ENDS.search(names[-1]) or line.strip()[:1].islower()):
            names[-1] = _join([names[-1], line])
        else:
            names.append(line.strip())
    return [(n, "", n) for n in (_clean(name) for name in names) if n]


def excerpt(raw):
    """{tables, period, deposits, appendix} of one notice: its tables as printed (fixed-width text, so that
    columns can be told apart) with the words just above each, the sentence that gives the period of review or
    investigation, the cash deposit section, and the appendices that list the companies not examined one by
    one (see `appendices`)."""
    lines = adcvd._without_footnotes(adcvd.plain_lines(raw))
    text = " ".join(" ".join(lines).split())
    period = PERIOD.search(text)
    deposits, i = "", 0
    while i < len(lines):
        if adcvd._heading(lines, i) and DEPOSIT_HEAD.search(lines[i].strip()):
            j = i + 1
            while j < len(lines) and not adcvd._heading(lines, j):
                j += 1
            deposits = " ".join(" ".join(lines[i + 1:j]).split())
            break
        i += 1
    found = [dict({"above": above[-1500:], "table": "\n".join(head) + "\n" + "-" * 20 + "\n" + "\n".join(body),
                   "heading": heading}, **({"follows": True} if follows else {}))
             for head, body, above, follows, heading in tables(adcvd.plain_lines(_without_page_breaks(raw)))]
    out = {"tables": found, "period": period.group(0) if period else "", "deposits": deposits[:3000],
           "appendix": appendices(adcvd.plain_lines(raw))}
    stated = statements(lines)
    if stated:
        out["statements"] = stated
    named = named_in_text(raw)
    if named:
        out["appendix"] = out["appendix"] + named
    pointing = pointers(raw)
    if pointing and not found:
        out["points_to"] = pointing
    return out


# -- notices that send the reader to an earlier one ---------------------------
# An order notice may print no rates and send the reader to the final determination instead: "Commerce also
# intends to instruct CBP to require cash deposits equal to the estimated weighted-average dumping margins listed
# in the LTFV Final Determination.\7\" with the footnote "\7\ See LTFV Final Determination, 90 FR at 39370."
# Others print the rates as a picture ("[GRAPHIC] [TIFF OMITTED]") under "a cash deposit ... equal to the rates
# noted below". Either way the rates are those of the case's final determination, which `fetch` then stores.
FINAL_DETERMINATION = re.compile(r"\bFinal (?:[A-Z][\w-]* )?Determinations?\b")
NOTED_BELOW = re.compile(r"(?i)cash deposit[^.;]{0,200}?(?:rates?|amounts?) (?:noted|listed|indicated) below")
CITATION = re.compile(r"(\d{2,3}) FR (?:\d+ )?at (\d+)")


def footnotes(raw):
    """{mark: text} of a notice's footnotes ("\\7\\ See LTFV Final Determination, 90 FR at 39370.")."""
    out, mark = {}, None
    for line in adcvd.plain_lines(raw):
        found = re.match(r"\s{2,}\\(\d+)\\\s+(.*)", line)
        if found:
            mark = found.group(1)
            out[mark] = found.group(2).strip()
        elif mark and line.strip() and not line.startswith("-----"):
            out[mark] += " " + line.strip()
        else:
            mark = None
    return out


def pointers(raw):
    """[{quote, heading, pages, kind}] of the sentences of a notice's cash deposit paragraphs that send the reader
    to the rates of a final determination: the sentence as printed, the heading over it, the [volume, page] of
    the Federal Register its footnotes cite, and the kind of duty it is about ('A', 'C' or '')."""
    lines = adcvd._without_footnotes(adcvd.plain_lines(raw))
    notes = footnotes(raw)
    out, heading = [], ""
    for statement in _paragraphs(lines):
        heading = statement["heading"]
        text = statement["text"]
        if not re.search(r"(?i)cash deposit", text):
            continue
        for clause in clauses(text):
            pictured = statement["graphic"] and NOTED_BELOW.search(clause)
            if not (pictured or re.search(r"(?i)cash deposit|rates|margins", clause) and FINAL_DETERMINATION.search(
                    clause) and re.search(r"(?i)listed|indicated|noted|set forth", clause)):
                continue
            pages = [[int(v), int(p)] for mark in re.findall(r"\\(\d+)\\", clause)
                     for v, p in CITATION.findall(notes.get(mark, ""))]
            context = clause + " " + heading
            kind = "A" if re.search(r"dumping|\bLTFV\b|--AD\b", context, re.I) else \
                "C" if re.search(r"countervail|subsid|\bCVD\b", context, re.I) else ""
            out.append({"quote": clause, "heading": heading, "pages": pages, "kind": kind})
    return out


def _paragraphs(lines):
    """[{heading, text, graphic}] of a notice's paragraphs; graphic: a picture ("[GRAPHIC]") follows it."""
    out, heading, paragraph = [], "", []

    def close(i):
        if paragraph:
            following = [line for line in lines[i:i + 8] if line.strip() and not re.match(
                r"\s*(?:BILLING CODE|\[\[Page)", line)]
            out.append({"heading": heading, "text": " ".join(" ".join(paragraph).split()),
                        "graphic": bool(following) and following[0].lstrip().startswith("[GRAPHIC]")})
        paragraph.clear()

    for i, line in enumerate(lines):
        if not line.strip() or RULE.fullmatch(line.strip()) or line.lstrip().startswith("[GRAPHIC]"):
            close(i)
            continue
        if adcvd._heading(lines, i):
            close(i)
            heading = line.strip()
            continue
        if line.startswith("    ") and line[4:5].strip():
            close(i)
        paragraph.append(line)
    close(len(lines))
    return out


# -- rates stated in words ---------------------------------------------------
# Many notices print no table: a review that only confirms the country-wide rate, an old notice, a review of one
# company. They state the rates in the text: "the cash deposit rate for Onoda will be 24.27", "Wah Yuen's cash
# deposit rate will continue to be its existing exporter-producer specific rate, 30.55 percent", "the Vietnam-wide
# entity rate (i.e., 116.31 percent)", "the ``all others'' rate ... will be 70.23 percent", "The new rates are:
# 70.52 for Onoda; 69.89 for Nihon; and 70.23 for ``All Others''", and "Wah Yuen, Tianjin Tonghe, and Ningbo
# Homey are part of the China-wide entity".
FIGURE = r"(?<![\d.])(?<!CFR )(\d{1,3}\.\d{1,2})(?!\d)(?!\.\d)"
STATES = re.compile(r"(?i)-\s?wide (?:entity|rate)|all[- ]others|``all others|cash deposit rate|rates are:")
NOT_A_STATEMENT = re.compile(r"(?i)preliminar")
MAX_STATEMENTS = 12


def statements(lines):
    """[{heading, text}] of the paragraphs of a notice (footnotes left out) that state a rate in words: the
    heading the paragraph is under, and its text with the line breaks closed up. A paragraph starts after a
    blank line or at a line indented four spaces."""
    found = [{"heading": p["heading"], "text": p["text"][:2500]} for p in _paragraphs(lines)
             if STATES.search(p["text"]) and (re.search(FIGURE, p["text"]) or re.search(
                 r"(?i)part of the \S+-\s?wide", p["text"])) and not NOT_A_STATEMENT.search(p["text"])]
    return found[:MAX_STATEMENTS]


def clauses(text):
    """The clauses of a paragraph, as printed: split at semicolons, before a numbered item ("(2) for all ...") and
    at the end of each sentence, which keeps its footnote mark ("... Final Determination.\\7\\")."""
    cuts, start = [], 0
    for found in re.finditer(r"(;|:|(?<=[a-z0-9)'])\.(?:\\\d+\\)?)\s+(?=[A-Z(`\\])", text):
        if found.group(1) == ":" and not re.match(r"\(\d+\)\s", text[found.end():]):
            continue
        if found.group(1) == ";" or found.group(1) == ":" or found.group(1).startswith("."):
            cuts.append(text[start:found.end(1)])
            start = found.end()
    cuts.append(text[start:])
    return [c.strip().rstrip(";:").strip() for c in cuts if c.strip()]


NOT_A_NAME = re.compile(r"(?i)^(?:all|the|each|any|previously|merchandise|producers?|exporters?|companies|firms|these|"
                        r"those|respondents?|other|such|a |an |for |subject|non-)")
STATED_COMPANY = (
    re.compile(r"cash deposit rate (?:for|of) (?P<who>[A-Z][^;:,]{1,80}?) will (?:continue to )?be [^;]{0,60}?"
               + FIGURE),
    re.compile(r"(?P<who>[A-Z][\w&.,' ()/-]{1,80}?)'s cash deposit rate will (?:continue to )?be [^;]{0,80}?" + FIGURE
               + " percent"),
)
LISTED_RATES = re.compile(r"(?i)rates are:\s*(?P<items>.+)")
LISTED_ITEM = re.compile(FIGURE + r"(?: percent)? for (?:``)?(?P<who>[^;`']{2,60}?)(?:'')?\s*(?=;|\.?$|,? and )")
NAME = r"[A-Z][\w&.'/-]*(?:\s+(?:[A-Z(][\w&.'()/-]*|&|of|de|and)){0,6}"
MEMBERS = re.compile(r"^(?:(?:Accordingly|Therefore|Thus|As a result|As such|Consequently),\s+)?"
                     r"(?P<who>%s(?:,\s+(?:and\s+)?%s)*(?:,?\s+and\s+%s)?),? (?:are|is) (?:also )?part of the "
                     r"(?P<country>[A-Z][\w.']{1,30}?)-\s?wide entity" % (NAME, NAME, NAME))
STATED_WIDE = re.compile(r"(?P<country>[A-Z][\w.']{1,30}?)-\s?wide (?:entity|rate)")
STATED_OTHERS = re.compile(r"(?i)(?:``)?all[- ]others?(?:'')? rate")


def _names(text):
    """Company names of a list in a sentence: "Wah Yuen, Tianjin Tonghe, and Ningbo Homey"."""
    text = re.sub(r"^(?:Accordingly|Therefore|Thus|As a result|As such|Consequently),\s+", "", text.strip())
    return [n.strip() for n in re.split(r",\s+(?:and\s+)?|\s+and\s+", text) if n.strip()]


def stated_rates(statements_, country):
    """(rows, others) the text of a notice states for one country: rows [{exporter, producer, rate, unit, kind,
    quote, heading}] of the companies whose rate it states in words, others (rate, unit, basis, quote, heading)
    or None. A company the notice finds part of the country-wide entity gets that entity's rate, quoted from the
    sentence that says so. country: ITA's name of the case's country."""
    words = re.compile(r"(?i)\b(?:%s)\b" % _words(country))
    rows, wide, others, members = [], None, None, []
    for statement in statements_ or []:
        for clause in clauses(statement["text"]):
            if re.search(r"(?i)\bassess|liquidat|per (?:kilogram|kg)", clause):
                continue                     # what entries already made pay, not the deposit on new ones
            figure = re.search(FIGURE, clause)
            found = STATED_WIDE.search(clause)
            if found and figure and words.fullmatch(found.group("country")) and wide is None:
                wide = (float(figure.group(1)), "percent", "%s-wide entity" % found.group("country"), clause,
                        statement["heading"])
                continue
            if STATED_OTHERS.search(clause) and figure and others is None:
                others = (float(figure.group(1)), "percent", "all-others rate", clause, statement["heading"])
                continue
            member = MEMBERS.search(clause)
            if member and words.fullmatch(member.group("country")):
                members += [(name, clause, statement["heading"]) for name in _names(member.group("who"))]
                continue
            listed = LISTED_RATES.search(clause)
            for item in LISTED_ITEM.finditer(listed.group("items") if listed else ""):
                who = item.group("who").strip()
                if STATED_OTHERS.search(who + " rate") or re.fullmatch(r"(?i)all others?", who):
                    if others is None:
                        others = (float(item.group(1)), "percent", "all-others rate", clause, statement["heading"])
                elif not NOT_A_NAME.match(who):
                    rows.append({"exporter": who, "producer": "", "rate": float(item.group(1)), "unit": "percent",
                                 "kind": "company", "quote": clause, "heading": statement["heading"]})
            for pattern in STATED_COMPANY:
                for found in pattern.finditer(clause):
                    who = re.sub(r"^(?:Rather|However|Accordingly|Therefore|Thus|Instead|Moreover|Additionally),\s+",
                                 "", found.group("who").strip())
                    if not NOT_A_NAME.match(who):
                        rows.append({"exporter": who, "producer": "", "rate": float(found.group(2)), "unit": "percent",
                                     "kind": "company", "quote": clause, "heading": statement["heading"]})
    if wide is not None:
        others = wide
        named = {company_key(r["exporter"]) for r in rows}
        rows += [{"exporter": name, "producer": "", "rate": wide[0], "unit": "percent", "kind": "company",
                  "quote": clause, "heading": heading} for name, clause, heading in members
                 if company_key(name) not in named]
    return rows, others


# -- parse -------------------------------------------------------------------
# not a footnote mark (\6\), but a figure may carry one ("189.37\1\")
NUMBER = re.compile(r"(?<![\w.\\])(?:\$\s?)?(\d{1,4}(?:\.\d+)?)(?![\w.])(?!\\(?!\d+\\))")
FOOTMARK = re.compile(r"\\\d+\\|\*+|\(\d+\)")
ABBREVIATION = re.compile(r"\b(?:Ltd|Inc|Co|Corp|Bhd|Pvt|Pte|Pty|Ltda|Mfg|Ind|Intl|Jr|S\.A|C\.V|L\.P|S\.p\.A|A\.S|"
                          r"S\.L|B\.V|N\.V|L\.L\.C|S\.A\.S|S\.R\.L|Sti|Tic|Sirketi|Ve|Pt|A\.G|e\.V|S\.A\.B)$", re.I)
ALL_OTHERS = re.compile(r"(?i)^all[- ]others?\b")
COUNTRY_WIDE = re.compile(r"(?i)^(?:[A-Z][\w ]{1,30}: )?(?:the )?([A-Z][\w.']{1,30}?)[- ]wide\b")
# The row of the rate for companies not selected for individual examination, however a notice words it ("Review-
# Specific Rate for Non-Examined Companies", "Rate for Non-Selected Companies Under Review", "Separate Rate
# Companies", "Companies Receiving a Separate Rate", "Producers Supplying the Non-Individually-Examined ...").
NON_SELECTED = re.compile(r"(?i)non-?selected|non-?(?:individually[- ])?examined|not selected for individual|"
                          r"not individually examined|^review[- ]specific|^(?:the )?separate[- ]rates? "
                          r"(?:companies|applicable|for|respondents)|^companies receiving a separate rate|"
                          r"^producers supplying the non")
NON_SELECTED_LABEL = "Companies not selected for individual examination (listed in the notice)"
DEPOSIT_ALL_OTHERS = re.compile(r"(?i)all[- ]others? rate[^.;]{0,120}?(\d{1,3}(?:\.\d+)?) percent|"
                                r"(\d{1,3}(?:\.\d+)?) percent[^.;]{0,80}?all[- ]others? rate")
DEPOSIT_COUNTRY_WIDE = re.compile(r"(?i)([A-Z][\w.']{1,30}?)-wide (?:entity|rate)[^.;]{0,120}?"
                                  r"(?:(\d{1,3}(?:\.\d+)?) percent|\$(\d+(?:\.\d+)?) per (kilogram|kg))")


def _iso(text):
    month, day, year = re.match(r"(\w+) (\d{1,2}), ?(\d{4})", text).groups()
    return "%s-%02d-%02d" % (year, MONTHS.split("|").index(month) + 1, int(day))


def period(text):
    """(segment, start, end) from the sentence that gives the period: ('review', '2024-05-01', '2025-04-30')."""
    match = PERIOD.search(text or "")
    if not match:
        return "", "", ""
    return match.group(1).lower(), _iso(match.group(2)), _iso(match.group(3))


def _letters(text):
    """GPO's text marks letters outside ASCII by their HTML names in brackets: Soci[eacute]t[eacute]."""
    return re.sub(r"\[([A-Za-z]{2,8})\]", lambda m: html.unescape("&%s;" % m.group(1)) if html.unescape(
        "&%s;" % m.group(1)) != "&%s;" % m.group(1) else m.group(0), text)


def _clean(name):
    name = _letters(FOOTMARK.sub("", name)).replace("$", "").replace("=", "")
    name = re.sub(r"\s+", " ", name).strip()
    stripped = re.sub(r"(?:\s?\.){2,}$", "", name).strip()
    if stripped != name and ABBREVIATION.search(stripped):
        stripped += "."
    return stripped.rstrip(" :;,")


def _join(parts):
    out = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        out = out + part if not out or out.endswith(("/", "-")) else out + " " + part
    return out


def _figures(line):
    """[(position, value, in dollars)] of the figures at the right of a table line: after a gap of two spaces
    or a dot leader, so that a number inside a name ("Plant 2", "(No. 1)") is not taken for a rate."""
    out = []
    for match in NUMBER.finditer(line):
        before = line[:match.start()]
        if match.start() > 24 and (before.endswith("  ") or re.search(r"\.{2,}\s*\$?\s?$|\*\s?$|\\\s?$", before)):
            out.append((match.start(), float(match.group(1)), "$" in match.group(0)))
    return out


def _boundaries(lines, wanted):
    """Where the second and third columns of names start: the positions at which most lines start a run of
    text after a gap of two spaces or more. Heads are centred over their columns, so the body decides. A name's
    second line is printed one or two places further in (" Ltd./Chongqing Dajiang..."), so starts that close
    count as one column, which starts at the leftmost of them."""
    if not wanted:
        return []
    starts = {}
    for line in lines:
        for match in re.finditer(r"(?<=\S)(?:\.*\s{2,}|\.{2,}\s+)(?=\S)", line):
            starts[match.end()] = starts.get(match.end(), 0) + 1
            # where a dot leader ends: the column's left edge when its names are set flush right
            leader = re.match(r"\.{3,}", line[match.start():])
            if leader and match.end() - (match.start() + leader.end()) > 2:
                edge = match.start() + leader.end()
                starts[edge] = starts.get(edge, 0) + 1
    groups = []
    for x in sorted(starts):
        if groups and x - groups[-1][0] <= 2:
            groups[-1].append(x)
        else:
            groups.append([x])
    common = sorted(groups, key=lambda g: (-sum(starts[x] for x in g), g[0]))[:wanted]
    return sorted(g[0] for g in common)


def _layout(head_text):
    """(country column, two name columns, producer first) from a table's column heads."""
    words = re.findall(r"(?i)\b(?:country|exporters?|producers?|manufacturers?|companies|company)\b|/| or | and ",
                       head_text)
    joined = re.search(r"(?i)(?:exporters?|producers?|manufacturers?)\s*(?:/|or|and(?:/or)?)\s*"
                       r"(?:exporters?|producers?|manufacturers?)", head_text)
    exporter = re.search(r"(?i)\bexporters?\b", head_text)
    producer = re.search(r"(?i)\b(?:producers?|manufacturers?)\b", head_text)
    two = bool(exporter and producer and not joined and words)
    first = bool(two and producer.start() < exporter.start())
    return bool(re.search(r"(?i)\bcountry\b", head_text)), two, first


def _place_line(line, places):
    """(country, the line with the country blanked out) when a line starts with a country of the notice: printed
    alone ("Brazil......", "Korea:"), or before the first company ("Korea....  Hyundai HYSCO....", "Korea: Huvis
    Corporation"). (None, line) otherwise."""
    if places is None:
        return None, line
    found = re.match(r"(?i)\s*(%s)(?:\s*:\s*|\.{3,}\s*|\s*$)" % places.pattern.replace("(?i)", "", 1), line)
    if not found:
        return None, line
    return found.group(1), " " * found.end() + line[found.end():]


def quoted(lines):
    """A row as printed, for a reader to find it in the notice: its lines joined, dot leaders and runs of spaces
    closed up, and the GPO's character codes ("[Ccedil]") written as the letters they stand for."""
    return " ".join(_letters(re.sub(r"\.{4,}", " ", " ".join(lines))).split())


def rows_of(table, places=None, follows=False):
    """[{exporter, producer, rate, unit, kind, section, quote, heading}] of one stored table.

    kind is 'company', 'all others', 'country-wide' or 'non-selected'. A row of a table with one column of
    names ('Exporter/producer', 'Company') has the company as exporter and no producer: the rate is the
    company's whether it made or sold the goods. A table with an exporter column and a producer column (as
    in reviews of goods from China) gives the rate of that pair only. section is the country a row is
    printed under, in notices that cover several countries ('' otherwise). places: a pattern of the country
    names of the notice, so that a line naming one starts its section. quote: the row as printed (its lines
    joined, spaces closed up), so that a reader can find it in the notice. heading: the heading printed inside
    the table over the row ("Review-Specific Rate for Non-Examined Companies"), or ''. follows: the table comes
    right after another with only a country heading between (see `tables`), so heads that name only the
    exporter and producer columns still head rates.
    """
    head_text, _, body_text = table.partition("\n" + "-" * 20 + "\n")
    text = " ".join(head_text.split())
    rated = re.search(r"(?i)margin|subsid|rate|percent", text) or follows and re.search(r"(?i)exporter|producer", text)
    if not rated or re.search(r"(?i)\b(?:element|diameter|inch)\b", text):
        return []
    unit = "USD/kg" if re.search(r"(?i)dollars? per (?:kilogram|kg)|per kilogram|\$/kg", text) else "percent"
    # The deposit column: "cash deposit rate", or the margin "adjusted for subsidy offset(s)", which is what an
    # order netting export subsidies collects.
    cash = re.search(r"(?i)cash[\s-]+deposit|adjusted\s+for\s+(?:export\s+)?subsid", text)
    columns = max(1, len(re.findall(r"(?i)percent|%", text)))
    country_column, two, producer_first = _layout(text)
    lines, after_rule, ruled = [], [], True             # the first line follows the rule under the heads
    for line in body_text.split("\n"):
        if set(line.strip()) <= {"-"}:
            ruled = ruled or bool(line.strip())
            continue
        lines.append(line.rstrip())
        after_rule.append(ruled)
        ruled = False
    names = [line[:_figures(line)[0][0]] if _figures(line) else line for line in lines]
    cuts = _boundaries(names, int(country_column) + int(two))
    records, current, section, listed_under, place_next = [], None, "", "", False
    for line, left, ruled in zip(lines, names, after_rule):
        if place_next and places is not None:
            # "Exporters/producers from" on one line of a table's heads, the country on the next
            found = re.match(r"(?i)\s*(%s)\b" % places.pattern.replace("(?i)", "", 1), left)
            place_next = False
            if found:
                section, current, listed_under = _clean(found.group(1)), None, ""
                continue
        if not _figures(line) and re.fullmatch(r"(?i)\s*(?:exporters?|producers?|manufacturers?|companies)[\w/ ]*? "
                                               r"from\s*", left):
            place_next = True
            continue
        place, left = _place_line(left, None if country_column else places)
        if place:
            section, current = _clean(place), None
            if not left.strip():
                continue
        figures = _figures(line)
        indent = len(left) - len(left.lstrip())
        if not figures and (indent >= 6 or ruled) and len(left.strip()) <= 90 and NON_SELECTED.search(left.strip()):
            # "Review-Specific Rate for Non-Examined Companies" printed across the table, indented or between
            # rules: the rows under it are the companies the review did not examine, each printed with the rate
            # they pay.
            listed_under, current = _clean(left), None
            continue
        origin = re.fullmatch(r"(?i)\s*(?:exporters?|producers?|manufacturers?|companies)[\w/ ]*? from (?:the )?"
                              r"([A-Z][\w ,.'()-]{1,40}?):?\s*", left)
        if not figures and origin:
            section, current, listed_under = _clean(origin.group(1)), None, ""   # "Exporter/Producer from India:"
            continue
        centred = ruled and not figures and indent >= 10 and len(left.strip()) <= 40
        if centred or not figures and re.fullmatch(r"\s*[A-Z][\w ,.'()\[\]-]{1,60}:\s*", left):
            section = _clean(left.strip().rstrip(":"))              # "Canada:" over the rows of Canada
            current, listed_under = None, ""
            continue
        if not figures and current is not None and re.fullmatch(r"(?i)\s*(?:percent|ad|valorem|\s)+", left):
            current["printed"].append(line)          # "109.95 percent ad" with "valorem" on the next line
            continue
        parts = [left[a:b] for a, b in zip([0] + cuts, cuts + [len(left)])] if cuts else [left]
        if country_column and len(parts) > 1:
            if parts[0].strip():
                section = _clean(parts[0])
            parts = parts[1:]
        first = parts[0]
        ended = current is not None and re.search(r"\.{2,}\s*$", current["parts"][0][-1] if current["parts"][0] else "")
        starts = bool(figures) or current is None or (ended and first.strip() and len(first) - len(first.lstrip())
                                                      <= current["indent"])
        if starts:
            current = {"parts": [[] for _ in parts], "figures": figures, "section": section,
                       "indent": len(first) - len(first.lstrip()), "printed": [], "heading": listed_under}
            records.append(current)
        for i, part in enumerate(parts[:len(current["parts"])]):
            current["parts"][i].append(part)
        current.setdefault("whole", []).append(left)
        current["printed"].append(line)
    out, product = [], ""
    for record in records:
        names = [_clean(_join(p)) for p in record["parts"]]
        if not record["figures"]:
            # "Heavy Forged Hand Tools from the PRC: Axes/Adzes" over a country-wide row: an order whose classes
            # of goods each have their own country-wide rate
            found = re.search(r":\s*([A-Z][\w/ ,-]{2,40}?)\.*$", " ".join(" ".join(record["printed"]).split()))
            product = found.group(1).strip() if found else ""
            continue
        if not names[0]:
            continue
        exporter, producer = (names[1], names[0]) if producer_first and len(names) > 1 else (
            names[0], names[1] if len(names) > 1 else "")
        figures = record["figures"]
        # With a margin column and a cash deposit column (an order netting export subsidies), the deposit
        # is the last figure; so too when a row prints more figures than its table has columns of rates (a
        # country's rows printed under the heads of another country's table).
        rate = figures[-1][1] if len(figures) > 1 and (cash or len(figures) > columns) else figures[0][1]
        if not exporter and producer:            # "China-Wide Entity" printed in the first of two columns
            exporter, producer = producer, ""
        whole = _clean(_join(record["whole"]).replace("  ", " "))
        if len(names) > 1 and (COUNTRY_WIDE.match(whole) or ALL_OTHERS.match(whole)):
            exporter, producer = whole, ""       # a row printed across both columns
        kind = "company"
        if ALL_OTHERS.match(exporter):
            kind, exporter, producer = "all others", "All others", ""
        elif COUNTRY_WIDE.match(exporter):
            kind = "country-wide"
            country = COUNTRY_WIDE.match(exporter).group(1).strip()
            exporter, producer = "%s-wide entity" % (country.capitalize() if country.isupper() and len(country) > 3
                                                     else country), ""
            if product:
                # a choice of its own for each class; no one rate is the order's rate for all others
                # (named 'PRC-wide entity: Axes/Adzes', so that each class is a choice with a key of its own)
                kind, exporter = "company", "%s: %s" % (exporter, product)
        elif NON_SELECTED.search(exporter):
            # Notices word it differently; the companies themselves are listed in an appendix of each notice.
            kind, exporter, producer = "non-selected", NON_SELECTED_LABEL, ""
        out.append({"exporter": exporter, "producer": producer, "rate": rate,
                    "unit": "USD/kg" if unit == "USD/kg" or figures[0][2] else "percent", "kind": kind,
                    "section": record["section"], "quote": quoted(record["printed"]), "heading": record["heading"]})
    return out


# How the notices name the countries ITA's case list names differently.
COUNTRY_WORDS = {"People's Republic of China": "China|PRC|People's Republic", "South Korea": "Korea", "Russian Federation": "Russia",
                 "United Arab Emirates": "United Arab Emirates|UAE",
                 "Turkey": r"T(?:urkey|\[uuml\]rkiye|ürkiye|urkiye)", "Vietnam": "Viet ?nam", "Burma": "Burma|Myanmar",
                 "Czech Republic": "Czech"}


def _words(country):
    return COUNTRY_WORDS.get(country, re.escape(country))


def places_of(countries):
    """A pattern that finds any of these countries (ITA's names) as the notices print them."""
    return re.compile(r"(?i)\b(?:%s(?:%s))\b" % (REPUBLIC, "|".join(sorted({_words(c) for c in countries}, key=len,
                                                                          reverse=True))))


# "the Republic of Korea", "the Socialist Republic of Vietnam", "People's Republic of China": printed before a name.
REPUBLIC = r"(?:(?:the )?(?:Socialist |People's |Federative |Islamic |Arab |Kyrgyz |Hellenic )?Republic of (?:the )?)?"


def all_others(deposits):
    """(rate, unit, basis, quote) the cash deposit section gives everyone without a rate of their own, or None.
    basis: 'all-others rate', or '<country>-wide entity' in a non-market economy; quote: the words that state it."""
    wide = DEPOSIT_COUNTRY_WIDE.search(deposits or "")
    if wide:
        if wide.group(2):
            return float(wide.group(2)), "percent", "%s-wide entity" % wide.group(1), wide.group(0)
        return float(wide.group(3)), "USD/kg", "%s-wide entity" % wide.group(1), wide.group(0)
    found = DEPOSIT_ALL_OTHERS.search(deposits or "")
    if found:
        return float(found.group(1) or found.group(2)), "percent", "all-others rate", found.group(0)
    return None


def _is_countervailing(head):
    """A countervailing duty table heads its column 'subsidy rate'. An antidumping table names a dumping margin,
    even when its cash deposit column is 'adjusted for subsidy offsets'."""
    return bool(re.search(r"(?i)subsid", head)) and not re.search(r"(?i)dumping|margin", head)


def _rows_for(entry, case_number, country, cases, places, heads_tell):
    """The rows of one table that belong to this case. In a notice that names several cases, a table is
    the case's by the kind of duty its head names (when the notice has both kinds), and a row by the
    country it is printed under; failing that, a table by the country its head names ("Exporter/Producer
    from Brazil", when no two tables of the notice name the same one), or by the last country named in the
    text above it (a heading "Taiwan", or "For the PRC, ...").

    Rows printed before the first country heading of a table belong to the country its head names ("Exporters/
    producers from Argentina") or, failing that, to the country printed just above the table ("PRC" over a table
    that goes on under "Germany", "Japan"...)."""
    rows = rows_of(entry["table"], places, entry.get("follows", False))
    head = " ".join(entry["table"].partition("\n" + "-" * 20)[0].split())
    if len({c[0] for c in cases}) > 1 and _is_countervailing(head) != (case_number[0] == "C"):
        return []
    if len({c[2:5] for c in cases if c[0] == case_number[0]}) == 1:   # one country for this kind of duty
        return rows
    words = re.compile(r"(?i)\b(?:%s)\b" % _words(country))
    if any(r["section"] for r in rows):
        named = {p.casefold() for p in places.findall(head)}
        lead = named.pop() if len(named) == 1 else ""
        if not lead:
            found = re.search(r"(%s)(?:\s|\\\d+\\|[:.])*$" % places.pattern.replace("(?i)", "", 1), _letters(entry["above"]))
            lead = found.group(1) if found else ""
        rows = [dict(r, section=r["section"] or lead) for r in rows]
        return [r for r in rows if words.search(r["section"])]
    if heads_tell and places.search(head):
        return [dict(r, section=places.search(head).group(0)) for r in rows] if words.search(head) else []
    named = places.findall(_letters(entry["above"]))
    return [dict(r, section=named[-1]) for r in rows] if named and words.search(named[-1]) else []


def _where(table_heading, row, places=None):
    """Where a table row stands in its notice: the heading over the table, then the country and the list printed
    over the row inside it. A heading that is only the name of another country of the notice (the first of two
    tables, "Brazil", "South Africa", whose second is headed by a line just above it) is left out."""
    section = row.get("section", "")
    if (section and places is not None and places.fullmatch(table_heading.strip())
            and table_heading.strip().casefold() != section.strip().casefold()):
        table_heading = ""
    if section.strip().casefold() == table_heading.strip().casefold():
        section = ""
    return " / ".join(p for p in (table_heading, section, row.get("heading", "")) if p)


SUSPENDED = re.compile(r"(?i)agreement suspending|suspension agreement")


REVOCATION_LISTS = re.compile(r"(?i)Revoke|Transition Orders")


def _gap_reason(case_number, documents, country, stopped=None):
    """Why no rate was read for a case whose stored notices were all looked at. stopped: [(document number,
    problem)] of the notices whose tables `docket_rows` refused to place."""
    if stopped:
        return ("the tables of %s are not placed by country: %s"
                % (stopped[0][0], "; ".join(problem for _, problem in stopped)))
    if not documents:
        return "no stored review result or order notice names the case"
    if any(SUSPENDED.search(d["title"]) for d in documents):
        return ("the order is suspended by an agreement; its stored notices set no cash deposit rates by company "
                "and state no all-others rate")
    if all(REVOCATION_LISTS.search(d["title"]) for d in documents):
        return ("the only stored notices are Commerce's yearly lists of old orders it did not revoke (%s), which "
                "print no rates; the order and its reviews predate the Federal Register's online text"
                % ", ".join(sorted(d["document_number"] for d in documents)))
    pointing = [(d, p) for d in documents for p in d.get("points_to", [])
                if not p["kind"] or p["kind"] == case_number[0]]
    if pointing and not any(d.get("pointed_from") for d in documents):
        d, p = pointing[0]
        return ("notice %s prints no rates and sends the reader to the final determination (\"%s\"), which the "
                "Federal Register's search for %s does not find" % (d["document_number"], p["quote"],
                                                                    case_number))
    if not any(d["tables"] for d in documents):
        return ("no stored review result or order notice prints a rate table, and none states a rate in its text "
                "(%s)" % ", ".join(sorted(d["document_number"] for d in documents)))
    return ("the stored notices print rate tables, but none says which rows are %s's: no country heading or case "
            "number over them, or a head naming another country (%s)"
            % (country, ", ".join(sorted(d["document_number"] for d in documents if d["tables"]))))


# A notice on one product from several countries may print one rate table per country with nothing over it to
# say which country it is, or one table whose rows run on from one country to the next, each country's rows
# closed by its own all-others line:
#
#     [C-357-821 and C-560-831]
#     Biodiesel From the Republic of Argentina and the Republic of Indonesia: Countervailing Duty Orders
#       Exporters/Producers from Argentina          Subsidy rate %
#       LDC Argentina S.A ......................... 72.28
#       Vicentin S.A.I.C .......................... 71.45
#       All Others ................................ 71.87
#       Wilmar Trading Co., Ltd ................... 34.45
#       PT Musim Mas .............................. 64.73
#       All Others ................................ 38.95
#
# The rows then go to the countries in the order the head of the notice lists their case numbers, one block of
# rows (ending at an all-others line) each. A case number printed beside a block, or a country printed over a
# table's first block when no two tables name the same country, must agree with that order; when one does not,
# the notice's tables are not read for any of its cases (`docket_rows` says why).
BLOCK_END = re.compile(r"(?i)^\s*(?:all[\s-]+others?|[A-Z][\w.']{1,30}?-\s?wide entity)\b")


def _blocks(entry, places):
    """[(rows, case numbers printed beside them)] of one stored table, cut after each all-others or country-wide
    row, or None when the rows do not end in such a row (a table not set out by country). A case number in the
    table's heads or just above it is printed beside the first block; one in a line of the body, beside the block
    that line opens."""
    rows = rows_of(entry["table"], places, entry.get("follows", False))
    if not rows or rows[-1]["kind"] not in ("all others", "country-wide"):
        return None
    head, _, body = entry["table"].partition("\n" + "-" * 20 + "\n")
    out, current = [], []
    for row in rows:
        current.append(row)
        if row["kind"] in ("all others", "country-wide"):
            out.append((current, set()))
            current = []
    printed = [set() for _ in out]
    above = (entry.get("above") or "")[-200:]
    printed[0] |= set(adcvd.CASE.findall(head + " " + above))
    block = 0
    for line in body.split("\n"):
        found = adcvd.CASE.findall(line)
        if found and block < len(printed):
            printed[block] |= set(found)
        if BLOCK_END.search(line):
            block += 1
    if block != len(out):           # a wrapped or unusual all-others line: the cut cannot be checked
        return None
    return [(rows_, numbers) for (rows_, _), numbers in zip(out, printed)]


def docket_rows(document, countries, places, heads_tell=True):
    """({case_number: [(table heading, row)]}, problem) for a notice whose head lists several cases of one kind of
    duty, whose tables of that kind hold one block of rows per case (see `_blocks`), and whose tables `_rows_for`
    cannot tell apart: one table runs on from one country's rows to the next, or a table is claimed by two of the
    cases or by none. The blocks in print order then go to the cases in the order the head lists them, each row
    keeping as its heading its block's place in that order.

    problem is '' when the rows were placed, or why they were not: a case number printed beside a block that is not
    the case in that place, a table whose head names another country than the one in its place (when no two
    tables name the same country), or a title that names the countries in another order than the head lists their
    case numbers. Of the 75 stored notices whose tables each carry a printed country, the tables follow the head's
    order in 74 and the title's in 59; where the two orders agree, in all 58. ({}, '') when the notice is not of
    this shape, and its tables are read as before."""
    docket = document.get("docket") or []
    for kind in "CA":
        listed = [c for c in docket if c[0] == kind]
        if len(listed) < 2 or not all(c in countries for c in listed) or \
                len({countries[c] for c in listed}) < len(listed):
            continue
        mixed = len({c[0] for c in docket}) > 1
        mine = [e for e in document["tables"] if not mixed or _is_countervailing(
            " ".join(e["table"].partition("\n" + "-" * 20)[0].split())) == (kind == "C")]
        cut = [_blocks(e, places) for e in mine]
        if not mine or any(c is None for c in cut) or any(r["section"] for c in cut for rows, _ in c for r in rows):
            continue                # not set out one block per country, or country headings `_rows_for` reads
        blocks = [(i, j, rows, numbers) for i, c in enumerate(cut) for j, (rows, numbers) in enumerate(c)]
        if len(blocks) != len(listed):
            continue
        claims = [[c for c in listed if _rows_for(e, c, countries[c], document["cases"], places, heads_tell)]
                  for e in mine]
        if all(len(c) == 1 for c in cut) and all(len(c) == 1 for c in claims):
            continue                # each table already goes to one case
        for place, (case_number, (i, j, _, numbers)) in enumerate(zip(listed, blocks)):
            others = sorted(n for n in numbers if n[0] == kind and n != case_number)
            if others:
                return {}, ("case number %s is printed beside the %s block of rows, the place of %s in the order "
                            "the head lists %s" % (others[0], _ordinal(place + 1), case_number, ", ".join(listed)))
            named = places.findall(mine[i]["table"].partition("\n" + "-" * 20)[0])
            if j == 0 and heads_tell and named and not re.fullmatch(r"(?i)%s(?:%s)" % (REPUBLIC,
                                                                                        _words(countries[case_number])),
                                                                     named[0]):
                return {}, ("the table in %s's place in the order the head lists %s names %s over its rows"
                            % (case_number, ", ".join(listed), named[0]))
        title = _letters(document["title"])
        where = [re.search(r"(?i)\b(?:%s)\b" % _words(countries[c]), title) for c in listed]
        if not all(where) or [m.start() for m in where] != sorted(m.start() for m in where):
            return {}, ("no country is printed over the rows, and the title does not name %s in the order the head "
                        "lists %s" % (", ".join(countries[c] for c in listed), ", ".join(listed)))
        out = {}
        for place, (case_number, (i, _, rows, _)) in enumerate(zip(listed, blocks)):
            heading = "rows %d of %d in the order the head lists %s" % (place + 1, len(listed), ", ".join(listed))
            out[case_number] = [(mine[i].get("heading", ""), dict(r, heading=heading)) for r in rows]
        return out, ""
    return {}, ""


def _ordinal(n):
    return {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}.get(n, "%dth" % n)


def parse(documents, countries):
    """(notices, rates, gaps) from the stored notices.

    documents: excerpts as `fetch` keeps them; countries: {case_number: ITA's country name} of the cases
    wanted. notices: one row per case and notice: {case_number, document_number, document_title,
    document_date, url, segment, period_start, period_end, all_others_rate, all_others_unit,
    all_others_basis, all_others_quote, all_others_paragraph}. rates: one row per company and notice:
    {case_number, document_number, exporter, producer, rate, unit, kind, quote, paragraph, source}, source 'table'
    or 'text'. gaps:
    [{case_number, reason}] of the cases with no rate read.

    quote is the row of the table as printed, or the clause of the text that states the rate; paragraph where it
    stands: the heading over the table (and the country or the list printed over the row inside it), or the
    heading over the paragraph of text. A notice's text is read for a case only when no table row is.
    """
    notices, rates, stopped = [], [], {}
    places = places_of(set(countries.values()))
    for document in documents:
        named = [c for c in document["cases"] if c in countries]
        segment = segment_of(document["title"])
        _, start, end = period(document["period"])
        heads = [tuple(m.casefold() for m in places.findall(e["table"].partition("\n" + "-" * 20)[0]))
                 for e in document["tables"]]
        heads = [h for h in heads if h]
        heads_tell = len(set(heads)) == len(heads)
        by_docket, problem = docket_rows(document, countries, places, heads_tell)
        for case_number in named:
            words = re.compile(r"(?i)\b(?:%s)\b" % _words(countries[case_number]))
            if problem and case_number in document.get("docket", []):
                stopped.setdefault(case_number, []).append((document["document_number"], problem))
                rows = []
            elif case_number in by_docket:
                rows = by_docket[case_number]
            else:
                rows = [(entry.get("heading", ""), row) for entry in document["tables"]
                        for row in _rows_for(entry, case_number, countries[case_number], document["cases"], places,
                                             heads_tell)]
            # a country-wide rate of another country shows a table read for the wrong case
            rows = [(h, row) for h, row in rows if row["kind"] != "country-wide" or words.search(row["exporter"])]
            rows = [dict(r, paragraph=_where(entry_heading, r, places)) for entry_heading, r in rows]
            others = next(((r["rate"], r["unit"], "all-others rate" if r["kind"] == "all others" else r["exporter"],
                            r["quote"], r["paragraph"])
                           for r in rows if r["kind"] in ("all others", "country-wide")), None)
            if others is None and len(document["cases"]) == 1:
                found = all_others(document["deposits"])
                others = found + ("cash deposit section",) if found else None
            companies = [r for r in rows if r["kind"] in ("company", "non-selected")]
            if not companies and others is None:
                # a notice that prints no rate table for the case and whose cash deposit section names no rate:
                # the rates it states in words
                stated, stated_others = stated_rates(document.get("statements"), countries[case_number])
                companies = [dict(r, paragraph=r.pop("heading"), source="text") for r in stated]
                # a country-wide entity is a rate of an antidumping order; an all-others rate stated in a notice
                # on several countries or both kinds of duty cannot be told to be this case's
                if stated_others and ("wide" in stated_others[2] and case_number[0] == "A" or len(
                        {c[2:5] for c in document["cases"]}) == 1 and len({c[0] for c in document["cases"]}) == 1):
                    others = stated_others
            if not companies and others is None:
                continue
            notices.append({"case_number": case_number, "document_number": document["document_number"],
                            "document_title": document["title"], "document_date": document["publication_date"],
                            "url": document["html_url"], "segment": segment, "period_start": start,
                            "period_end": end, "all_others_rate": others[0] if others else None,
                            "all_others_unit": others[1] if others else "",
                            "all_others_basis": others[2] if others else "",
                            "all_others_quote": others[3] if others else "",
                            "all_others_paragraph": others[4] if others else ""})
            seen = set()
            for row in companies:
                key = (row["exporter"], row["producer"])
                if key not in seen:          # a company listed twice in one notice keeps its first rate
                    seen.add(key)
                    rates.append({**{k: row[k] for k in ("exporter", "producer", "rate", "unit", "kind", "quote",
                                                         "paragraph")}, "source": row.get("source", "table"),
                                  "case_number": case_number, "document_number": document["document_number"]})
    read = {n["case_number"] for n in notices}
    gaps = [{"case_number": c, "reason": _gap_reason(c, [d for d in documents if c in d["cases"]], countries[c],
                                                     stopped.get(c))}
            for c in sorted(countries) if c not in read]
    return notices, rates, gaps


def appendix_companies(documents, notices):
    """[{case_number, document_number, position, company, producer, company_key, listed_as, heading}]: the
    companies each notice's appendix lists as not selected for individual examination. position is the item's
    place in the list; listed_as the item as printed; company each name in it, since an item may give one entity
    several names ("Canadian Forest Products, Ltd.; Canfor Corporation; Canfor Wood Products Marketing"), and a
    broker may know it by any. In a list of exporter and producer pairs, company is the exporter and producer the
    producer, and the pair is one choice (company_key 'exporter|producer', as in the rate tables); producer is ''
    otherwise. Only for the case and notice pairs in notices (from `parse`), and only from a notice of one
    country, so that a name is never put under the wrong order. The rate those companies pay is the notice's own
    row for the companies not selected (kind 'non-selected'); the query joins the two."""
    by_number = {d["document_number"]: d for d in documents}
    out = []
    for notice in notices:
        document = by_number.get(notice["document_number"])
        if not document or len({c[2:5] for c in document["cases"]}) > 1:
            continue
        position = 0
        for listed in document.get("appendix", []):
            entries = text_entries(listed["text"]) if listed.get("in_text") else appendix_entries(listed["text"])
            for exporter, producer, item in entries:
                position += 1
                row = {"case_number": notice["case_number"], "document_number": notice["document_number"],
                       "position": position, "listed_as": item, "heading": listed["heading"]}
                if producer:
                    key = company_key(exporter) + "|" + company_key(producer)
                    out.append(dict(row, company=exporter, producer=producer, company_key=key))
                    continue
                keys = set()
                for name in [n.strip() for n in exporter.split(";") if n.strip()]:
                    key = company_key(name)
                    if key and key not in keys:
                        keys.add(key)
                        out.append(dict(row, company=name, producer="", company_key=key))
    return out


def _document(notice, text):
    """The excerpt of one notice with its cases; docket: the case numbers in the order the head prints them
    ("[C-570-061, C-533-876]"), kept when it prints more than one (see `docket_rows`)."""
    header = "\n".join(adcvd.plain_lines(text)[:40])
    printed = []
    for number in adcvd.CASE.findall(" ".join(re.findall(r"\[([AC]-[^\]]*)\]", header))):
        if number not in printed:
            printed.append(number)
    return dict({k: notice[k] for k in ("document_number", "title", "publication_date", "html_url")},
                cases=sorted(printed), **({"docket": printed} if len(printed) > 1 else {}), **excerpt(text))


def printed_pages(text):
    """(volume, first page, last page) of a notice from the header of the Federal Register's text."""
    volume = re.search(r"\[Federal Register Volume (\d+)", text)
    pages = re.search(r"\[Pages? (\d+)(?:-(\d+))?\]", text)
    if not volume or not pages:
        return None
    return int(volume.group(1)), int(pages.group(1)), int(pages.group(2) or pages.group(1))


FINAL_TITLE = re.compile(r"(?i)\bFinal (?:Affirmative )?(?:Countervailing Duty )?Determination")
NOT_FINAL_TITLE = re.compile(r"(?i)Preliminary|Postpone|Extension|Correction|Circumvention|Scope|Covered Merchandise")


def followed(documents, countries, cache, log=print, **kwargs):
    """The final determinations the notices of cases with no rate read send the reader to (see `pointers`), as
    excerpts like `fetch`'s, each with pointed_from: [{document_number, quote}] of the notices that cite it. A
    cited page picks the notice whose pages hold it; with no page cited, the case's newest final determination
    of its kind of duty is taken. Only notices the case's own Federal Register search found are read."""
    read = {n["case_number"] for n in parse(documents, countries)[0]}
    out = {}
    for document in documents:
        for case_number in [c for c in document["cases"] if c in countries and c not in read]:
            for pointer in document.get("points_to", []):
                if pointer["kind"] and pointer["kind"] != case_number[0]:
                    continue
                candidates = [n for n in notices_for(case_number, cache, **kwargs)
                              if FINAL_TITLE.search(n["title"]) and not NOT_FINAL_TITLE.search(n["title"])
                              and n["publication_date"] <= document["publication_date"]
                              and not n["document_number"].startswith(("C", "Z", "R"))
                              and ("Countervailing" in n["title"]) == (case_number[0] == "C")]
                for notice in candidates:
                    text = adcvd._cached_text(notice, cache, **kwargs)
                    pages = printed_pages(text)
                    if pointer["pages"] and not (pages and any(v == pages[0] and pages[1] <= p <= pages[2]
                                                               for v, p in pointer["pages"])):
                        continue
                    kept = out.setdefault(notice["document_number"], dict(_document(notice, text), pointed_from=[]))
                    kept["cases"] = sorted(set(kept["cases"]) | {case_number})
                    source = {"document_number": document["document_number"], "quote": pointer["quote"]}
                    if source not in kept["pointed_from"]:
                        kept["pointed_from"].append(source)
                    log("deposit rates: %s points %s to %s" % (document["document_number"], case_number,
                                                              notice["document_number"]))
                    break
    return list(out.values())


def fetch(case_numbers, cache, log=print, countries=None, **kwargs):
    """(documents, failures): the excerpts of the chosen notices of every case, each kept once with every
    case it was found for, newest first, and the final determinations the notices of cases with no rate read
    point to (see `followed`)."""
    raw, failures = raw_notices(case_numbers, cache, log=log, countries=countries, **kwargs)
    documents = {}
    for number, found in raw.items():
        for notice, text in found:
            if notice["document_number"] not in documents:
                documents[notice["document_number"]] = _document(notice, text)
            kept = documents[notice["document_number"]]
            if number not in kept["cases"]:
                kept["cases"] = sorted(set(kept["cases"]) | {number})
    if countries:
        try:
            for document in followed(list(documents.values()), countries, cache, log=log, **kwargs):
                if document["document_number"] in documents:
                    kept = documents[document["document_number"]]
                    kept["cases"] = sorted(set(kept["cases"]) | set(document["cases"]))
                    kept["pointed_from"] = document["pointed_from"]
                else:
                    documents[document["document_number"]] = document
        except http.FetchError as exc:
            failures.append({"case_number": "", "reason": "following the notices that point to a final "
                                                          "determination: %s" % exc})
    kept = sorted(documents.values(), key=lambda d: (d["publication_date"], d["document_number"]), reverse=True)
    return kept, failures

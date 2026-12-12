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
period of review and the cash deposit paragraph. `parse` turns those into one row per company and notice.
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


def chosen(notices, case_number=""):
    """The notices worth reading for one case, newest first: up to three review results and the newest
    order or final determination, one that names the case's kind of duty when there is one. notices: as
    the Federal Register search returns them."""
    usable = [n for n in notices if not n["document_number"].startswith("C")]     # C1-...: corrections
    usable.sort(key=lambda n: (n["publication_date"], n["document_number"]), reverse=True)
    reviews = [n for n in usable if segment_of(n["title"]) == "review"][:REVIEWS_KEPT]
    orders = [n for n in usable if segment_of(n["title"]) == "investigation"]
    word = {"A": "Antidumping", "C": "Countervailing"}.get(case_number[:1])
    if word and any(word in n["title"] for n in orders):
        orders = [n for n in orders if word in n["title"]]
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


def raw_notices(case_numbers, cache, log=print, **kwargs):
    """{case_number: [(notice, raw text)]} of the chosen notices of each case, and [{case_number, reason}]
    of the searches or downloads that failed."""
    out, failures = {}, []
    for i, number in enumerate(case_numbers):
        if i % 50 == 0:
            log("deposit rates: case %d of %d" % (i, len(case_numbers)))
        try:
            out[number] = [(n, adcvd._cached_text(n, cache, **kwargs))
                           for n in chosen(notices_for(number, cache, **kwargs), number)]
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
    """[(head lines, body lines, the text above)] of the fixed-width tables in a notice. The text above runs
    back to the previous table (at most 40 lines), so that a country named over a table is kept with it."""
    rules = [i for i, line in enumerate(lines) if RULE.fullmatch(line) and i > 12]
    out, k, last_bottom = [], 0, -1
    while k + 2 < len(rules):
        top, middle, bottom = rules[k:k + 3]
        head = lines[top + 1:middle]
        if 0 < len([h for h in head if h.strip()]) <= 9 and HEADS.search(" ".join(head)) and bottom - middle > 1:
            before = [line.strip() for line in lines[max(0, top - 40, last_bottom + 1):top] if line.strip()]
            # Some tables go on in blocks set off by rules, each under a centred country name: the blocks
            # follow the rule with no blank line between them.
            k += 3
            while k < len(rules) and all(line.strip() for line in lines[bottom + 1:rules[k]]) \
                    and rules[k] > bottom + 1:
                bottom, k = rules[k], k + 1
            out.append((head, lines[middle + 1:bottom], " ".join(before)))
            last_bottom = bottom
        else:
            k += 1
    return out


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
    found = [{"above": above[-1500:], "table": "\n".join(head) + "\n" + "-" * 20 + "\n" + "\n".join(body)}
             for head, body, above in tables(adcvd.plain_lines(_without_page_breaks(raw)))]
    return {"tables": found, "period": period.group(0) if period else "", "deposits": deposits[:3000],
            "appendix": appendices(adcvd.plain_lines(raw))}


# -- parse -------------------------------------------------------------------
NUMBER = re.compile(r"(?<![\w.\\])(?:\$\s?)?(\d{1,4}(?:\.\d+)?)(?![\w.\\])")       # not a footnote mark \6\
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
    text after a gap of two spaces or more. Heads are centred over their columns, so the body decides."""
    if not wanted:
        return []
    starts = {}
    for line in lines:
        for match in re.finditer(r"(?<=\S)(?:\.*\s{2,}|\.{2,}\s+)(?=\S)", line):
            starts[match.end()] = starts.get(match.end(), 0) + 1
    common = sorted(starts, key=lambda x: (-starts[x], x))[:wanted]
    return sorted(common)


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


def rows_of(table, places=None):
    """[{exporter, producer, rate, unit, kind, section}] of one stored table.

    kind is 'company', 'all others', 'country-wide' or 'non-selected'. A row of a table with one column of
    names ('Exporter/producer', 'Company') has the company as exporter and no producer: the rate is the
    company's whether it made or sold the goods. A table with an exporter column and a producer column (as
    in reviews of goods from China) gives the rate of that pair only. section is the country a row is
    printed under, in notices that cover several countries ('' otherwise). places: a pattern of the country
    names of the notice, so that a line naming one starts its section.
    """
    head_text, _, body_text = table.partition("\n" + "-" * 20 + "\n")
    text = " ".join(head_text.split())
    if not re.search(r"(?i)margin|subsid|rate|percent", text) or re.search(r"(?i)\b(?:element|diameter|inch)\b", text):
        return []
    unit = "USD/kg" if re.search(r"(?i)dollars? per (?:kilogram|kg)|per kilogram|\$/kg", text) else "percent"
    cash = re.search(r"(?i)cash\s+deposit", text)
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
    records, current, section = [], None, ""
    for line, left, ruled in zip(lines, names, after_rule):
        place, left = _place_line(left, None if country_column else places)
        if place:
            section, current = _clean(place), None
            if not left.strip():
                continue
        figures = _figures(line)
        centred = ruled and not figures and len(left) - len(left.lstrip()) >= 10 and len(left.strip()) <= 40
        if centred or not figures and re.fullmatch(r"\s*[A-Z][\w ,.'()\[\]-]{1,60}:\s*", left):
            section = _clean(left.strip().rstrip(":"))              # "Canada:" over the rows of Canada
            current = None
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
                       "indent": len(first) - len(first.lstrip())}
            records.append(current)
        for i, part in enumerate(parts[:len(current["parts"])]):
            current["parts"][i].append(part)
        current.setdefault("whole", []).append(" ".join(parts))
    out = []
    for record in records:
        names = [_clean(_join(p)) for p in record["parts"]]
        if not names[0] or not record["figures"]:
            continue
        exporter, producer = (names[1], names[0]) if producer_first and len(names) > 1 else (
            names[0], names[1] if len(names) > 1 else "")
        figures = record["figures"]
        # With a margin column and a cash deposit column (an order netting export subsidies), the deposit
        # is the last figure.
        rate = figures[-1][1] if cash and len(figures) > 1 else figures[0][1]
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
            exporter, producer = "%s-wide entity" % COUNTRY_WIDE.match(exporter).group(1).strip(), ""
        elif NON_SELECTED.search(exporter):
            # Notices word it differently; the companies themselves are listed in an appendix of each notice.
            kind, exporter, producer = "non-selected", NON_SELECTED_LABEL, ""
        out.append({"exporter": exporter, "producer": producer, "rate": rate,
                    "unit": "USD/kg" if unit == "USD/kg" or figures[0][2] else "percent", "kind": kind,
                    "section": record["section"]})
    return out


# How the notices name the countries ITA's case list names differently.
COUNTRY_WORDS = {"People's Republic of China": "China|PRC|People's Republic", "South Korea": "Korea", "Russian Federation": "Russia",
                 "Turkey": r"T(?:urkey|\[uuml\]rkiye|ürkiye|urkiye)", "Vietnam": "Viet ?nam", "Burma": "Burma|Myanmar",
                 "Czech Republic": "Czech"}


def _words(country):
    return COUNTRY_WORDS.get(country, re.escape(country))


def places_of(countries):
    """A pattern that finds any of these countries (ITA's names) as the notices print them."""
    return re.compile(r"(?i)\b(?:%s)\b" % "|".join(sorted({_words(c) for c in countries}, key=len, reverse=True)))


def all_others(deposits):
    """(rate, unit, basis) the cash deposit section gives everyone without a rate of their own, or None.
    basis: 'all-others rate', or '<country>-wide entity' in a non-market economy."""
    wide = DEPOSIT_COUNTRY_WIDE.search(deposits or "")
    if wide:
        if wide.group(2):
            return float(wide.group(2)), "percent", "%s-wide entity" % wide.group(1)
        return float(wide.group(3)), "USD/kg", "%s-wide entity" % wide.group(1)
    found = DEPOSIT_ALL_OTHERS.search(deposits or "")
    if found:
        return float(found.group(1) or found.group(2)), "percent", "all-others rate"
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
    text above it (a heading "Taiwan", or "For the PRC, ...")."""
    rows = rows_of(entry["table"], places)
    head = " ".join(entry["table"].partition("\n" + "-" * 20)[0].split())
    if len({c[0] for c in cases}) > 1 and _is_countervailing(head) != (case_number[0] == "C"):
        return []
    if len({c[2:5] for c in cases if c[0] == case_number[0]}) == 1:   # one country for this kind of duty
        return rows
    words = re.compile(r"(?i)\b(?:%s)\b" % _words(country))
    if any(r["section"] for r in rows):
        return [r for r in rows if words.search(r["section"])]
    if heads_tell and places.search(head):
        return rows if words.search(head) else []
    named = places.findall(_letters(entry["above"]))
    return rows if named and words.fullmatch(named[-1]) else []


SUSPENDED = re.compile(r"(?i)agreement suspending|suspension agreement")


def _gap_reason(case_number, documents, country):
    """Why no rate was read for a case whose stored notices were all looked at."""
    if not documents:
        return "no stored review result or order notice names the case"
    if any(SUSPENDED.search(d["title"]) for d in documents):
        return ("the order is suspended by an agreement; its stored notices set no cash deposit rates by company "
                "and state no all-others rate")
    if not any(d["tables"] for d in documents):
        return ("no stored review result or order notice prints a rate table, and none states an all-others rate "
                "in its cash deposit section")
    return ("the stored notices print rate tables, but no row of them could be tied to %s (a notice covering "
            "several countries that does not say which rows are whose, or a table laid out differently)" % country)


def parse(documents, countries):
    """(notices, rates, gaps) from the stored notices.

    documents: excerpts as `fetch` keeps them; countries: {case_number: ITA's country name} of the cases
    wanted. notices: one row per case and notice: {case_number, document_number, document_title,
    document_date, url, segment, period_start, period_end, all_others_rate, all_others_unit,
    all_others_basis}. rates: one row per company and notice: {case_number, document_number, exporter,
    producer, rate, unit, kind}. gaps: [{case_number, reason}] of the cases with no rate read.
    """
    notices, rates = [], []
    places = places_of(set(countries.values()))
    for document in documents:
        named = [c for c in document["cases"] if c in countries]
        segment = segment_of(document["title"])
        _, start, end = period(document["period"])
        heads = [tuple(m.casefold() for m in places.findall(e["table"].partition("\n" + "-" * 20)[0]))
                 for e in document["tables"]]
        heads = [h for h in heads if h]
        heads_tell = len(set(heads)) == len(heads)
        for case_number in named:
            words = re.compile(r"(?i)\b(?:%s)\b" % _words(countries[case_number]))
            rows = [row for entry in document["tables"]
                    for row in _rows_for(entry, case_number, countries[case_number], document["cases"], places,
                                         heads_tell)
                    # a country-wide rate of another country shows a table read for the wrong case
                    if row["kind"] != "country-wide" or words.search(row["exporter"])]
            others = next(((r["rate"], r["unit"], "all-others rate" if r["kind"] == "all others" else r["exporter"])
                           for r in rows if r["kind"] in ("all others", "country-wide")), None)
            if others is None and len(document["cases"]) == 1:
                others = all_others(document["deposits"])
            companies = [r for r in rows if r["kind"] in ("company", "non-selected")]
            if not companies and others is None:
                continue
            notices.append({"case_number": case_number, "document_number": document["document_number"],
                            "document_title": document["title"], "document_date": document["publication_date"],
                            "url": document["html_url"], "segment": segment, "period_start": start,
                            "period_end": end, "all_others_rate": others[0] if others else None,
                            "all_others_unit": others[1] if others else "",
                            "all_others_basis": others[2] if others else ""})
            seen = set()
            for row in companies:
                key = (row["exporter"], row["producer"])
                if key not in seen:          # a company listed twice in one notice keeps its first rate
                    seen.add(key)
                    rates.append(dict(row, case_number=case_number, document_number=document["document_number"]))
    read = {n["case_number"] for n in notices}
    gaps = [{"case_number": c, "reason": _gap_reason(c, [d for d in documents if c in d["cases"]], countries[c])}
            for c in sorted(countries) if c not in read]
    return notices, rates, gaps


def appendix_companies(documents, notices):
    """[{case_number, document_number, position, company, listed_as, heading}]: the companies each notice's
    appendix lists as not selected for individual examination. position is the item's number as printed;
    listed_as the item; company each name in it, since an item may give one entity several names
    ("Canadian Forest Products, Ltd.; Canfor Corporation; Canfor Wood Products Marketing"), and a broker may
    know it by any. Only for the case and notice pairs in notices (from `parse`), and only from a notice of one
    country, so that a name is never put under the wrong order. The rate those companies pay is the notice's
    own row for the companies not selected (kind 'non-selected'); the query joins the two."""
    by_number = {d["document_number"]: d for d in documents}
    out = []
    for notice in notices:
        document = by_number.get(notice["document_number"])
        if not document or len({c[2:5] for c in document["cases"]}) > 1:
            continue
        position = 0
        for listed in document.get("appendix", []):
            for item in appendix_names(listed["text"]):
                position += 1
                keys = set()
                for name in [n.strip() for n in item.split(";") if n.strip()]:
                    key = company_key(name)
                    if key and key not in keys:
                        keys.add(key)
                        out.append({"case_number": notice["case_number"], "document_number": notice["document_number"],
                                    "position": position, "company": name, "company_key": key, "listed_as": item,
                                    "heading": listed["heading"]})
    return out


def fetch(case_numbers, cache, log=print, **kwargs):
    """(documents, failures): the excerpts of the chosen notices of every case, each kept once with every
    case it was found for, newest first."""
    raw, failures = raw_notices(case_numbers, cache, log=log, **kwargs)
    documents = {}
    for number, found in raw.items():
        for notice, text in found:
            if notice["document_number"] not in documents:
                header = "\n".join(adcvd.plain_lines(text)[:40])
                cases = sorted(set(adcvd.CASE.findall(" ".join(re.findall(r"\[([AC]-[^\]]*)\]", header)))))
                documents[notice["document_number"]] = dict(
                    {k: notice[k] for k in ("document_number", "title", "publication_date", "html_url")},
                    cases=cases, **excerpt(text))
            kept = documents[notice["document_number"]]
            if number not in kept["cases"]:
                kept["cases"] = sorted(set(kept["cases"]) | {number})
    kept = sorted(documents.values(), key=lambda d: (d["publication_date"], d["document_number"]), reverse=True)
    return kept, failures

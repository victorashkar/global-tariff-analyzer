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
HEADS = re.compile(r"(?i)margin|rate|percent|subsid|exporter|producer|manufacturer|company")
PERIOD = re.compile(r"(?i)period of (review|investigation)\W{0,12}(?:\((?:POR|POI)\)\W{0,4})?(?:is |was |of )?"
                    r"(?:from )?((?:%s) \d{1,2}, ?\d{4}),? (?:through|to) ((?:%s) \d{1,2}, ?\d{4})" % (MONTHS, MONTHS))
DEPOSIT_HEAD = re.compile(r"(?i)cash deposit|^(?:continuation of )?suspension of liquidation$")


def tables(lines):
    """[(head lines, body lines, the last lines of text above)] of the fixed-width tables in a notice."""
    rules = [i for i, line in enumerate(lines) if RULE.fullmatch(line) and i > 12]
    out, k = [], 0
    while k + 2 < len(rules):
        top, middle, bottom = rules[k:k + 3]
        head = lines[top + 1:middle]
        if 0 < len([h for h in head if h.strip()]) <= 9 and HEADS.search(" ".join(head)) and bottom - middle > 1:
            before = [line.strip() for line in lines[max(0, top - 12):top] if line.strip()]
            # Some tables go on in blocks set off by rules, each under a centred country name: the blocks
            # follow the rule with no blank line between them.
            k += 3
            while k < len(rules) and all(line.strip() for line in lines[bottom + 1:rules[k]]) \
                    and rules[k] > bottom + 1:
                bottom, k = rules[k], k + 1
            out.append((head, lines[middle + 1:bottom], " ".join(before[-4:])))
        else:
            k += 1
    return out


def excerpt(raw):
    """{tables, period, deposits} of one notice: its tables as printed (fixed-width text, so that columns
    can be told apart) with the words just above each, the sentence that gives the period of review or
    investigation, and the cash deposit section."""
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
    found = [{"above": above[-400:], "table": "\n".join(head) + "\n" + "-" * 20 + "\n" + "\n".join(body)}
             for head, body, above in tables(adcvd.plain_lines(raw))]
    return {"tables": found, "period": period.group(0) if period else "", "deposits": deposits[:3000]}


# -- parse -------------------------------------------------------------------
NUMBER = re.compile(r"(?<![\w.\\])(?:\$\s?)?(\d{1,4}(?:\.\d+)?)(?![\w.\\])")       # not a footnote mark \6\
FOOTMARK = re.compile(r"\\\d+\\|\*+|\(\d+\)")
ABBREVIATION = re.compile(r"\b(?:Ltd|Inc|Co|Corp|Bhd|Pvt|Pte|Pty|Ltda|Mfg|Ind|Intl|Jr|S\.A|C\.V|L\.P|S\.p\.A|A\.S|"
                          r"S\.L|B\.V|N\.V|L\.L\.C|S\.A\.S|S\.R\.L|Sti|Tic|Sirketi|Ve|Pt|A\.G|e\.V|S\.A\.B)$", re.I)
ALL_OTHERS = re.compile(r"(?i)^all[- ]others?\b")
COUNTRY_WIDE = re.compile(r"(?i)^(?:[A-Z][\w ]{1,30}: )?(?:the )?([A-Z][\w.']{1,30}?)[- ]wide\b")
NON_SELECTED = re.compile(r"(?i)^(?:review-specific .*|non-?selected (?:companies|respondents)|companies not "
                          r"(?:selected|individually examined).*)$")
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


def rows_of(table):
    """[{exporter, producer, rate, unit, kind, section}] of one stored table.

    kind is 'company', 'all others', 'country-wide' or 'non-selected'. A row of a table with one column of
    names ('Exporter/producer', 'Company') has the company as exporter and no producer: the rate is the
    company's whether it made or sold the goods. A table with an exporter column and a producer column (as
    in reviews of goods from China) gives the rate of that pair only. section is the country a row is
    printed under, in notices that cover several countries ('' otherwise).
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
        elif NON_SELECTED.match(exporter):
            # Notices word it differently; the companies themselves are listed in an appendix of each notice.
            kind, exporter, producer = "non-selected", NON_SELECTED_LABEL, ""
        out.append({"exporter": exporter, "producer": producer, "rate": rate,
                    "unit": "USD/kg" if unit == "USD/kg" or figures[0][2] else "percent", "kind": kind,
                    "section": record["section"]})
    return out


# How the notices name the countries ITA's case list names differently.
COUNTRY_WORDS = {"People's Republic of China": "China|PRC|People's Republic", "South Korea": "Korea", "Russian Federation": "Russia",
                 "Turkey": r"T(?:urkey|\[uuml\]rkiye|ürkiye)", "Vietnam": "Viet ?nam", "Burma": "Burma|Myanmar",
                 "Czech Republic": "Czech"}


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


def _rows_for(entry, case_number, country, cases):
    """The rows of one table that belong to this case. In a notice that names several cases, a table is
    the case's by the kind of duty its head names (when the notice has both kinds), and a row by the
    country it is printed under, or failing that the country named just above the table."""
    rows = rows_of(entry["table"])
    head = entry["table"].partition("\n" + "-" * 20)[0]
    if len({c[0] for c in cases}) > 1 and bool(re.search(r"(?i)subsid", head)) != (case_number[0] == "C"):
        return []
    if len({c[2:5] for c in cases}) == 1:                        # one country: A-821 and C-821 are both Russia
        return rows
    words = re.compile(r"(?i)\b(?:%s)\b" % COUNTRY_WORDS.get(country, re.escape(country)))
    if any(r["section"] for r in rows):
        return [r for r in rows if words.search(r["section"])]
    return rows if words.search(entry["above"]) else []


def parse(documents, countries):
    """(notices, rates, gaps) from the stored notices.

    documents: excerpts as `fetch` keeps them; countries: {case_number: ITA's country name} of the cases
    wanted. notices: one row per case and notice: {case_number, document_number, document_title,
    document_date, url, segment, period_start, period_end, all_others_rate, all_others_unit,
    all_others_basis}. rates: one row per company and notice: {case_number, document_number, exporter,
    producer, rate, unit, kind}. gaps: [{case_number, reason}] of the cases with no rate read.
    """
    notices, rates = [], []
    for document in documents:
        named = [c for c in document["cases"] if c in countries]
        segment = segment_of(document["title"])
        _, start, end = period(document["period"])
        for case_number in named:
            words = re.compile(r"(?i)\b(?:%s)\b" % COUNTRY_WORDS.get(countries[case_number],
                                                                     re.escape(countries[case_number])))
            rows = [row for entry in document["tables"]
                    for row in _rows_for(entry, case_number, countries[case_number], document["cases"])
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
    gaps = [{"case_number": c, "reason": "no stored review result or order notice prints a rate table or an "
             "all-others rate that could be read"} for c in sorted(countries) if c not in read]
    return notices, rates, gaps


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

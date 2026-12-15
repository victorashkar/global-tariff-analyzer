"""WTO notices of measures partners propose against US goods, read from the public docs.wto.org documents.

When a member treats another member's tariff as a safeguard (Article XIX of GATT 1994), Article 8.2 of the
Agreement on Safeguards lets it "suspend ... substantially equivalent concessions or other obligations": raise its
own duties on the other member's goods by about as much trade as the safeguard hits ("rebalancing"). Article 12.5
asks it to tell the Council for Trade in Goods first, in a notice of proposed suspension circulated as a G/L
document with a G/SG/N/12 symbol, at least 30 days before (Article 8.2). Since March 2025 the EU, the United
Kingdom, India and Japan have filed such notices against the US duties on steel, aluminium, copper, cars, car parts,
timber, trucks, semiconductors and the country-wide duties of April 2025. A notice is not a duty: most reserve a
right and give no products; three EU notices list products by Combined Nomenclature (CN) code with the extra duty.

Every notice is read from its PDF (no sign-in: directdoc2.aspx serves the file to anyone) and stored whole, so the
status quoted for it and every product line can be found in its text by a test.
"""
import datetime
import re

from . import http

DOCUMENT = "https://docs.wto.org/dol2fe/Pages/SS/directdoc2.aspx?filename=q%%3a%%2fG%%2fL%%2f%s.pdf&Open=True"
PAGE = "https://docs.wto.org/dol2fe/Pages/SS/directdoc.aspx?filename=q:/G/L/%s.pdf&Open=True"
SEARCH = ("https://docs.wto.org/dol2fe/Pages/FE_Search/FE_S_S006.aspx?Query=(@Symbol=%%20g/sg/n/12/%s/*)"
          "&Language=ENGLISH&Context=FomerScriptedSearch&languageUIChanged=true")
# The members whose G/SG/N/12 notices the search reads (its pages list the newest ten of each).
SEARCHED = ("eu", "gbr", "ind", "jpn", "can", "chn", "bra", "che", "nor", "tur", "kor", "mex", "rus")
SINCE = datetime.date(2025, 1, 1)

# Every G/L notice with a G/SG/N/12 symbol (Article 12.5) circulated from January 2025 to the last refresh, found by
# the search above; the reader keeps those that propose a suspension against the United States. The others are
# here so that a test shows why they are left out: GBR/5 is against Türkiye, GBR/8 and GBR/11 against Canada,
# BRA/6 against the EU, IND/4 the results of consultations with the EU.
SYMBOLS = ("G/L/1237/Suppl.1", "G/L/1237/Suppl.2", "G/L/1565", "G/L/1570", "G/L/1571", "G/L/1571/Add.1",
           "G/L/1572", "G/L/1574", "G/L/1575", "G/L/1576", "G/L/1577", "G/L/1580", "G/L/1583", "G/L/1584",
           "G/L/1585", "G/L/1586", "G/L/1600", "G/L/1618", "G/L/1621", "G/L/1623", "G/L/1624", "G/L/1625",
           "G/L/1629")

# The notifying member as the notice names it ("at the request of the delegation of ..."), and the places of the
# map whose goods it taxes: the EU's 27 members apply one customs tariff.
EU = ("AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL", "ITA", "LVA",
      "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE")
MEMBERS = {"the European Union": EU, "the United Kingdom": ("GBR",), "India": ("IND",), "Japan": ("JPN",),
           "Brazil": ("BRA",)}

MONTHS = {m: i for i, m in enumerate(("January February March April May June July August September October "
                                      "November December").split(), 1)}


def file_name(symbol):
    """The file of a G/L symbol on docs.wto.org: G/L/1571 -> 1571, G/L/1571/Add.1 -> 1571A1, /Suppl.2 -> S2."""
    parts = symbol.split("/")
    if parts[:2] != ["G", "L"] or not parts[2].isdigit():
        raise ValueError("not a G/L symbol: %r" % symbol)
    tail = ""
    for part in parts[3:]:
        found = re.fullmatch(r"(Add|Suppl|Rev|Corr)\.(\d+)", part)
        if not found:
            raise ValueError("cannot name the file of %r" % symbol)
        tail += {"Add": "A", "Suppl": "S", "Rev": "R", "Corr": "C"}[found.group(1)] + found.group(2)
    return parts[2] + tail


def url(symbol):
    return DOCUMENT % file_name(symbol)


def page(symbol):
    """The address a reader opens (the page that sends on to the PDF)."""
    return PAGE % file_name(symbol)


def pdf_text(data):
    """Text of a notice's PDF, page after page, as pypdf reads it. Needs pypdf, used only when refreshing."""
    import io

    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def fetch_text(symbol, pause=1.0):
    data = http.get(url(symbol), pause=pause)
    if not data.startswith(b"%PDF"):
        raise http.FetchError("%s is not published as a PDF (docs.wto.org answered with a page)" % symbol)
    return pdf_text(data)


def search_symbols(html):
    """[(G/L symbol, circulation date)] of one search page, for the notices that carry a G/SG/N/12 symbol."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", re.sub(r"<script.*?</script>", " ", html, flags=re.S)))
    out = []
    for found in re.finditer(r"(G/L/\d+(?:/(?:Add|Suppl|Rev|Corr)\.\d+)?)((?: ; G/[A-Z]+/\S+)*) .{0,700}?"
                             r"Access: \w+ \| (\d\d)/(\d\d)/(\d{4})", text):
        if "G/SG/N/12/" in found.group(2):
            day, month, year = (int(found.group(i)) for i in (3, 4, 5))
            out.append((found.group(1), datetime.date(year, month, day)))
    return out


def new_symbols(pages, known=SYMBOLS, since=SINCE):
    """G/L symbols the search pages list from `since` that `known` does not hold yet, oldest first."""
    found = {symbol: day for html in pages for symbol, day in search_symbols(html) if day >= since}
    return sorted((s for s in found if s not in known), key=lambda s: found[s])


def flat(text):
    """The text on one line, runs of white space as one space: how quotes are matched against a notice."""
    return re.sub(r"\s+", " ", text).strip()


def symbols(text):
    """Every symbol of the notice's head (G/L/..., G/SG/N/12/..., WT/...), before its date line."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if re.fullmatch(r"\d{1,2} [A-Z][a-z]+ \d{4}", line):
            break
        out += re.findall(r"\b(?:G|WT)/[A-Za-z0-9/.]+[A-Za-z0-9]", line)
    return out


def circulated(text):
    """The date the WTO circulated the notice, the first date line of its head."""
    for line in text.splitlines():
        found = re.fullmatch(r"(\d{1,2}) ([A-Z][a-z]+) (\d{4})", line.strip())
        if found and found.group(2) in MONTHS:
            return datetime.date(int(found.group(3)), MONTHS[found.group(2)], int(found.group(1)))
    raise ValueError("no date line in the notice")


def member(text):
    """The notifying member as written in "circulated at the request of the delegation of ..."."""
    found = re.search(r"at\s+the\s+request\s+of\s+the\s+delegation\s+of\s+(.+?)\.", text, flags=re.S)
    if not found:
        found = re.search(r"COMMUNICATION FROM\s+(.+?)\n", text, flags=re.I)
    if not found:
        raise ValueError("the notice does not say who sent it")
    return flat(found.group(1))


HEADINGS = {2: r"2\. Specify the measure.*?referred to in Article 8\.2(?: of the Agreement on Safeguards)?[.:?]?\s*",
            3: r"3\. Describe the proposed suspension.*?(?:come|comes) into effect[.:?]?\s*"}


def section(text, number):
    """The text of the notice's numbered section (2 or 3 of the agreed format) without its heading, on one line.
    Section 3 runs to the first annex, if any."""
    body = flat(text)
    start = re.search(HEADINGS[number], body)
    if not start:
        return ""
    end = re.search(r"\b%d\. (?:Which|Specify|Describe)" % (number + 1), body[start.end():])
    stop = start.end() + end.start() if end else len(body)
    annex = re.search(r" Annex I \w", body[start.end():stop])
    return body[start.end():start.end() + annex.start() if annex else stop]


def sentences(text):
    """The sentences of a piece of flat text: a sentence ends at a full stop before a capital letter, or before the
    number of a footnote the PDF prints in the middle of the text ("... European Union. 3 Notice by ...")."""
    return [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z(]|\d{1,2} [A-Z])", text) if s.strip()]


def is_proposal(text):
    """True for a notice of proposed suspension (not a notice of the results of consultations)."""
    head = flat(text)[:1500].upper()
    return "PROPOSED SUSPENSION OF CONCESSIONS" in head


def against_us(text):
    """True when section 2 (the measure answered) names the United States as the member imposing it."""
    return "United States" in section(text, 2)


# The status of the proposed suspension, decided by the notice's own words in section 3, most decided first. Each
# notice keeps the sentence that decided it, word for word. Every notice stored so far is a proposal: a member that
# applies, suspends or withdraws its measure files a further notice saying so, and none has been filed.
STATUS_RULES = (
    ("withdrawn", r"\bhereby withdraws\b|\bhas withdrawn\b"),
    ("suspended", r"\bhas suspended the application\b|\bhereby suspends the application\b"),
    ("in force", r"\b(?:applies|has applied|shall apply) the suspension\b|\bentered into force on\b"),
    ("proposed", r"reserves (?:the|its) right to apply the proposed suspension"),
    ("proposed", r"reserves (?:the|its) right to suspend concessions or other obligations after"),
    ("proposed", r"before the suspension of concessions is actually applied"),
    ("proposed", r"reserves (?:the|its) rights? to suspend"),
)


def status(text):
    """(status, the sentence of section 3 that says it, word for word)."""
    for name, pattern in STATUS_RULES:
        for sentence in sentences(section(text, 3)):
            if re.search(pattern, sentence):
                return name, sentence
    raise ValueError("section 3 of the notice says nothing the status rules know")


def rate_sentence(text):
    """The sentence of section 3 that says what form the suspension takes (an increase in duty, at what rate)."""
    for sentence in sentences(section(text, 3)):
        if re.search(r"take[s]? the form of|would take the form", sentence):
            return sentence
    return ""


def stated_rate(sentence):
    """The one ad valorem rate a form sentence names ("an additional ad valorem import duty of 25%"), or None."""
    found = re.findall(r"duty of (\d+(?:\.\d+)?)\s?%", sentence)
    return float(found[0]) if len(found) == 1 else None


def measure_sentence(text):
    """The first sentence of section 2 that names the US measure answered (a date, the United States)."""
    for sentence in sentences(section(text, 2)):
        if "United States" in sentence:
            return sentence
    return ""


CN = re.compile(r"^(\d{4} \d{2} \d{2}|\d{8})\b")
# The rate column of a table annex: a line that is only the rate, or a row that ends with it after the two spaces
# pypdf leaves between the description and the rate column. A description may itself end in a percentage ("of a fat
# content by weight of > 30%"), after one space only.
RATE = re.compile(r"(?:^|\s{2,})(\d+(?:\.\d+)?)%$")


def product_lines(text):
    """[{annex, code, hs6, rate, line}] of the notice's annexes of import duties on US goods. In an annex printed as a
    table (a column "Additional duty") each row opens with a CN code of 8 digits and ends with its rate; a row broken
    over several lines takes the rate that closes it. In an annex printed as a grid of codes (EU/3's Annex I) every
    code of a line of codes only is a line, with no rate of its own. `line` is the code as printed. The annexes of
    export restrictions (EU/3's Annex II) and of the calculation (US codes of 10 digits in Annex III) are not lists of
    duties on US goods and are skipped."""
    out, annex, duties, table, pending = [], None, False, False, None

    def close(rate):
        if pending is not None:
            out.append(dict(pending, rate=rate))

    for raw in text.splitlines():
        line = raw.strip()
        heading = re.fullmatch(r"Annex (I{1,3}|IV)", line)
        if heading:
            close(None)
            pending, annex, duties, table = None, heading.group(1), False, False
            continue
        if annex is None:
            continue
        if line.startswith("Products are determined by CN codes") or line.startswith(
                "Products originating in the United States"):
            duties = True
        elif line.startswith("Products originating in the European Union") or line.startswith(
                "The substantially equivalent"):
            duties = False
        if not duties:
            continue
        if "Additional duty" in line:
            table = True
            continue
        if not table and re.fullmatch(r"(\d{8}\s+)*\d{8}", line):
            out.extend({"annex": annex, "code": code, "hs6": code[:6], "rate": None, "line": code}
                       for code in line.split())
            continue
        found = CN.match(line) if table else None
        rate = RATE.search(raw.rstrip()) if table else None
        if found:
            close(None)
            code = found.group(1).replace(" ", "")
            pending = {"annex": annex, "code": code, "hs6": code[:6], "line": found.group(1)}
        if rate and pending is not None:
            close(float(rate.group(1)))
            pending = None
    close(None)
    return out


def read(symbol, text, retrieved):
    """The stored record of one notice: its symbols, date, member, the places it taxes, whether it answers the
    United States, the status with its quote, the form sentence with its rate, the product lines and the whole
    text."""
    proposal, us = is_proposal(text), False
    record = {"symbol": symbol, "symbols": symbols(text), "circulated": circulated(text).isoformat(),
              "member": member(text), "url": page(symbol), "retrieved": retrieved, "text": text}
    record["places"] = list(MEMBERS.get(record["member"], ()))
    if proposal:
        us = against_us(text)
    record.update(proposal=proposal, against_us=us)
    if not (proposal and us):
        return record
    record["status"], record["status_quote"] = status(text)
    record["form_quote"] = rate_sentence(text)
    record["rate"] = stated_rate(record["form_quote"])
    record["measure_quote"] = measure_sentence(text)
    record["lines"] = product_lines(text)
    return record


def lines_csv(records):
    """Rows of data/wto/notice_lines.csv: one row per product line of the notices against the US."""
    rows = []
    for r in records:
        if not r.get("against_us"):
            continue
        for item in r.get("lines", ()):
            rate = item["rate"] if item["rate"] is not None else r["rate"]
            rows.append({"symbol": r["symbol"], "member": r["member"], "annex": item["annex"], "code": item["code"],
                         "line": item["line"], "hs6": item["hs6"], "extra_rate": "" if rate is None else rate})
    return rows


NOTICE_FIELDS = ["symbol", "member", "circulated", "status", "status_quote", "rate", "form_quote", "measure_quote",
                 "lines", "url"]


def notices_csv(records):
    """Rows of data/wto/notices.csv: one row per notice against the US, without its text."""
    return [{"symbol": r["symbol"], "member": r["member"], "circulated": r["circulated"], "status": r["status"],
             "status_quote": r["status_quote"], "rate": "" if r["rate"] is None else r["rate"],
             "form_quote": r["form_quote"], "measure_quote": r["measure_quote"], "lines": len(r["lines"]),
             "url": r["url"]} for r in records if r.get("against_us")]

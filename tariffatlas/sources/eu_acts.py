"""The EU's implementing regulations that enact (and suspend) its measures against US goods, read from the
Publications Office.

A WTO notice of proposed suspension (sources/wto.py) says what a member may do. The member's own law says what its
customs will charge and from when. For the EU that law is a Commission Implementing Regulation under Regulation
(EU) No 654/2014: its Article 2 names, annex by annex, the additional ad valorem duty and the date it applies from,
and each annex is a table of Combined Nomenclature (CN) codes with the duty printed beside each one. Later
implementing regulations suspend the application of those articles for a period, or repeal the regulation.

Since 2025 the EU has adopted two regulations of measures against US goods and five suspensions:

- (EU) 2025/778 of 14 April 2025 (four annexes: the 2018 and 2020 rebalancing lists and the two lists of G/L/1237's
  supplements), suspended by (EU) 2025/786 until 14 July 2025 and by (EU) 2025/1446 until 6 August 2025, and
  repealed by (EU) 2025/1564 before any of its duties applied;
- (EU) 2025/1564 of 24 July 2025 (thirteen annexes of import duties and Annex XIV, an export ban on ferrous and
  aluminium waste, which is not a duty and is not read as a line), suspended by (EU) 2025/1727 for six months from
  6 August 2025, by (EU) 2026/295 from 7 February to 6 August 2026 and by (EU) 2026/1893 from 7 August 2026 with no
  end date.

Every act is fetched whole as XHTML from the Publications Office's Cellar (publications.europa.eu/resource/celex/,
no sign-in; EUR-Lex's own pages sit behind a bot check) and stored as flat text, so every quote and every line can be
found in it by a test. The United Kingdom, India and Japan have notified the WTO (data/wto/notices.csv) but none of
their notices lists products, and no act of theirs enacting a list against US goods is stored.
"""
import datetime
import html
import re

from . import http

CELLAR = "https://publications.europa.eu/resource/celex/%s"
EURLEX = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:%s"
ACCEPT = {"Accept": "application/xhtml+xml", "Accept-Language": "eng"}
MEMBER = "the European Union"

# The acts read. kind 'measures' are read for their annexes and Article 2; kind 'suspension' for the period they
# suspend, which is typed here with the sentence each date is read from (tests/test_enacted_measures.py finds every
# quote in the stored text of the act named and reads the date back out of it). A suspension starts on the day its
# act enters into force or the day it says it applies from, whichever is later.
ACTS = [
    {"act": "2025/778", "celex": "32025R0778", "kind": "measures",
     "repealed_by": "2025/1564",
     "repeal_quote": "Implementing Regulations (EU) 2018/724, (EU) 2018/886, (EU) 2020/502, and (EU) 2025/778 are "
                     "repealed."},
    {"act": "2025/786", "celex": "32025R0786", "kind": "suspension", "suspends": "2025/778",
     "until": "2025-07-14",
     "quote": "The application of Article 2 and Article 3 of Implementing Regulation (EU) 2025/778 shall be "
              "suspended until 14 July 2025.", "until_act": "2025/786"},
    {"act": "2025/1446", "celex": "32025R1446", "kind": "suspension", "suspends": "2025/778",
     "until": "2025-08-06",
     "quote": "The application of Articles 2 and 3 of Implementing Regulation (EU) 2025/778 shall be suspended "
              "until 6 August 2025.", "until_act": "2025/1446"},
    {"act": "2025/1564", "celex": "32025R1564", "kind": "measures"},
    # 2025/1727 names no end itself: it was adopted under the urgency procedure of Article 8 of Regulation (EU)
    # No 182/2011, under which it stays in force for six months, as 2026/295 says of it.
    {"act": "2025/1727", "celex": "32025R1727", "kind": "suspension", "suspends": "2025/1564",
     "until": "2026-02-06",
     "quote": "The application of Articles 1, 2 and 3 of Implementing Regulation (EU) 2025/1564 shall be suspended.",
     "until_quote": "suspending for six months, as from 6 August 2025,", "until_act": "2026/295"},
    {"act": "2026/295", "celex": "32026R0295", "kind": "suspension", "suspends": "2025/1564",
     "from": "2026-02-07", "until": "2026-08-06",
     "quote": "The application of Articles 1, 2 and 3 of Implementing Regulation (EU) 2025/1564 shall be suspended.",
     "until_quote": "This Regulation shall apply from 7 February 2026 to 6 August 2026.", "until_act": "2026/295"},
    {"act": "2026/1893", "celex": "32026R1893", "kind": "suspension", "suspends": "2025/1564",
     "from": "2026-08-07", "until": "",
     "quote": "The application of Articles 1, 2 and 3 of Implementing Regulation (EU) 2025/1564 shall be suspended.",
     "until_quote": "This Regulation shall apply from 7 August 2026.", "until_act": "2026/1893"},
]
# Why an annex holds lines no stored WTO notice lists. The stored notices start in 2025 (sources/wto.SINCE); the
# 2018 and 2020 lists were notified before. A line enacted without a notified line and outside these annexes stops
# the refresh (enacted.new_lines), so that a new gap is looked at before it is listed. The dbt test
# enacted_lines_match_notices_or_listed_new holds the seed enacted_lines_new to the stored files both ways.
NEW_REASONS = {
    ("2025/778", "I"): "Article 3 writes this list into Implementing Regulation (EU) 2018/886 (the 2018 rebalancing "
                       "measures), notified in G/L/1237 of 18 May 2018, before the notices stored here",
    ("2025/1564", "I"): "the 2018 rebalancing list (recital 22), notified in G/L/1237 of 18 May 2018, before the "
                        "notices stored here",
    ("2025/1564", "II"): "the 2020 rebalancing list (recital 23), notified in G/L/1356 of 7 April 2020, before the "
                         "notices stored here",
    ("2025/1564", "IX"): "not on Annex I of G/L/1574, whose list starts at 0102 21 10: added by the regulation",
}
ENTRY_INTO_FORCE = ("This Regulation shall enter into force on the day following that of its publication in the "
                    "Official Journal of the European Union")

ACT_FIELDS = ["member", "act", "celex", "kind", "title", "adopted", "published", "in_force_from", "repealed_by",
              "repealed_from", "repeal_quote", "url"]
ANNEX_FIELDS = ["act", "annex", "applies_from", "rates_named", "lines", "quote"]
LINE_FIELDS = ["member", "act", "annex", "code", "taric", "hs6", "printed", "extra_rate"]
SUSPENSION_FIELDS = ["act", "suspends", "suspended_from", "suspended_until", "quote", "until_quote", "until_act"]

MONTHS = {m: i for i, m in enumerate(("January February March April May June July August September October "
                                      "November December").split(), 1)}


def url(celex):
    """The address a reader opens (EUR-Lex)."""
    return EURLEX % celex


def fetch(celex, get=http.get, pause=1.0):
    return get(CELLAR % celex, pause=pause, headers=ACCEPT).decode("utf-8", "replace")


def flat(markup):
    """The text of an XHTML act on one line: tags dropped, entities read, every run of white space one space
    (the narrow no-break space the Official Journal prints before % included)."""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", markup, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()


def day(text):
    """'7 August 2025' -> date(2025, 8, 7)."""
    found = re.fullmatch(r"(\d{1,2}) ([A-Z][a-z]+) (\d{4})", text.strip())
    if not found or found.group(2) not in MONTHS:
        raise ValueError("not a date: %r" % text)
    return datetime.date(int(found.group(3)), MONTHS[found.group(2)], int(found.group(1)))


def published(text, act):
    """The date of the Official Journal issue that printed the act, from the head of its text
    ('L series 2025/1564 24.7.2025')."""
    found = re.search(r"L series %s (\d{1,2})\.(\d{1,2})\.(\d{4})" % re.escape(act), text)
    if not found:
        raise ValueError("no Official Journal date for %s" % act)
    return datetime.date(int(found.group(3)), int(found.group(2)), int(found.group(1)))


def title(text, act):
    found = re.search(r"(COMMISSION IMPLEMENTING REGULATION \(EU\) %s of \d{1,2} [A-Z][a-z]+ \d{4} .+?) THE "
                      r"EUROPEAN COMMISSION" % re.escape(act), text)
    if not found:
        raise ValueError("no title for %s" % act)
    return found.group(1)


def adopted(text, act):
    found = re.search(r"REGULATION \(EU\) %s of (\d{1,2} [A-Z][a-z]+ \d{4})" % re.escape(act), text)
    if not found:
        raise ValueError("no date of adoption for %s" % act)
    return day(found.group(1))


def in_force_from(text, act):
    """The day after publication: every act read says so in its last article."""
    if ENTRY_INTO_FORCE not in text:
        raise ValueError("%s does not enter into force the day after publication" % act)
    return published(text, act) + datetime.timedelta(days=1)


# One point of Article 2 (or of the Article 2 that 2025/778 writes into 2018/886): the rate or rates, the annex and
# the date the duty applies from. The quote runs from "additional" to the date.
POINT = re.compile(r"((?:[Aa]n )?additional ad valorem duty of a rate of ([^;‘’]*?) (?:shall be applied )?on "
                   r"imports of products listed in Annex ([IVX]+),? (?:as |and )specified therein,? from "
                   r"(\d{1,2} [A-Z][a-z]+ \d{4}))")


def annex_dates(text):
    """{annex: (applies from, rates the article names, quote)} from the act's articles (the text before the first
    annex)."""
    articles = text.split(" ANNEX I ", 1)[0]
    found = {}
    for quote, rates, annex, when in POINT.findall(articles):
        if annex in found:
            raise ValueError("Annex %s is given two dates" % annex)
        named = sorted({float(r) for r in re.findall(r"(\d+(?:\.\d+)?)\s*%", rates)})
        found[annex] = (day(when), named, quote)
    if not found:
        raise ValueError("no annex is given a date")
    return found


ANNEX_HEAD = re.compile(r'<p class="oj-doc-ti"[^>]*>\s*ANNEX ([IVX]+)\s*</p>')
ROW = re.compile(r'<tr class="oj-table">(.*?)</tr>', re.S)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
CODE = re.compile(r"(\d{4}) (\d{2}) (\d{2})(?: (\d{2}))?")
RATE = re.compile(r"(\d+(?:\.\d+)?) ?%")


def annex_lines(markup):
    """[(annex, code of 8 digits, TARIC code of 10 or '', the cell as printed, rate)] of every annex table whose
    rows are a code and a rate. A table of codes alone (2025/1564's Annex XIV, the export ban) gives no line."""
    parts = ANNEX_HEAD.split(markup)
    lines = []
    for annex, body in zip(parts[1::2], parts[2::2]):
        for row in ROW.findall(body):
            cells = [flat(c) for c in CELL.findall(row)]
            if len(cells) != 2:
                continue
            code, rate = CODE.match(cells[0]), RATE.fullmatch(cells[1])
            if not code or not rate:
                continue
            eight = "".join(code.groups()[:3])
            lines.append((annex, eight, eight + code.group(4) if code.group(4) else "", cells[1],
                          float(rate.group(1))))
    return lines


def read_measures(spec, markup):
    """The act row, its annex rows and its line rows from one act of kind 'measures'."""
    text = flat(markup)
    act = spec["act"]
    dates = annex_dates(text)
    lines = annex_lines(markup)
    annexes = []
    for annex, (when, named, quote) in sorted(dates.items(), key=lambda kv: roman(kv[0])):
        count = sum(1 for line in lines if line[0] == annex)
        if not count:
            raise ValueError("%s Annex %s has a date and no line" % (act, annex))
        annexes.append({"act": act, "annex": annex, "applies_from": when.isoformat(),
                        "rates_named": " ".join("%g" % r for r in named), "lines": count, "quote": quote})
    undated = sorted({line[0] for line in lines} - set(dates))
    if undated:
        raise ValueError("%s: Annexes %s have lines and no date" % (act, ", ".join(undated)))
    rows = [{"member": MEMBER, "act": act, "annex": annex, "code": code, "taric": taric, "hs6": code[:6],
             "printed": printed, "extra_rate": rate}
            for annex, code, taric, printed, rate in lines]
    return act_row(spec, text), annexes, rows, text


def act_row(spec, text):
    act = spec["act"]
    return {"member": MEMBER, "act": act, "celex": spec["celex"], "kind": spec["kind"], "title": title(text, act),
            "adopted": adopted(text, act).isoformat(), "published": published(text, act).isoformat(),
            "in_force_from": in_force_from(text, act).isoformat(), "repealed_by": spec.get("repealed_by", ""),
            "repealed_from": "", "repeal_quote": spec.get("repeal_quote", ""), "url": url(spec["celex"])}


def read_suspension(spec, text, texts):
    """The suspension row of one act of kind 'suspension': it starts on the later of its entry into force and the
    date it says it applies from, and ends on the date typed in ACTS, which must be in its quote."""
    start = in_force_from(text, spec["act"])
    if spec.get("from"):
        start = max(start, datetime.date.fromisoformat(spec["from"]))
    if spec["quote"] not in text:
        raise ValueError("%s does not say %r" % (spec["act"], spec["quote"]))
    until_quote = spec.get("until_quote") or spec["quote"]
    if until_quote not in texts.get(spec["until_act"], ""):
        raise ValueError("%s does not say %r" % (spec["until_act"], until_quote))
    return {"act": spec["act"], "suspends": spec["suspends"], "suspended_from": start.isoformat(),
            "suspended_until": spec["until"], "quote": spec["quote"], "until_quote": until_quote,
            "until_act": spec["until_act"]}


def roman(numeral):
    values = {"I": 1, "V": 5, "X": 10}
    total = 0
    for i, ch in enumerate(numeral):
        value = values[ch]
        total += -value if i + 1 < len(numeral) and values[numeral[i + 1]] > value else value
    return total


def read_all(markups):
    """Read every act of ACTS from {act: XHTML}; return (acts, annexes, lines, suspensions, texts)."""
    texts = {spec["act"]: flat(markups[spec["act"]]) for spec in ACTS}
    acts, annexes, lines, suspensions = [], [], [], []
    for spec in ACTS:
        if spec["kind"] == "measures":
            act, its_annexes, its_lines, _ = read_measures(spec, markups[spec["act"]])
            acts.append(act)
            annexes += its_annexes
            lines += its_lines
        else:
            acts.append(act_row(spec, texts[spec["act"]]))
            suspensions.append(read_suspension(spec, texts[spec["act"]], texts))
    by_act = {a["act"]: a for a in acts}
    for a in acts:
        if a["repealed_by"]:
            if a["repeal_quote"] not in texts[a["repealed_by"]]:
                raise ValueError("%s does not repeal %s in the words stored" % (a["repealed_by"], a["act"]))
            a["repealed_from"] = by_act[a["repealed_by"]]["in_force_from"]
    return acts, annexes, lines, suspensions, texts

"""The US tariff schedule, chapters 1 to 97, in an SQLite database built in memory at start,
with the goods lists of US notes 50 and 52 to chapter 99 and US imports by 6-digit code.

The tables and every query are plain SQL files in `tariffatlas/sql/`; this module only
loads the stored rows and runs those files. Nothing is written to disk.

The schedule prints a line's rates on its 8-digit subheading. The 10-digit lines under it
exist for statistics (and carry the unit of quantity), so a 10-digit code with no rate of
its own takes the rate of its 8-digit parent.
"""
import json
import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from . import unit_rates

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")

SQL = Path(__file__).resolve().parent / "sql"
PROGRAM = re.compile(r"[A-Z]{1,2}[+*]?")
PARENS = re.compile(r"\(([^()]*)\)")
LINE_FIELDS = ("code", "htsno", "indent", "description", "full_description", "unit", "general", "special",
               "column_2")


def query(name):
    return (SQL / name).read_text(encoding="utf-8")


def digits(code):
    """'0101.21.00.10' -> '0101210010'; spaces and dots are ignored."""
    return re.sub(r"[\s.]", "", code or "")


def special_rates(text):
    """[(program, rate text)] from a special column as printed.

    "Free (A+,AU,KR) 3% (JP)" gives Free for A+, AU and KR and 3% for JP. A bracket counts as a list
    of programs only when every item in it looks like an indicator; any other bracket is part of
    the rate text.
    """
    out, start = [], 0
    for match in PARENS.finditer(text or ""):
        codes = [c.strip() for c in match.group(1).split(",")]
        if not codes or not all(PROGRAM.fullmatch(c) for c in codes):
            continue
        rate = re.sub(r"\s+", " ", text[start:match.start()]).strip()
        out += [(code, rate) for code in codes if rate]
        start = match.end()
    return out


def joined_lines(rows):
    """Rows with a code, each with its description and those of the headings above it."""
    above, out = [], []
    for row in rows:
        while above and above[-1][0] >= row["indent"]:
            above.pop()
        own = row["description"].rstrip(":").strip()
        above.append((row["indent"], own))
        if not row["htsno"]:
            continue
        out.append({"code": digits(row["htsno"]), "htsno": row["htsno"], "indent": row["indent"],
                    "description": own, "full_description": " > ".join(text for _, text in above if text),
                    "unit": ", ".join(row["units"]), "general": row["general"], "special": row["special"],
                    "column_2": row["other"]})
    return out


@dataclass(frozen=True)
class Exemption:
    """One entry of a goods list in US note 50 or 52."""
    note: str
    subdivision: str
    heading: str
    hts_prefix: str
    entry: str
    condition_text: str
    source_quote: str

    @property
    def where(self):
        return "U.S. note %s%s to chapter 99" % (self.note, self.subdivision)


@dataclass(frozen=True)
class Line:
    code: str
    htsno: str
    indent: int
    description: str
    full_description: str
    unit: str
    general: str
    special: str
    column_2: str


@dataclass(frozen=True)
class Order:
    """An antidumping or countervailing duty order whose scope names a matching HTS number."""
    case_number: str
    kind: str
    country: str
    product: str
    order_date: str
    document_number: str
    document_title: str
    document_date: str
    url: str
    listed: str                 # the matching HTS numbers as the notice prints them


@dataclass(frozen=True)
class DepositRate:
    """A company's cash deposit rate under one order, from the newest notice that names it."""
    exporter: str
    producer: str
    company_key: str
    rate: float                 # percent, or US dollars per kilogram
    unit: str
    kind: str                   # company; appendix (named in the list of companies a review did not examine one by
                                # one, at that review's rate for them); or non-selected (that rate, under its label)
    segment: str                # review or investigation
    period_start: str
    period_end: str
    document_number: str
    document_title: str
    document_date: str
    url: str
    notices: int                # how many stored notices name the company
    quote: str = ""             # the table row, sentence or appendix item that gives the rate, as printed
    paragraph: str = ""         # the heading it is printed under

    @property
    def label(self):
        """How the worksheet names the choice: the company, or 'exporter | producer' for a pair."""
        return "%s | %s" % (self.exporter, self.producer) if self.producer else self.exporter


@dataclass(frozen=True)
class AllOthers:
    """The rate of producers and exporters with none of their own, from the newest notice that states it."""
    rate: float
    unit: str
    basis: str                  # 'all-others rate' or 'China-wide entity'
    segment: str
    period_start: str
    period_end: str
    document_number: str
    document_title: str
    document_date: str
    url: str
    quote: str = ""             # the table row or sentence that states it, as printed
    paragraph: str = ""         # the heading it is printed under


def company_key(name):
    """The first company a table row names, in lower-case letters and digits: 'Canfor Corporation/Canadian
    Forest Products Ltd./...', 'Canfor Corporation and its cross-owned affiliates' and 'Canfor Corporation' are
    all 'canforcorporation'."""
    name = re.sub(r"(?i),? and its (?:cross-owned )?(?:affiliates|subsidiaries)\b.*$| single entity\b.*$", "", name)
    first = re.split(r"/|;| and (?=[A-Z])| \(", name, maxsplit=1)[0]
    return re.sub(r"[^0-9a-z]", "", first.casefold())


@dataclass(frozen=True)
class Alternative:
    """One way to meet a product-specific rule (USMCA, KORUS or CAFTA-DR); see sources/usmca.py."""
    position: int
    text: str
    shift: str                  # chapter, heading, subheading, tariff item, group, or None
    within: str                 # subheading, heading, group or None
    rvc_transaction_value: float
    rvc_net_cost: float
    condition: str
    applies_to: str
    parsed: bool
    also_from: tuple = ()       # ((low, high), ...)
    except_from: tuple = ()
    rvc_build_up: float = None  # KORUS and CAFTA-DR
    rvc_build_down: float = None
    described_from: tuple = ()  # ((low, high, word), ...): codes a material may come from only when its name has the
                                # word, set by an amendment (customs/rule_amendments.py: "cuprammonium rayon yarn of
                                # subheading 5403.39")

    @property
    def thresholds(self):
        """{method: percent} of the regional value content this way asks for, in regional_value's method names."""
        return {method: level for method, level in (("build-up", self.rvc_build_up), ("build-down", self.rvc_build_down),
                                                    ("transaction value", self.rvc_transaction_value),
                                                    ("net cost", self.rvc_net_cost)) if level is not None}

    @property
    def asks_value_content(self):
        return bool(self.thresholds)


@dataclass(frozen=True)
class OriginRule:
    """A product-specific rule for a code or a range, with its alternatives: USMCA Annex 4-B, KORUS Annex 6-A or
    CAFTA-DR Annex 4.1."""
    rule_id: int
    first: str
    last: str
    level: str
    chapter: str
    chapter_title: str
    scope: str
    note: str
    vehicle_note: bool
    text: str
    rvc_role: str
    alternatives: tuple = ()
    agreement: str = "USMCA"

    @property
    def printed(self):
        """The codes as the annex prints them: 04.01-04.04, 8402.90, 1901.10.aa."""
        def dotted(code):
            if len(code) == 4:
                return code[:2] + "." + code[2:]
            return code[:4] + "." + code[4:6] + ("." + code[6:] if len(code) > 6 else "")
        return dotted(self.first) + ("" if self.last == self.first else "-" + dotted(self.last))


@dataclass(frozen=True)
class Successor:
    """A line of today's schedule a Section C line no longer in it ends on, through the USITC change records (the
    seed warehouse/seeds/section_c_concordance.csv, walked by the view origin_item_successor)."""
    section_c_line: str         # digits of the line Section C prints
    line: str                   # digits of today's line
    steps: int
    path: str                   # '8473.10.40 > 8473.10.41 (PP 9466, 2016-07-01, renumbered) > 8473.40.41 (...)'
    changes: str                # what each step did: renumbered, split, merged, split and merged
    share: str                  # which goods of the old line took today's line, when it split
    holds_more: str             # what else today's line holds: the item is then part of it only
    entries: str                # the change records' entries, quoted, record by record

    @property
    def printed(self):
        return "%s.%s.%s" % (self.line[:4], self.line[4:6], self.line[6:8])


@dataclass(frozen=True)
class ItemLine:
    """A US 8-digit line the table of Annex 4-B Section C gives a Party-specific tariff item."""
    line: str                   # digits
    printed: str
    partial: bool               # marked "ex.": only part of the line is the item
    in_schedule: bool           # still a line of the stored schedule (the table is in HS 2012)
    today: tuple = ()           # [Successor] when it is not: the lines it was renumbered to


@dataclass(frozen=True)
class ItemSource:
    """Where an item Section C leaves out got its description and US lines (warehouse/seeds/section_c_supplement.csv)."""
    description_source: str
    mentioned_in: str           # the Chapter 4 text that names the item, quoted
    lines_source: str           # HTSUS General Note 11, chapter 84, subdivision 178
    lines_quote: str
    note: str


@dataclass(frozen=True)
class PartyItem:
    """A Party-specific tariff item of Annex 4-B (1901.10.aa) and its US lines."""
    item: str                   # 190110aa
    printed: str
    description: str
    us_lines: list
    source: object = None       # ItemSource when the lines are not Section C's but General Note 11's

    @property
    def lines_from(self):
        """Where the US lines were read, in words, for the page and the workbook."""
        if self.source is None:
            return "the table of Annex 4-B Section C"
        return "%s (Section C leaves the item out)" % self.source.lines_source

    @property
    def lines(self):
        """The item's US lines as Section C prints them, and the lines of today those no longer in the schedule
        were renumbered to: a material or good on either is on the item."""
        return frozenset([l.line for l in self.us_lines if l.line] + [s.line for l in self.us_lines for s in l.today])


@dataclass(frozen=True)
class CorePart:
    """A row of Table A.1 of the Appendix to USMCA Annex 4-B (core parts for passenger vehicles and light trucks)."""
    position: int
    subheading: str             # digits
    printed: str                # '8407.31'
    ex: int                     # 1: only the goods the description names
    description: str
    table_row: str


@dataclass(frozen=True)
class Threshold:
    """One threshold of the Appendix's tests, with the words of the provision it is quoted from."""
    measure: str
    test: str
    bound: str                  # 'at least' or 'at most'
    value: float
    unit: str
    provision: str
    quote: str


@dataclass(frozen=True)
class ChapterNote:
    """One chapter note of USMCA Annex 4-B for chapters 61 to 63 that a good's code is under (chapter_notes_for_code.sql),
    with its words as stored."""
    key: str
    chapter: str
    note: str                   # 'Note 3', 'Note 5, second paragraph', 'Note to 6205.20-6205.30'
    position: int
    kind: str                   # component, fabric, sewing_thread, pocket_bag, listed_fabrics
    asks_for: str               # the material it names, in words
    needs: str                  # formed, formed_and_yarn, base_fabric, none
    months_after: int
    effective_from: str         # YYYY-MM-DD
    denim: str                  # 'yes', 'no' or ''
    unless_words: str
    passage: str
    source_url: str
    quote: str
    material_codes: str         # digits, space-separated; '' for any material
    not_for: int                # 1: the note says it does not apply to goods of this code
    not_for_unless: int         # 1: it applies to goods of this code only when unless_words hold


class TariffBook:
    """Lines of the schedule and their special-program rates, with the release they came from."""

    def __init__(self, rows, release):
        """rows: the stored rows (see sources.hts.parse_chapters); release: {name, title, start, retrieved}."""
        self.release = release
        self.chapter6 = ""          # Article 6.1 of USMCA Chapter 6, quoted by de minimis by weight; set by the store
        self.connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.lock = threading.Lock()
        self.connection.executescript(query("schema.sql") + query("programs.sql") + query("usmca_de_minimis.sql")
                                      + query("fta_de_minimis.sql") + query("automotive.sql")
                                      + query("chapter_notes.sql"))
        lines = joined_lines(rows)
        with self.connection:
            self.connection.executemany(
                "INSERT INTO tariff_line VALUES (%s)" % ", ".join(":" + f for f in LINE_FIELDS), lines)
            self.connection.executemany(
                "INSERT OR IGNORE INTO special_program VALUES (?, ?, ?)",
                [(line["code"], program, rate) for line in lines for program, rate in special_rates(line["special"])])
            # The parts of each ordinary rate written per unit, read by tariffatlas/unit_rates.py, and the
            # Comtrade units each part's unit accepts, for unit_values.sql.
            texts = {line["general"].strip() for line in lines if line["general"].strip()}
            self.connection.executemany(
                "INSERT INTO rate_part VALUES (?, ?, ?, ?, ?)",
                [(text, p["unit"], p["specific_usd"], p["ad_valorem"], p["reason"])
                 for text, p in ((t, unit_rates.rate_parts(t)) for t in sorted(texts))])
            self.connection.executemany(
                "INSERT INTO unit_quantity VALUES (?, ?, ?)",
                [(unit, code, per) for unit, codes in unit_rates.UNITS.items() for code, per in codes.items()])
            # The same for Census's 10-digit quantities, for unit_values_hts8.sql.
            census_parts = []
            for text in sorted(texts):
                p = unit_rates.census_rate_parts(text)
                (u1, d1), (u2, d2) = (p["parts"] + [(None, None), (None, None)])[:2]
                census_parts.append((text, u1, d1, u2, d2, p["ad_valorem"], p["reason"], int(bool(p["lines"]))))
            self.connection.executemany("INSERT INTO census_rate_part VALUES (?, ?, ?, ?, ?, ?, ?, ?)", census_parts)
            self.connection.executemany("INSERT INTO census_line_rule VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                        unit_rates.census_line_rules(lines))
            self.connection.executemany(
                "INSERT INTO census_unit VALUES (?, ?, ?)",
                [(unit, code, f) for unit, codes in unit_rates.CENSUS_UNITS.items() for code, f in codes.items()])

    @classmethod
    def load(cls, path, release):
        with open(path, encoding="utf-8") as handle:
            rows = [json.loads(text) for text in handle if text.strip()]
        return cls(rows, release)

    def _rows(self, name, **parameters):
        with self.lock:
            return self.connection.execute(query(name), parameters).fetchall()

    def _line(self, name, code):
        found = self._rows(name, code=code)
        return Line(*found[0]) if found else None

    def line(self, code):
        """The line with exactly this code, or None."""
        return self._line("rate_by_code.sql", digits(code))

    def parent(self, code):
        """The 8-digit line above a 10-digit code, when it prints a rate; else None."""
        return self._line("statistical_parent.sql", digits(code))

    def starting_with(self, prefix, limit=10):
        """[(htsno, full description, unit, general rate)] of lines whose code starts with these digits."""
        return [row[1:] for row in self._rows("prefix_search.sql", prefix=digits(prefix), limit=limit)]

    def special(self, code):
        """[(program, rate, name)] printed for a line."""
        return self._rows("special_rates.sql", code=digits(code))

    def special_for(self, code, iso3):
        """[(program, rate, name)] of the agreements whose partner list holds this origin."""
        return self._rows("special_for_origin.sql", code=digits(code), iso3=iso3)

    def add_exemptions(self, rows):
        """rows from sources.notes.parse."""
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO exemption VALUES (:note, :subdivision, :heading, :hts_prefix, :entry, :condition_text, "
                ":source_quote)", rows)
            self.connection.executemany("INSERT OR IGNORE INTO exemption_lifts VALUES (?, ?)",
                                        [(row["heading"], lifted) for row in rows for lifted in row["lifts"]])

    def add_trade(self, rows):
        """rows: {partner, year, hs6, value_usd} and, when Comtrade gave them, net_wgt_kg, qty and qty_unit_code
        (a blank or missing one is NULL)."""
        def amount(row, key, kind):
            value = row.get(key)
            return None if value is None or value == "" else kind(value)
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO code_trade VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(r["partner"], r["year"], r["hs6"], r["value_usd"], amount(r, "net_wgt_kg", float),
                  amount(r, "qty", float), amount(r, "qty_unit_code", int)) for r in rows])

    def add_valuation_basis(self, rows):
        """rows: {partner, year, cif_usd, fob_usd} of data/comtrade/totals.csv; fob_to_cif = FOB / CIF, for each
        row with both above zero."""
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO valuation_basis VALUES (?, ?, ?)",
                [(r["partner"], int(r["year"]), float(r["fob_usd"]) / float(r["cif_usd"])) for r in rows
                 if float(r["cif_usd"]) > 0 and float(r["fob_usd"]) > 0])

    def add_census_charges(self, rows):
        """rows: (partner, year, hs6, customs_usd, cif_usd) of Census's charges added up by 6-digit code
        (store.census_charges)."""
        with self.lock, self.connection:
            self.connection.executemany("INSERT INTO census_charge VALUES (?, ?, ?, ?, ?)", rows)

    def freight_by_code(self, partner, year):
        """[(hs6, value_usd, fob_to_cif, basis)] of each code the partner sells in `year`; see freight_by_code.sql."""
        return self._rows("freight_by_code.sql", partner=partner, year=year)

    def add_census_lines(self, rows):
        """rows: {partner, year, hts10, unit1, quantity1, unit2, quantity2, value_usd} of
        data/census/imports_hts10_units.csv (a blank unit is '')."""
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO census_line VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(r["partner"], int(r["year"]), r["hts10"], r["unit1"] or "", float(r["quantity1"] or 0),
                  r["unit2"] or "", float(r["quantity2"] or 0), float(r["value_usd"])) for r in rows])

    def add_orders(self, orders):
        """orders from sources.adcvd.parse."""
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO adcvd_order VALUES (:case_number, :kind, :iso3, :country, :product, :order_date, "
                ":document_number, :document_title, :document_date, :url)", orders)
            self.connection.executemany("INSERT OR IGNORE INTO adcvd_code VALUES (?, ?, ?)",
                                        [(o["case_number"], code, printed) for o in orders for printed, code in o["codes"]])

    def add_deposit_rates(self, notices, rates, appendix=()):
        """notices and rates from sources.deposit_rates.parse; appendix from sources.deposit_rates.appendix_companies."""
        rows = []
        for rate in rates:
            key = company_key(rate["exporter"]) + ("|" + company_key(rate["producer"]) if rate["producer"] else "")
            rows.append(dict({"quote": "", "paragraph": "", "source": "table"}, **rate, company_key=key))
        notices = [dict({"all_others_quote": "", "all_others_paragraph": ""}, **n) for n in notices]
        appendix = [dict({"producer": ""}, **a) for a in appendix]
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO deposit_notice VALUES (:case_number, :document_number, :document_title, :document_date, "
                ":url, :segment, :period_start, :period_end, :all_others_rate, :all_others_unit, :all_others_basis, "
                ":all_others_quote, :all_others_paragraph)",
                notices)
            self.connection.executemany(
                "INSERT OR IGNORE INTO deposit_rate VALUES (:case_number, :document_number, :exporter, :producer, "
                ":company_key, :rate, :unit, :kind, :quote, :paragraph, :source)", rows)
            self.connection.executemany(
                "INSERT INTO deposit_appendix_company VALUES (:case_number, :document_number, :position, :company, "
                ":producer, :company_key, :listed_as, :heading)", appendix)

    def appendix_notices(self, case_number):
        """The notices under one order whose appendix of companies not selected was read, by document number."""
        with self.lock:
            return {row[0] for row in self.connection.execute(
                "SELECT DISTINCT document_number FROM deposit_appendix_company WHERE case_number = ?", (case_number,))}

    def deposit_rates(self, case_number):
        """[DepositRate] of every company named under one order, each from the newest notice naming it."""
        return [DepositRate(*row) for row in self._rows("deposit_rates_for_case.sql", case_number=case_number)]

    def all_others(self, case_number):
        """AllOthers of one order, or None when no stored notice states it."""
        found = self._rows("all_others_for_case.sql", case_number=case_number)
        return AllOthers(*found[0]) if found else None

    def deposit_counts(self):
        return dict(zip(("cases", "notices", "rates", "cases_with_all_others", "appendix_companies"),
                        self._rows("deposit_counts.sql")[0]))

    def orders_for(self, code, iso3):
        """[Order] on goods of this origin (of any origin when iso3 is None) whose scope names an HTS number
        matching the code by prefix."""
        code = digits(code)
        if len(code) < 4 or not code.isdigit():
            return []
        return [Order(*row) for row in self._rows("orders_for_code.sql", code=code, iso3=iso3)]

    def add_origin_rules(self, rules, agreement="USMCA"):
        """rules from sources.usmca.parse (USMCA), or sources.fta_rules.rules_from_seed (KORUS, CAFTA-DR)."""
        with self.lock, self.connection:
            start = self.connection.execute("SELECT coalesce(max(rule_id), 0) FROM origin_rule").fetchone()[0]
            for rule_id, rule in enumerate(rules, start + 1):
                self.connection.execute(
                    "INSERT INTO origin_rule VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (rule_id, rule["first"], rule["last"], rule["level"], rule["chapter"], rule["chapter_title"],
                     rule["scope"], rule["note"], int(rule["vehicle_note"]), rule["text"], rule["rvc_role"], agreement))
                for position, a in enumerate(rule["alternatives"], 1):
                    self.connection.execute(
                        "INSERT INTO origin_alternative VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (rule_id, position, a["text"], a["shift"], a["within"], a["rvc_transaction_value"],
                         a["rvc_net_cost"], a["condition"], a["applies_to"], int(a["parsed"]), a.get("rvc_build_up"),
                         a.get("rvc_build_down")))
                    self.connection.executemany(
                        "INSERT INTO origin_code VALUES (?, ?, ?, ?, ?)",
                        [(rule_id, position, role, low, high) for role, key in (("also", "also_from"), ("except", "except_from"))
                         for low, high in a[key]])

    def _origin_rule(self, row, agreement="USMCA"):
        rule = OriginRule(*row[:8], bool(row[8]), *row[9:11])
        codes = self._rows("origin_codes.sql", rule_id=rule.rule_id)
        alternatives = []
        for position, text, shift, within, tv, nc, condition, applies_to, parsed, up, down in self._rows(
                "origin_alternatives.sql", rule_id=rule.rule_id):
            mine = [(role, (low, high)) for p, role, low, high in codes if p == position]
            alternatives.append(Alternative(position, text, shift, within, tv, nc, condition, applies_to, bool(parsed),
                                            tuple(r for role, r in mine if role == "also"),
                                            tuple(r for role, r in mine if role == "except"), up, down))
        fields = [getattr(rule, f) for f in OriginRule.__dataclass_fields__ if f not in ("alternatives", "agreement")]
        return OriginRule(*fields, alternatives=tuple(alternatives), agreement=agreement)

    def origin_rules(self, code, agreement="USMCA"):
        """[OriginRule] of one agreement for a good's code: the narrowest printed code or range holding it, one per
        scope."""
        return [self._origin_rule(row, agreement)
                for row in self._rows("origin_rules_for_code.sql", code=digits(code), agreement=agreement)]

    def origin_item_rules(self, code):
        """[(OriginRule, applies, partial)] printed for Party-specific tariff items of the code's subheading;
        applies is True when Section C lists the code's US 8-digit line under the item (see origin_item_rules.sql)."""
        return [(self._origin_rule(row[:11]), bool(row[11]), bool(row[12]))
                for row in self._rows("origin_item_rules.sql", code=digits(code))]

    def add_origin_items(self, items):
        """items from sources.usmca.parse_section_c."""
        with self.lock, self.connection:
            self.connection.executemany("INSERT INTO origin_item VALUES (?, ?, ?)",
                                        [(i["code"], i["printed"], i["description"]) for i in items])
            self.connection.executemany(
                "INSERT INTO origin_item_line VALUES (?, ?, ?, ?, ?)",
                [(i["code"], party, line["line"], line["printed"], int(line["partial"]))
                 for i in items for party in ("canada", "usa", "mexico") for line in i[party]])

    def add_origin_supplement(self, rows):
        """rows of warehouse/seeds/section_c_supplement.csv: the items the rules name and Section C leaves out, each
        with its US lines as HTSUS General Note 11 prints them. A line General Note 11 prints that is no longer in the
        schedule ("8702.90.30 > 8702.90.31" in renumbered) becomes a step of the concordance, quoting the change
        record's entries about the two lines, so a material on today's line is on the item."""
        items, lines, sources, steps = [], [], [], []
        for r in rows:
            item = digits(r["item"])
            items.append((item, r["item"], r["description"]))
            lines += [(item, "usa", digits(line), line, 0) for line in r["us_lines"].split()]
            sources.append((item, r["description_source"], r["mentioned_in"], r["lines_source"], r["lines_quote"],
                            r["note"]))
            entries = r["record_entries"].split(" | ") if r["record_entries"] else []
            for pair in filter(None, r["renumbered"].split(" | ")):
                old, new = [p.strip() for p in pair.split(">")]
                quoted = [e for e in entries if e.startswith((old + " ", new + " "))]
                date = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})", quoted[0])
                effective = "%s-%02d-%02d" % (date.group(3), MONTHS.index(date.group(1)) + 1, int(date.group(2)))
                source = re.search(r"(PP \d+|P\.L\. [\d-]+)\s*$", quoted[0]).group(1)
                steps.append((digits(old), 1, digits(old), digits(new), effective, source, r["record"],
                              " | ".join(quoted), "", "", "", "", "a line of HTSUS General Note 11, not of Section C"))
        with self.lock, self.connection:
            self.connection.executemany("INSERT INTO origin_item VALUES (?, ?, ?)", items)
            self.connection.executemany("INSERT INTO origin_item_line VALUES (?, ?, ?, ?, ?)", lines)
            self.connection.executemany("INSERT INTO origin_item_supplement VALUES (?, ?, ?, ?, ?, ?)", sources)
            self.connection.executemany("INSERT INTO origin_item_concordance VALUES (%s)" % ", ".join("?" * 13), steps)

    def add_automotive(self, parts, thresholds):
        """rows of warehouse/seeds/automotive_core_parts.csv (Table A.1 of the Appendix to Annex 4-B) and of
        automotive_thresholds.csv (the thresholds of its Articles 3, 6 and 7)."""
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO automotive_core_part VALUES (?, ?, ?, ?, ?, ?)",
                [(int(r["position"]), digits(r["subheading"]), r["subheading"], int(r["ex"] == "yes"), r["description"],
                  r["table_row"]) for r in parts])
            self.connection.executemany(
                "INSERT INTO automotive_threshold VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(r["test"], r["measure"], r["vehicle"], r["bound"], float(r["value"]), r["unit"], r["provision"],
                  r["quote"]) for r in thresholds])

    def add_chapter_notes(self, rows):
        """rows of warehouse/seeds/usmca_chapter_notes.csv: the chapter notes of USMCA Annex 4-B for chapters 61 to 63."""
        fields = ("key", "chapter", "note", "position", "kind", "asks_for", "needs", "months_after", "effective_from",
                  "denim", "unless_words", "passage", "source_url", "quote")
        roles = {"applies_to": "good", "codes": "material", "not_for": "not_for", "not_for_unless": "not_for_unless"}
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO usmca_chapter_note VALUES (%s)" % ", ".join("?" * len(fields)),
                [tuple(int(r[f]) if f in ("position", "months_after") else r[f] for f in fields) for r in rows])
            self.connection.executemany(
                "INSERT INTO usmca_chapter_note_code VALUES (?, ?, ?)",
                [(r["key"], role, digits(code)) for r in rows for column, role in roles.items()
                 for code in r[column].split()])

    def chapter_notes(self, code):
        """[ChapterNote] of USMCA Annex 4-B the good of `code` is under, in the order printed; [] outside chapters 61
        to 63 or when the seed is not loaded."""
        return [ChapterNote(*row) for row in self._rows("chapter_notes_for_code.sql", code=digits(code))]

    def core_part(self, code):
        """The CorePart of Table A.1 a part's code falls in (by its first six digits), or None."""
        found = self._rows("automotive_core_part.sql", code=digits(code))
        return CorePart(*found[0]) if found else None

    def core_parts(self):
        """[CorePart] of Table A.1, in the order printed."""
        return [CorePart(*row) for row in self._rows("automotive_core_parts.sql")]

    def automotive_requirements(self, vehicle):
        """{measure: Threshold} the Appendix sets a 'passenger vehicle' or a 'light truck'; {} when not loaded."""
        return {row[0]: Threshold(*row) for row in self._rows("automotive_requirements.sql", vehicle=vehicle)}

    def add_concordance(self, rows):
        """rows of warehouse/seeds/section_c_concordance.csv: the steps from each Section C line no longer in the
        schedule to today's lines."""
        fields = ("section_c_line", "step", "from_line", "to_line", "effective", "source", "record", "record_entries",
                  "from_words", "to_words", "share", "to_holds_more", "note")
        lines = ("section_c_line", "from_line", "to_line")
        with self.lock, self.connection:
            self.connection.executemany(
                "INSERT INTO origin_item_concordance VALUES (%s)" % ", ".join("?" * len(fields)),
                [tuple(digits(r[f]) if f in lines else int(r[f]) if f == "step" else r[f] for f in fields)
                 for r in rows])

    def origin_items(self, code="", item=""):
        """[PartyItem] of the code's subheading, or the one item named (digits and letters, '732190aa'); each US
        line no longer in the schedule with the lines of today it was renumbered to."""
        out = {}
        for key, printed, description, line, line_printed, partial, in_schedule, *source in self._rows(
                "origin_items.sql", code=digits(code), item=item):
            entry = out.setdefault(key, PartyItem(key, printed, description, [],
                                                  ItemSource(*source) if source[0] is not None else None))
            today = () if in_schedule else tuple(self.successors(line))
            entry.us_lines.append(ItemLine(line, line_printed, bool(partial), bool(in_schedule), today))
        return list(out.values())

    def successors(self, line):
        """[Successor] of one Section C line (digits): the lines of today it ends on; [] for a line still in the
        schedule or one the concordance does not follow."""
        return [Successor(*row) for row in self._rows("origin_item_successors.sql", line=digits(line))]

    def concordance_rows(self):
        """[(item, printed, description, Successor, has_rule)]: every Section C line no longer in the schedule with
        each line of today it ends on, ordered by the Section C line (origin_item_concordance_rows.sql)."""
        return [(row[0], row[1], row[2], Successor(*row[3:11]), bool(row[11]))
                for row in self._rows("origin_item_concordance_rows.sql")]

    def renumbered_to(self, code):
        """[(item, Successor)]: the Party-specific items whose Section C line was renumbered to the code's 8-digit
        line of today, with the path that leads there (origin_item_paths.sql); [] for a code of 6 digits."""
        return [(row[0], Successor(*row[1:])) for row in self._rows("origin_item_paths.sql", code=digits(code))]

    def origin_item_lines(self, item):
        """[(party, line, printed, partial)] of one item, Canada, then the United States, then Mexico."""
        return [row[1:] for row in self._rows("origin_item_lines.sql", item=item)]

    def origin_item_counts(self):
        """How much of Section C is stored (items, US lines, those renumbered, followed, and the lines of today they
        end on), and how many items the supplement adds from General Note 11 with how many US lines."""
        return dict(zip(("items", "us_lines", "us_lines_renumbered", "us_lines_followed", "today_lines",
                         "supplement_items", "supplement_us_lines"), self._rows("origin_item_counts.sql")[0]))

    def supplement_items(self):
        """[PartyItem] of the items Section C leaves out, each with its ItemSource."""
        with self.lock:
            keys = [row[0] for row in self.connection.execute("SELECT item FROM origin_item_supplement ORDER BY item")]
        return [found for key in keys for found in self.origin_items(item=key)]

    def de_minimis_exceptions(self, material, good, agreement="USMCA"):
        """[(letter, quote)] of the agreement's exceptions (USMCA Annex 4-A, KORUS Annex 6-B, CAFTA-DR Annex 4.6) that
        keep de minimis from saving this material in this good."""
        return self._rows("de_minimis_exceptions.sql", material=digits(material), good=digits(good), agreement=agreement)

    def de_minimis_goods(self, good, agreement="USMCA"):
        """[letter] of the agreement's exceptions to de minimis that name goods of this code."""
        return [row[0] for row in self._rows("de_minimis_goods.sql", good=digits(good), agreement=agreement)]

    def origin_counts(self, agreement="USMCA"):
        names = ("rules", "alternatives", "parsed", "shift_only", "rvc_alternative", "rvc_addition")
        return dict(zip(names, self._rows("origin_counts.sql", agreement=agreement)[0]))

    def order_counts(self):
        return dict(zip(("orders", "codes"), self._rows("order_counts.sql")[0]))

    def exemptions(self, code, heading):
        """[Exemption] whose list holds this code and whose heading removes `heading`; unconditional first."""
        return [Exemption(*row) for row in self._rows("exemptions_for_code.sql", code=digits(code), heading=heading)]

    def exemptions_of(self, heading, code=""):
        """[Exemption] of one exception heading: the entry holding the code if there is one, else any entry."""
        return [Exemption(*row) for row in self._rows("exemptions_of_heading.sql", heading=heading, code=digits(code))]

    def exempt_trade(self, partner, year, heading):
        """[(product group, trade, listed, conditional)] in dollars; see exempt_trade.sql."""
        return self._rows("exempt_trade.sql", partner=partner, year=year, heading=heading)

    def lifted_lists(self):
        """[(lifted heading, hts_prefix, condition_text)] of every list entry down to 8 digits; see lifted_lists.sql."""
        return self._rows("lifted_lists.sql")

    def lifted_lines(self):
        """[(lifted heading, hts_prefix, condition_text)] of the list entries of 10 digits, each one statistical
        line; see lifted_lines.sql."""
        return self._rows("lifted_lines.sql")

    def ordinary_rates(self, partner, year):
        """[(product group, imports, ad valorem, other, unmatched dollars, ad valorem lines, other lines, simple
        average, weighted average, fob_to_cif)] of the ordinary US rate on one partner's imports; see
        ordinary_rates.sql. fob_to_cif is the ratio its AVEs are scaled by (None without a stored total)."""
        return self._rows("ordinary_rates.sql", partner=partner, year=year)

    def unit_values(self, partner, year):
        """[(product group, subheading, rate text, trade, unit, quantity of the 6-digit code in that unit, unit
        value at FOB, AVE at FOB, subheadings of the code, fob_to_cif, unit value at CIF, AVE at CIF)] of each
        subheading at a rate that is not ad valorem; see unit_values.sql. Quantity, unit values and AVEs are None
        where the rate or Comtrade's unit does not allow one; without a stored total FOB is CIF."""
        return self._rows("unit_values.sql", partner=partner, year=year)

    def census_line_rules(self):
        """Rows of unit_rates.RULE_FIELDS: what each statistical line of a subheading measured line by line owes
        (for the Spark job, which reads no schedule of its own)."""
        with self.lock:
            return self.connection.execute(
                "SELECT %s FROM census_line_rule ORDER BY sub8, suffix" % ", ".join(unit_rates.RULE_FIELDS)).fetchall()

    def unit_values_hts8(self, partner, year):
        """[(product group, subheading, rate text, trade, Census value of the lines counted, quantity in the rate's
        unit, unit value, AVE)] of each subheading at a rate that is not ad valorem, from its own Census 10-digit
        lines; see unit_values_hts8.sql. The last four are None where no line counts or the rate allows none."""
        return self._rows("unit_values_hts8.sql", partner=partner, year=year)

    def rate_lines(self):
        """[(code, general rate text)] of the line that prints each 8-digit subheading's rate; see rate_lines.sql."""
        return self._rows("rate_lines.sql")

    def subheadings(self):
        """[8-digit code] of every subheading in chapters 1 to 97."""
        return [row[0] for row in self._rows("subheadings.sql")]

    def wits_groups(self):
        """[(first chapter, last chapter, product group)] as in schema.sql."""
        return self._rows("wits_groups.sql")

    def counts(self):
        names = ("lines", "statistical_lines", "rate_lines", "special_rates")
        return dict(zip(names, self._rows("counts.sql")[0]))

    def citation(self):
        return "USITC HTS, %s, in effect from %s, retrieved %s" % (
            self.release["description"], self.release["start"], self.release["retrieved"])

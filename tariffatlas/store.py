"""Reads the stored datasets and answers questions with a source attached to every figure."""
import csv
import datetime
import json
from collections import defaultdict
from functools import cached_property, lru_cache

from . import binding, history, programs, quota_fill
from .tariff_book import TariffBook
from .countries import EU_MEMBERS, NOTES
from .bound_conversion import BoundConversion
from .line_bindings import LineBindings
from .measures import PartnerMeasures
from .paths import (AUTOMOTIVE_CORE_PARTS, AUTOMOTIVE_THRESHOLDS, DATA, FTA_ORIGIN_RULES, FTA_RULE_AMENDMENT_QUOTES,
                    FTA_RULE_AMENDMENTS, KORUS_SHORT_SUPPLY, KORUS_TEXTILE_PROVISIONS, SECTION_C_CONCORDANCE,
                    SECTION_C_SUPPLEMENT, STACKING_RULES, USMCA_CHAPTER_NOTES)
from .customs import rule_amendments
from .sources import adcvd, census, comtrade, deposit_rates, fedreg, fta_rules, notes, usmca, wits

US = "USA"
WORLD = "WLD"
RATE_FIELDS = ("ahs_simple", "ahs_weighted", "mfn_simple", "mfn_weighted")
SHARE_FIELDS = ("mfn_duty_free_share", "ahs_duty_free_share")
BOUND_FIELDS = ("bound_simple", "bound_lines_share", "mfn_simple")
ORDINARY_FIELDS = ("imports_usd", "ad_valorem_usd", "other_usd", "unmatched_usd", "simple_average", "weighted_average",
                   "ave_usd", "simple_average_with_ave", "weighted_average_with_ave", "ave_hts8_usd",
                   "simple_average_with_ave_hts8", "weighted_average_with_ave_hts8", "covered_share_with_ave",
                   "covered_share_with_ave_hts8", "fob_to_cif")
COVERED_FIELDS = ("imports_usd", "listed_usd", "conditional_usd", "covered_share", "covered_share_if_conditions_met")


def _csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _number(text):
    return float(text) if text not in ("", None) else None


# The columns of scenario_list_coverage on the heading a good falls to when it does not meet a list's condition
# (int_condition_pairs) and on a list's tariff-rate quota (int_list_quotas); blank where the list has neither.
COVERAGE_PAIRED_QUOTA = ("paired_usd", "unpaired_usd", "paired_points", "paired_points_lower", "quota_points",
                         "quota_fill", "quota_usd", "within_quota_usd")


class Table:
    """One WITS table: reporter's imports from a partner, by product group."""

    def __init__(self, reporter, partner, year, rows, url):
        self.reporter, self.partner, self.year, self.rows, self.url = reporter, partner, year, rows, url

    @property
    def total(self):
        return self.rows.get(wits.TOTAL_GROUP)

    def products(self):
        return [self.rows[g] for g in wits.PRODUCT_GROUPS if g in self.rows]

    @property
    def has_rates(self):
        return any(r[f] is not None for r in self.rows.values() for f in RATE_FIELDS)


def census_charges(path, years):
    """[(partner, year, hs6, customs_usd, cif_usd)] of data/census/charges_hts10.csv (Census's 10-digit lines) added
    up by 6-digit code, for `years` only (those of the trade by code); [] without the file."""
    if not path.exists():
        return []
    wanted, sums = {str(y) for y in years}, {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        at = {name: header.index(name) for name in ("partner", "year", "hts10", "customs_usd", "cif_usd")}
        for row in reader:
            if row[at["year"]] not in wanted:
                continue
            key = (row[at["partner"]], int(row[at["year"]]), row[at["hts10"]][:6])
            found = sums.setdefault(key, [0, 0])
            found[0] += int(row[at["customs_usd"]])
            found[1] += int(row[at["cif_usd"]])
    return [key + tuple(values) for key, values in sorted(sums.items())]


class Store:
    def __init__(self, data=DATA):
        self.data = data
        self.countries = {r["iso3"]: r for r in _csv(data / "countries.csv")}
        self.manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
        self.programs = programs.load(data / "programs.json")
        chapter = json.loads((data / "hts" / "chapter99.json").read_text(encoding="utf-8"))
        self.release = chapter["release"]
        as_of = datetime.date.fromisoformat(self.manifest["hts"]["retrieved"])
        self.headings = []
        for h in chapter["headings"]:
            program = programs.program_for(h["htsno"], self.programs)
            status = programs.heading_status(h["description"], program["status"], as_of)
            self.headings.append(dict(h, program=dict(program, status=status)))
        chapters = self.manifest["chapters"]
        self.book = TariffBook.load(data / "hts" / "chapters.jsonl",
                                    dict(chapters["release"], retrieved=chapters["retrieved"]))
        self.book.add_exemptions(notes.parse((data / "hts" / "notes_50_52.txt").read_text(encoding="utf-8"),
                                             {h["htsno"]: h["description"] for h in chapter["headings"]}))
        self.order_gaps = self._load_orders(data / "adcvd")
        annexes = data / "usmca" / "chapter4_annexes.txt"
        if annexes.exists():
            self.book.add_origin_rules(usmca.parse(annexes.read_text(encoding="utf-8")))
            if USMCA_CHAPTER_NOTES.exists():
                self.book.add_chapter_notes(_csv(USMCA_CHAPTER_NOTES))
        section_c = data / "usmca" / "annex_4b_section_c.txt"
        if section_c.exists():
            self.book.add_origin_items(usmca.parse_section_c(section_c.read_text(encoding="utf-8")))
            if SECTION_C_CONCORDANCE.exists():
                self.book.add_concordance(_csv(SECTION_C_CONCORDANCE))
            if SECTION_C_SUPPLEMENT.exists():
                self.book.add_origin_supplement(_csv(SECTION_C_SUPPLEMENT))
        # KORUS and CAFTA-DR: the rules are the dbt seed read from the stored annexes; the texts are quoted by the page,
        # the workbook and the brief.
        self.fta_texts = {}
        fta_texts = data / "fta_origin" / "texts.jsonl"
        if fta_texts.exists():
            for line in fta_texts.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                self.fta_texts[(record["agreement"], record["passage"])] = record
            if FTA_ORIGIN_RULES.exists():
                seed = _csv(FTA_ORIGIN_RULES)
                for agreement in fta_rules.AGREEMENTS:
                    self.book.add_origin_rules(fta_rules.rules_from_seed(seed, agreement), agreement)
        self.book.fta_texts = {key: record["text"] for key, record in self.fta_texts.items()}
        # KORUS short supply (Appendix 4-B-1's lists) and the provisions quoted for it and for sets (Article 4.2.8).
        self.book.korus_short_supply = _csv(KORUS_SHORT_SUPPLY) if KORUS_SHORT_SUPPLY.exists() else []
        self.book.korus_provisions = ({r["key"]: r for r in _csv(KORUS_TEXTILE_PROVISIONS)}
                                      if KORUS_TEXTILE_PROVISIONS.exists() else {})
        # The KORUS rule changes USTR's annex does not print yet, each applied from its date of entry
        # (customs/rule_amendments.py); only with the rules they change.
        self.book.rule_amendments = (rule_amendments.read(FTA_RULE_AMENDMENTS, FTA_RULE_AMENDMENT_QUOTES)
                                     if self.fta_texts else [])
        articles = data / "usmca" / "articles_4_11_4_12.txt"
        self.usmca_articles = articles.read_text(encoding="utf-8") if articles.exists() else ""
        chapter6 = data / "usmca" / "chapter6_article_6_1.txt"
        self.usmca_chapter6 = chapter6.read_text(encoding="utf-8") if chapter6.exists() else ""
        self.book.chapter6 = self.usmca_chapter6
        appendix = data / "usmca" / "appendix_automotive.txt"
        self.usmca_appendix = appendix.read_text(encoding="utf-8") if appendix.exists() else ""
        if self.usmca_appendix and AUTOMOTIVE_CORE_PARTS.exists() and AUTOMOTIVE_THRESHOLDS.exists():
            self.book.add_automotive(_csv(AUTOMOTIVE_CORE_PARTS), _csv(AUTOMOTIVE_THRESHOLDS))
        trade = data / "comtrade" / "us_imports_hs6.csv"
        rows = [dict(r, year=int(r["year"]), value_usd=float(r["value_usd"])) for r in _csv(trade)] if trade.exists() else []
        self.book.add_trade(rows)
        totals = data / "comtrade" / "totals.csv"
        totals = _csv(totals) if totals.exists() else []
        self.book.add_valuation_basis(totals)
        self.partner_fob = {r["partner"]: float(r["fob_usd"]) / float(r["cif_usd"]) for r in totals
                            if float(r["cif_usd"]) > 0 and float(r["fob_usd"]) > 0}
        self.book.add_census_charges(census_charges(data / "census" / "charges_hts10.csv",
                                                    {r["year"] for r in rows}))
        lines = data / "census" / "imports_hts10_units.csv"
        self.book.add_census_lines(_csv(lines) if lines.exists() else [])
        self.covered = defaultdict(dict)
        shares = data / "comtrade" / "covered_shares.csv"
        for row in _csv(shares) if shares.exists() else []:
            self.covered[row["partner"], row["heading"]][row["product_group"]] = {
                "year": int(row["year"]), **{f: float(row[f]) for f in COVERED_FIELDS},
                "basis": row.get("basis") or "even split", "lines_usd": float(row.get("lines_usd") or 0)}
        self.list_coverage, self.list_coverage_date = self._load_list_coverage(data)
        self.list_overlaps = self._load_list_overlaps(data)
        self.list_triples = self._load_list_triples(data)
        self.list_set_parts = self._load_list_sets(data)
        self.usmca_claims, self.usmca_claims_date = self._load_usmca_claims(data)
        self.usmca_windows = self._load_usmca_windows(data)
        self.vehicles_wood_shares, self.vehicles_wood_date = self._load_vehicles_wood(data)
        self.quota_months = self._load_quota_months(data)
        self.partner_measures = PartnerMeasures(data, self.manifest)
        self.line_bindings = LineBindings(data, self.manifest, BoundConversion(data, self.book.wits_groups()))
        self.ordinary = defaultdict(dict)
        rates = data / "comtrade" / "ordinary_rates.csv"
        for row in _csv(rates) if rates.exists() else []:
            self.ordinary[row["partner"]][row["product_group"]] = {
                "year": int(row["year"]), "ad_valorem_lines": int(row["ad_valorem_lines"]),
                "other_lines": int(row["other_lines"]),
                "ave_lines": int(row["ave_lines"]) if row.get("ave_lines") else 0,
                "ave_hts8_lines": int(row["ave_hts8_lines"]) if row.get("ave_hts8_lines") else 0,
                "scenario_basis": row.get("scenario_basis") or "",
                **{f: _number(row.get(f)) for f in ORDINARY_FIELDS}}
        self.non_ad_valorem = defaultdict(list)
        other = data / "comtrade" / "non_ad_valorem.csv"
        values = data / "comtrade" / "unit_values.csv"
        found = {(r["partner"], r["subheading"]): r for r in _csv(values)} if values.exists() else {}
        by_subheading = data / "comtrade" / "unit_values_hts8.csv"
        found8 = {(r["partner"], r["subheading"]): r for r in _csv(by_subheading)} if by_subheading.exists() else {}
        for row in _csv(other) if other.exists() else []:
            value = found.get((row["partner"], row["subheading"]), {})
            value8 = found8.get((row["partner"], row["subheading"]), {})
            self.non_ad_valorem[row["partner"]].append(dict(
                row, year=int(row["year"]), trade_usd=float(row["trade_usd"]), ave=_number(value.get("ave")),
                unit_value_usd=_number(value.get("unit_value_usd")), unit=value.get("unit") or "",
                ave_cif=_number(value.get("ave_cif")), unit_value_cif_usd=_number(value.get("unit_value_cif_usd")),
                spread=value.get("spread") == "yes", reason=value.get("reason", "no unit value computed yet"),
                fob_to_cif=_number(value.get("fob_to_cif")), freight_basis=value.get("freight_basis") or "",
                ave_hts8=_number(value8.get("ave")), unit_value_hts8_usd=_number(value8.get("unit_value_usd")),
                unit_hts8=value8.get("unit") or "", census_units=value8.get("census_units") or "",
                reason_hts8=value8.get("reason", "no unit value by subheading computed yet")))
        self.economy = {r["iso3"]: r for r in _csv(data / "worldbank" / "economy.csv")}
        self.gaps = {(g["reporter"], g["partner"]): g["reason"] for g in _csv(data / "wits" / "gaps.csv")}
        self.tables = self._tables(_csv(data / "wits" / "tariffs.csv"))
        self.bound = defaultdict(dict)
        bound = data / "wits" / "bound.csv"
        for row in _csv(bound) if bound.exists() else []:
            clean = dict(row, year=int(row["year"]), **{f: _number(row[f]) for f in BOUND_FIELDS})
            self.bound[row["reporter"]][row["product_group"]] = binding.judge(clean)
        self.us_imports = defaultdict(dict)
        for row in _csv(data / "imf" / "us_imports.csv"):
            self.us_imports[row["partner"]][int(row["year"])] = float(row["imports_usd"])
        lines = (data / "federal_register" / "documents.jsonl").read_text(encoding="utf-8").splitlines()
        self.documents = {d["document_number"]: d for d in map(json.loads, lines)}
        # Each document's body and annexes as character ranges of its text (data/federal_register/document_parts.jsonl,
        # written with the documents; worked out from the text where a copy of the data has no such file).
        parts_file = data / "federal_register" / "document_parts.jsonl"
        self.document_parts = defaultdict(list)
        if parts_file.exists():
            for part in map(json.loads, parts_file.read_text(encoding="utf-8").splitlines()):
                self.document_parts[part["document_number"]].append(part)
        for number, document in self.documents.items():
            if number not in self.document_parts:
                self.document_parts[number] = fedreg.document_parts(document)

    @staticmethod
    def _load_list_coverage(data):
        """({partner: {heading: {product group: row}}}, as_of) of the newest date in
        data/history/scenario_list_coverage.csv, the dbt mart kept by scripts/warehouse.py; ({}, None) without it."""
        path = data / "history" / "scenario_list_coverage.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}, None
        newest = max(r["as_of"] for r in rows)
        out = defaultdict(lambda: defaultdict(dict))
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"]][r["heading"]][r["product_group"]] = dict(
                    r, points=_number(r["points"]), list_points=_number(r.get("list_points") or r["points"]),
                    rate_heading=r.get("rate_heading") or r["heading"],
                    list_rate_kind=r.get("list_rate_kind") or r["rate_kind"],
                    year=int(r["year"]), imports_usd=float(r["imports_usd"]),
                    covered_usd=float(r["covered_usd"]), covered_share=float(r["covered_share"]),
                    codes_named=int(r["codes_named"]),
                    paired_headings=r.get("paired_headings") or "", quota_heading=r.get("quota_heading") or "",
                    **{f: _number(r.get(f)) for f in COVERAGE_PAIRED_QUOTA})
        return out, newest

    @staticmethod
    def _load_usmca_claims(data):
        """({partner: {scope: {product group: row}}}, as_of) of the newest date in
        data/history/usmca_claimed_share.csv, the dbt mart of the dollars entered free under USMCA; ({}, None)
        without it."""
        path = data / "history" / "usmca_claimed_share.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}, None
        newest = max(r["as_of"] for r in rows)
        money = ("imports_usd", "claimed_usd", "claimed_dutiable_usd", "program_free_usd", "dutiable_usd",
                 "claimed_share", "program_free_share")
        out = defaultdict(lambda: defaultdict(dict))
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"]][r["scope"]][r["product_group"]] = dict(
                    r, codes_claimed=int(r["codes_claimed"]), codes=int(r["codes"]), **{f: float(r[f]) for f in money})
        return out, newest

    @staticmethod
    def _load_vehicles_wood(data):
        """({partner: {product group: row}}, as_of) of the newest date in data/history/vehicles_wood_off_lists.csv,
        the dbt mart of each partner's trade per group off the passenger-vehicle and wood-product lists; ({}, None)
        without it."""
        path = data / "history" / "vehicles_wood_off_lists.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}, None
        newest = max(r["as_of"] for r in rows)
        money = ("imports_usd", "split_usd", "unsplit_usd", "vehicles_usd", "wood_usd", "off_lists_usd",
                 "off_lists_share", "census_usd", "census_vehicles_usd", "census_wood_usd", "census_off_lists_usd")
        out = defaultdict(dict)
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"]][r["product_group"]] = dict(
                    r, year=int(r["year"]), census_year=int(r["census_year"]) if r["census_year"] else None, codes_on_lists=int(r["codes_on_lists"]),
                    **{f: float(r[f]) for f in money})
        return out, newest

    @staticmethod
    def _load_quota_months(data):
        """{partner: {quota heading: [month rows of `quota_fill.fill`, with basis, source_year and actual_through]}}
        from data/powerbi/tableau_quota_fill.csv, the dbt model of the quota filled month by month for 2026 (each
        month 2026's own count where Census has published it, else 2025's standing in); {} without it."""
        path = data / "powerbi" / "tableau_quota_fill.csv"
        out = defaultdict(lambda: defaultdict(list))
        for r in _csv(path) if path.exists() else []:
            out[r["partner_iso3"]][r["quota_heading"]].append({
                "month": int(r["month"][5:7]), "quarter": int(r["quarter"]), "year": int(r["year"]),
                "basis": r["basis"], "source_year": int(r["source_year"]),
                "actual_through": datetime.date.fromisoformat(r["actual_through"]),
                "vehicles": int(r["vehicles"]), "value_usd": float(r["census_usd"]), "room": int(r["room"]),
                "quarter_within": int(r["quarter_within"]), "within": int(r["within_vehicles"]),
                "beyond": int(r["beyond_vehicles"]), "within_usd": float(r["within_usd"]),
                "beyond_usd": float(r["beyond_usd"]), "annual_limit": int(r["annual_limit"])})
        return out

    def quota_year(self, iso3, heading):
        """The quota's year filled month by month for one partner and quota heading: {year, months (sorted),
        quarters (quota_fill.quarters), actual_through, actual_months, actual_vehicles, vehicles, within, beyond,
        annual_limit, year_used (cars within over the year's limit, in percent), within_share (dollars within over
        all, in percent)}; None where the model has no row."""
        months = sorted(self.quota_months.get(iso3, {}).get(heading, []), key=lambda r: r["month"])
        if not months:
            return None
        total = quota_fill.totals(months)
        limit = months[0]["annual_limit"]
        actual = [r for r in months if r["basis"] == quota_fill.ACTUAL]
        return {"year": months[0]["year"], "months": months, "quarters": quota_fill.quarters(months),
                "actual_through": months[0]["actual_through"], "actual_months": len(actual),
                "actual_vehicles": sum(r["vehicles"] for r in actual),
                "stand_in_year": next((r["source_year"] for r in months if r["basis"] != quota_fill.ACTUAL), None),
                "vehicles": total["vehicles"], "within": total["within"], "beyond": total["beyond"],
                "annual_limit": limit, "year_used": total["within"] / limit * 100,
                "within_share": total["within_usd"] / total["value_usd"] * 100 if total["value_usd"] else None}

    def vehicles_wood(self, iso3):
        """{product group: row} of the mart vehicles_wood_off_lists for one partner: its trade by code in the group
        (imports_usd, Comtrade's year), the dollars on the passenger-vehicle list (vehicles_usd) and on the
        wood-product lists (wood_usd), each 6-digit code split by Census's 10-digit lines, and the dollars and
        share off both (off_lists_usd, off_lists_share). {} for a partner the mart has no row for."""
        return self.vehicles_wood_shares.get(iso3, {})

    def vehicles_wood_citation(self):
        """The source of the shares off the passenger-vehicle and wood-product lists."""
        entry = self.manifest.get("census_hts10", {})
        return {"source": "US Census Bureau, US imports for consumption by country and 10-digit HTS number, "
                          "chapters 44, 87 and 94 (December 2025 U.S. Imports of Merchandise file, year to date), "
                          "matched to the lists of US notes 33(b) and 37(b), (d) and (f) and applied to trade by "
                          "6-digit code by the dbt mart vehicles_wood_off_lists",
                "url": entry.get("url", census.PAGE), "period": entry.get("months", ""),
                "retrieved": entry.get("retrieved", ""), "as_of": self.vehicles_wood_date or "",
                "file": "data/history/vehicles_wood_off_lists.csv"}

    @staticmethod
    def _load_usmca_windows(data):
        """{partner: {window: {scope: {product group: row}}}} of the newest date in
        data/history/usmca_claimed_share_recent.csv, the dbt mart of the USMCA claimed share by window of months
        ('all months', 'latest 12 months', 'weighted'); {} without it."""
        path = data / "history" / "usmca_claimed_share_recent.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}
        newest = max(r["as_of"] for r in rows)
        money = ("imports_usd", "claimed_usd", "claimed_dutiable_usd", "program_free_usd", "dutiable_usd",
                 "claimed_share", "program_free_share")
        shares = ("min_month_share", "max_month_share", "latest_month_share")
        out = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"]][r["window_name"]][r["scope"]][r["product_group"]] = dict(
                    r, months_taken=int(r["months_taken"]), **{f: float(r[f]) for f in money},
                    **{f: float(r[f]) if r[f] else None for f in shares})
        return out

    @staticmethod
    def _load_list_overlaps(data):
        """{(partner, heading A, heading B): {product group: row}} of the newest date in
        data/history/list_pair_overlap.csv, the dbt mart of two lists at once; {} without it."""
        path = data / "history" / "list_pair_overlap.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}
        newest = max(r["as_of"] for r in rows)
        out = defaultdict(dict)
        money = ("imports_usd", "list_a_usd", "list_b_usd", "a_only_usd", "b_only_usd", "both_usd", "union_usd",
                 "a_only_share", "b_only_share", "both_share", "points_a", "points_b")
        later = ("stated_only_paired_usd", "both_paired_usd", "quota_only_within_usd", "both_within_usd")
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"], r["heading_a"], r["heading_b"]][r["product_group"]] = dict(
                    r, year=int(r["year"]), codes_on_both=int(r["codes_on_both"]),
                    on_both_points=_number(r["on_both_points"]), **{f: float(r[f]) for f in money},
                    **{f: float(r.get(f) or 0.0) for f in later})
        return out

    def list_overlap(self, iso3, first, second):
        """Two lists at once for one partner, from the dbt mart list_pair_overlap, with the mart's A and B turned
        into the order the lists were chosen in: {first, second, as_of, on_both ('both add', 'first only',
        'second only', 'one of the two', 'cap, then add' (the mart's A is a cap counting the column 1 rate, its
        B added after it) or 'not settled'), on_both_basis, on_both_document (the Federal Register
        document of a proclamation's rule, the seed stacking_rules; '' when the headings' text settles it), groups: {product group: {imports_usd, first_only_usd,
        second_only_usd, both_usd, first_only_share, second_only_share, both_share, codes_on_both}}}. None when
        the mart has no row for the pair (one list does not reach the partner, or neither names its trade)."""
        a, b = sorted((first, second))
        groups = self.list_overlaps.get((iso3, a, b))
        if not groups:
            return None
        swap = first != a
        side = {"a": "second" if swap else "first", "b": "first" if swap else "second"}
        row = next(iter(groups.values()))
        rule = {"both add": "both add", "not settled": "not settled", "one of the two": "one of the two",
                "cap, then add": "cap, then add",
                "A only": side["a"] + " only", "B only": side["b"] + " only"}[row["on_both"]]
        stated = row.get("stated_heading") or ""
        stated_side = "" if not stated else ("first" if stated == first else "second")
        # A quota reaches only the groups its subheadings are in (the UK's cars: transport equipment).
        quota_row = next((r for r in groups.values() if r.get("quota_list")), {})
        quota_list = quota_row.get("quota_list") or ""
        quota_side = "" if not quota_list else ("first" if quota_list == first else "second")

        def paired(r):
            """{part: (dollars, points, points at the lower heading)} of the stated side's paired heading."""
            if not stated_side:
                return {}
            return {stated_side + "_only": (r["stated_only_paired_usd"], _number(r["stated_only_paired_points"]),
                                            _number(r["stated_only_paired_points_lower"])),
                    "both": (r["both_paired_usd"], _number(r["both_paired_points"]),
                             _number(r["both_paired_points_lower"]))}

        def quota(r):
            """{part: dollars within the quota} of the quota list's side."""
            if not quota_side:
                return {}
            return {quota_side + "_only": r["quota_only_within_usd"], "both": r["both_within_usd"]}

        return {"first": first, "second": second, "as_of": row["as_of"], "on_both": rule,
                "on_both_basis": row["on_both_basis"], "on_both_document": row.get("on_both_document") or "",
                "year": row["year"], "stated_heading": stated, "stated_side": stated_side,
                "paired_headings": row.get("paired_headings") or "",
                "paired_on_both": row.get("paired_on_both") or "",
                "quota_heading": quota_row.get("quota_heading") or "", "quota_list": quota_list,
                "quota_side": quota_side, "quota_points": _number(quota_row.get("quota_points")),
                "groups": {group: {"imports_usd": r["imports_usd"], "both_usd": r["both_usd"],
                                   "both_share": r["both_share"], "codes_on_both": r["codes_on_both"],
                                   side["a"] + "_only_usd": r["a_only_usd"], side["b"] + "_only_usd": r["b_only_usd"],
                                   side["a"] + "_only_share": r["a_only_share"],
                                   side["b"] + "_only_share": r["b_only_share"],
                                   "paired": paired(r), "quota": quota(r)}
                           for group, r in groups.items()}}

    @staticmethod
    def _load_list_triples(data):
        """{(partner, heading A, heading B, heading C): {product group: row}} of the newest date in
        data/history/list_triple_overlap.csv, the dbt mart of three lists at once; {} without it."""
        path = data / "history" / "list_triple_overlap.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}
        newest = max(r["as_of"] for r in rows)
        out = defaultdict(dict)
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"], r["heading_a"], r["heading_b"], r["heading_c"]][r["product_group"]] = r
        return out

    def list_triple(self, iso3, first, second, third):
        """Three lists at once for one partner, from the dbt mart list_triple_overlap, in the order the lists were
        chosen in (triple_view). None when the mart has no row for the set: one list does not reach the partner,
        a pair of them is not one the pair mart takes, or the three name no good in common."""
        groups = self.list_triples.get((iso3, *sorted((first, second, third))))
        return triple_view(groups, (first, second, third)) if groups else None

    def triple_thirds(self, iso3, first, second):
        """The list headings that make a set of three in the mart list_triple_overlap with first and second for
        this partner, sorted: the third lists the country page offers."""
        pair = {first, second}
        return sorted({h for key in self.list_triples if key[0] == iso3 and pair < set(key[1:])
                       for h in key[1:]} - pair)

    @staticmethod
    def _load_list_sets(data):
        """{(partner, list_set): {product group: {mask: row}}} of the newest date in data/history/list_set_overlap.csv,
        the dbt mart of any number of lists at once; {} without it."""
        path = data / "history" / "list_set_overlap.csv"
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}
        newest = max(r["as_of"] for r in rows)
        out = defaultdict(lambda: defaultdict(dict))
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"], r["list_set"]][r["product_group"]][int(r["mask"])] = r
        return {key: dict(groups) for key, groups in out.items()}

    def list_set(self, iso3, chosen):
        """Any number of lists at once for one partner, from the dbt mart list_set_overlap, in the order the lists were
        chosen in (set_view). None when the mart has no row for the set: a list does not reach the partner, a pair of
        them is not one the pair mart takes, or the lists name no good in common."""
        groups = self.list_set_parts.get((iso3, " ".join(sorted(chosen))))
        return set_view(groups, tuple(chosen)) if groups else None

    def set_nexts(self, iso3, chosen):
        """The list headings that make a set of the mart list_set_overlap with all of chosen for this partner, sorted:
        the next list the country page offers."""
        chosen = set(chosen)
        return sorted({h for partner, name in self.list_set_parts if partner == iso3
                       for h in name.split() if len(name.split()) == len(chosen) + 1 and chosen < set(name.split())}
                      - chosen)

    def _load_orders(self, folder):
        """Load the AD/CVD orders and the deposit rates under them into the tariff book; return the open cases
        the lookup cannot find."""
        self.deposit_gaps = []
        if not (folder / "cases.json").exists():
            return []
        documents = [json.loads(line) for line in (folder / "notices.jsonl").read_text(encoding="utf-8").splitlines()]
        orders, gaps = adcvd.parse((folder / "cases.json").read_text(encoding="utf-8"), documents,
                                   {r["name"]: r["iso3"] for r in self.countries.values()})
        self.book.add_orders(orders)
        stored = folder / "rate_notices.jsonl"
        if stored.exists():
            notices = [json.loads(line) for line in stored.read_text(encoding="utf-8").splitlines() if line]
            countries = {o["case_number"]: o["country"] for o in orders}
            found, rates, self.deposit_gaps = deposit_rates.parse(notices, countries)
            self.book.add_deposit_rates(found, rates, deposit_rates.appendix_companies(notices, found))
        return gaps

    def orders_for(self, code, iso3):
        """[Order] on goods of this origin whose scope names an HTS number matching the code."""
        return self.book.orders_for(code, iso3) if code else []

    def orders_of_type(self, code):
        """[Order] from any country whose scope names an HTS number matching the code: the goods are "of a type of
        merchandise subject to" those orders, as a proclamation's drawback condition reads it."""
        return self.book.orders_for(code, None) if code else []

    def order_gaps_for(self, iso3):
        """Open cases on this origin whose scope could not be read, so the lookup cannot find them."""
        return [g for g in self.order_gaps if g["iso3"] == iso3]

    def deposits_citation(self):
        entry = self.manifest.get("deposit_rates")
        if not entry:
            return None
        return {"source": "Final results of reviews and order notices in the Federal Register", "url": adcvd.SEARCH_PAGE,
                "retrieved": entry["retrieved"], "cases": entry["cases"], "gaps": entry["gaps"]}

    def origin_rules_citation(self, agreement="USMCA", textile=False):
        """Where an agreement's product-specific rules were read, with the counts of rules and ways stored; None when
        they are not stored. textile: the good is of chapters 50 to 63, whose KORUS rules are printed in Annex 4-A."""
        if agreement != "USMCA":
            entry = self.manifest.get("fta_origin")
            annex = fta_rules.ANNEXES.get(agreement)
            if textile and agreement == fta_rules.TEXTILE_ANNEX.agreement:
                annex = fta_rules.TEXTILE_ANNEX
            if not entry or annex is None:
                return None
            return {"source": "%s %s, USTR" % (agreement, annex.name), "url": annex.url,
                    "retrieved": entry["retrieved"], **self.book.origin_counts(agreement)}
        entry = self.manifest.get("usmca")
        if not entry:
            return None
        return {"source": entry["source"], "url": entry["url"], "retrieved": entry["retrieved"],
                **self.book.origin_counts(), **self.book.origin_item_counts()}

    def appendix_citation(self):
        """Where the Appendix to Annex 4-B was read from, or None."""
        entry = self.manifest.get("usmca_appendix")
        if not entry:
            return None
        return {"source": entry["source"], "url": entry["url"], "retrieved": entry["retrieved"]}

    def orders_citation(self):
        entry = self.manifest.get("adcvd")
        if not entry:
            return None
        return {"source": "ITA AD/CVD case list and the Federal Register notice of each order", "url": adcvd.SEARCH_PAGE,
                "retrieved": entry["retrieved"], "orders": entry["records"], "gaps": entry["gaps"]}

    def _tables(self, rows):
        grouped = defaultdict(dict)
        for row in rows:
            clean = {"group": row["group"], "import_kusd": _number(row["import_kusd"])}
            clean.update((f, _number(row[f])) for f in RATE_FIELDS)
            clean.update((f, _number(row.get(f))) for f in SHARE_FIELDS)
            grouped[row["reporter"], row["partner"], int(row["year"])][row["group"]] = clean
        return {(rep, part): Table(rep, part, year, groups, self._wits_url(rep, part, year))
                for (rep, part, year), groups in grouped.items()}

    def _wits_url(self, reporter, partner, year):
        def code(iso):
            return WORLD if iso == WORLD else self.countries[iso]["wits_code"]
        return wits.profile_url(code(reporter), year, code(partner))

    # -- places -------------------------------------------------------------
    @cached_property
    def history(self):
        """The dated history of the schedule in data/history/, read on first use."""
        return history.History.load(self.data / "history")

    def name(self, iso3):
        return "World" if iso3 == WORLD else self.countries[iso3]["name"]

    def find_country(self, iso3):
        return self.countries.get((iso3 or "").upper())

    # -- WITS ---------------------------------------------------------------
    def table(self, reporter, partner):
        return self.tables.get((reporter, partner))

    def gap(self, reporter, partner):
        """Why a table or its rates are missing, or None when they are there."""
        table = self.table(reporter, partner)
        if table is not None and table.has_rates:
            return None
        if (reporter, partner) in self.gaps:
            return self.gaps[reporter, partner]
        for iso in (reporter, partner):
            if iso != WORLD and not self.countries.get(iso, {}).get("wits_code"):
                return "WITS has no entry for %s" % self.name(iso)
        return "not in the stored data"

    def citation(self, table):
        return {"source": "World Bank WITS, %s imports from %s" % (self.name(table.reporter),
                                                                   self.name(table.partner)),
                "url": table.url, "period": str(table.year),
                "retrieved": self.manifest["wits"]["retrieved"]}

    def bindings(self, iso3):
        """[judged row] of data/wits/bound.csv for this reporter, in the order of binding.GROUPS, each with its
        binding, overhang and the reason when there is none (tariffatlas/binding.py); [] when it has no row."""
        rows = self.bound.get(iso3, {})
        return [dict(rows[g], why=binding.why_not(rows[g])) for g in binding.GROUPS if g in rows]

    def bound_by_line(self, iso3):
        """[row of the mart bound_rates_by_group] of this place, 'All Products' first and then the 16 WITS groups in
        their order (tariffatlas/line_bindings.py); [] when its WTO Schedule has not been read line by line."""
        return self.line_bindings.rows(iso3, wits.PRODUCT_GROUPS)

    def bound_citation(self):
        entry = self.manifest.get("wits_bound", {})
        return {"source": "World Bank WDI computed with WITS from the WTO IDB and CTS: bound rate (simple mean), "
                          "binding coverage and MFN simple mean", "url": wits.BOUND_PAGE,
                "period": "latest year with a bound average", "retrieved": entry.get("retrieved", "")}

    def covered_shares(self, iso3, heading):
        """{product group: {year, imports_usd, listed_usd, conditional_usd, covered_share,
        covered_share_if_conditions_met, basis, lines_usd}} of US imports from this partner under this heading, as the
        Spark jobs tariffatlas/spark/covered_shares.py and covered_shares_hts10.py wrote them to
        data/comtrade/covered_shares.csv (basis '10-digit lines' where lines_usd of the group's dollars were measured
        by Census's 10-digit lines, 'even split' otherwise); {} when it has no row."""
        return self.covered.get((iso3, heading), {})

    def covered_partners(self):
        """The partners data/comtrade/covered_shares.csv has rows for."""
        return sorted({partner for partner, _ in self.covered})

    def covered_citation(self, iso3, year):
        return {"source": "UN Comtrade, US imports from %s by 6-digit HS code, matched to the lists of US notes 50 "
                          "and 52 by tariffatlas/spark/covered_shares.py" % self.name(iso3),
                "url": comtrade.PAGE, "period": str(year),
                "retrieved": self.manifest.get("comtrade", {}).get("retrieved", "")}

    def list_parts(self, iso3):
        """[{heading, what, note, subdivision, points, rate_kind, rate_heading, rate_text, list_points,
        list_rate_kind, program_name, status, url, quote, condition, statement, groups}] of the
        product-list headings in force whose list reaches this partner, from the dbt mart scenario_list_coverage:
        groups is {product group: {imports_usd, covered_usd, covered_share, codes_named, year}}. A heading appears
        only when some of the partner's trade is on its list. statement: for a list whose note gives a condition no
        code can show (certified truck parts), the note's sentence a user must state before a scenario takes it.

        points and rate_kind are the rate this partner pays on the list: where a heading sets the list's duty for it
        (rate_heading, such as 9903.94.43 for Japan's car parts, "15%" in all), that heading's; else the list
        heading's own, which list_points and list_rate_kind always give. rate_text is rate_heading's own words."""
        lists = self.stored_lists
        out = []
        for heading, groups in sorted(self.list_coverage.get(iso3, {}).items()):
            first = next(iter(groups.values()))
            if first["status"] != "in force" or not any(g["covered_usd"] > 0 for g in groups.values()):
                continue
            rate_heading = first["rate_heading"]
            out.append({"heading": heading, "what": first["what"], "note": first["note"],
                        "subdivision": first["subdivision"], "points": first["points"],
                        "rate_kind": first["rate_kind"], "rate_heading": rate_heading,
                        "rate_text": self.heading_text(rate_heading),
                        "rate_url": "https://hts.usitc.gov/search?query=" + rate_heading,
                        "list_points": first["list_points"], "list_rate_kind": first["list_rate_kind"],
                        "program_id": first["program_id"],
                        "program_name": first["program_name"], "status": first["status"],
                        "url": "https://hts.usitc.gov/search?query=" + heading,
                        "quote": lists.get(heading, {}).get("quote", ""),
                        "condition": lists.get(heading, {}).get("condition", ""),
                        "statement": lists.get(heading, {}).get("statement", ""), "groups": groups,
                        "year": first["year"], "as_of": self.list_coverage_date})
        return out

    def list_part(self, iso3, heading):
        """One of list_parts(iso3) by its heading, or None."""
        return next((p for p in self.list_parts(iso3) if p["heading"] == heading), None)

    @cached_property
    def stored_lists(self):
        """{heading: row of data/hts/lists.csv}: the note, subdivision and introducing sentence of each list, the
        note's sentence that narrows it (condition) and the headings its goods are not subject to."""
        path = self.data / "hts" / "lists.csv"
        return {r["heading"]: r for r in _csv(path)} if path.exists() else {}

    @cached_property
    def stacking_rules(self):
        """[row of warehouse/seeds/stacking_rules.csv]: what a good on two lists pays where a proclamation sets it,
        each row with its Federal Register document, clause and quoted sentence (the dbt seed list_pair_overlap
        reads; a dbt test finds every quote in its stored document). [] without the file."""
        return _csv(STACKING_RULES) if STACKING_RULES.exists() else []

    def caps(self):
        """{cap heading: [rule rows 'cap, then add']}: headings whose rate is a cap that counts the column 1 rate and
        comes before the additions of the other headings the rules name (9903.08.24 against the car parts list)."""
        out = defaultdict(list)
        for rule in self.stacking_rules:
            if rule["on_both"] == "cap, then add":
                out[rule["heading_a"]].append(rule)
        return dict(out)

    @cached_property
    def list_entries(self):
        """{heading: [hts_prefix]}: the codes of each product list as data/hts/list_codes.csv stores them."""
        path = self.data / "hts" / "list_codes.csv"
        out = defaultdict(list)
        for r in (_csv(path) if path.exists() else []):
            out[r["heading"]].append(r["hts_prefix"])
        return dict(out)

    def list_citation(self):
        entry = self.manifest.get("lists", {})
        return {"source": "Code lists of US notes 16, 20, 31, 33 and 37 to 40 to chapter 99 (%s), matched to US imports by 6-digit "
                          "HS code (UN Comtrade) by the dbt mart scenario_list_coverage"
                          % entry.get("release", {}).get("description", "HTS"),
                "url": entry.get("url", ""), "period": self.list_coverage_date or "",
                "retrieved": "lists %s, Comtrade %s" % (entry.get("retrieved", ""),
                                                        self.manifest.get("comtrade", {}).get("retrieved", ""))}

    def usmca_claimed(self, iso3, scope="all"):
        """{product group: {imports_usd, claimed_usd, claimed_share, claimed_dutiable_usd, program_free_usd,
        program_free_share, dutiable_usd, codes_claimed, codes, months}} of US imports from Canada or Mexico entered
        free under USMCA, from the dbt mart usmca_claimed_share. scope 'all' is each group's whole trade; a list
        heading, the trade off that list. {} for another partner, or a scope the mart has no row for."""
        return self.usmca_claims.get(iso3, {}).get(scope, {})

    def usmca_recent(self, iso3, scope, window):
        """{product group: row} of the mart usmca_claimed_share_recent for one partner, scope and window of months
        ('all months', 'latest 12 months', 'weighted'); each row has the columns of usmca_claimed (the dollars are
        weighted sums in 'weighted') and months, weighting, months_taken, min_month_share, max_month_share and
        latest_month_share. scope is 'all', 'note52', a list heading or two headings joined by '+' (the lower
        first): the trade off both. {} for another partner, scope or window."""
        return self.usmca_windows.get(iso3, {}).get(window, {}).get(scope, {})

    def usmca_citation(self, window=None, iso3=None):
        """The source of the claimed shares (the pooled mart usmca_claimed_share); with a window of
        usmca_claimed_share_recent and a partner, that window's months, weighting and file."""
        entry = self.manifest.get("census", {})
        out = {"source": "US Census Bureau, US imports for consumption by HTS code, special program claimed and rate "
                          "provision (monthly U.S. Imports of Merchandise files), added up by WITS product group by "
                          "the dbt mart usmca_claimed_share",
                "url": entry.get("url", census.PAGE), "period": entry.get("months", ""),
                "codes_url": census.CODES_PAGE, "programs_url": census.PROGRAMS_PAGE,
                "as_of": self.usmca_claims_date or "", "retrieved": entry.get("retrieved", ""),
                "note": census.USMCA_NOTE, "file": "data/history/usmca_claimed_share.csv",
                "window": None, "weighting": None, "all_months": entry.get("months", "")}
        if window is None:
            return out
        row = next((r for scopes in self.usmca_windows.get(iso3, {}).get(window, {}).values()
                    for r in scopes.values()), None) if iso3 else None
        if row is None:
            return out
        return dict(out, source=out["source"].replace("usmca_claimed_share", "usmca_claimed_share_recent"),
                    period=row["months"], as_of=row["as_of"], file="data/history/usmca_claimed_share_recent.csv",
                    window=window, weighting=row["weighting"])

    def ordinary_rates(self, iso3):
        """{product group: {year, imports_usd, ad_valorem_usd, other_usd, unmatched_usd, ad_valorem_lines,
        other_lines, simple_average, weighted_average, ave_usd, ave_lines, simple_average_with_ave,
        weighted_average_with_ave, ave_hts8_usd, ave_hts8_lines, simple_average_with_ave_hts8,
        weighted_average_with_ave_hts8, covered_share_with_ave, covered_share_with_ave_hts8, scenario_basis,
        fob_to_cif}} of the
        ordinary US rate (percent) on US imports from this partner, from its
        trade by code, as tariffatlas/spark/ordinary_rates.py, unit_values.py (AVEs from each 6-digit code's unit
        value) and unit_values_hts8.py (AVEs from each 8-digit subheading's unit value) wrote them to
        data/comtrade/ordinary_rates.csv; {} when it has no row. fob_to_cif is the group's codes at FOB over the same
        at CIF, each code scaled by its own ratio from Census's charges (None: the AVEs stay at CIF). The first two averages are None in a group with no
        ad valorem subheading; those with AVE, in a group with neither an ad valorem subheading nor an AVE."""
        return self.ordinary.get(iso3, {})

    def non_ad_valorem_lines(self, iso3):
        """[{product_group, subheading, rate, trade_usd, ave, unit_value_usd, ave_cif, unit_value_cif_usd, unit,
        spread, reason, ave_hts8,
        unit_value_hts8_usd, unit_hts8, census_units, reason_hts8, ...}] of the subheadings this partner sells whose
        ordinary rate is specific, compound or other text, largest trade first within each group
        (data/comtrade/non_ad_valorem.csv), with the ad valorem equivalent from the 6-digit code's unit value or the
        reason there is none (data/comtrade/unit_values.csv), and the same from the 8-digit subheading's own unit
        value in Census's 10-digit quantities (data/comtrade/unit_values_hts8.csv)."""
        return self.non_ad_valorem.get(iso3, [])

    def ordinary_citation(self, iso3, year):
        return {"source": "Ordinary (column 1 general) rate of each 8-digit subheading in USITC HTS chapters 1 to 97, "
                          "weighted by US imports from %s by 6-digit HS code (UN Comtrade) split evenly over its "
                          "subheadings, by tariffatlas/spark/ordinary_rates.py; rates per unit as ad valorem "
                          "equivalents from Comtrade's net weight or quantity of the 6-digit code, its unit value "
                          "scaled from CIF to FOB by the partner's ratio of Comtrade's totals, by "
                          "tariffatlas/spark/unit_values.py, and from US Census imports of 2025 by 10-digit number "
                          "added up to each 8-digit subheading by tariffatlas/spark/unit_values_hts8.py"
                          % self.name(iso3),
                "url": comtrade.PAGE, "period": str(year),
                "retrieved": "HTS %s, Comtrade %s" % (self.manifest["chapters"]["retrieved"],
                                                      self.manifest.get("comtrade", {}).get("retrieved", ""))}

    # -- HTS chapter 99 -----------------------------------------------------
    def applies_to(self, heading, iso3):
        named = heading["countries"]
        return iso3 in named or ("EU" in named and iso3 in EU_MEMBERS)

    def headings_for(self, iso3, include_ended=False):
        """Headings that name this country and set an extra rate."""
        return [h for h in self.headings
                if h["kind"] in ("additive", "total", "partial") and self.applies_to(h, iso3)
                and (include_ended or h["program"]["status"] in ("in force", "not reviewed"))]

    def country_wide(self, iso3):
        """Live headings that cover a country's goods in general (exemptions aside)."""
        return [h for h in self.headings_for(iso3)
                if h["program"]["scope"] == "country-wide" and h["program"]["status"] == "in force"]

    def all_origin_headings(self):
        """Live product-list headings that apply whatever the origin."""
        return [h for h in self.headings if h["kind"] in ("additive", "total")
                and h["program"]["status"] == "in force"
                and (not h["countries"] or h["countries"] == ["*"])]

    def heading_text(self, htsno):
        """The stored description of a chapter 99 heading, '' when the schedule has none by that number."""
        return next((h["description"] for h in self.headings if h["htsno"] == htsno), "")

    def heading_citation(self, heading):
        return {"source": "USITC HTS heading %s" % heading["htsno"], "url": heading["url"],
                "period": self.release["title"], "retrieved": self.manifest["hts"]["retrieved"]}

    # -- World Bank ---------------------------------------------------------
    def economy_figure(self, iso3, field):
        row = self.economy.get(iso3, {})
        value, year = _number(row.get(field)), row.get(field.split("_")[0] + "_year")
        if value is None:
            return None
        return {"value": value, "period": year, "source": "World Bank WDI",
                "url": "https://data.worldbank.org/country/%s" % iso3,
                "retrieved": self.manifest["worldbank"]["retrieved"]}

    # -- IMF ----------------------------------------------------------------
    def recorded_imports(self, iso3):
        """US imports from a partner by year as the IMF publishes them, or None."""
        years = self.us_imports.get(iso3)
        if not years:
            return None
        return {"years": dict(sorted(years.items())), "source": "IMF International Trade in Goods (IMTS)",
                "url": self.manifest["imf"]["url"], "retrieved": self.manifest["imf"]["retrieved"]}

    def notes(self, iso3):
        notes = [NOTES[iso3]] if iso3 in NOTES else []
        if iso3 in EU_MEMBERS:
            notes.append("EU member: it applies the EU's common external tariff.")
        return notes


@lru_cache(maxsize=1)
def default_store():
    return Store()


# The seven parts of a set of three lists, by the roles of the lists in the order they were chosen (0 the first,
# 1 the second, 2 the third), in the order list_fields and the page show them.
TRIPLE_PARTS = [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]


def triple_view(groups, chosen):
    """The rows of one set of three in the mart list_triple_overlap ({product group: row}, A, B and C the headings
    in number order) turned to the order the lists were chosen in (chosen, three headings):

        {headings, as_of, year, on_all_three, charged (the roles a good on all three pays), one_of (the two roles
         of a 'one of the two' pair among them, or ()), rules ({(i, j): the rule of the pair of roles i < j, with
         'A only' and 'B only' turned into 'first only' or 'second only' of i and j}), basis, documents,
         groups: {product group: {imports_usd, union_usd, codes_on_all_three, parts: {roles: {usd, share}}}}}"""
    row = next(iter(groups.values()))
    letters = {letter: chosen.index(row["heading_" + letter.lower()]) for letter in "ABC"}

    def roles(text):
        return tuple(sorted(letters[letter] for letter in text.split()))

    rules = {}
    for x, y in ("AB", "AC", "BC"):
        i, j = letters[x], letters[y]
        rule = row["on_" + (x + y).lower()]
        if rule in ("A only", "B only"):
            kept = letters[x] if rule == "A only" else letters[y]
            rule = "first only" if kept == min(i, j) else "second only"
        rules[min(i, j), max(i, j)] = rule
    names = {"a_only": "A", "b_only": "B", "c_only": "C", "ab_only": "A B", "ac_only": "A C", "bc_only": "B C",
             "abc": "A B C"}
    return {"headings": tuple(chosen), "as_of": row["as_of"], "year": int(row["year"]),
            "on_all_three": row["on_all_three"], "charged": roles(row["charged"]), "one_of": roles(row["one_of"]),
            "rules": rules, "basis": row["on_all_three_basis"],
            "documents": row["on_all_three_documents"].split(),
            "groups": {group: {"imports_usd": float(r["imports_usd"]), "union_usd": float(r["union_usd"]),
                               "codes_on_all_three": int(r["codes_on_all_three"]),
                               "parts": {roles(letters_of): {"usd": float(r[name + "_usd"]),
                                                             "share": float(r[name + "_share"])}
                                         for name, letters_of in names.items()}}
                       for group, r in groups.items()}}


def set_view(groups, chosen):
    """The rows of one set in the mart list_set_overlap ({product group: {mask: row}}, the mask's bits the set's
    headings in number order) turned to the order the lists were chosen in (chosen: the headings):

        {headings, as_of, year, combos (the roles of each part, in TRIPLE_PARTS's order: by how many lists, then by
         role), rules ({roles: {on_part, charged (roles charged), one_of (the two roles of a mutually exclusive
         pair, or ())}}), groups: {product group: {imports_usd, union_usd, parts: {roles: {usd, share, codes}}}},
         totals: {roles: dollars over every group}}

    A part the group has no trade in is left out of its parts; a part no group has is left out of rules."""
    order = sorted(chosen)
    role = {h: chosen.index(h) for h in chosen}

    def roles(mask):
        return tuple(sorted(role[h] for i, h in enumerate(order) if mask >> i & 1))

    def of(text):
        return tuple(sorted(role[h] for h in text.split()))

    rules, out, first = {}, {}, None
    for group, parts in groups.items():
        for mask, r in parts.items():
            first = first or r
            rules[roles(mask)] = {"on_part": r["on_part"], "charged": of(r["charged_headings"]), "one_of": of(r["one_of"])}
        row = next(iter(parts.values()))
        out[group] = {"imports_usd": float(row["imports_usd"]), "union_usd": float(row["union_usd"]),
                      "parts": {roles(mask): {"usd": float(r["part_usd"]), "share": float(r["part_share"]),
                                              "codes": int(r["codes"]),
                                              "paired_usd": float(r.get("paired_usd") or 0.0),
                                              "paired_points": _number(r.get("paired_points")),
                                              "paired_points_lower": _number(r.get("paired_points_lower")),
                                              "paired_on_part": r.get("paired_on_part") or "",
                                              "within_quota_usd": float(r.get("within_quota_usd") or 0.0)}
                                for mask, r in parts.items()}}
    totals = defaultdict(float)
    for row in out.values():
        for part, amount in row["parts"].items():
            totals[part] += amount["usd"]
    stated = next((r.get("stated_heading") for parts in groups.values() for r in parts.values()
                   if r.get("stated_heading")), "")
    quota = next((r for parts in groups.values() for r in parts.values() if r.get("quota_heading")), None)
    quota_list = quota["quota_list"] if quota else ""
    return {"headings": tuple(chosen), "as_of": first["as_of"], "year": int(first["year"]),
            "combos": sorted(rules, key=lambda r: (len(r), r)), "rules": rules, "groups": out, "totals": dict(totals),
            "stated_heading": stated, "stated_role": role.get(stated),
            "quota_heading": quota["quota_heading"] if quota else "",
            "quota_points": _number(quota["quota_points"]) if quota else None,
            "quota_role": role.get(quota_list)}

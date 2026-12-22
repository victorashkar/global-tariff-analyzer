"""The Power BI project in powerbi/: its model read from TMDL, its measures worked out again in Python.

Power BI Desktop does not run here (it is a Windows program with a licence), so nothing evaluates the DAX. The
tests do the next best things:

1. Read the TMDL (tests/tmdl.py) and check its structure: every column a measure names is a column of its table,
   every measure it names exists, every table reads a CSV file whose header is exactly its columns, and every
   relationship runs many to one onto a key that dbt tests unique, which the exported files bear out.
2. Work out each measure's rule in Python on the exported CSV files (the rule as the DAX states it: what is
   summed, what is divided, when it is BLANK) and hold the results to the app's own figures for Canada, Mexico
   and China by product group, within 0.01 points; one group is worked by hand.
3. Rebuild the exported files with dbt and compare them byte for byte with the committed ones.
"""
import csv
import datetime
import io
import json
import re
import shutil
import zipfile
from pathlib import Path

import pytest

import tmdl
from tariffatlas import analysis, binding, history
from tariffatlas.paths import DATA, ROOT

POWERBI = ROOT / "powerbi"
DEFINITION = POWERBI / "TariffHistory.SemanticModel" / "definition"
REPORT = POWERBI / "TariffHistory.Report" / "definition"
EXPORTS = DATA / "powerbi"
MODELS = ROOT / "warehouse" / "models"
PARTNERS = ("CAN", "MEX", "CHN")
CLOSE = 0.01                              # points (percent): the issue's tolerance


def stated_headings():
    """The headings tableau_lists marks needs_statement: the lists given by a condition no code can show, which the
    measures charge on the share chosen in 'Condition share' only."""
    with open(EXPORTS / "tableau_lists.csv", newline="", encoding="utf-8") as handle:
        return {r["heading"] for r in csv.DictReader(handle) if r["needs_statement"] == "true"}


STATED = stated_headings()


@pytest.fixture(scope="module")
def model():
    return tmdl.read(DEFINITION)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def header(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return next(csv.reader(handle))


def csv_file(table):
    """The file a table's M partition reads in CSV mode (DataFolder & "folder\\file.csv"), or None."""
    partition = next(iter(table.partitions.values()))
    match = re.search(r'DataFolder & "([^"]+\.csv)"', partition.get("source", ""))
    return DATA.joinpath(*match.group(1).split("\\")) if match else None


def dbt_unique_keys():
    """{(model, column)} that a dbt test holds unique: a column's `unique` test, or unique_together of one."""
    yaml = pytest.importorskip("yaml")                 # PyYAML comes with dbt (warehouse/requirements.txt)
    keys = set()
    for path in MODELS.rglob("*.yml"):
        for node in (yaml.safe_load(path.read_text()) or {}).get("models", []):
            for column in node.get("columns", []):
                if "unique" in (column.get("data_tests") or []):
                    keys.add((node["name"], column["name"]))
            for test in node.get("data_tests") or []:
                if isinstance(test, dict) and "unique_together" in test:
                    columns = test["unique_together"]["arguments"]["columns"]
                    if len(columns) == 1:
                        keys.add((node["name"], columns[0]))
    return keys


def dbt_models():
    return {path.stem for path in MODELS.rglob("*.sql")}


# 1. The model's structure.

def test_the_model_lists_every_table_and_parameter_it_defines(model):
    assert sorted(name for kind, name in model.refs if kind == "table") == sorted(model.tables)
    assert sorted(name for kind, name in model.refs if kind == "expression") == sorted(model.expressions)
    assert set(model.tables) == {"tableau_rates", "tableau_countries", "tableau_product_groups", "tableau_refreshes",
                                 "tableau_lists", "powerbi_dates", "scenario_list_coverage", "list_pair_overlap", "list_triple_overlap", "list_set_overlap", "list_set_rates", "Scenario duty",
                                 "Compare from", "Column 1 rate", "Condition share", "Claimed heading", "tableau_usmca_claims", "usmca_claimed_share_recent",
                                 "partner_measures_on_us", "tableau_wto_notices", "tableau_quota_fill", "bound_rates_by_group"}
    assert model.properties["model"].get("discourageImplicitMeasures") is True


def test_every_column_a_measure_names_is_in_its_table_and_every_measure_it_names_exists(model):
    measures = {name for table in model.tables.values() for name in table.measures}
    checked = 0
    for table in model.tables.values():
        expressions = [m["expression"] for m in table.measures.values()]
        expressions += [p["source"] for p in table.partitions.values() if p["kind"] == "calculated"]
        for dax in expressions:
            columns, named = tmdl.references(dax)
            for owner, column in columns:
                assert owner in model.tables, (table.name, owner)
                assert column in model.tables[owner].columns, (owner, column)
                checked += 1
            assert named <= measures, named - measures
    assert checked > 40              # distinct (table, column) pairs per expression


def test_a_measure_name_is_not_also_a_column_name(model):
    """DAX reads [name] as a measure; a column of the same name would make the measures above ambiguous."""
    measures = {name for table in model.tables.values() for name in table.measures}
    columns = {name for table in model.tables.values() for name in table.columns}
    assert not measures & columns


def test_each_imported_table_reads_a_csv_whose_header_is_its_columns_in_order(model):
    imported = [t for t in model.tables.values() if next(iter(t.partitions.values()))["kind"] == "m"]
    assert len(imported) == 17
    for table in imported:
        path = csv_file(table)
        assert path is not None and path.exists(), table.name
        assert header(path) == list(table.columns), table.name
        # The type step names the same columns, in the same order, with a type that fits the column's dataType.
        source = next(iter(table.partitions.values()))["source"]
        typed = re.findall(r'\{"([^"]+)", ([\w.]+(?: [\w.]+)?)\}', source)
        assert [name for name, _ in typed] == list(table.columns), table.name
        fits = {"type text": "string", "type date": "dateTime", "type number": "double", "Int64.Type": "int64",
                "type logical": "boolean"}
        assert all(fits[kind] == table.columns[name]["dataType"] for name, kind in typed), table.name
        assert all(column["sourceColumn"] == name for name, column in table.columns.items()), table.name


def test_the_snowflake_switch_reads_the_same_model_from_the_marts_schema(model):
    """With DataSource = "Snowflake" each table is read from MARTS by its dbt model's name, as the READER role of
    infra/snowflake.tf, which may select there and nowhere else."""
    terraform = (ROOT / "infra" / "snowflake.tf").read_text()
    local = dict(re.findall(r'^\s+(\w+)\s+=\s+"([A-Z_]+)"', terraform, re.M))
    defaults = {name: re.match(r'"([^"]*)"', text).group(1) for name, text in model.expressions.items()}
    assert defaults["DataSource"] == "CSV" and 'List = {"CSV", "Snowflake"}' in model.expressions["DataSource"]
    assert defaults["SnowflakeDatabase"] == local["database"] == "TARIFF_HISTORY"
    assert defaults["SnowflakeWarehouse"] == local["warehouse"]
    assert defaults["SnowflakeRole"] == local["reader_role"] == "READER"
    marts = {path.stem for path in (MODELS / "marts").rglob("*.sql")}
    for table in model.tables.values():
        partition = next(iter(table.partitions.values()))
        if partition["kind"] != "m":
            continue
        assert re.search(r'\{\[Name = "MARTS", Kind = "Schema"\]\}\[Data\]\{\[Name = "%s", Kind = "Table"\]\}'
                         % table.name.upper(), partition["source"]), table.name
        assert table.name in marts
        assert 'if DataSource = "Snowflake" then FromSnowflake() else FromCsv()' in partition["source"]


def test_every_relationship_is_many_to_one_on_a_key_dbt_tests_unique(model):
    unique = dbt_unique_keys()
    models = dbt_models()
    files = {name: read_csv(csv_file(table)) for name, table in model.tables.items() if csv_file(table)}
    active = {}
    assert len(model.relationships) == 25
    for name, relationship in model.relationships.items():
        many_table, many_column = relationship["fromColumn"].split(".")
        one_table, one_column = relationship["toColumn"].split(".")
        assert many_column in model.tables[many_table].columns and one_column in model.tables[one_table].columns
        # Many to one and filtering one way are TMDL's defaults; nothing may override them.
        assert relationship.get("fromCardinality", "many") == "many", name
        assert relationship.get("toCardinality", "one") == "one", name
        assert relationship.get("crossFilteringBehavior", "oneDirection") == "oneDirection", name
        assert one_table in models and (one_table, one_column) in unique, name
        # The files bear it out: the key is unique, and every value on the many side is one of the keys.
        keys = [row[one_column] for row in files[one_table]]
        assert len(keys) == len(set(keys)), name
        assert {row[many_column] for row in files[many_table]} <= set(keys), name
        if relationship.get("isActive", "true") != "false":
            pair = frozenset((many_table, one_table))
            assert pair not in active, "two active relationships between %s" % sorted(pair)
            active[pair] = name
    # The country dimension filters the fact by its reporter; the partner relationship stays off.
    assert model.relationships["rates_partner"]["isActive"] == "false"


def test_the_list_dimension_takes_the_partners_own_headings_and_filters_the_coverage_mart_only(model):
    """One row per list and heading whose rate a partner pays on it, keyed on rate_key: the 31 lists' general rows
    and 17 rows of partners' own headings, from the sentences of notes 33(b), 33(g), 37(d) and 37(f) that name
    "the rates of duty set forth in headings ..." (warehouse/models/staging/stg_partner_list_rates.sql)."""
    lists = model.tables["tableau_lists"]
    assert lists.columns["rate_key"].get("isKey") is True and not lists.columns["heading"].get("isKey")
    assert ("tableau_lists", "rate_key") in dbt_unique_keys()
    assert {name: r for name, r in model.relationships.items() if "tableau_lists" in r["toColumn"]} == {
        "coverage_list": {"fromColumn": "scenario_list_coverage.rate_key", "toColumn": "tableau_lists.rate_key"}}
    every = read_csv(csv_file(lists))
    assert len(every) == 48 and len({r["heading"] for r in every}) == 31
    partners = {(r["heading"], r["rate_heading"]): (r["rate_kind"], r["points"], r["countries"])
                for r in every if r["partner_rate"] == "true"}
    assert partners == {
        ("9903.94.01", "9903.94.41"): ("total", "15.0", "JPN"), ("9903.94.01", "9903.94.51"): ("total", "15.0", "EU"),
        ("9903.94.01", "9903.94.61"): ("total", "15.0", "KOR"),
        ("9903.94.05", "9903.94.43"): ("total", "15.0", "JPN"), ("9903.94.05", "9903.94.53"): ("total", "15.0", "EU"),
        ("9903.94.05", "9903.94.63"): ("total", "15.0", "KOR"), ("9903.94.05", "9903.94.67"): ("total", "15.0", "TWN"),
        **{(list_heading, rate): kind for list_heading in ("9903.76.02", "9903.76.03") for rate, kind in (
            ("9903.76.20", ("additive", "10.0", "GBR")), ("9903.76.21", ("total", "15.0", "JPN")),
            ("9903.76.22", ("total", "15.0", "EU")), ("9903.76.23", ("total", "15.0", "KOR")),
            ("9903.76.24", ("total", "15.0", "TWN")))}}
    japan = next(r for r in every if r["rate_key"] == "9903.94.05/9903.94.43")
    assert japan["rate_description"].startswith("Parts of passenger vehicles and light trucks that are products of Japan")
    assert (japan["what"], japan["note"], japan["codes"]) == ("Parts of passenger vehicles and light trucks", "33", "130")
    rows = [r for r in every if r["partner_rate"] == "false"]
    assert len(rows) == 31 and len({r["heading"] for r in rows}) == 31
    assert all(r["rate_heading"] == r["heading"] for r in rows)
    assert {r["heading"] for r in rows if r["needs_statement"] == "true"} == {"9903.74.09", "9903.91.12", "9903.91.14",
                                                                               "9903.08.23", "9903.08.24"}
    drones = next(r for r in rows if r["heading"] == "9903.08.21")
    assert (drones["note"], drones["codes"], drones["points"], drones["needs_statement"]) == ("43", "16", "100.0", "false")
    chips = next(r for r in rows if r["heading"] == "9903.79.01")
    assert (chips["note"], chips["codes"], chips["has_condition"], chips["points"]) == ("39", "3", "true", "25.0")
    # No measure is written for one list: the overlap measures read the two headings picked on the dimension.
    measures = {name: m["expression"] for table in model.tables.values() for name, m in table.measures.items()}
    assert not [name for name in measures if re.search(r"9903\.\d\d\.\d\d", name + measures[name])]
    for name in ("Overlap share of imports (%)", "Overlap share of list A (%)"):
        assert "COUNTROWS ( Picked ) = 2" in measures[name] and "MIN ( tableau_lists[heading] )" in measures[name]


def test_the_date_table_has_every_day_from_the_first_claims_month_to_the_last_refresh(model):
    """The monthly USMCA claims start in April 2025, the refreshes in December 2026: the table spans both."""
    assert model.tables["powerbi_dates"].properties.get("dataCategory") == "Time"
    assert model.tables["powerbi_dates"].columns["calendar_date"].get("isKey") is True
    rows = read_csv(EXPORTS / "powerbi_dates.csv")
    days = [datetime.date.fromisoformat(r["calendar_date"]) for r in rows]
    refreshes = [datetime.date.fromisoformat(r["refreshed_on"]) for r in read_csv(EXPORTS / "tableau_refreshes.csv")]
    months = sorted({datetime.date.fromisoformat(r["month"]) for r in read_csv(EXPORTS / "tableau_usmca_claims.csv")})
    assert days == [days[0] + datetime.timedelta(n) for n in range((days[-1] - days[0]).days + 1)]
    assert (days[0], days[-1]) == (min(months + refreshes), max(months + refreshes))
    assert (days[0], days[-1]) == (datetime.date(2025, 4, 1), max(refreshes))
    assert [d for d, r in zip(days, rows) if r["is_refresh_date"] == "true"] == sorted(refreshes)
    assert [d for d, r in zip(days, rows) if r["is_claims_month"] == "true"] == months
    assert len(months) == 19 and all(m.day == 1 for m in months)


def test_the_what_if_parameter_runs_from_0_to_100_points_in_steps_of_5(model):
    table = model.tables["Scenario duty"]
    assert table.partitions["Scenario duty"]["source"] == "GENERATESERIES ( 0, 100, 5 )"
    assert "extendedProperty ParameterMetadata" in table.columns["Scenario duty"]
    assert "SELECTEDVALUE ( 'Scenario duty'[Scenario duty], 25 )" in table.measures["Scenario duty (points)"]["expression"]


# The report.

def report_fields():
    """[(page, visual, entity, property, kind)] of every field a visual of the report puts in a role or a filter."""
    out = []
    for path in sorted(REPORT.glob("pages/*/visuals/*/visual.json")):
        text = path.read_text()
        for kind, entity, prop in re.findall(
                r'"(Column|Measure)": \{\s*"Expression": \{\s*"SourceRef": \{\s*"Entity": "([^"]+)"\s*\}\s*\},'
                r'\s*"Property": "([^"]+)"', text):
            out.append((path.parts[-4], path.parts[-2], entity, prop, kind))
    return out


def test_the_report_has_five_pages_over_the_model(model):
    pages = json.loads((REPORT / "pages" / "pages.json").read_text())
    assert pages["pageOrder"] == ["overhang_map", "coverage", "what_changed", "usmca_claims", "bound_rates"]
    names = [json.loads((REPORT / "pages" / p / "page.json").read_text())["displayName"] for p in pages["pageOrder"]]
    assert names == ["Map of overhang", "Coverage by group and list", "What changed", "USMCA claims by month",
                     "Bound rates by group"]
    report = json.loads((POWERBI / "TariffHistory.Report" / "definition.pbir").read_text())
    assert report["datasetReference"]["byPath"]["path"] == "../TariffHistory.SemanticModel"
    fields = report_fields()
    assert len(fields) > 25
    for page, visual, entity, prop, kind in fields:
        table = model.tables[entity]
        assert prop in (table.columns if kind == "Column" else table.measures), (page, visual, entity, prop)


def test_each_page_shows_what_the_issue_asks_for():
    by_page = {}
    for page, visual, entity, prop, _ in report_fields():
        by_page.setdefault(page, set()).add((visual, entity, prop))
    assert ("overhang_map", "tableau_rates", "Overhang (points)") in by_page["overhang_map"]
    kinds = {path.parts[-2]: json.loads(path.read_text())["visual"]["visualType"]
             for path in REPORT.glob("pages/*/visuals/*/visual.json")}
    assert kinds["overhang_map"] == "filledMap"
    assert ("duty_slicer", "Scenario duty", "Scenario duty") in by_page["coverage"] and kinds["duty_slicer"] == "slicer"
    assert ("coverage_matrix", "scenario_list_coverage", "Covered share (%)") in by_page["coverage"]
    assert ("overlap_matrix", "list_pair_overlap", "Overlap share of imports (%)") in by_page["coverage"]
    assert ("three_lists_card", "list_triple_overlap", "Duty on three lists (points)") in by_page["coverage"]
    assert ("chosen_lists_card", "list_set_overlap", "Duty on chosen lists (points)") in by_page["coverage"]
    assert ("list_slicer", "tableau_lists", "what") in by_page["coverage"] and kinds["list_slicer"] == "slicer"
    assert ("refresh_slicer", "tableau_refreshes", "refreshed_on") in by_page["what_changed"]
    assert ("compare_slicer", "Compare from", "Compare from") in by_page["what_changed"]
    assert ("cause_table", "scenario_list_coverage", "Heading behind the change") in by_page["what_changed"]
    # Canada's and Mexico's claimed share by month: one line per partner over the months, and the three windows.
    assert kinds["claims_chart"] == "lineChart"
    assert {("claims_chart", "tableau_usmca_claims", "month"), ("claims_chart", "tableau_countries", "country_name"),
            ("claims_chart", "tableau_usmca_claims", "Claimed share (%)")} <= by_page["usmca_claims"]
    assert {("window_table", "tableau_usmca_claims", "Claimed share, %s (%%)" % w)
            for w in ("all months", "latest 12 months", "weighted")} <= by_page["usmca_claims"]
    assert ("scope_slicer", "tableau_usmca_claims", "scope") in by_page["usmca_claims"]


# 2. Each measure's rule in Python, on the exported files.

def number(text):
    return float(text) if text not in ("", None) else None


def day(text):
    return datetime.date.fromisoformat(text) if text else None


class Rules:
    """The measures of the model as Python. A view is the rows of a table left by the filters of a visual
    (partner, group, heading, chosen on slicers or as the visual's rows); `end` is the refresh date chosen in
    tableau_refreshes (None: none chosen) and `since` the one chosen in 'Compare from'."""

    def __init__(self, coverage, overlap, rates, refreshes):
        self.coverage = [dict(r, as_of=day(r["as_of"]), points=number(r["points"]) or 0.0,
                              imports_usd=float(r["imports_usd"]), covered_usd=float(r["covered_usd"]),
                              **{k: number(r[k]) for k in ("paired_usd", "paired_points", "paired_points_lower",
                                                           "quota_points", "within_quota_usd")})
                         for r in coverage]
        self.overlap = [dict(r, as_of=day(r["as_of"]), on_both_points=number(r["on_both_points"]),
                             cap_points=number(r["cap_points"]), after_cap_points=number(r["after_cap_points"]),
                             **{k: number(r[k]) for k in ("stated_only_paired_usd", "both_paired_usd",
                                                          "stated_only_paired_points",
                                                          "stated_only_paired_points_lower", "both_paired_points",
                                                          "both_paired_points_lower", "quota_points",
                                                          "quota_only_within_usd", "both_within_usd")},
                             **{k: float(r[k]) for k in ("imports_usd", "list_a_usd", "both_usd", "a_only_usd",
                                                         "b_only_usd", "union_usd", "points_a", "points_b")})
                        for r in overlap]
        self.rates = [dict(r, refresh_date=day(r["refresh_date"]), bound_simple=number(r["bound_simple"]),
                           bound_mfn_simple=number(r["bound_mfn_simple"])) for r in rates]
        self.refreshes = [dict(r, refreshed_on=day(r["refreshed_on"]), headings_added=number(r["headings_added"]),
                               headings_ended=number(r["headings_ended"])) for r in refreshes]

    @staticmethod
    def view(rows, **filters):
        """The rows whose columns hold one of the values given: view(rows, partner={"CAN"}, heading={"9903.82.02"})."""
        return [r for r in rows if all(r[k] in v for k, v in filters.items())]

    # scenario_list_coverage

    def coverage_date(self, end=None):
        """'Coverage date': the latest as_of on or before the chosen refresh, over every row (REMOVEFILTERS)."""
        return max((r["as_of"] for r in self.coverage if end is None or r["as_of"] <= end), default=None)

    @staticmethod
    def one(view, column):
        """HASONEVALUE."""
        return len({r[column] for r in view}) == 1

    def summed(self, view, column, as_of):
        rows = [r for r in view if r["as_of"] == as_of]
        return sum(r[column] for r in rows) if rows else None        # SUM of no rows is BLANK

    def imports(self, view, end=None):
        return self.summed(view, "imports_usd", self.coverage_date(end)) if self.one(view, "heading") else None

    def covered(self, view, end=None):
        return self.summed(view, "covered_usd", self.coverage_date(end)) if self.one(view, "heading") else None

    def covered_share(self, view, end=None):
        """'Covered share (%)' = DIVIDE ( [Covered (USD)], [Imports (USD)] ) * 100: dollars over dollars."""
        covered, imports = self.covered(view, end), self.imports(view, end)
        return covered / imports * 100 if covered is not None and imports else None

    @staticmethod
    def above_column_1(points, kind, column_1):
        """IF ( kind = "total", MAX ( 0, points - Column1 ), points ): the points a rate adds above column 1."""
        return max(0.0, points - column_1) if kind == "total" else points

    def duty_on(self, view, as_of, column_1=0.0, share=1.0):
        """Sum of covered dollars (times share on a row whose list needs a statement) times the points each row's
        rate adds above column 1, over the rows in force, over the imports, on one as_of (as in 'Listed duty change
        (points)', which charges neither the share, the paired heading nor the quota)."""
        rows = [r for r in view if r["as_of"] == as_of]
        imports = sum(r["imports_usd"] for r in rows)
        listed = sum(r["covered_usd"] * (share if r.get("needs_statement") == "true" else 1)
                     * self.above_column_1(r["points"], r.get("rate_kind"), column_1)
                     for r in rows if r["status"] == "in force")
        return listed / imports if rows and imports else None

    def certified_on(self, view, as_of, column_1=0.0, share=1.0):
        """'Listed duty, certified (points)' on one as_of: as duty_on, with a row's within_quota_usd (a list without
        a condition only) at its quota points (QuotaEff) and the rest of its covered dollars at its own."""
        rows = [r for r in view if r["as_of"] == as_of]
        imports = sum(r["imports_usd"] for r in rows)
        total = 0.0
        for r in rows:
            if r["status"] != "in force":
                continue
            stated = r.get("needs_statement") == "true"
            within = 0.0 if stated else (r.get("within_quota_usd") or 0.0)
            quota = self.above_column_1(r.get("quota_points") or 0.0, r.get("quota_rate_kind"), column_1)
            total += ((r["covered_usd"] - within) * (share if stated else 1)
                      * self.above_column_1(r["points"], r.get("rate_kind"), column_1) + within * quota)
        return total / imports if rows and imports else None

    def uncertified_on(self, view, as_of, share=1.0, claim="higher"):
        """'Listed duty, uncertified (points)' on one as_of: on the rows in force of a list given by a condition,
        paired_usd times 1 - share times the paired heading's points (paired_points_lower when the claim is "lower"
        and the row has one), over the imports; 0 (BLANK + 0) where no such row is."""
        rows = [r for r in view if r["as_of"] == as_of]
        imports = sum(r["imports_usd"] for r in rows)
        total = 0.0
        for r in rows:
            if r["status"] != "in force" or r.get("needs_statement") != "true":
                continue
            points = r["paired_points_lower"] if claim == "lower" and r.get("paired_points_lower") is not None \
                else (r.get("paired_points") or 0.0)
            total += (r.get("paired_usd") or 0.0) * (1 - share) * points
        return total / imports if rows and imports else 0.0

    def listed_certified(self, view, end=None, column_1=None, share=None):
        if not self.one(view, "heading"):
            return None
        return self.certified_on(view, self.coverage_date(end), self.column_1_rate(column_1),
                                 self.condition_share(share) / 100)

    def listed_uncertified(self, view, end=None, share=None, claim=None):
        if not self.one(view, "heading"):
            return None
        return self.uncertified_on(view, self.coverage_date(end), self.condition_share(share) / 100,
                                   self.heading_claimed(claim))

    def listed_duty(self, view, end=None, column_1=None, share=None, claim=None):
        """'Listed duty (points)' = 'Listed duty, certified (points)' + 'Listed duty, uncertified (points)', with the
        column 1 rate chosen in 'Column 1 rate' (column_1_rate: 0 when none), the share of 'Condition share'
        (condition_share: 100 when none) and the heading of 'Claimed heading'."""
        if not self.one(view, "heading"):
            return None
        certified = self.listed_certified(view, end, column_1, share)
        return None if certified is None else certified + self.listed_uncertified(view, end, share, claim)

    def refresh_dates(self):
        return sorted(r["refreshed_on"] for r in self.refreshes)

    def listed_duty_change(self, view, end=None, since=None, column_1=None):
        """'Listed duty change (points)': on the coverage date of the refresh in view minus on the coverage date
        of the earlier refresh (the one chosen, or the one before); a date with no row counts 0."""
        end_refresh = end or max(self.refresh_dates())
        start_refresh = since or max((d for d in self.refresh_dates() if d < end_refresh), default=None)
        start_as_of = self.coverage_date(start_refresh) if start_refresh else None
        if not self.one(view, "heading") or start_refresh is None or start_as_of is None:
            return None
        column_1 = self.column_1_rate(column_1)
        return ((self.duty_on(view, self.coverage_date(end), column_1) or 0)
                - (self.duty_on(view, start_as_of, column_1) or 0))

    def heading_behind_the_change(self, view, end=None, since=None):
        """'Heading behind the change': the heading whose change is largest in size, ties to the lower number."""
        moves = [(h, self.listed_duty_change([r for r in view if r["heading"] == h], end, since))
                 for h in sorted({r["heading"] for r in view})]
        moves = [(h, m) for h, m in moves if m]
        if not moves:
            return None
        heading, move = min(moves, key=lambda hm: (-abs(hm[1]), hm[0]))
        return "%s (%+.2f points)" % (heading, move)

    # 'Scenario duty'

    @staticmethod
    def scenario_duty(chosen=None):
        return 25 if chosen is None else chosen

    def scenario_trade_weighted(self, view, chosen=None, end=None):
        share = self.covered_share(view, end)
        return share * self.scenario_duty(chosen) / 100 if share is not None else None

    def scenario_usd(self, view, chosen=None, end=None):
        covered = self.covered(view, end)
        return covered * self.scenario_duty(chosen) / 100 if covered is not None else None

    # list_pair_overlap

    def overlap_date(self, end=None):
        return max((r["as_of"] for r in self.overlap if end is None or r["as_of"] <= end), default=None)

    def overlap_share(self, view, of="imports_usd", end=None, picked=None):
        """'Overlap share of imports (%)' (of imports_usd) and 'Overlap share of list A (%)' (of list_a_usd).
        picked: the headings picked on the list slicer (tableau_lists). With exactly two, the pair is theirs, the
        lower as A; otherwise the one heading_a and heading_b in view, or None (BLANK)."""
        if picked is not None and len(set(picked)) == 2:
            a, b = sorted(set(picked))
            view = [r for r in view if (r["heading_a"], r["heading_b"]) == (a, b)]
        elif not (self.one(view, "heading_a") and self.one(view, "heading_b")):
            return None
        both, base = self.summed(view, "both_usd", self.overlap_date(end)), self.summed(view, of, self.overlap_date(end))
        return both / base * 100 if both is not None and base else None

    @staticmethod
    def column_1_rate(chosen=None):
        """'Column 1 rate (%)' = SELECTEDVALUE ( 'Column 1 rate'[Column 1 rate], 0 )."""
        return 0 if chosen is None else chosen

    @staticmethod
    def condition_share(chosen=None):
        """'Condition share (%)' = SELECTEDVALUE ( 'Condition share'[Condition share], 100 )."""
        return 100 if chosen is None else chosen

    @staticmethod
    def heading_claimed(chosen=None):
        """'Heading claimed' = SELECTEDVALUE ( 'Claimed heading'[Claimed heading], "higher" )."""
        return "higher" if chosen is None else chosen

    @staticmethod
    def one_of(claim, x, y, eff_x, eff_y):
        """The points of a 'one of the two' pair charged: SWITCH ( TRUE (), Claim = HeadingX, EffX, Claim = HeadingY,
        EffY, Claim = "lower", MIN, MAX )."""
        if claim == x:
            return eff_x
        if claim == y:
            return eff_y
        return min(eff_x, eff_y) if claim == "lower" else max(eff_x, eff_y)

    def duty_two_lists(self, view, end=None, picked=None, column_1=None, claim=None, share=None):
        """'Duty on two lists (points)': over the rows of one pair on the overlap date, each side at the points its
        partner's own rate adds above column 1 (EffA, EffB: MAX(0, points - column 1) for a rate of kind "total",
        else the points; A's is MAX(0, cap - column 1) on a row with cap_points), A only at EffA, B only at EffB, and
        both by on_both (SWITCH: 'both add' and 'cap, then add' EffA + EffB, 'A only' EffA, 'B only' EffB, else the
        larger; 'one of the two' the heading claimed), summed, over the dollars on either list, with the column 1 rate of
        'Column 1 rate'. A list of STATED charges the share of 'Condition share' (MetA, MetB) at its own points; of the
        rest, the dollars its paired heading names (stated_only_paired_usd, both_paired_usd) pay the paired points
        (the lower on a "lower" claim), on both by paired_on_both with the other side's points, and the others pay
        nothing alone and the other side's points on both. The side that is quota_list charges its dollars within the
        quota (quota_only_within_usd, both_within_usd) at quota_points in its place (EffAQ, EffBQ, BothQ)."""
        if picked is not None and len(set(picked)) == 2:
            a, b = sorted(set(picked))
            view = [r for r in view if (r["heading_a"], r["heading_b"]) == (a, b)]
        elif not (self.one(view, "heading_a") and self.one(view, "heading_b")):
            return None
        rows = [r for r in view if r["as_of"] == self.overlap_date(end)]
        union = sum(r["union_usd"] for r in rows)
        if not rows or not union:
            return None
        column_1, claim = self.column_1_rate(column_1), self.heading_claimed(claim)
        share = self.condition_share(share) / 100
        a, b = rows[0]["heading_a"], rows[0]["heading_b"]
        met_a, met_b = (share if a in STATED else 1), (share if b in STATED else 1)
        total = 0.0
        for r in rows:
            if r.get("cap_points") is not None:
                eff_a = max(0, r["cap_points"] - column_1)
            else:
                eff_a = self.above_column_1(r["points_a"], r.get("rate_kind_a"), column_1)
            eff_b = self.above_column_1(r["points_b"], r.get("rate_kind_b"), column_1)

            def rule(x, y):
                return {"both add": x + y, "cap, then add": x + y, "A only": x, "B only": y,
                        "one of the two": self.one_of(claim, a, b, x, y)}.get(r.get("on_both"), max(x, y))
            both = rule(eff_a, eff_b)
            quota_a, quota_b = r.get("quota_list") == a, r.get("quota_list") == b
            eff_aq = r.get("quota_points") if quota_a else eff_a
            eff_bq = r.get("quota_points") if quota_b else eff_b
            within_a = (r.get("quota_only_within_usd") or 0.0) if quota_a else 0.0
            within_b = (r.get("quota_only_within_usd") or 0.0) if quota_b else 0.0
            within_both = (r.get("both_within_usd") or 0.0) if quota_a or quota_b else 0.0
            paired_a, paired_b = r.get("stated_heading") == a, r.get("stated_heading") == b
            only_paired, both_paired = r.get("stated_only_paired_usd") or 0.0, r.get("both_paired_usd") or 0.0

            def paired_points(high, low):
                return low if claim == "lower" and low is not None else (high or 0.0)
            only_points = paired_points(r.get("stated_only_paired_points"), r.get("stated_only_paired_points_lower"))
            both_points = paired_points(r.get("both_paired_points"), r.get("both_paired_points_lower"))
            other = eff_b if paired_a else eff_a
            paid = {"paired only": both_points, "other only": other,
                    "one of the two": min(both_points, other) if claim == "lower" else max(both_points, other),
                    "both add": both_points + other, "cap, then add": both_points + other}.get(
                        r.get("paired_on_both"), max(both_points, other))
            total += (met_a * ((r["a_only_usd"] - within_a) * eff_a + within_a * eff_aq)
                      + (1 - met_a) * (only_paired * only_points if paired_a else 0.0)
                      + met_b * ((r["b_only_usd"] - within_b) * eff_b + within_b * eff_bq)
                      + (1 - met_b) * (only_paired * only_points if paired_b else 0.0)
                      + met_a * met_b * ((r["both_usd"] - within_both) * both + within_both * rule(eff_aq, eff_bq))
                      + (1 - met_a) * ((r["both_usd"] - both_paired) * eff_b + both_paired * paid if paired_a
                                       else r["both_usd"] * eff_b)
                      + (1 - met_b) * ((r["both_usd"] - both_paired) * eff_a + both_paired * paid if paired_b
                                       else r["both_usd"] * eff_a))
        return total / union

    # tableau_rates and tableau_refreshes

    def overhang(self, view):
        """'Overhang (points)': on the latest refresh in view, the one bound row against the world; bound minus
        applied simple average when the binding flag is 'fully bound', else None (BLANK)."""
        last = max((r["refresh_date"] for r in view), default=None)
        rows = [r for r in view if r["refresh_date"] == last and r["partner_iso3"] == "WLD" and r["bound_year"]]
        if len(rows) != 1 or rows[0]["binding"] != "fully bound":
            return None
        return round(rows[0]["bound_simple"] - rows[0]["bound_mfn_simple"], 2)

    def headings(self, column, refreshed_on):
        values = [r[column] for r in self.refreshes if r["refreshed_on"] == refreshed_on and r[column] is not None]
        return sum(values) if values else None


class TripleRules:
    """The three-list measures of list_triple_overlap as Python. picked: the headings picked on the list slicer;
    with exactly three, the set is theirs in number order (A, B, C), otherwise the one set in view, or None."""

    PARTS = ("a_only_usd", "b_only_usd", "c_only_usd", "ab_only_usd", "ac_only_usd", "bc_only_usd", "abc_usd")

    def __init__(self, rows):
        self.rows = [dict(r, as_of=day(r["as_of"]), **{k: float(r[k]) for k in self.PARTS + (
            "imports_usd", "union_usd", "points_a", "points_b", "points_c")}) for r in rows]

    def triple_date(self, end=None):
        return max((r["as_of"] for r in self.rows if end is None or r["as_of"] <= end), default=None)

    def chosen(self, view, end=None, picked=None):
        if picked is not None and len(set(picked)) == 3:
            a, b, c = sorted(set(picked))
            view = [r for r in view if (r["heading_a"], r["heading_b"], r["heading_c"]) == (a, b, c)]
        elif len({(r["heading_a"], r["heading_b"], r["heading_c"]) for r in view}) != 1:
            return None
        return [r for r in view if r["as_of"] == self.triple_date(end)]

    def all_three_share(self, view, end=None, picked=None):
        rows = self.chosen(view, end, picked)
        imports = sum(r["imports_usd"] for r in rows or [])
        return sum(r["abc_usd"] for r in rows) / imports * 100 if rows and imports else None

    def duty(self, view, end=None, picked=None, column_1=None, claim=None):
        """'Duty on three lists (points)': EffA, EffB and EffC as in 'Duty on two lists (points)'; each pair's part
        by its rule (SWITCH on on_ab, on_ac, on_bc; 'one of the two' the heading claimed); the part on all three the
        charged sides' points added, less the one of the one_of pair not claimed (by default the smaller), or the
        largest of the three when 'not settled'; over the dollars on any."""
        rows = self.chosen(view, end, picked)
        union = sum(r["union_usd"] for r in rows or [])
        if not rows or not union:
            return None
        column_1, claim = Rules.column_1_rate(column_1), Rules.heading_claimed(claim)
        total = 0.0
        for r in rows:
            eff = {x: Rules.above_column_1(r["points_" + x], r["rate_kind_" + x], column_1) for x in "abc"}

            def pair(x, y):
                return {"both add": eff[x] + eff[y], "cap, then add": eff[x] + eff[y], "A only": eff[x],
                        "B only": eff[y],
                        "one of the two": Rules.one_of(claim, r["heading_" + x], r["heading_" + y], eff[x], eff[y])
                        }.get(r["on_" + x + y], max(eff[x], eff[y]))
            if r["on_all_three"] == "not settled":
                every = max(eff.values())
            else:
                every = sum(eff[x.lower()] for x in "ABC" if x in r["charged"])
                if r["one_of"]:
                    x, y = (v.lower() for v in r["one_of"].split())
                    every -= eff[x] + eff[y] - Rules.one_of(claim, r["heading_" + x], r["heading_" + y], eff[x], eff[y])
            paid = (eff["a"], eff["b"], eff["c"], pair("a", "b"), pair("a", "c"), pair("b", "c"), every)
            total += sum(r[part] * points for part, points in zip(self.PARTS, paid))
        return total / union


class SetRules:
    """The list-set measures of list_set_overlap and list_set_rates as Python. picked: the headings picked on the list
    slicer; the set is theirs in number order joined by spaces (CONCATENATEX ... ASC), BLANK with fewer than two."""

    def __init__(self, parts, rates):
        self.rows = [dict(r, as_of=day(r["as_of"]), mask=int(r["mask"]), part_usd=float(r["part_usd"]),
                          **{k: number(r[k]) for k in ("paired_usd", "paired_points", "paired_points_lower",
                                                       "quota_points", "within_quota_usd")})
                     for r in parts]
        self.rates = {}
        for r in rates:
            key = (day(r["as_of"]), r["list_set"], r["partner"], int(r["mask"]))
            self.rates.setdefault(key, []).append(dict(r, points=float(r["points"]), charged=r["charged"] == "true",
                                                       in_one_of=r["in_one_of"] == "true"))

    def set_date(self, end=None):
        return max((r["as_of"] for r in self.rows if end is None or r["as_of"] <= end), default=None)

    @staticmethod
    def points(lists, on_part, has_one_of, column_1, claim, quota_list=None, quota_points=None):
        """Points: the charged lists' @eff added, less NotClaimed of the in_one_of pair ('lower': the larger; a claimed
        heading of the pair: the other; else the smaller), or MAXX where on_part is 'not settled'. With quota_list,
        that list's @eff is quota_points (QuotaEffective, WithinPoints)."""
        eff = [(quota_points if x["heading"] == quota_list else
                Rules.above_column_1(x["points"], x["rate_kind"], column_1), x) for x in lists]
        if on_part == "not settled":
            return max(e for e, _ in eff)
        points = sum(e for e, x in eff if x["charged"])
        if has_one_of:
            pair = [(e, x) for e, x in eff if x["in_one_of"]]
            if claim == "lower":
                points -= max(e for e, _ in pair)
            elif any(x["heading"] == claim for _, x in pair):
                points -= sum(e for e, x in pair if x["heading"] != claim)
            else:
                points -= min(e for e, _ in pair)
        return points

    def duty(self, view, picked, end=None, column_1=None, claim=None, share=None):
        """'Duty on chosen lists (points)': each part's lists (list_set_rates of its set, partner and mask) at the
        points they add above column 1 (Effective, @eff); the charged ones added, less the one of the mutually
        exclusive pair not claimed, or the largest where on_part is 'not settled' (points). A part holding a list of
        STATED (its bit: the heading's place in the set name, (SEARCH - 1) / 11) pays Met * Points + (1 - Met) *
        RestPoints, Met the share of 'Condition share' and RestPoints those of the part without that bit (the
        largest other list's when the mart has no such part, 0 when it is empty), except its paired_usd, which pays
        PairedPaid: the paired points (Mine, the lower on a "lower" claim) alone, by paired_on_part with one other
        list, the largest with more. A part's within_quota_usd pays WithinPoints, its lists with quota_list at
        quota_points, in place of Points. Dollars times points over the dollars of every part."""
        picked = sorted(set(picked))
        as_of, name = self.set_date(end), " ".join(picked)
        rows = [r for r in view if r["as_of"] == as_of and r["list_set"] == name]
        dollars = sum(r["part_usd"] for r in rows)
        if len(picked) < 2 or not dollars > 0:
            return None
        column_1, claim = Rules.column_1_rate(column_1), Rules.heading_claimed(claim)
        share = Rules.condition_share(share) / 100
        stated = min((h for h in picked if h in STATED), default=None)
        bit = 2 ** (name.index(stated) // 11) if stated else 0
        total = 0.0
        for r in rows:
            lists = self.rates[as_of, name, r["partner"], r["mask"]]
            points = self.points(lists, r["on_part"], r["one_of"] != "", column_1, claim)
            met = share if bit and r["mask"] // bit % 2 == 1 else 1
            rest_points = 0.0
            rest = r["mask"] - (bit if met < 1 else 0)
            if met != 1 and rest != 0:
                rest_lists = self.rates.get((as_of, name, r["partner"], rest))
                if not rest_lists:
                    rest_points = max(Rules.above_column_1(x["points"], x["rate_kind"], column_1) for x in lists
                                      if x["heading"] != stated)
                else:
                    rest_points = self.points(rest_lists, max(x["on_part"] for x in rest_lists),
                                              any(x["in_one_of"] for x in rest_lists), column_1, claim)
            quota_list = r.get("quota_list") or None
            within = (r["within_quota_usd"] or 0.0) if quota_list else 0.0
            within_points = self.points(lists, r["on_part"], r["one_of"] != "", column_1, claim, quota_list,
                                        r.get("quota_points") or 0.0)
            paired_usd = (r["paired_usd"] or 0.0) if met < 1 else 0.0
            mine = r["paired_points_lower"] if claim == "lower" and r["paired_points_lower"] is not None \
                else (r["paired_points"] or 0.0)
            others = [Rules.above_column_1(x["points"], x["rate_kind"], column_1) for x in lists
                      if x["heading"] != stated]
            if not others:
                paid = mine
            elif len(others) > 1:
                paid = max(mine, max(others))
            else:
                other = others[0]
                paid = {"paired only": mine, "other only": other,
                        "one of the two": min(mine, other) if claim == "lower" else max(mine, other),
                        "both add": mine + other, "cap, then add": mine + other}.get(r["paired_on_part"],
                                                                                    max(mine, other))
            total += (met * ((r["part_usd"] - within) * points + within * within_points)
                      + (1 - met) * ((r["part_usd"] - paired_usd) * rest_points + paired_usd * paid))
        return total / dollars


class ClaimsRules:
    """The USMCA claims measures as Python, on tableau_usmca_claims.csv and usmca_claimed_share_recent.csv. A view
    is the rows left by the filters in view (partner, group); the measures of the windows drop any filter on the
    month (REMOVEFILTERS ( powerbi_dates ), REMOVEFILTERS ( tableau_usmca_claims[month] )), so a view never filters
    months here. scope is the one chosen on a slicer, else 'note52' (SELECTEDVALUE)."""

    def __init__(self, claims, recent):
        self.claims = [dict(r, month=day(r["month"]), imports_usd=float(r["imports_usd"]),
                            claimed_usd=float(r["claimed_usd"])) for r in claims]
        self.recent = [dict(r, as_of=day(r["as_of"]), imports_usd=float(r["imports_usd"]),
                            claimed_usd=float(r["claimed_usd"])) for r in recent]

    @staticmethod
    def claims_scope(chosen=None):
        """'Claims scope' = SELECTEDVALUE ( tableau_usmca_claims[scope], "note52" )."""
        return chosen or "note52"

    def latest_claims_month(self):
        """'Latest claims month': MAX of month over every row."""
        return max(r["month"] for r in self.claims)

    @staticmethod
    def months_apart(earlier, later):
        """DATEDIFF ( earlier, later, MONTH ): month boundaries crossed."""
        return (later.year - earlier.year) * 12 + later.month - earlier.month

    def weighed(self, view, scope, weight):
        """DIVIDE ( sum of claimed x weight, sum of imports x weight ) * 100 over the rows of the scope."""
        rows = [r for r in view if r["scope"] == self.claims_scope(scope)]
        imports = sum(r["imports_usd"] * weight(r) for r in rows)
        return sum(r["claimed_usd"] * weight(r) for r in rows) / imports * 100 if imports else None

    def claimed_share(self, view, scope=None):
        """'Claimed share (%)': summed claimed over summed imports of the rows in view (one month on the chart)."""
        return self.weighed(view, scope, lambda r: 1.0)

    def all_months(self, view, scope=None):
        return self.weighed(view, scope, lambda r: 1.0)

    def latest_12_months(self, view, scope=None):
        """month > EDATE ( Last, -12 ): the 12 months up to the latest."""
        last = self.latest_claims_month()
        start = datetime.date(last.year - 1, last.month, 1)
        return self.weighed(view, scope, lambda r: 1.0 if r["month"] > start else 0.0)

    def weighted(self, view, scope=None):
        """POWER ( 0.5, DATEDIFF ( month, Last, MONTH ) / 6 )."""
        last = self.latest_claims_month()
        return self.weighed(view, scope, lambda r: 0.5 ** (self.months_apart(r["month"], last) / 6))

    def claims_as_of(self):
        return max(r["as_of"] for r in self.recent)

    def mart_share(self, view, window=None, scope=None):
        """'Claimed share, mart (%)': on the latest as_of, the window chosen (else the latest 12 months) and the
        scope chosen (else note52), summed claimed over summed imports."""
        rows = [r for r in view if r["as_of"] == self.claims_as_of()
                and r["window_name"] == (window or "latest 12 months") and r["scope"] == (scope or "note52")]
        imports = sum(r["imports_usd"] for r in rows)
        return sum(r["claimed_usd"] for r in rows) / imports * 100 if imports else None


class PartnerRules:
    """The partner-measure measures as Python, on data/history/partner_measures_on_us.csv and tableau_rates.csv. A
    view is the mart's rows left by the filters in view (partner, product group, notice)."""

    def __init__(self, measures, rates):
        self.rows = [dict(r, as_of=day(r["as_of"]), exports_usd=float(r["exports_usd"]),
                          listed_usd=float(r["listed_usd"]), extra_duty_usd=number(r["extra_duty_usd"]),
                          listed_usd_us=number(r.get("listed_usd_us")))
                     for r in measures]
        self.rates = [dict(r, refresh_date=day(r["refresh_date"]), ahs_weighted=number(r["ahs_weighted"]))
                      for r in rates if r["partner_iso3"] == "USA"]

    def measures_date(self):
        """'Measures date': the latest as_of over every row (REMOVEFILTERS)."""
        return max(r["as_of"] for r in self.rows)

    def summed(self, view, column, symbol=None):
        rows = [r for r in view if r["as_of"] == self.measures_date() and symbol in (None, r["symbol"])]
        return sum(r[column] or 0.0 for r in rows) if any(r[column] is not None for r in rows) else None

    def exports(self, view):
        """'US exports (USD)': one notice only (HASONEVALUE), else BLANK."""
        return self.summed(view, "exports_usd") if Rules.one(view, "symbol") else None

    def listed(self, view):
        return self.summed(view, "listed_usd") if Rules.one(view, "symbol") else None

    def share(self, view):
        """'Share of US goods listed (%)': DIVIDE of the two sums, times 100."""
        exports, listed = self.exports(view), self.listed(view)
        return listed / exports * 100 if exports else None

    def listed_us(self, view):
        """'US exports listed, US side (USD)': one notice only, summed on the measures date."""
        return self.summed(view, "listed_usd_us") if Rules.one(view, "symbol") else None

    def share_us(self, view):
        """'Share of US goods listed, US side (%)': DIVIDE of the US side's listed dollars by the exports, times 100."""
        exports, listed = self.exports(view), self.listed_us(view)
        return listed / exports * 100 if exports and listed is not None else None

    def gap(self, view):
        """'Gap between the sides (points)': the US side's share less the partner side's."""
        us, partner = self.share_us(view), self.share(view)
        return us - partner if us is not None and partner is not None else None

    def notified(self, view):
        """'Notified extra duty (points)': over the notices in view, each one's extra duty over its exports, summed;
        a notice with no extra duty (BLANK) adds nothing."""
        total = 0.0
        for symbol in {r["symbol"] for r in view}:
            duty, exports = self.summed(view, "extra_duty_usd", symbol), self.summed(view, "exports_usd", symbol)
            if duty is not None and exports:
                total += duty / exports * 100
        return total

    def with_notified(self, iso3, group):
        """'Rate on US goods with the notified duty (%)' for one partner and one group: the WITS rate on US goods of
        the partner's latest refresh in the group, plus the notified points; BLANK where WITS has no rate."""
        rates = [r for r in self.rates if r["reporter_iso3"] == iso3 and r["product_group"] == group]
        last = max((r["refresh_date"] for r in rates), default=None)
        applied = max((r["ahs_weighted"] for r in rates if r["refresh_date"] == last
                       and r["ahs_weighted"] is not None), default=None)
        if applied is None:
            return None
        view = [r for r in self.rows if r["partner"] == iso3 and r["product_group"] == group]
        return applied + self.notified(view)


class QuotaRules:
    """The car-quota measures as Python, on data/powerbi/tableau_quota_fill.csv. A view is the rows of the months in
    view (a quarter, the year)."""

    def __init__(self, months):
        self.rows = [dict(r, quarter=int(r["quarter"]), within_vehicles=int(r["within_vehicles"]),
                          beyond_vehicles=int(r["beyond_vehicles"]), census_usd=float(r["census_usd"]),
                          within_usd=float(r["within_usd"]), beyond_usd=float(r["beyond_usd"]),
                          quota_points=float(r["quota_points"]), list_points=float(r["list_points"]),
                          vehicles=int(r["vehicles"]), room=int(r["room"]), annual_limit=int(r["annual_limit"]),
                          actual_through=day(r["actual_through"]))
                     for r in months]

    @staticmethod
    def within(view):
        """'Quota cars within': SUM of within_vehicles."""
        return sum(r["within_vehicles"] for r in view)

    @staticmethod
    def beyond(view):
        return sum(r["beyond_vehicles"] for r in view)

    @staticmethod
    def share(view):
        """'Quota share within (%)': the sum of dollars within over the sum of all the dollars, times 100."""
        total = sum(r["census_usd"] for r in view)
        return sum(r["within_usd"] for r in view) / total * 100 if total else None

    @staticmethod
    def duty(view):
        """'Quota duty (USD)': each month's dollars within at the quota's points and beyond at the list's."""
        return sum(r["within_usd"] * r["quota_points"] / 100 + r["beyond_usd"] * r["list_points"] / 100 for r in view)

    @staticmethod
    def figures_to(view):
        """'Quota figures run to': MAX of actual_through."""
        return max(r["actual_through"] for r in view) if view else None

    @staticmethod
    def year_used(view):
        """'Quota year used (%)': SUM of cars within over MAX of the year's limit, times 100."""
        return sum(r["within_vehicles"] for r in view) / max(r["annual_limit"] for r in view) * 100 if view else None

    @staticmethod
    def room_used(view):
        """'Quota room used (%)': with one quarter in view, its cars within over its room, times 100; BLANK else."""
        if len({r["quarter"] for r in view}) != 1:
            return None
        return sum(r["within_vehicles"] for r in view) / max(r["room"] for r in view) * 100

    @staticmethod
    def actual_cars(view):
        """'Quota cars, actual months': SUM of vehicles where basis is actual."""
        return sum(r["vehicles"] for r in view if r["basis"] == "actual")


class BoundRules:
    """The bound-rate measures as Python, on data/history/bound_rates_by_group.csv. A view is the mart's rows left by
    the filters in view (places, product groups). With several groups in view the All Products rows are left out,
    as the measures leave them out, so that no dollar or line counts twice."""

    def __init__(self, rows):
        self.rows = [dict(r, as_of=day(r["as_of"]), **{f: number(r[f]) for f in (
            "bound_simple", "bound_weighted", "weighted_usd", "matched_usd", "non_ad_valorem_usd", "mfn_weighted_us",
            "us_imports_kusd", "overhang_weighted", "exports_usd", "direct_usd", "correlated_usd", "unmatched_usd",
            "ave_usd", "ave_heading_usd", "ave_estimated_usd", "bound_weighted_ave", "overhang_weighted_ave")},
            ad_valorem_lines=int(r["ad_valorem_lines"]),
            unbound_lines=int(r["unbound_lines"])) for r in rows]

    def date(self, view=None):
        """'Bound rates date': the latest as_of over every row (REMOVEFILTERS)."""
        return max(r["as_of"] for r in self.rows)

    def kept(self, view):
        one = Rules.one(view, "product_group")
        return [r for r in view if r["as_of"] == self.date() and (one or r["product_group"] != "All Products")]

    def bound_weighted(self, view):
        """'Bound, trade-weighted (%)': SUMX of rate x dollars over SUMX of dollars; BLANK over no dollars."""
        rows = self.kept(view)
        dollars = sum(r["weighted_usd"] or 0.0 for r in rows)
        return sum((r["bound_weighted"] or 0.0) * r["weighted_usd"] for r in rows) / dollars if dollars else None

    def mfn_us(self, view):
        """'MFN on US goods, weighted (%)': over the rows with both a trade-weighted bound rate and an MFN rate on US
        goods, WITS's rate times the imports it rests on, over those imports."""
        rows = [r for r in self.kept(view) if r["bound_weighted"] is not None and r["mfn_weighted_us"] is not None]
        imports = sum(r["us_imports_kusd"] or 0.0 for r in rows)
        return sum(r["mfn_weighted_us"] * (r["us_imports_kusd"] or 0.0) for r in rows) / imports if imports else None

    def overhang_weighted(self, view):
        """'Overhang, trade-weighted (points)': the difference, where it is not negative and at most 1 dollar in 10 of
        the matched dollars is on lines bound per unit."""
        bound, applied = self.bound_weighted(view), self.mfn_us(view)
        rows = self.kept(view)
        per_unit = sum(r["non_ad_valorem_usd"] for r in rows)
        matched = sum(r["matched_usd"] for r in rows)
        if bound is None or applied is None or bound < applied or per_unit > 0.1 * matched:
            return None
        return bound - applied

    def bound_simple(self, view):
        """'Bound, simple (%)': each row's simple average times its ad valorem lines, over those lines."""
        rows = [r for r in self.kept(view) if r["bound_simple"] is not None]
        lines = sum(r["ad_valorem_lines"] for r in rows)
        return sum(r["bound_simple"] * r["ad_valorem_lines"] for r in rows) / lines if lines else None

    def share(self, view, column):
        """'US goods matched directly (%)', '... through the HS correlation (%)', '... still unmatched (%)': 100 x
        SUMX of the column over SUMX of exports_usd; BLANK over no exports."""
        rows = self.kept(view)
        exports = sum(r["exports_usd"] for r in rows)
        return 100 * sum(r[column] for r in rows) / exports if exports else None

    def direct(self, view):
        return self.share(view, "direct_usd")

    def correlated(self, view):
        return self.share(view, "correlated_usd")

    def unmatched(self, view):
        return self.share(view, "unmatched_usd")

    def ave_share(self, view):
        """'US goods with an equivalent per 100 kg (%)': 100 x SUMX of ave_usd over SUMX of exports_usd."""
        rows = self.kept(view)
        exports = sum(r["exports_usd"] for r in rows)
        return 100 * sum(r["ave_usd"] or 0.0 for r in rows) / exports if exports else None

    def ave_fallback_share(self, view):
        """'US goods with an equivalent on a fallback weight (%)': the heading's and the estimated dollars."""
        rows = self.kept(view)
        exports = sum(r["exports_usd"] for r in rows)
        fallback = sum((r["ave_heading_usd"] or 0.0) + (r["ave_estimated_usd"] or 0.0) for r in rows)
        return 100 * fallback / exports if exports else None

    def bound_weighted_ave(self, view):
        """'Bound with equivalents, trade-weighted (%)': each row's rate with equivalents (its bound rate where it has
        none) times weighted_usd + ave_usd, over those dollars."""
        rows = self.kept(view)
        dollars = sum((r["weighted_usd"] or 0.0) + (r["ave_usd"] or 0.0) for r in rows)
        rated = sum((r["bound_weighted"] or 0.0) * r["weighted_usd"] if r["bound_weighted_ave"] is None
                    else r["bound_weighted_ave"] * (r["weighted_usd"] + r["ave_usd"]) for r in rows)
        return rated / dollars if dollars else None

    def overhang_weighted_ave(self, view):
        """'Overhang with equivalents, trade-weighted (points)': the difference from the MFN rate on US goods over the
        rows with either bound rate, where not negative and at most 1 matched dollar in 10 is per unit unconverted."""
        rows = self.kept(view)
        bound = self.bound_weighted_ave(view)
        priced = [r for r in rows if (r["bound_weighted"] is not None or r["bound_weighted_ave"] is not None)
                  and r["mfn_weighted_us"] is not None]
        imports = sum(r["us_imports_kusd"] or 0.0 for r in priced)
        applied = sum(r["mfn_weighted_us"] * (r["us_imports_kusd"] or 0.0) for r in priced) / imports \
            if imports else None
        unconverted = sum(r["non_ad_valorem_usd"] - (r["ave_usd"] or 0.0) for r in rows)
        matched = sum(r["matched_usd"] for r in rows)
        if bound is None or applied is None or bound < applied or unconverted > 0.1 * matched:
            return None
        return bound - applied

    def unbound(self, view):
        """'Unbound lines'."""
        rows = self.kept(view)
        return sum(r["unbound_lines"] for r in rows) if rows else None


MEASURES = {
    "Claims scope": ClaimsRules.claims_scope, "Latest claims month": ClaimsRules.latest_claims_month,
    "Claimed share (%)": ClaimsRules.claimed_share, "Claimed share, all months (%)": ClaimsRules.all_months,
    "Claimed share, latest 12 months (%)": ClaimsRules.latest_12_months,
    "Claimed share, weighted (%)": ClaimsRules.weighted, "Claims as of": ClaimsRules.claims_as_of,
    "Claimed share, mart (%)": ClaimsRules.mart_share,
    "Coverage date": Rules.coverage_date, "Imports (USD)": Rules.imports, "Covered (USD)": Rules.covered,
    "Covered share (%)": Rules.covered_share, "Listed duty (points)": Rules.listed_duty,
    "Listed duty, certified (points)": Rules.listed_certified,
    "Listed duty, uncertified (points)": Rules.listed_uncertified,
    "Listed duty change (points)": Rules.listed_duty_change, "Heading behind the change": Rules.heading_behind_the_change,
    "Scenario duty (points)": Rules.scenario_duty, "Scenario duty, trade-weighted (points)": Rules.scenario_trade_weighted,
    "Scenario duty on listed trade (USD)": Rules.scenario_usd, "Overlap date": Rules.overlap_date,
    "Column 1 rate (%)": Rules.column_1_rate, "Condition share (%)": Rules.condition_share,
    "Heading claimed": Rules.heading_claimed,
    "Overlap share of imports (%)": Rules.overlap_share, "Overlap share of list A (%)": Rules.overlap_share,
    "Duty on two lists (points)": Rules.duty_two_lists, "Three lists date": TripleRules.triple_date,
    "Share on all three lists (%)": TripleRules.all_three_share, "Duty on three lists (points)": TripleRules.duty,
    "List set date": SetRules.set_date, "Duty on chosen lists (points)": SetRules.duty,
    "Overhang (points)": Rules.overhang, "Headings added": Rules.headings, "Headings ended": Rules.headings,
    "Measures date": PartnerRules.measures_date, "US exports (USD)": PartnerRules.exports,
    "US exports listed (USD)": PartnerRules.listed, "Share of US goods listed (%)": PartnerRules.share,
    "Notified extra duty (points)": PartnerRules.notified,
    "US exports listed, US side (USD)": PartnerRules.listed_us,
    "Share of US goods listed, US side (%)": PartnerRules.share_us,
    "Gap between the sides (points)": PartnerRules.gap,
    "Rate on US goods with the notified duty (%)": PartnerRules.with_notified,
    "Quota cars within": QuotaRules.within, "Quota cars beyond": QuotaRules.beyond,
    "Quota share within (%)": QuotaRules.share, "Quota duty (USD)": QuotaRules.duty,
    "Quota figures run to": QuotaRules.figures_to, "Quota year used (%)": QuotaRules.year_used,
    "Quota room used (%)": QuotaRules.room_used, "Quota cars, actual months": QuotaRules.actual_cars,
    "Bound rates date": BoundRules.date, "Bound, trade-weighted (%)": BoundRules.bound_weighted,
    "MFN on US goods, weighted (%)": BoundRules.mfn_us, "Overhang, trade-weighted (points)": BoundRules.overhang_weighted,
    "Bound, simple (%)": BoundRules.bound_simple, "Unbound lines": BoundRules.unbound,
    "US goods matched directly (%)": BoundRules.direct,
    "US goods matched through the HS correlation (%)": BoundRules.correlated,
    "US goods still unmatched (%)": BoundRules.unmatched,
    "US goods with an equivalent per 100 kg (%)": BoundRules.ave_share,
    "US goods with an equivalent on a fallback weight (%)": BoundRules.ave_fallback_share,
    "Bound with equivalents, trade-weighted (%)": BoundRules.bound_weighted_ave,
    "Overhang with equivalents, trade-weighted (points)": BoundRules.overhang_weighted_ave,
}


@pytest.fixture(scope="module")
def rules():
    return Rules(read_csv(DATA / "history" / "scenario_list_coverage.csv"),
                 read_csv(DATA / "history" / "list_pair_overlap.csv"),
                 read_csv(EXPORTS / "tableau_rates.csv"), read_csv(EXPORTS / "tableau_refreshes.csv"))


@pytest.fixture(scope="module")
def claims():
    return ClaimsRules(read_csv(EXPORTS / "tableau_usmca_claims.csv"),
                       read_csv(DATA / "history" / "usmca_claimed_share_recent.csv"))


def test_every_measure_of_the_model_has_its_rule_here(model):
    assert sorted(name for table in model.tables.values() for name in table.measures) == sorted(MEASURES)


def test_the_measures_divide_sums_and_never_average_shares(model):
    measures = {name: m["expression"] for table in model.tables.values() for name, m in table.measures.items()}
    assert measures["Covered share (%)"] == "DIVIDE ( [Covered (USD)], [Imports (USD)] ) * 100"
    assert "SUM ( scenario_list_coverage[covered_usd] )" in measures["Covered (USD)"]
    assert "SUM ( scenario_list_coverage[imports_usd] )" in measures["Imports (USD)"]
    assert "SUM ( list_pair_overlap[both_usd] )" in measures["Overlap share of imports (%)"]
    assert not [name for name, dax in measures.items() if re.search(r"AVERAGE\w*\s*\(.*share", dax, re.S)]
    # Overhang: bound minus applied, and only where the mart's binding flag says the two are comparable.
    assert '= "fully bound"' in measures["Overhang (points)"]
    assert "tableau_rates[bound_simple] - tableau_rates[bound_mfn_simple]" in measures["Overhang (points)"]


def test_covered_share_matches_the_app_for_canada_mexico_and_china_by_group(rules, store):
    compared = 0
    for iso3 in PARTNERS:
        for part in store.list_parts(iso3):
            for group, row in part["groups"].items():
                view = rules.view(rules.coverage, partner={iso3}, product_group={group}, heading={part["heading"]})
                assert rules.covered_share(view) == pytest.approx(row["covered_share"] * 100, abs=CLOSE)
                assert rules.covered(view) == pytest.approx(row["covered_usd"], abs=0.01)
                compared += 1
            # Over all groups of one heading: dollars over dollars of the app's own groups.
            whole = rules.view(rules.coverage, partner={iso3}, heading={part["heading"]})
            app = sum(g["covered_usd"] for g in part["groups"].values()) / \
                sum(g["imports_usd"] for g in part["groups"].values()) * 100
            assert rules.covered_share(whole) == pytest.approx(app, abs=CLOSE)
    assert compared == 54 * 16          # 14 live headings reach Canada, 14 Mexico, 26 China; each over 16 groups


def test_listed_duty_and_the_scenario_duty_match_the_apps_scenario_by_group(rules, store):
    """The country scenario charges a list's points on each group's listed share (analysis.list_fields); spread
    over the group, that is share times points: 'Listed duty (points)' at the heading's own rate, and the What-if
    measure at a duty typed in, here 40 points."""
    compared = 0
    for iso3 in PARTNERS:
        for heading in [p["heading"] for p in store.list_parts(iso3)]:
            own = analysis.list_part(store, iso3, heading, stated=True)
            typed = analysis.list_part(store, iso3, heading, heading_points=40, stated=True)
            for group in own["groups"]:
                view = rules.view(rules.coverage, partner={iso3}, product_group={group}, heading={heading})
                fields = analysis.list_fields(own, group, None)
                app = fields["list_share"] * fields["list_points"] if fields else 0.0
                assert rules.listed_duty(view) == pytest.approx(app, abs=CLOSE)
                fields = analysis.list_fields(typed, group, None)
                app = fields["list_share"] * fields["list_points"] if fields else 0.0
                assert rules.scenario_trade_weighted(view, 40) == pytest.approx(app, abs=CLOSE)
                assert rules.scenario_usd(view, 40) == pytest.approx(own["groups"][group]["covered_usd"] * 0.40, abs=0.01)
                compared += 1
    assert compared == 54 * 16


def test_overlap_shares_match_the_app_for_canada_mexico_and_china_by_group(rules, store):
    compared = 0
    for iso3 in PARTNERS:
        pairs = sorted({(r["heading_a"], r["heading_b"]) for r in rules.view(rules.overlap, partner={iso3})})
        for a, b in pairs:
            app = store.list_overlap(iso3, a, b)
            for group, row in app["groups"].items():
                view = rules.view(rules.overlap, partner={iso3}, product_group={group}, heading_a={a}, heading_b={b})
                assert rules.overlap_share(view) == pytest.approx(row["both_share"] * 100, abs=CLOSE)
                on_a = row["first_only_usd"] + row["both_usd"]
                if on_a:
                    assert rules.overlap_share(view, "list_a_usd") == pytest.approx(row["both_usd"] / on_a * 100,
                                                                                    abs=CLOSE)
                compared += 1
    assert compared == 250 + 250 + 1703    # the mart's rows of 2026-12-11 for Canada, Mexico and China


def test_the_duty_on_two_lists_follows_the_proclamations_rule_and_matches_the_app_by_group(rules, store, model):
    """Truck parts against car parts (Proclamation 10984, clause (12)): goods on both lists pay 25 points, not 50.
    The measure's trade-weighted duty over the trade on either list matches the app's three slices per group."""
    from tariffatlas import analysis
    dax = model.tables["list_pair_overlap"].measures["Duty on two lists (points)"]["expression"]
    assert "SWITCH (" in dax and "list_pair_overlap[on_both]," in dax and "list_pair_overlap[rate_kind_b]" in dax
    checked = 0
    for iso3 in ("CAN", "MEX", "MLT"):
        first = analysis.list_part(store, iso3, "9903.74.08")
        second = analysis.list_part(store, iso3, "9903.94.05")
        pair = analysis.list_pair(store, iso3, first, second)
        assert pair["on_both"] == "one of the two"
        for group in pair["groups"]:
            app = analysis.list_fields(first, group, 0.0, second, pair)
            if not app:
                continue
            want = sum(share * rate * 100 for share, rate, _ in app["list_slices"]) / app["list_share"]
            view = rules.view(rules.overlap, partner={iso3}, product_group={group})
            got = rules.duty_two_lists(view, picked=["9903.94.05", "9903.74.08"])
            assert got == pytest.approx(want, abs=CLOSE), (iso3, group)
            checked += 1
    assert checked >= 6
    # Malta, Transportation, worked out by hand in tests/test_stacking_rules.py: $1,740,696.50 on the car parts
    # list only, at the EU's 15% in all (9903.94.53; 15 points above a column 1 rate of 0), and $5,222,089.50 on
    # both at the larger of 25 and 15 (50 before the rule), over $6,962,786 on either list. At Malta's own
    # Transportation rate, 2.5 points of column 1 would leave 12.5 on the car parts list only.
    malta = rules.view(rules.overlap, partner={"MLT"}, product_group={"Transportation"})
    assert rules.duty_two_lists(malta, picked=["9903.74.08", "9903.94.05"]) == pytest.approx(22.5, abs=1e-9)
    assert (1740696.50 * 15 + 5222089.50 * 25) / 6962786.0 == pytest.approx(22.5, abs=1e-9)
    assert rules.duty_two_lists(malta, picked=["9903.74.08", "9903.94.05"], column_1=2.5) == \
        pytest.approx((1740696.50 * 12.5 + 5222089.50 * 25) / 6962786.0, abs=1e-9)
    before = (1740696.50 * 25 + 5222089.50 * 50) / 6962786.0
    assert before == pytest.approx(43.75, abs=CLOSE)


def test_the_duty_on_two_lists_follows_the_eu_drone_cap(rules, model):
    """The EU's certified drones (9903.08.24, 15% including column 1) against the car parts list (+ 25): the cap first,
    the addition after it (Proclamation 11055, clauses (3) and (4); tests/test_drone_cap.py). The measure takes the
    column 1 rate from the 'Column 1 rate' slicer.

    The $10,000 German docking-station part of the worked example, on both lists at 2.7%: MAX(0, 15 - 2.7) + 25 =
    37.3 points above column 1, $3,730, so with the $270 of column 1 a duty of $4,000; the other order (the cap
    over the addition) would have been 15 - 2.7 = 12.3 points, $1,500 in all."""
    table = model.tables["Column 1 rate"]
    assert table.partitions["Column 1 rate"]["source"] == "GENERATESERIES ( 0, 30, 0.01 )"
    assert "SELECTEDVALUE ( 'Column 1 rate'[Column 1 rate], 0 )" in table.measures["Column 1 rate (%)"]["expression"]
    dax = model.tables["list_pair_overlap"].measures["Duty on two lists (points)"]["expression"]
    assert "VAR Column1 = [Column 1 rate (%)]" in dax
    assert "MAX ( 0, list_pair_overlap[cap_points] - Column1 )" in dax and '"cap, then add", EffA + EffB' in dax
    as_of = rules.overlap_date()
    one = [dict(as_of=as_of, heading_a="9903.08.24", heading_b="9903.94.05", points_a=15.0, points_b=25.0,
                a_only_usd=0.0, b_only_usd=0.0, both_usd=10000.0, union_usd=10000.0, on_both_points=None,
                on_both="cap, then add", cap_points=15.0, after_cap_points=25.0, rate_kind_b="additive")]
    points = rules.duty_two_lists(one, column_1=2.7)
    assert points == pytest.approx(37.3, abs=1e-9)
    assert round(10000 * (points + 2.7) / 100, 2) == 4000.00
    assert rules.duty_two_lists(one, column_1=20) == 25.0           # the cap leaves nothing above 20%
    # Germany, machinery, on the mart's newest date: $12,004,546.00 on the drone list only (12.3 points at 2.7%),
    # $6,308,189,040.78 on the car parts list only and $55,084,364.10 on both, over $6,375,277,950.88. A German car
    # part pays the EU's 15% in all (9903.94.53), 12.3 points above 2.7% of column 1, not 9903.94.05's 25 on top;
    # on both lists the cap's 12.3 and the part's 12.3 (24.6). Before the partners' own headings the part paid 25
    # and the measure gave 25.08.
    germany = rules.view(rules.overlap, partner={"DEU"}, product_group={"Mach and Elec"})
    (row,) = [r for r in germany if r["as_of"] == as_of and (r["heading_a"], r["heading_b"]) == ("9903.08.24", "9903.94.05")]
    assert (row["rate_heading_b"], row["rate_kind_b"], row["points_b"]) == ("9903.94.53", "total", 15.0)
    want = (12004546.00 * 12.3 + 6308189040.78 * 12.3 + 55084364.10 * 24.6) / 6375277950.88
    got = rules.duty_two_lists(germany, picked=["9903.94.05", "9903.08.24"], column_1=2.7)
    assert got == pytest.approx(want, abs=1e-9) and round(got, 2) == 12.41
    old = (12004546.00 * 12.3 + 6308189040.78 * 25 + 55084364.10 * 37.3) / 6375277950.88
    assert round(old, 2) == 25.08
    # With no column 1 rate chosen the slicer's measure gives 0: 15 on the drone list alone, 15 on the car parts
    # list alone, 30 on both.
    zero = (12004546.00 * 15 + 6308189040.78 * 15 + 55084364.10 * 30) / 6375277950.88
    assert rules.duty_two_lists(germany, picked=["9903.94.05", "9903.08.24"]) == pytest.approx(zero, abs=1e-9)


@pytest.fixture(scope="module")
def triples():
    return TripleRules(read_csv(DATA / "history" / "list_triple_overlap.csv"))


def test_the_duty_on_three_lists_matches_the_app_for_every_set_and_group(triples, store, model):
    """'Duty on three lists (points)', followed in Python, against the app's seven slices (analysis.list_fields with
    list_triple), for every set of three in the mart that reaches Canada, Mexico, China or Japan, group by group,
    within 0.01 points. Each group's old rate is the column 1 rate chosen, as the app's scenario charges a partner's
    rate of kind "total" (Japan's car parts, 9903.94.43) only above it."""
    dax = model.tables["list_triple_overlap"].measures["Duty on three lists (points)"]["expression"]
    assert "COUNTROWS ( Picked ) = 3" in dax and "MINX ( FILTER ( Picked, tableau_lists[heading] > HeadingA )" in dax
    assert 'CONTAINSSTRING ( Charged, "A" )' in dax and 'Claim = "lower", MAX ( EffA, EffB ), MIN ( EffA, EffB )' in dax
    assert "list_triple_overlap[abc_usd] * All" in dax and "SUMX ( Rows, list_triple_overlap[union_usd] )" in dax
    compared = 0
    for iso3 in PARTNERS + ("JPN",):
        rates = {row["group"]: analysis.usable_rate(row)[0] for row in store.table("USA", iso3).products()}
        sets = sorted({(r["heading_a"], r["heading_b"], r["heading_c"]) for r in triples.rows if r["partner"] == iso3})
        for headings in sets:
            first, second, third = (analysis.list_part(store, iso3, h) for h in headings)
            triple = analysis.list_triple(store, iso3, first, second, third)
            for group in triple["groups"]:
                old = rates.get(group)
                if old is None:
                    continue
                app = analysis.list_fields(first, group, old, second, triple)
                want = sum(share * rate * 100 for share, rate, _ in app["list_slices"]) / app["list_share"]
                view = Rules.view(triples.rows, partner={iso3}, product_group={group})
                got = triples.duty(view, picked=[headings[2], headings[0], headings[1]], column_1=old)
                assert got == pytest.approx(want, abs=CLOSE), (iso3, headings, group)
                compared += 1
    assert compared >= 100


def test_chinas_metals_on_metals_list_3_and_car_parts_worked_by_hand(triples):
    """China, Metals, 9903.82.02 (metals, + 50), 9903.88.03 (list 3, + 25) and 9903.94.05 (car parts, + 25), column 1
    at 0. Car parts are not subject to the metals duty (note 33(f)): a part on metals and car parts only pays 25, and
    one on all three 25 + 25 = 50, not 100. The seven parts' dollars come from the mart; the points are the rules."""
    (row,) = [r for r in triples.rows if (r["partner"], r["product_group"], r["heading_a"], r["heading_b"],
                                          r["heading_c"]) == ("CHN", "Metals", "9903.82.02", "9903.88.03",
                                                              "9903.94.05") and r["as_of"] == triples.triple_date()]
    points = {"a_only_usd": 50, "b_only_usd": 25, "c_only_usd": 25, "ab_only_usd": 75, "ac_only_usd": 25,
              "bc_only_usd": 50, "abc_usd": 50}
    by_hand = sum(row[part] * p for part, p in points.items()) / row["union_usd"]
    view = Rules.view(triples.rows, partner={"CHN"}, product_group={"Metals"})
    got = triples.duty(view, picked=["9903.94.05", "9903.82.02", "9903.88.03"])
    assert got == pytest.approx(by_hand, abs=1e-9)
    # Adding the three lists' duties up instead charges the metals 50 again on the goods also on car parts.
    added = sum(row[part] * p for part, p in dict(points, ac_only_usd=75, abc_usd=100).items()) / row["union_usd"]
    assert added > got
    assert triples.all_three_share(view, picked=["9903.82.02", "9903.88.03", "9903.94.05"]) == pytest.approx(
        row["abc_usd"] / row["imports_usd"] * 100, abs=1e-9)
    # With not exactly three lists picked and several sets in view, the measures are BLANK.
    assert triples.duty(view, picked=["9903.82.02", "9903.94.05"]) is None


@pytest.fixture(scope="module")
def sets():
    return SetRules(read_csv(DATA / "history" / "list_set_overlap.csv"), read_csv(DATA / "history" / "list_set_rates.csv"))


def app_set(store, iso3, headings, share=1.0):
    """The app's lists for a set of any size, as the country page takes them: the first heading's part, then the
    pair, the triple, or the set of four or more; a list on a stated condition taken with share of its trade."""
    parts = [analysis.list_part(store, iso3, h, stated=True, share=share) for h in headings]
    if len(parts) == 2:
        return parts, analysis.list_pair(store, iso3, *parts)
    if len(parts) == 3:
        return parts, analysis.list_triple(store, iso3, *parts)
    return parts, analysis.list_set(store, iso3, parts)


def test_the_duty_on_chosen_lists_matches_the_app_for_every_set_and_group(sets, store, model):
    """'Duty on chosen lists (points)', followed in Python, against the app's slices (analysis.list_fields with the
    pair, the triple or the set of four of the same lists) for every set in the mart that reaches Canada, Mexico,
    China, Japan or Germany, group by group, within 0.01 points. The lists are picked in another order than the
    app's, as a slicer does not keep one. Each group's old rate is the column 1 rate chosen, so that Japan's and the
    EU's car parts at 15% in all are charged only above it, as in the app. A set with a list taken on a stated
    condition (the certified drones of note 43(d) with car parts) is compared with 40% of its trade meeting it, and
    every set again with the lower heading claimed on a 'one of the two' pair."""
    dax = " ".join(model.tables["list_set_overlap"].measures["Duty on chosen lists (points)"]["expression"].split())
    assert 'CONCATENATEX ( Picked, tableau_lists[heading], " ", tableau_lists[heading], ASC )' in dax
    assert "FILTER ( ALL ( list_set_rates )," in dax and "MAXX ( Effective, [@eff] )" in dax
    assert "VAR OneOf = FILTER ( Effective, list_set_rates[in_one_of] )" in dax and "MINX ( OneOf, [@eff] )" in dax
    assert "COUNTROWS ( Picked ) >= 2" in dax
    compared, sizes, stated_sets = 0, set(), 0
    for iso3 in PARTNERS + ("JPN", "DEU", "GBR"):
        table = store.table("USA", iso3)
        rates = {row["group"]: analysis.usable_rate(row)[0] for row in table.products()} if table else {}
        names = sorted({r["list_set"] for r in sets.rows if r["partner"] == iso3})
        for name in names:
            headings = name.split()[::-1]
            stated = any(store.list_part(iso3, h).get("statement") for h in headings)
            share = 0.4 if stated else 1.0
            parts, lists = app_set(store, iso3, headings, share)
            for claim in ("higher", "lower"):
                for group in lists["groups"]:
                    old = rates.get(group)
                    if old is None:
                        continue
                    app = analysis.list_fields(parts[0], group, old, parts[1], lists, claim)
                    if not app:
                        continue
                    want = sum(part * rate * 100 for part, rate, _ in app["list_slices"]) / app["union_share"]
                    view = Rules.view(sets.rows, partner={iso3}, product_group={group})
                    got = sets.duty(view, picked=headings, column_1=old, claim=claim, share=share * 100)
                    assert got == pytest.approx(want, abs=CLOSE), (iso3, name, group, claim)
                    compared += 1
                    sizes.add(len(headings))
                    stated_sets += stated
    assert compared >= 600 and sizes == {2, 3, 4} and stated_sets >= 4


def test_chinas_metals_on_four_lists_worked_by_hand(sets):
    """China, Metals, truck parts 9903.74.08 (+ 25), metals 9903.82.02 (+ 50), list 3 9903.88.03 (+ 25) and car parts
    9903.94.05 (+ 25), column 1 at 0. In number order the bits are 1, 2, 4 and 8. Truck and car parts are not subject
    to the metals duty (notes 38 and 33(f)) and are one of the two on a part on both (Proclamation 10984, clause (12)),
    so each part pays:

        1 T 25    2 M 50    4 L 25    8 C 25    3 T M 25 (M left out)    5 T L 50    6 M L 75    9 T C 25
        10 M C 25    12 L C 50    7 T M L 50    11 T M C 25    13 T L C 50    14 M L C 50    15 all four 50

    The parts' dollars come from the mart; the duty is dollars times points over the dollars in every part."""
    points = {1: 25, 2: 50, 4: 25, 8: 25, 3: 25, 5: 50, 6: 75, 9: 25, 10: 25, 12: 50, 7: 50, 11: 25, 13: 50,
              14: 50, 15: 50}
    name = "9903.74.08 9903.82.02 9903.88.03 9903.94.05"
    rows = [r for r in sets.rows if (r["partner"], r["product_group"], r["list_set"]) == ("CHN", "Metals", name)
            and r["as_of"] == sets.set_date()]
    assert rows and {r["mask"] for r in rows} <= set(points) and 15 in {r["mask"] for r in rows}
    by_hand = sum(r["part_usd"] * points[r["mask"]] for r in rows) / sum(r["part_usd"] for r in rows)
    view = Rules.view(sets.rows, partner={"CHN"}, product_group={"Metals"})
    got = sets.duty(view, picked=["9903.94.05", "9903.88.03", "9903.82.02", "9903.74.08"])
    assert got == pytest.approx(by_hand, abs=1e-9)
    # List by list, each list's dollars at its own rate, the duty would count the goods on two or more lists again.
    alone = {1: 25, 2: 50, 4: 25, 8: 25}
    again = sum(r["part_usd"] * sum(p for bit, p in alone.items() if r["mask"] & bit) for r in rows)
    assert again / sum(r["part_usd"] for r in rows) > got
    # One list picked: BLANK; a set the mart does not hold: BLANK.
    assert sets.duty(view, picked=["9903.94.05"]) is None
    assert sets.duty(view, picked=["9903.94.05", "9903.91.03", "9903.82.02"]) is None


def test_japans_car_parts_pay_their_own_rate_in_the_measures_as_in_the_app(rules, store, model):
    """A Japanese car part pays heading 9903.94.43, "15%" in all where column 1 is under 15 percent, not
    9903.94.05's 25 on top. The country scenario charges max(0, 15 - the group's old rate) on each group's listed
    share (analysis.list_fields); 'Listed duty (points)' with that old rate chosen in 'Column 1 rate' gives the same
    figure, group by group, within 0.01 points. By hand, Transportation: $4,475,277,189.06 of $52,521,848,207.00 on
    the list (0.085207915), at 15 - 2.40 = 12.60 points, is 1.07 points over the group; at 25 points it would have
    been 2.13."""
    dax = model.tables["scenario_list_coverage"].measures["Listed duty, certified (points)"]["expression"]
    assert 'scenario_list_coverage[rate_kind] = "total"' in dax and "VAR Column1 = [Column 1 rate (%)]" in dax
    part = analysis.list_part(store, "JPN", "9903.94.05")
    assert (part["rate_heading"], part["rate_kind"], part["points"], part["list_points"]) == \
        ("9903.94.43", "total", 15.0, 25.0)
    rates = {row["group"]: analysis.usable_rate(row)[0] for row in store.table("USA", "JPN").products()}
    compared = 0
    for group, row in part["groups"].items():
        fields = analysis.list_fields(part, group, rates[group])
        app = fields["list_share"] * fields["list_points"] if fields else 0.0
        view = rules.view(rules.coverage, partner={"JPN"}, product_group={group}, heading={"9903.94.05"})
        assert rules.listed_duty(view, column_1=rates[group]) == pytest.approx(app, abs=CLOSE), group
        compared += 1
    assert compared == 16
    transport = rules.view(rules.coverage, partner={"JPN"}, product_group={"Transportation"}, heading={"9903.94.05"})
    assert (rules.imports(transport), rules.covered(transport)) == (52521848207.00, 4475277189.06)
    assert rates["Transportation"] == 2.4
    assert round(rules.listed_duty(transport, column_1=2.4), 2) == round(0.085207915 * 12.6, 2) == 1.07
    assert round(0.085207915 * 25, 2) == 2.13
    # Mexico has no heading of its own on the list: 25 points on top whatever its column 1 rate.
    mexico = rules.view(rules.coverage, partner={"MEX"}, product_group={"Transportation"}, heading={"9903.94.05"})
    share = rules.covered_share(mexico) / 100
    assert rules.listed_duty(mexico, column_1=2.4) == pytest.approx(share * 25, abs=1e-9)


def test_the_duty_on_two_lists_charges_japan_its_own_rate_and_matches_the_app_by_group(rules, store):
    """Japan, truck parts (9903.74.08, 25 on top) against car parts (9903.94.05, Japan's own 9903.94.43): the
    measure, with each group's old rate chosen in 'Column 1 rate', against the app's three slices per group."""
    first = analysis.list_part(store, "JPN", "9903.74.08")
    second = analysis.list_part(store, "JPN", "9903.94.05")
    pair = analysis.list_pair(store, "JPN", first, second)
    rates = {row["group"]: analysis.usable_rate(row)[0] for row in store.table("USA", "JPN").products()}
    checked = 0
    for group in pair["groups"]:
        app = analysis.list_fields(first, group, rates[group], second, pair)
        want = sum(share * rate * 100 for share, rate, _ in app["list_slices"]) / app["list_share"]
        view = rules.view(rules.overlap, partner={"JPN"}, product_group={group})
        got = rules.duty_two_lists(view, picked=["9903.94.05", "9903.74.08"], column_1=rates[group])
        assert got == pytest.approx(want, abs=CLOSE), group
        checked += 1
    assert checked >= 3
    assert {r["rate_heading_b"] for r in rules.view(rules.overlap, partner={"JPN"}, heading_a={"9903.74.08"},
                                                    heading_b={"9903.94.05"}) if r["as_of"] == rules.overlap_date()} \
        == {"9903.94.43"}


def test_overhang_matches_the_app_for_canada_mexico_and_china_by_group(rules, store):
    compared = 0
    for iso3 in PARTNERS:
        for row in store.bindings(iso3):
            view = rules.view(rules.rates, reporter_iso3={iso3}, product_group={row["product_group"]})
            if row["overhang"] is None:
                assert rules.overhang(view) is None
            else:
                assert rules.overhang(view) == pytest.approx(row["overhang"], abs=CLOSE)
            compared += 1
    assert compared == 3 * len(binding.GROUPS)


def test_overhang_is_blank_where_the_group_is_not_comparable(rules, store):
    """Canada's primary products are fully bound but bound below the applied average (2.73 against 5.17):
    the app gives no overhang, and neither does the measure."""
    view = rules.view(rules.rates, reporter_iso3={"CAN"}, product_group={"Primary products"})
    assert {r["binding"] for r in view if r["partner_iso3"] == "WLD" and r["bound_year"]} == {"not comparable"}
    assert rules.overhang(view) is None
    assert [r["overhang"] for r in store.bindings("CAN") if r["product_group"] == "Primary products"] == [None]
    # Over several reporters or groups there is no one bound row, so the measure is BLANK too.
    assert rules.overhang(rules.view(rules.rates, reporter_iso3={"CAN", "MEX"}, product_group={"All Products"})) is None


def test_headings_added_and_ended_match_the_apps_what_changed_list(rules, store):
    dates = rules.refresh_dates()
    assert rules.headings("headings_added", dates[0]) is None          # the first record adds nothing
    for before, after in zip(dates, dates[1:]):
        changes = [c for c in store.history.changes_between(before, after) if c.part == "chapter 99"]
        if store.history.compared("chapter 99", before):
            assert rules.headings("headings_added", after) == sum(c.change == "added" for c in changes)
            assert rules.headings("headings_ended", after) == sum(c.change == "ended" for c in changes)


def test_with_one_coverage_date_recorded_there_is_no_change_to_show(rules, store):
    """The committed mart has three dates: 2026-12-10 (nine partners), 2026-12-11, written by the trade DAG's run
    of the 40 largest partners and the retries after it (144 partners), and 2026-12-12, with the partners the next
    retries brought in (154) and, since the run of 12 December 2026, the last 63 partners with trade (217). The refreshes of the model end at 2026-12-10, whose coverage date is 2026-12-10;
    the refresh before it (2026-12-09) has no coverage recorded, so the change is BLANK for every heading and
    group of Canada, Mexico and China, and no heading is named."""
    assert {r["as_of"] for r in rules.coverage} == {datetime.date(2026, 12, d) for d in (10, 11, 12)}
    assert len({r["partner"] for r in rules.coverage if r["as_of"] == datetime.date(2026, 12, 11)}) == 144
    assert len({r["partner"] for r in rules.coverage if r["as_of"] == datetime.date(2026, 12, 12)}) == 217
    assert rules.refresh_dates()[-2:] == [datetime.date(2026, 12, 9), datetime.date(2026, 12, 10)]
    for iso3 in PARTNERS:
        view = rules.view(rules.coverage, partner={iso3})
        for heading in {r["heading"] for r in view}:
            assert rules.listed_duty_change(rules.view(view, heading={heading})) is None
        assert rules.heading_behind_the_change(view) is None
    # Compared with itself, the latest refresh shows a change of 0 and so no heading behind it.
    latest = datetime.date(2026, 12, 10)
    view = rules.view(rules.coverage, partner={"CHN"}, product_group={"Metals"}, heading={"9903.88.03"})
    assert rules.listed_duty_change(view, end=latest, since=latest) == 0
    # With no refresh chosen the measures read the newest coverage date, 2026-12-12 (every row of 2026-12-11 is
    # there unchanged, with the new partners' rows added). Its rows were built after the fix of December 2026 (int_list_units counts a subheading printed only as its 10-digit line), so against
    # 2026-12-10 China's metals carry 3.15 points more of list 3's 25 points (54.06% of the group on the list
    # instead of 41.47%: 0.12590 x 25 = 3.15).
    assert round(rules.listed_duty_change(view, since=latest), 2) == 3.15


def test_the_change_and_the_heading_behind_it_on_a_hand_made_earlier_date(rules):
    """A made-up earlier record (as_of 2026-12-09, not data): China's coverage as committed, except heading
    9903.88.15 at 15 points instead of 7.5. Between 2026-12-09 and 2026-12-10 that heading's duty on China's
    Hides and Skins falls by its covered share times 7.5 points, and it is the heading named for the group."""
    china = [r for r in read_csv(DATA / "history" / "scenario_list_coverage.csv")
             if r["partner"] == "CHN" and r["as_of"] == "2026-12-10"]
    earlier = [dict(r, as_of="2026-12-09", points="15.0" if r["heading"] == "9903.88.15" else r["points"])
               for r in china]
    made = Rules(china + earlier, [], [], read_csv(EXPORTS / "tableau_refreshes.csv"))
    group = made.view(made.coverage, product_group={"Hides and Skins"})
    row = next(r for r in group if r["heading"] == "9903.88.15" and r["as_of"] == datetime.date(2026, 12, 10))
    share = row["covered_usd"] / row["imports_usd"]
    move = made.listed_duty_change(made.view(group, heading={"9903.88.15"}))
    assert move == pytest.approx(-7.5 * share)
    assert made.heading_behind_the_change(group) == "9903.88.15 (%+.2f points)" % (-7.5 * share)
    for heading in {r["heading"] for r in group} - {"9903.88.15"}:
        assert made.listed_duty_change(made.view(group, heading={heading})) == 0
    # Viewing the earlier refresh, nothing came before the record of 2026-12-09 at 2026-12-01: BLANK.
    assert made.listed_duty_change(made.view(group, heading={"9903.88.15"}), end=datetime.date(2026, 12, 9)) is None


def test_one_group_worked_by_hand(rules):
    """Mexico, Metals, heading 9903.82.02 (articles of aluminum, steel and copper, 50 points). From the committed
    row of 2026-12-11: $10,843,900,974.04 of $18,698,720,738.00 imported is on the list.

        covered share  = 10,843,900,974.04 / 18,698,720,738.00 = 0.579927425 -> 57.99 %
        listed duty    = 0.579927425 * 50 points                             = 29.00 points
        scenario 25    = 0.579927425 * 25 points                             = 14.50 points
    """
    view = rules.view(rules.coverage, partner={"MEX"}, product_group={"Metals"}, heading={"9903.82.02"})
    assert rules.imports(view) == 18698720738.00 and rules.covered(view) == 10843900974.04
    assert round(rules.covered_share(view), 2) == 57.99
    assert round(rules.listed_duty(view), 2) == 29.00
    assert round(rules.scenario_trade_weighted(view), 2) == 14.50
    assert rules.scenario_duty() == 25
    # Mexico's other 15 groups have nothing on this list, so over all 16 the share is the same dollars over
    # Mexico's whole imports, not the average of 57.99 and fifteen zeros.
    whole = rules.view(rules.coverage, partner={"MEX"}, heading={"9903.82.02"})
    assert round(rules.imports(whole) / 1e9, 2) == 469.14
    assert round(rules.covered_share(whole), 2) == round(10843900974.04 / 469138086335.00 * 100, 2) == 2.31
    assert round(57.9927425 / 16, 2) == 3.62


def test_two_lists_picked_on_the_list_slicer_give_the_apps_overlap_for_a_new_pair(rules, store):
    """China, truck parts (9903.74.08, note 38(i)) and steel, aluminum and copper (9903.82.02, note 16): the slicer
    picks the two lists, in either order, and the measure reads the pair from them with no measure of its own."""
    app = store.list_overlap("CHN", "9903.82.02", "9903.74.08")
    assert app["on_both"] == "second only"      # note 38(h)(1): truck parts are not subject to heading 9903.82.02
    compared = 0
    for group, row in app["groups"].items():
        view = rules.view(rules.overlap, partner={"CHN"}, product_group={group})
        for picked in (["9903.82.02", "9903.74.08"], ["9903.74.08", "9903.82.02"]):
            assert rules.overlap_share(view, picked=picked) == pytest.approx(row["both_share"] * 100, abs=CLOSE)
        on_a = row["second_only_usd"] + row["both_usd"]                   # A is 9903.74.08, the lower number
        if on_a:
            assert rules.overlap_share(view, "list_a_usd", picked=["9903.82.02", "9903.74.08"]) == \
                pytest.approx(row["both_usd"] / on_a * 100, abs=CLOSE)
        compared += 1
    assert compared == len(app["groups"]) >= 2
    whole = rules.view(rules.overlap, partner={"CHN"})
    assert rules.overlap_share(whole, picked=["9903.74.08"]) is None            # one list picked, many pairs
    metals = next(r for r in rules.view(whole, product_group={"Metals"})
                  if (r["heading_a"], r["heading_b"]) == ("9903.74.08", "9903.82.02") and r["as_of"] == rules.overlap_date())
    assert rules.overlap_share(rules.view(whole, product_group={"Metals"}), picked=["9903.74.08", "9903.82.02"]) == \
        pytest.approx(metals["both_usd"] / metals["imports_usd"] * 100)


def test_an_average_of_shares_would_be_a_different_and_wrong_figure(rules):
    """China under heading 9903.88.03 (list 3 of section 301): the dollar-weighted share of all its groups and the
    plain average of the 16 group shares, as HOW_IT_WORKS.md quotes them. The measure reads the newest coverage
    date, so the average is taken over that date's 16 rows, not over every date the mart keeps. By hand:
    $105,877,110,962 of $437,963,601,747 is 24.17%; the 16 shares add up to 6.6661, and 6.6661 / 16 is 41.66%."""
    view = rules.view(rules.coverage, partner={"CHN"}, heading={"9903.88.03"})
    weighted = rules.covered_share(view)
    newest = [r for r in view if r["as_of"] == rules.coverage_date()]
    average = sum(float(r["covered_share"]) for r in newest) / len(newest) * 100
    assert len(newest) == 16 and (round(weighted, 2), round(average, 2)) == (24.17, 41.66)


def test_measures_with_more_than_one_heading_or_pair_in_view_are_blank(rules):
    """Each heading's rows repeat its group's imports, so adding two headings would count the imports twice."""
    view = rules.view(rules.coverage, partner={"CAN"}, product_group={"Metals"})
    assert len({r["heading"] for r in view}) == 15
    assert rules.covered_share(view) is None and rules.listed_duty(view) is None and rules.imports(view) is None
    assert rules.overlap_share(rules.view(rules.overlap, partner={"CAN"})) is None


WINDOWS = {"all months": ClaimsRules.all_months, "latest 12 months": ClaimsRules.latest_12_months,
           "weighted": ClaimsRules.weighted}


def test_the_window_measures_state_the_marts_rules_in_dax(model):
    measures = model.tables["tableau_usmca_claims"].measures
    dax = {name: m["expression"] for name, m in measures.items()}
    assert dax["Claims scope"] == 'SELECTEDVALUE ( tableau_usmca_claims[scope], "note52" )'
    for name in ("Claimed share, all months (%)", "Claimed share, latest 12 months (%)", "Claimed share, weighted (%)"):
        assert "REMOVEFILTERS ( powerbi_dates )" in dax[name] and "REMOVEFILTERS ( tableau_usmca_claims[month] )" in dax[name]
        assert "tableau_usmca_claims[scope] = Scope" in dax[name]
    assert "tableau_usmca_claims[month] > EDATE ( Last, -12 )" in dax["Claimed share, latest 12 months (%)"]
    assert "POWER ( 0.5, DATEDIFF ( tableau_usmca_claims[month], Last, MONTH ) / 6 )" in dax["Claimed share, weighted (%)"]
    # The weight is the one of the dbt macro the mart uses (warehouse/macros/month_windows.sql).
    macro = (ROOT / "warehouse" / "macros" / "month_windows.sql").read_text()
    assert "{% macro half_life() -%}6{%- endmacro %}" in macro and "power(0.5, {{ months_back }} / {{ half_life() }}" in macro
    assert '"latest 12 months"' in model.tables["usmca_claimed_share_recent"].measures["Claimed share, mart (%)"]["expression"]


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
@pytest.mark.parametrize("scope", ["note52", "all", "9903.82.02", "9903.74.08"])
def test_each_window_measure_gives_the_marts_share_by_group_and_over_all_groups(claims, iso3, scope):
    """The measures read the monthly fact; the mart weighs each code's months and adds the codes up. The two
    agree within 0.01 points for every group and over all of a partner's groups (dollars over dollars)."""
    compared = 0
    for window, rule in WINDOWS.items():
        mart = [r for r in claims.recent if (r["partner"], r["scope"], r["window_name"]) == (iso3, scope, window)]
        assert len(mart) in (15, 16)                  # Fuels lie wholly on note 52's lists: no trade off them
        for row in mart:
            view = [r for r in claims.claims if (r["partner_iso3"], r["product_group"]) == (iso3, row["product_group"])]
            assert rule(claims, view, scope) == pytest.approx(float(row["claimed_share"]) * 100, abs=CLOSE)
            compared += 1
        whole = [r for r in claims.claims if r["partner_iso3"] == iso3]
        by_mart = sum(r["claimed_usd"] for r in mart) / sum(r["imports_usd"] for r in mart) * 100
        assert rule(claims, whole, scope) == pytest.approx(by_mart, abs=CLOSE)
        assert claims.mart_share([r for r in claims.recent if r["partner"] == iso3], window, scope) == \
            pytest.approx(by_mart, abs=1e-9)
    assert compared >= 45


def test_canada_and_mexico_over_all_groups_off_note_52s_lists():
    """From the claims fact, the figures of the report page (no slicer: scope note52, which leaves out note 52's
    lists, the eight entries of it that name a single 10-digit line, and the car and wood lines, read by 10-digit
    number in the 13 chapters of usmca_line_chapters and off each code's listed line share elsewhere), in percent:

                    all months   latest 12 months   weighted   April 2025   December 2025   October 2026
        Canada         80.63          79.29           78.56       78.93         86.17           72.89
        Mexico         78.31          76.21           76.55       78.99         78.71           75.94

    Both fell, Canada most: the latest 12 months sit below the 19 pooled; Canada's weighted window lower still,
    Mexico's a little above its latest 12, its October 2026 being claimed more than the months before it. (With the
    cars in, before the 10-digit claims: Canada 72.78, 71.38, 70.05; Mexico 70.26, 68.46, 67.98. Read by line in
    chapters 44, 87 and 94 alone, before the steel, aluminum and truck chapters were: Canada 80.72, 79.39, 78.69;
    Mexico 78.42, 76.35, 76.69. With the 13 chapters alone by line and the single-line entries left in: Canada 80.71,
    79.38, 78.67; Mexico 78.44, 76.37, 76.70. With the claims of the codes note 52 lists in part spread over each code's
    dollars outside the 13 chapters, Canada's October 2026 was 72.90 and Mexico's December 2025 78.70.)"""
    rules = ClaimsRules(read_csv(EXPORTS / "tableau_usmca_claims.csv"),
                        read_csv(DATA / "history" / "usmca_claimed_share_recent.csv"))
    expected = {"CAN": (80.63, 79.29, 78.56, 78.93, 86.17, 72.89), "MEX": (78.31, 76.21, 76.55, 78.99, 78.71, 75.94)}
    for iso3, figures in expected.items():
        view = [r for r in rules.claims if r["partner_iso3"] == iso3]
        months = [rules.claimed_share([r for r in view if r["month"] == datetime.date(*m, 1)])
                  for m in ((2025, 4), (2025, 12), (2026, 10))]
        assert tuple(round(x, 2) for x in [rules.all_months(view), rules.latest_12_months(view),
                                           rules.weighted(view), *months]) == figures
    assert rules.latest_claims_month() == datetime.date(2026, 10, 1)


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
@pytest.mark.parametrize("heading", ["9903.74.08", "9903.82.02"])
def test_the_claims_measures_on_a_list_scope_follow_the_country_page(claims, store, iso3, heading):
    """With the truck parts (9903.74.08) or the steel and aluminum derivatives (9903.82.02) chosen on the country
    page, the USMCA condition is read on the trade off that list, every line of the 13 chapters of
    usmca_line_chapters on or off it by its own number. The claims measures with that scope on the slicer, over
    all of the partner's groups, give the claimed share the page shows under each window within 0.01 points."""
    from tariffatlas import analysis
    result = analysis.analyse(store, iso3, draws=50, list_heading=heading)
    windows = {w["window"]: w for w in result["usmca_windows"]}
    view = [r for r in claims.claims if r["partner_iso3"] == iso3]
    for window, rule in WINDOWS.items():
        assert rule(claims, view, heading) == pytest.approx(windows[window]["share"] * 100, abs=CLOSE), window


def test_mexico_off_the_truck_parts_by_window():
    """Mexico, off the truck parts list (scope 9903.74.08), in percent: all months 83.00, latest 12 months 80.71,
    weighted 80.20. (Before the truck-parts chapters were read by line, the latest 12 months gave 80.49.)"""
    rules = ClaimsRules(read_csv(EXPORTS / "tableau_usmca_claims.csv"),
                        read_csv(DATA / "history" / "usmca_claimed_share_recent.csv"))
    view = [r for r in rules.claims if r["partner_iso3"] == "MEX"]
    assert tuple(round(f(rules, view, "9903.74.08"), 2) for f in WINDOWS.values()) == (83.00, 80.71, 80.20)


def test_canadas_transport_equipment_worked_by_hand_from_the_monthly_files(claims):
    """Canada, Transportation (HS 86 to 89), which note 52's lists do not touch, so scope note52 is the group off the
    passenger-vehicle list. Summed by hand from data/census/usmca_monthly/ (chapters 86, 88 and 89) and
    data/census/usmca_monthly_hts10/ (chapter 87, without the lines heading 9903.94.01 names; claimed: program S or
    S+ on a rate provision that is not dutiable): the latest 12 months, November 2025 to October 2026, hold
    $17,802,067,575 claimed of $25,042,157,076, 71.09%; all 19 months $29,330,500,719 of $39,564,999,046, 74.13%;
    weighted 70.51%. The measures follow the mart within 0.01 points (test above); here they give it exactly."""
    view = [r for r in claims.claims if (r["partner_iso3"], r["product_group"]) == ("CAN", "Transportation")]
    assert claims.latest_12_months(view) == pytest.approx(17802067575 / 25042157076 * 100, abs=1e-6)
    assert claims.all_months(view) == pytest.approx(29330500719 / 39564999046 * 100, abs=1e-6)
    assert round(claims.weighted(view), 2) == 70.51
    mart = claims.mart_share([r for r in claims.recent if (r["partner"], r["product_group"]) == ("CAN", "Transportation")])
    assert claims.latest_12_months(view) == pytest.approx(mart, abs=CLOSE)


# 3. The exported files.

@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    pytest.importorskip("dbt.cli.main")
    import warehouse
    folder = tmp_path_factory.mktemp("powerbi")
    shutil.copytree(DATA / "history", folder / "history")
    warehouse.record(history_dir=folder / "history", powerbi_dir=folder / "powerbi")
    return folder


def test_the_exported_files_are_the_ones_dbt_rebuilds(rebuilt):
    import warehouse
    assert sorted(p.name for p in EXPORTS.glob("*.csv")) == sorted("%s.csv" % m for m in warehouse.POWERBI_TABLES)
    for path in EXPORTS.glob("*.csv"):
        assert (rebuilt / "powerbi" / path.name).read_bytes() == path.read_bytes(), path.name
    for name in ("scenario_list_coverage.csv", "list_pair_overlap.csv", "list_triple_overlap.csv",
                 "list_set_overlap.csv", "list_set_rates.csv", "usmca_claimed_share_recent.csv",
                 "partner_measures_on_us.csv"):
        assert (rebuilt / "history" / name).read_bytes() == (DATA / "history" / name).read_bytes(), name


def test_each_exported_file_is_sorted_by_a_key_dbt_tests_unique():
    import warehouse
    unique = dbt_unique_keys()
    for model_name, keys in warehouse.POWERBI_TABLES.items():
        rows = read_csv(EXPORTS / ("%s.csv" % model_name))
        assert [tuple(r[k] for k in keys) for r in rows] == sorted(tuple(r[k] for k in keys) for r in rows)
        assert len({tuple(r[k] for k in keys) for r in rows}) == len(rows)
        assert len(keys) > 1 or (model_name, keys[0]) in unique


# The app.

def test_the_what_changed_page_offers_the_project_with_its_files(browser, client):
    page = browser.text("/changes")
    assert '<a href="/download/tariff_history_powerbi.zip">' in page
    response = client.get("/download/tariff_history_powerbi.zip")
    assert response.status_code == 200 and "attachment" in response.headers["Content-Disposition"]
    archive = zipfile.ZipFile(io.BytesIO(response.get_data()))
    names = set(archive.namelist())
    project = {p.relative_to(ROOT).as_posix() for p in POWERBI.rglob("*") if p.is_file()}
    assert project <= names and "powerbi/TariffHistory.pbip" in names
    assert {"data/powerbi/tableau_rates.csv", "data/powerbi/powerbi_dates.csv",
            "data/history/scenario_list_coverage.csv", "data/history/list_pair_overlap.csv",
            "data/history/list_triple_overlap.csv", "data/history/list_set_overlap.csv",
            "data/history/list_set_rates.csv",
            "data/powerbi/tableau_usmca_claims.csv", "data/history/usmca_claimed_share_recent.csv"} <= names
    assert archive.read("data/powerbi/tableau_rates.csv") == (EXPORTS / "tableau_rates.csv").read_bytes()
    # Every file the model reads in CSV mode is in the download, where DataFolder will find it.
    for table in tmdl.read(DEFINITION).tables.values():
        if csv_file(table):
            assert csv_file(table).relative_to(ROOT).as_posix() in names, table.name
    assert client.get("/download/tariff_history_powerbi.zip").get_data() == response.get_data()


def test_the_duty_on_chosen_lists_gives_the_two_list_measure_for_every_pair_and_column_1_rate(sets, rules):
    """For two lists the measure must be 'Duty on two lists (points)' of the same pair, the EU drones' cap included
    (9903.08.24, 15 in all with column 1, before car parts' 15 in all for Germany): for every pair of the set mart
    that reaches Germany, Japan or China, group by group, at column 1 rates of 0, 2.5 and 20."""
    compared = 0
    for iso3 in ("DEU", "JPN", "CHN"):
        for name in sorted({r["list_set"] for r in sets.rows if r["partner"] == iso3 and r["lists"] == "2"}):
            a, b = name.split()
            for group in sorted({r["product_group"] for r in sets.rows if r["partner"] == iso3 and r["list_set"] == name}):
                for column_1 in (0.0, 2.5, 20.0):
                    two = rules.duty_two_lists(rules.view(rules.overlap, partner={iso3}, product_group={group}),
                                               picked=[b, a], column_1=column_1)
                    got = sets.duty(Rules.view(sets.rows, partner={iso3}, product_group={group}), picked=[b, a],
                                    column_1=column_1)
                    assert got == pytest.approx(two, abs=CLOSE), (iso3, name, group, column_1)
                    compared += 1
    assert compared > 100
    assert any(r["cap_heading"] == "9903.08.24" for r in sets.rows if r["partner"] == "DEU")


# The What-if parameters 'Condition share' and 'Claimed heading' (issue 113) ----------------------------------------

def test_the_condition_share_and_the_claimed_heading_are_what_if_parameters(model):
    share = model.tables["Condition share"]
    assert share.partitions["Condition share"]["source"] == "GENERATESERIES ( 0, 100, 1 )"
    assert "extendedProperty ParameterMetadata" in share.columns["Condition share"]
    assert share.measures["Condition share (%)"]["expression"] == "SELECTEDVALUE ( 'Condition share'[Condition share], 100 )"
    claimed = model.tables["Claimed heading"]
    source = " ".join(claimed.partitions["Claimed heading"]["source"].split())
    assert 'DATATABLE ( "Claimed heading", STRING, { { "higher" }, { "lower" } } )' in source
    assert 'SELECTCOLUMNS ( tableau_lists, "Claimed heading", tableau_lists[heading] )' in source
    assert claimed.measures["Heading claimed"]["expression"] == \
        'SELECTEDVALUE ( \'Claimed heading\'[Claimed heading], "higher" )'
    for table, measure in (("scenario_list_coverage", "Listed duty, certified (points)"),
                           ("scenario_list_coverage", "Listed duty, uncertified (points)"),
                           ("list_pair_overlap", "Duty on two lists (points)"),
                           ("list_set_overlap", "Duty on chosen lists (points)")):
        assert "[Condition share (%)] / 100" in model.tables[table].measures[measure]["expression"]
    for table, measure in (("list_pair_overlap", "Duty on two lists (points)"),
                           ("list_triple_overlap", "Duty on three lists (points)"),
                           ("list_set_overlap", "Duty on chosen lists (points)")):
        assert "VAR Claim = [Heading claimed]" in model.tables[table].measures[measure]["expression"]
    assert STATED == {"9903.08.23", "9903.08.24", "9903.74.09", "9903.91.12", "9903.91.14"}


def app_listed_duty(fields):
    """The app's list duty on a group in points of its imports: each slice's share times its rate (list_slices where
    the list's goods are not all charged at one rate), else list_share times list_points."""
    if not fields:
        return 0.0
    if "list_slices" in fields:
        return sum(share * rate * 100 for share, rate, _ in fields["list_slices"])
    return fields["list_share"] * fields["list_points"]


def test_the_listed_duty_of_a_stated_list_follows_the_share_as_the_app_does(rules, store):
    """The UK's certified drones (9903.08.23, + 10) and Germany's (9903.08.24, 15% in all) alone, at 0%, 40% and 100%
    certified and under each claim, group by group: 'Listed duty (points)' against the app's list duty, within 0.01
    points; its certified and uncertified parts against the app's certified slice and paired slice. A list with no
    condition is not moved by the share."""
    compared = 0
    for iso3, heading in (("GBR", "9903.08.23"), ("DEU", "9903.08.24")):
        for percent in (0, 40, 100):
            for claim in ("higher", "lower"):
                part = dict(analysis.list_part(store, iso3, heading, stated=True, share=percent / 100), claim=claim)
                for group in part["groups"]:
                    view = rules.view(rules.coverage, partner={iso3}, product_group={group}, heading={heading})
                    fields = analysis.list_fields(part, group, None)
                    app = app_listed_duty(fields)
                    assert rules.listed_duty(view, share=percent, claim=claim) == pytest.approx(app, abs=CLOSE), \
                        (iso3, percent, claim, group)
                    paired = fields.get("paired_rate_share", 0.0) * 100 if fields else 0.0
                    assert rules.listed_uncertified(view, share=percent, claim=claim) == \
                        pytest.approx(paired, abs=CLOSE)
                    assert rules.listed_certified(view, share=percent) == pytest.approx(app - paired, abs=CLOSE)
                    compared += 1
    assert compared == 2 * 3 * 2 * 16
    # Germany's cars (9903.94.01, no condition) pay the same at any share.
    view = rules.view(rules.coverage, partner={"DEU"}, product_group={"Transportation"}, heading={"9903.94.01"})
    assert rules.listed_duty(view, share=0) == rules.listed_duty(view)
    assert rules.listed_uncertified(view, share=0) == 0.0


def test_the_uk_drones_split_into_certified_and_uncertified_points_by_hand(rules):
    """The UK's transport equipment, 9903.08.23, 40% certified: $2,222,032,570.00 listed of $11,314,039,162.00 of
    imports; the certified part 0.4 x 2,222,032,570.00 x 10 points, the uncertified 0.6 x 2,222,032,570.00 at
    9903.08.21's 100 (higher) or, claiming the lower, at paired_points_lower 99.99395226 (the $179,177 of 8806.21,
    .22, .23 and .92 at 9903.08.22's 25 instead):

        certified    0.4 x 2,222,032,570.00 x 10 / 11,314,039,162.00          = 0.79 points
        uncertified  0.6 x 2,222,032,570.00 x 100 / 11,314,039,162.00         = 11.78 points
        total                                                                  = 12.57 points (1,422,100,844.80 USD)
    """
    view = rules.view(rules.coverage, partner={"GBR"}, product_group={"Transportation"}, heading={"9903.08.23"})
    (row,) = [r for r in view if r["as_of"] == rules.coverage_date()]
    assert (row["imports_usd"], row["covered_usd"], row["paired_usd"]) == (11314039162.0, 2222032570.0, 2222032570.0)
    imports = 11314039162.0
    assert rules.listed_certified(view, share=40) == pytest.approx(0.4 * 2222032570.0 * 10 / imports, abs=1e-9)
    assert rules.listed_uncertified(view, share=40) == pytest.approx(0.6 * 2222032570.0 * 100 / imports, abs=1e-9)
    assert round(rules.listed_duty(view, share=40), 2) == 12.57
    assert round(rules.listed_duty(view, share=40) * imports / 100, 2) == 1422100844.80
    lower = rules.listed_uncertified(view, share=40, claim="lower")
    assert lower == pytest.approx(0.6 * 2222032570.0 * row["paired_points_lower"] / imports, abs=1e-9)
    assert round((rules.listed_certified(view, share=40) + lower) * imports / 100, 2) == 1422020215.15


def test_the_uk_cars_within_and_beyond_the_quota_follow_the_app(rules, store):
    """The UK's passenger vehicles and light trucks, 9903.94.01 (+ 25), with the quota of 9903.94.31 (+ 7.5 within
    100,000 vehicles a year and 25,000 a quarter, note 33(i), filled month by month): of $6,574,280,137.00 listed,
    $6,573,183,504.00 within the quota (2026's fill: every car within). 'Listed duty, certified (points)' over the
    $11,314,039,162.00 the UK sold in transport equipment:

        (6,573,183,504.00 x 7.5 + (6,574,280,137.00 - 6,573,183,504.00) x 25) / 11,314,039,162.00 = 4.36 points

    which is the app's list duty on the group to 0.01 points; 2025's months alone gave 6.21, and 25 on all of it would
    be 14.53."""
    view = rules.view(rules.coverage, partner={"GBR"}, product_group={"Transportation"}, heading={"9903.94.01"})
    want = (6573183504.00 * 7.5 + (6574280137.00 - 6573183504.00) * 25) / 11314039162.00
    assert rules.listed_duty(view) == pytest.approx(want, abs=1e-9) and round(want, 2) == 4.36
    assert round(6574280137.00 * 25 / 11314039162.00, 2) == 14.53
    assert rules.listed_uncertified(view) == 0.0
    part = analysis.list_part(store, "GBR", "9903.94.01")
    for group in part["groups"]:
        fields = analysis.list_fields(part, group, None)
        view = rules.view(rules.coverage, partner={"GBR"}, product_group={group}, heading={"9903.94.01"})
        assert rules.listed_duty(view) == pytest.approx(app_listed_duty(fields), abs=CLOSE), group


def test_the_duty_on_two_lists_follows_the_drone_share_and_the_claimed_heading_as_the_app_does(rules, store):
    """'Duty on two lists (points)' followed in Python against the app's slices (analysis.list_fields), group by
    group, within 0.01 points: the certified drones with the car parts list for the UK and Germany at 0%, 40% and
    100% certified (the pairs the mart holds, by Proclamation 11055), and passenger vehicles against trucks
    (9903.74.01 and 9903.94.01, one of the two) for Japan and Germany under each claim. Each group's old rate is the
    column 1 rate chosen, so that the EU's and Japan's 15% in all are charged only above it, as in the app."""
    compared = 0
    cases = [(iso3, (drone, "9903.94.05"), percent, "higher") for iso3, drone in (("GBR", "9903.08.23"),
                                                                                  ("DEU", "9903.08.24"))
             for percent in (0, 40, 100)]
    cases += [(iso3, ("9903.74.01", "9903.94.01"), 100, claim) for iso3 in ("JPN", "DEU")
              for claim in ("higher", "lower", "9903.74.01", "9903.94.01")]
    # The UK's drones under the lower claim, and its cars, whose quota (9903.94.31) is on one list of the pair.
    cases += [("GBR", ("9903.08.23", "9903.94.05"), 40, "lower")]
    cases += [("GBR", headings, 100, claim) for headings in (("9903.94.01", "9903.94.05"), ("9903.74.01", "9903.94.01"))
              for claim in ("higher", "lower")]
    for iso3, headings, percent, claim in cases:
        rates = {row["group"]: analysis.usable_rate(row)[0] for row in store.table("USA", iso3).products()}
        first, second = (analysis.list_part(store, iso3, h, stated=True, share=percent / 100) for h in headings)
        pair = analysis.list_pair(store, iso3, first, second)
        for group in pair["groups"]:
            old = rates.get(group)
            app = analysis.list_fields(first, group, old, second, pair, claim) if old is not None else {}
            if not app or not app["union_share"]:
                continue
            want = sum(part * rate * 100 for part, rate, _ in app["list_slices"]) / app["union_share"]
            view = rules.view(rules.overlap, partner={iso3}, product_group={group})
            got = rules.duty_two_lists(view, picked=list(headings)[::-1], column_1=old, claim=claim, share=percent)
            assert got == pytest.approx(want, abs=CLOSE), (iso3, headings, percent, claim, group)
            compared += 1
    # drone pairs: two partners, three shares, six groups; trucks: two partners x four claims; the UK's drones at
    # the lower claim in six groups; its two pairs with the car list under two claims, seven groups over the two.
    assert compared == 2 * 3 * 6 + 2 * 4 + 6 + 2 * 7


# Partner measures against US goods notified to the WTO (issue 135) ---------------------------------------------------

@pytest.fixture(scope="module")
def partner_rules():
    return PartnerRules(read_csv(DATA / "history" / "partner_measures_on_us.csv"), read_csv(EXPORTS / "tableau_rates.csv"))


def test_the_notified_duty_is_summed_per_notice_and_added_to_the_wits_rate_in_dax(model):
    measures = {name: m["expression"] for table in model.tables.values() for name, m in table.measures.items()}
    assert measures["Share of US goods listed (%)"] == "DIVIDE ( [US exports listed (USD)], [US exports (USD)] ) * 100"
    notified = measures["Notified extra duty (points)"]
    assert "SUMX (" in notified and "VALUES ( partner_measures_on_us[symbol] )" in notified
    assert "SUM ( partner_measures_on_us[extra_duty_usd] )" in notified
    assert "SUM ( partner_measures_on_us[exports_usd] )" in notified
    rate = measures["Rate on US goods with the notified duty (%)"]
    assert 'tableau_rates[partner_iso3] = "USA"' in rate and "MAX ( tableau_rates[ahs_weighted] )" in rate
    assert "Applied + [Notified extra duty (points)]" in rate
    for name in ("measures_partner", "measures_group", "measures_notice"):
        assert model.relationships[name]["fromColumn"].startswith("partner_measures_on_us.")


def test_the_rate_with_the_notified_duty_matches_the_app_for_every_partner_and_group(partner_rules, store):
    """For every partner with a mart row and every group of the country page, the measure equals the page's total
    (WITS plus the points of the rated notices) within 0.01 points; where no rated notice reaches the group, the WITS
    rate alone, as on the page."""
    from tariffatlas import measures
    from tariffatlas.web import mapdata
    compared = 0
    for iso3 in sorted({r["partner"] for r in partner_rules.rows}):
        page = measures.view(store, iso3)
        for row in page["rows"]:
            expected = row["total"] if row["total"] is not None else row["applied"]
            got = partner_rules.with_notified(iso3, row["group"])
            if expected is None:
                assert got is None, (iso3, row["group"])
                continue
            assert got == pytest.approx(expected, abs=CLOSE), (iso3, row["group"])
            compared += 1
        app = mapdata.value(store, "on_us_notified", iso3)["value"]
        dax = partner_rules.with_notified(iso3, "All Products")
        assert (app is None and dax is None) or dax == pytest.approx(app, abs=CLOSE), iso3
    assert compared > 27 * 10


def test_a_partner_with_no_listed_notice_gets_the_wits_rate_in_both(partner_rules, store):
    from tariffatlas.web import mapdata
    for iso3 in ("GBR", "IND", "JPN", "CAN", "CHN"):
        app = mapdata.value(store, "on_us_notified", iso3)
        assert app["value"] == mapdata.value(store, "on_us", iso3)["value"]
        assert partner_rules.with_notified(iso3, "All Products") == pytest.approx(app["value"], abs=CLOSE)


def test_the_share_listed_per_notice_is_the_marts_covered_share(partner_rules):
    """The measure reads the newest date of the mart (since 16 December 2026 the EU's share line by line); the rows
    of earlier dates, kept with their 6-digit share, are not what it shows."""
    newest = partner_rules.measures_date()
    for r in [x for x in partner_rules.rows if x["as_of"] == newest]:
        view = [x for x in partner_rules.rows if (x["partner"], x["product_group"], x["symbol"])
                == (r["partner"], r["product_group"], r["symbol"])]
        assert partner_rules.share(view) == pytest.approx(float(r["covered_share"]), abs=CLOSE)
    two = [r for r in partner_rules.rows if r["partner"] == "DEU" and r["product_group"] == "All Products"]
    assert len({r["symbol"] for r in two}) == 3 and partner_rules.exports(two) is None     # one notice only


def test_the_us_side_share_and_the_gap_follow_the_country_page_for_every_partner_group_and_notice(
        model, partner_rules, store):
    """Issue 162: 'Share of US goods listed, US side (%)' and 'Gap between the sides (points)' equal what the country
    page shows in its column "share listed, US side (gap in points)" within 0.01 points, for every EU member, every
    group with a row and every notice with a product list."""
    from tariffatlas import measures
    model_measures = {name: m["expression"] for table in model.tables.values() for name, m in table.measures.items()}
    assert model_measures["Share of US goods listed, US side (%)"] == (
        "DIVIDE ( [US exports listed, US side (USD)], [US exports (USD)] ) * 100")
    assert "SUM ( partner_measures_on_us[listed_usd_us] )" in model_measures["US exports listed, US side (USD)"]
    assert model_measures["Gap between the sides (points)"] == (
        "[Share of US goods listed, US side (%)] - [Share of US goods listed (%)]")
    compared = 0
    for iso3 in sorted({r["partner"] for r in partner_rules.rows}):
        page = measures.view(store, iso3)
        for group in page["rows"]:
            for cell in group["notices"]:
                if not cell:
                    continue
                view = [r for r in partner_rules.rows
                        if (r["partner"], r["product_group"], r["symbol"]) == (iso3, group["group"], cell["symbol"])]
                assert partner_rules.share_us(view) == pytest.approx(cell["covered_share_us"], abs=CLOSE)
                assert partner_rules.gap(view) == pytest.approx(cell["share_gap"], abs=CLOSE)
                compared += 1
    assert compared == 1374
    # Germany's optical fibres group under Suppl.2: 6.88% on the US side, 0.33 points above the partner side.
    misc = [r for r in partner_rules.rows if (r["partner"], r["product_group"], r["symbol"])
            == ("DEU", "Miscellaneous", "G/L/1237/Suppl.2")]
    assert round(partner_rules.share_us(misc), 2) == 6.88 and round(partner_rules.gap(misc), 2) == 0.33


# The UK's car quota filled month by month.

def test_the_quota_measures_sum_the_months_and_divide_the_sums_in_dax(model):
    measures = model.tables["tableau_quota_fill"].measures
    assert measures["Quota cars within"]["expression"] == "SUM ( tableau_quota_fill[within_vehicles] )"
    share = measures["Quota share within (%)"]["expression"]
    assert "DIVIDE ( SUM ( tableau_quota_fill[within_usd] ), SUM ( tableau_quota_fill[census_usd] ) ) * 100" in share
    duty = measures["Quota duty (USD)"]["expression"]
    assert "tableau_quota_fill[within_usd] * tableau_quota_fill[quota_points] / 100" in duty
    assert "tableau_quota_fill[beyond_usd] * tableau_quota_fill[list_points] / 100" in duty
    assert model.relationships["quota_fill_partner"]["toColumn"] == "tableau_countries.country_iso3"


def test_the_new_quota_measures_mark_the_months_and_the_date_in_dax(model):
    measures = model.tables["tableau_quota_fill"].measures
    assert measures["Quota figures run to"]["expression"] == "MAX ( tableau_quota_fill[actual_through] )"
    used = measures["Quota year used (%)"]["expression"]
    assert "DIVIDE ( SUM ( tableau_quota_fill[within_vehicles] ), MAX ( tableau_quota_fill[annual_limit] ) ) * 100" in used
    room = measures["Quota room used (%)"]["expression"]
    assert "HASONEVALUE ( tableau_quota_fill[quarter] )" in room
    assert "DIVIDE ( SUM ( tableau_quota_fill[within_vehicles] ), MAX ( tableau_quota_fill[room] ) ) * 100" in room
    assert 'tableau_quota_fill[basis] = "actual"' in measures["Quota cars, actual months"]["expression"]
    columns = model.tables["tableau_quota_fill"].columns
    assert {"basis", "source_year", "actual_through", "annual_limit"} <= set(columns)


def test_the_quota_measures_by_quarter_and_year_follow_the_mart_and_the_country_page(store):
    """2026, the quota's own year: January to October Census's own counts (79,181 cars), November and December 2025's
    standing in (4,880 and 10,061). Every quarter stays within its room, so over the year the measures give 94,122
    cars within, none beyond and 100.00% of the dollars within, the share the country page charges at 7.5 points; the
    duty is $6,895,152,709 x 7.5% = $517,136,453.175. 'Quota year used (%)' 94,122 / 100,000 = 94.12 (79.18 on the
    actual months alone); 'Quota room used (%)' by quarter 22,115 / 25,000 = 88.46, 23,411 / 25,000 = 93.64,
    23,962 / 27,885 = 85.93 and 24,634 / 26,589 = 92.65; the figures run to 2026-10-31. Each is the country page's
    figure (store.quota_year) within 0.01 points."""
    quota = QuotaRules(read_csv(EXPORTS / "tableau_quota_fill.csv"))
    year = quota.rows
    assert (quota.within(year), quota.beyond(year), quota.actual_cars(year)) == (94122, 0, 79181)
    assert round(quota.share(year), 2) == 100.0
    assert quota.duty(year) == pytest.approx(6895152709 * 0.075, abs=0.01) == 517136453.175
    assert quota.figures_to(year) == datetime.date(2026, 10, 31)
    assert quota.room_used(year) is None
    actual = [r for r in year if r["basis"] == "actual"]
    assert round(quota.year_used(year), 2) == 94.12 and round(quota.year_used(actual), 2) == 79.18
    by_quarter = {q: [r for r in year if r["quarter"] == q] for q in (1, 2, 3, 4)}
    assert [round(quota.room_used(v), 2) for v in by_quarter.values()] == [88.46, 93.64, 85.93, 92.65]
    # The country page's figures: the same within 0.01 points, quarter by quarter and over the year.
    page = store.quota_year("GBR", "9903.94.31")
    assert page["actual_through"] == quota.figures_to(year) and page["actual_vehicles"] == quota.actual_cars(year)
    assert abs(page["year_used"] - quota.year_used(year)) < 0.01
    assert abs(page["within_share"] - quota.share(year)) < 0.01
    for q in page["quarters"]:
        assert abs(q["used"] - quota.room_used(by_quarter[q["quarter"]])) < 0.01, q["quarter"]
    assert [q["basis"] for q in page["quarters"]] == ["actual", "actual", "actual", "part actual"]
    # The country page's list part takes the same share: within over listed dollars on the quota's codes.
    row = analysis.list_part(store, "GBR", "9903.94.01")["groups"]["Transportation"]
    assert row["within_quota_usd"] / row["quota_usd"] == pytest.approx(quota.share(year) / 100, abs=1e-8)


# The bound rates by group from the bound rate of every tariff line.

@pytest.fixture(scope="module")
def bound_rules():
    return BoundRules(read_csv(DATA / "history" / "bound_rates_by_group.csv"))


def test_the_trade_weighted_overhang_divides_sums_in_dax(model):
    measures = model.tables["bound_rates_by_group"].measures
    bound = measures["Bound, trade-weighted (%)"]["expression"]
    assert "SUMX ( Rows, bound_rates_by_group[bound_weighted] * bound_rates_by_group[weighted_usd] )" in bound
    assert "SUMX ( Rows, bound_rates_by_group[weighted_usd] )" in bound
    assert 'bound_rates_by_group[product_group] <> "All Products"' in bound
    applied = measures["MFN on US goods, weighted (%)"]["expression"]
    assert "bound_rates_by_group[mfn_weighted_us] * bound_rates_by_group[us_imports_kusd]" in applied
    overhang = measures["Overhang, trade-weighted (points)"]["expression"]
    assert "Bound >= Applied && PerUnit <= 0.1 * Matched" in overhang and "Bound - Applied" in overhang
    for name in ("bound_place", "bound_group"):
        assert model.relationships[name]["fromColumn"].startswith("bound_rates_by_group.")


def test_the_bound_measures_give_the_marts_figures_for_every_place_and_group(bound_rules, store):
    """For each of the 646 rows of the newest date, one place and one group in view: the measures are the mart's
    columns, and the app's country table (store.bound_by_line) shows the same within 0.01."""
    newest = [r for r in bound_rules.rows if r["as_of"] == bound_rules.date()]
    assert len(newest) == 646
    for row in newest:
        view = [row]
        for got, want in ((bound_rules.bound_weighted(view), row["bound_weighted"]),
                          (bound_rules.bound_simple(view), row["bound_simple"]),
                          (bound_rules.overhang_weighted(view), row["overhang_weighted"])):
            assert (got is None and want is None) or got == pytest.approx(want, abs=1e-6), (row["place"], row)
        app = {r["product_group"]: r for r in store.bound_by_line(row["place"])}[row["product_group"]]
        assert (app["overhang_weighted"] is None) == (row["overhang_weighted"] is None)
        if app["overhang_weighted"] is not None:
            assert app["overhang_weighted"] == pytest.approx(bound_rules.overhang_weighted([row]), abs=0.01)


def test_the_measures_with_equivalents_give_the_marts_figures_and_switzerlands_by_hand(model, bound_rules):
    """The four measures of the duties per 100 kg, one place and one group in view, are the mart's columns on every
    row of the newest date; a place with no equivalent (Australia) gets its plain trade-weighted bound rate back and a
    zero share. Switzerland, all products: the measures give 31.01% of its US goods with an equivalent, 27.17% on a
    fallback weight, a bound rate of 0.22% with them against WITS's 0.58% on US goods, so no room; Food Products have
    3.85 points of room with them, where without them the group had no trade-weighted overhang at all."""
    measures = model.tables["bound_rates_by_group"].measures
    assert "100 * SUMX ( Rows, bound_rates_by_group[ave_usd] )" in \
        measures["US goods with an equivalent per 100 kg (%)"]["expression"]
    assert "Unconverted <= 0.1 * Matched" in measures["Overhang with equivalents, trade-weighted (points)"]["expression"]
    newest = [r for r in bound_rules.rows if r["as_of"] == bound_rules.date()]
    for row in newest:
        view = [row]
        assert bound_rules.ave_share(view) == pytest.approx(100 * (row["ave_usd"] or 0) / row["exports_usd"]
                                                            if row["exports_usd"] else None, abs=1e-6)
        if row["bound_weighted_ave"] is not None:
            assert bound_rules.bound_weighted_ave(view) == pytest.approx(row["bound_weighted_ave"], abs=1e-6)
        got, want = bound_rules.overhang_weighted_ave(view), row["overhang_weighted_ave"]
        if row["bound_weighted_ave"] is not None:
            assert (got is None and want is None) or got == pytest.approx(want, abs=1e-6), (row["place"], row)
    australia = [r for r in newest if r["place"] == "AUS" and r["product_group"] == "All Products"]
    assert bound_rules.ave_share(australia) == 0.0
    assert bound_rules.bound_weighted_ave(australia) == pytest.approx(bound_rules.bound_weighted(australia))
    swiss = {r["product_group"]: [r] for r in newest if r["place"] == "CHE"}
    whole = swiss["All Products"]
    assert round(bound_rules.ave_share(whole), 2) == 31.01 and round(bound_rules.ave_fallback_share(whole), 2) == 27.17
    assert round(bound_rules.bound_weighted_ave(whole), 2) == 0.22 and whole[0]["mfn_weighted_us"] == 0.58
    assert bound_rules.overhang_weighted_ave(whole) is None
    assert round(bound_rules.overhang_weighted_ave(swiss["Food Products"]), 2) == 3.85
    assert swiss["Food Products"][0]["overhang_weighted"] is None


def test_the_eu_with_all_groups_in_view_weighs_its_27_members_dollars(bound_rules):
    """The 27 members share the EU's Schedule; with all of them and the 16 groups in view, the trade-weighted bound
    rate is every line's rate weighted by all 27 members' dollars, and the All Products rows are left out (they
    would count each dollar twice): the same figure as the 27 All Products rows alone."""
    eu = [r for r in bound_rules.rows if r["schedule"] == "EUN" and r["as_of"] == bound_rules.date()]
    assert len({r["place"] for r in eu}) == 27
    groups = [r for r in eu if r["product_group"] != "All Products"]
    totals = [r for r in eu if r["product_group"] == "All Products"]
    assert bound_rules.kept(eu) == groups
    assert bound_rules.bound_weighted(eu) == pytest.approx(bound_rules.bound_weighted(totals), abs=1e-6)
    want = sum(r["bound_weighted"] * r["weighted_usd"] for r in groups if r["bound_weighted"] is not None) / \
        sum(r["weighted_usd"] for r in groups)
    assert bound_rules.bound_weighted(eu) == pytest.approx(want)
    # Germany alone, all products: bound 3.14% on what it buys from the US against WITS's 2.03% (2.29% before the HS
    # correlation put the 25.85% of its US goods under codes the EU's HS2002 Schedule does not print on its lines).
    germany = [r for r in totals if r["place"] == "DEU"]
    assert round(bound_rules.bound_weighted(germany), 2) == 3.14 and bound_rules.mfn_us(germany) == pytest.approx(2.03)
    assert round(bound_rules.overhang_weighted(germany), 2) == 1.11


def test_the_matched_shares_follow_the_apps_sqlite_walk_within_a_hundredth(model, bound_rules, store):
    """The three share measures, one place and one group in view, against the app's own walk of the HS editions in
    SQLite (tariffatlas/bound_conversion.py): within 0.01 points on every row both have, and the three add up to
    100. With the EU's 27 members in view the shares are their summed dollars', not a mean of 27 shares."""
    measures = model.tables["bound_rates_by_group"].measures
    for name, column in (("US goods matched directly (%)", "direct_usd"),
                         ("US goods matched through the HS correlation (%)", "correlated_usd"),
                         ("US goods still unmatched (%)", "unmatched_usd")):
        expression = measures[name]["expression"]
        assert "100 * SUMX ( Rows, bound_rates_by_group[%s] )" % column in expression
        assert "SUMX ( Rows, bound_rates_by_group[exports_usd] )" in expression
    app = store.line_bindings.conversion.by_group()
    newest = [r for r in bound_rules.rows if r["as_of"] == bound_rules.date() and r["exports_usd"]]
    compared = 0
    for row in newest:
        mine = app.get((row["place"], row["product_group"]))
        if mine is None:
            continue
        view = [row]
        shares = (bound_rules.direct(view), bound_rules.correlated(view), bound_rules.unmatched(view))
        assert sum(shares) == pytest.approx(100.0)
        for got, column in zip(shares, ("direct_usd", "correlated_usd", "unmatched_usd")):
            assert got == pytest.approx(100 * mine[column] / mine["exports_usd"], abs=0.01), (row["place"], column)
        compared += 1
    assert compared == len(newest) == 645
    eu = [r for r in bound_rules.rows if r["schedule"] == "EUN" and r["as_of"] == bound_rules.date()
          and r["product_group"] == "All Products"]
    want = 100 * sum(app[r["place"], "All Products"]["unmatched_usd"] for r in eu) / \
        sum(app[r["place"], "All Products"]["exports_usd"] for r in eu)
    assert bound_rules.unmatched(eu) == pytest.approx(want, abs=0.01) and round(want, 2) == 0.06

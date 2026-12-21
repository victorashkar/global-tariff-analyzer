"""The Tableau extract of the dated history (scripts/tableau_extract.py) and its workbook.

The extract is built here from a copy of the committed data/history/ with dbt, written with the Hyper API and
read back with the Hyper API. Its tables are checked against the history CSV files counted in plain Python,
and two overhang figures against data/wits/bound.csv worked by hand. The workbook is checked to name only
tables and columns the extract has. dbt and the Hyper API run here (warehouse/requirements.txt; CI installs it).
"""
import csv
import datetime
import re
import shutil
import xml.etree.ElementTree as ElementTree

import pytest

from tariffatlas.paths import DATA

HISTORY = DATA / "history"
COMMITTED = DATA / "tableau" / "tariff_history.hyper"
WORKBOOK = DATA / "tableau" / "tariff_history.twb"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def day(text):
    return datetime.date.fromisoformat(text)


def plain(value):
    """Hyper's Date as a datetime.date; every other value as it comes."""
    return value.to_date() if hasattr(value, "to_date") else value


def read_extract(path):
    """{table: [dict per row]} of the tables in the schema Extract, read with the Hyper API."""
    from tableauhyperapi import Connection, TableName
    import tableau_extract
    out = {}
    with tableau_extract.hyper_process() as hyper:
        with Connection(hyper.endpoint, str(path)) as connection:
            assert sorted(t.name.unescaped for t in connection.catalog.get_table_names("Extract")) == \
                sorted(tableau_extract.TABLES)
            for table in tableau_extract.TABLES:
                definition = connection.catalog.get_table_definition(TableName("Extract", table))
                names = [c.name.unescaped for c in definition.columns]
                keys = ", ".join('"%s"' % key for key in tableau_extract.TABLES[table][1])
                rows = connection.execute_list_query("select * from %s order by %s" % (TableName("Extract", table), keys))
                out[table] = [dict(zip(names, map(plain, row))) for row in rows]
    return out


def unmatched(path):
    """{join: fact rows with no row in the dimension}, counted by Hyper with left joins in the extract."""
    from tableauhyperapi import Connection
    import tableau_extract
    out = {}
    with tableau_extract.hyper_process() as hyper:
        with Connection(hyper.endpoint, str(path)) as connection:
            for fact, fact_column, dimension, key in tableau_extract.JOINS:
                out[fact, fact_column] = connection.execute_scalar_query(
                    'select count(*) from "Extract"."%s" as f left join "Extract"."%s" as d '
                    'on f."%s" = d."%s" where d."%s" is null' % (fact, dimension, fact_column, key, key))
    return out


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The extract written by the refresh step from a copy of the committed history and the stored data."""
    pytest.importorskip("dbt.cli.main")
    pytest.importorskip("tableauhyperapi")
    import tableau_extract
    folder = tmp_path_factory.mktemp("tableau")
    shutil.copytree(HISTORY, folder / "history")
    path = folder / "tariff_history.hyper"
    _, counts = tableau_extract.build(path=path, history_dir=folder / "history")
    return {"path": path, "counts": counts, "tables": read_extract(path), "history": folder / "history"}


def refresh_dates():
    """Every date on which the history files start or end a period."""
    dates = set()
    for name in ("headings", "ordinary_lines", "wits_rates"):
        for row in read_csv(HISTORY / ("%s.csv" % name)):
            dates.add(day(row["valid_from"]))
            if row["valid_to"]:
                dates.add(day(row["valid_to"]))
    return sorted(dates)


def held_on(row, date):
    return day(row["valid_from"]) <= date and (not row["valid_to"] or day(row["valid_to"]) > date)


def test_building_the_extract_leaves_the_history_as_committed(built):
    for path in HISTORY.glob("*.csv"):
        assert (built["history"] / path.name).read_text() == path.read_text(), path.name


def test_the_fact_has_one_row_per_wits_period_and_refresh_date_it_covers(built):
    dates = refresh_dates()
    wits = read_csv(HISTORY / "wits_rates.csv")
    facts = built["tables"]["rates"]
    assert dates == [day("2026-12-01"), day("2026-12-09"), day("2026-12-10")]
    expected = sum(held_on(r, d) for r in wits for d in dates)
    assert len(facts) == built["counts"]["rates"] == expected == 35349
    for date in dates:
        on_day = {(r["reporter"], r["partner"], r["product_group"]) for r in wits if held_on(r, date)}
        assert {(f["reporter_iso3"], f["partner_iso3"], f["product_group"])
                for f in facts if f["refresh_date"] == date} == on_day


def test_the_fact_carries_the_rates_of_the_period_that_held(built):
    """Mexico, world, all products: the WITS table row of 2026-12-01 held until 2026-12-10, then a new period
    with the bound rates beside it."""
    wits = [r for r in read_csv(HISTORY / "wits_rates.csv")
            if (r["reporter"], r["partner"], r["product_group"]) == ("MEX", "WLD", "All Products")]
    facts = {f["refresh_date"]: f for f in built["tables"]["rates"]
             if (f["reporter_iso3"], f["partner_iso3"], f["product_group"]) == ("MEX", "WLD", "All Products")}
    assert sorted(facts) == refresh_dates()
    for date, fact in facts.items():
        period = next(r for r in wits if held_on(r, date))
        assert fact["mfn_simple"] == float(period["mfn_simple"])
        assert fact["bound_simple"] == (float(period["bound_simple"]) if period["bound_simple"] else None)


def test_the_dimensions_hold_each_key_of_the_fact_once(built):
    tables = built["tables"]
    wits = read_csv(HISTORY / "wits_rates.csv")
    countries = [r["country_iso3"] for r in tables["countries"]]
    groups = [r["product_group"] for r in tables["product_groups"]]
    coverage = [r for r in read_csv(HISTORY / "scenario_list_coverage.csv") if r["as_of"] == "2026-12-12"]
    assert len(countries) == len(set(countries)) == len({r["reporter"] for r in wits} | {r["partner"] for r in wits}
                                                        | {r["partner"] for r in coverage})
    assert len(groups) == len(set(groups)) == len({r["product_group"] for r in wits}) == 23
    assert [r["refreshed_on"] for r in tables["refreshes"]] == refresh_dates()
    names = {r["country_iso3"]: r["country_name"] for r in tables["countries"]}
    assert (names["WLD"], names["MEX"], names["USA"]) == ("World", "Mexico", "United States of America")
    kinds = {r["product_group"]: (r["group_kind"], r["first_chapter"], r["last_chapter"]) for r in tables["product_groups"]}
    assert kinds["Metals"] == ("HS chapters", "72", "83")
    assert kinds["Manufactured products"] == ("bound rates only", None, None)


def test_every_fact_row_joins_to_its_dimensions(built):
    assert unmatched(built["path"]) == {
        ("rates", "reporter_iso3"): 0, ("rates", "partner_iso3"): 0, ("rates", "product_group"): 0,
        ("rates", "refresh_date"): 0, ("list_coverage", "rate_key"): 0, ("list_coverage", "partner_iso3"): 0,
        ("list_coverage", "product_group"): 0, ("usmca_claims", "partner_iso3"): 0,
        ("usmca_claims", "product_group"): 0, ("list_triples", "partner_iso3"): 0,
        ("list_triples", "product_group"): 0, ("list_sets", "partner_iso3"): 0, ("list_sets", "product_group"): 0,
        ("reconciliation", "partner_iso3"): 0, ("partner_measures", "partner_iso3"): 0,
        ("partner_measures", "product_group"): 0, ("partner_measures", "symbol"): 0,
        ("quota_fill", "partner_iso3"): 0, ("bound_groups", "place_iso3"): 0, ("bound_groups", "product_group"): 0}


def test_the_list_dimension_reads_back_from_the_extract_with_each_new_list(built):
    """The 31 product lists of data/hts/lists.csv, one general row each, with the codes counted in list_codes.csv
    and the rate of the heading; the second fact holds the mart scenario_list_coverage of the build, row for row."""
    lists = {r["heading"]: r for r in built["tables"]["lists"] if not r["partner_rate"]}
    stored = read_csv(DATA / "hts" / "lists.csv")
    codes = read_csv(DATA / "hts" / "list_codes.csv")
    assert sorted(lists) == sorted(r["heading"] for r in stored) and len(lists) == 31
    for row in stored:
        got = lists[row["heading"]]
        assert (got["list_key"], got["note"], got["what"]) == (row["list_key"], row["note"], row["what"])
        assert got["codes"] == len({c["hts_prefix"] for c in codes if c["heading"] == row["heading"]})
        assert got["has_condition"] == bool(row["condition"]) and got["condition"] == row["condition"]
    assert (lists["9903.76.01"]["what"], lists["9903.76.01"]["points"], lists["9903.76.01"]["codes"]) == \
        ("Softwood timber and lumber", 10.0, 15)
    assert (lists["9903.91.03"]["legal_basis"], lists["9903.91.03"]["points"], lists["9903.91.03"]["countries"]) == \
        ("Section 301", 100.0, "CHN")
    assert (lists["9903.91.04"]["status"], lists["9903.79.01"]["has_condition"]) == ("ended", True)
    assert "9903.82.02" in lists["9903.74.08"]["not_subject_to"].split()
    # The lists added in December 2026: drones of note 43, and three lists a scenario takes on a stated condition.
    assert (lists["9903.08.21"]["codes"], lists["9903.08.21"]["points"], lists["9903.08.21"]["needs_statement"]) == \
        (16, 100.0, False)
    assert (lists["9903.08.22"]["codes"], lists["9903.08.22"]["points"]) == (6, 25.0)
    assert {h for h, r in lists.items() if r["needs_statement"]} == {"9903.74.09", "9903.91.12", "9903.91.14",
                                                                      "9903.08.23", "9903.08.24"}
    assert (lists["9903.08.24"]["codes"], lists["9903.08.24"]["points"], lists["9903.08.24"]["countries"]) == \
        (16, 15.0, "CHE EU JPN KOR LIE TWN")
    assert (lists["9903.74.09"]["codes"], lists["9903.74.09"]["status"]) == (94, "in force")
    assert (lists["9903.91.12"]["codes"], lists["9903.91.12"]["status"], lists["9903.91.12"]["countries"]) == \
        (3, "not started", "CHN")
    assert lists["9903.91.14"]["statement"].startswith("(i) Heading 9903.91.14 applies to ship-to-shore gantry cranes")
    coverage = [r for r in read_csv(HISTORY / "scenario_list_coverage.csv") if r["as_of"] == "2026-12-12"]
    facts = {(r["heading"], r["partner_iso3"], r["product_group"]): r for r in built["tables"]["list_coverage"]}
    assert len(facts) == len(coverage) == built["counts"]["list_coverage"]
    for row in coverage:
        fact = facts[row["heading"], row["partner"], row["product_group"]]
        assert (fact["covered_usd"], fact["imports_usd"]) == (float(row["covered_usd"]), float(row["imports_usd"]))
        assert (fact["rate_key"], fact["rate_heading"], fact["points"]) == \
            (row["rate_key"], row["rate_heading"], float(row["points"]) if row["points"] else None)


def test_the_partners_own_headings_read_back_from_the_extract(built):
    """The rows of the list dimension for the headings that set a list's duty for one partner, read back with the
    Hyper API: Japan, the EU, Korea and Taiwan pay 15% in all on car parts, the UK 10 points on top on furniture and
    cabinets. Each fact row joins the row of the rate its partner pays: a Japanese car part the row of 9903.94.43, a
    Mexican one the list's own row, 9903.94.05 at 25."""
    rows = built["tables"]["lists"]
    keys = [r["rate_key"] for r in rows]
    assert len(keys) == len(set(keys)) == 48
    own = {r["rate_key"]: r for r in rows if r["partner_rate"]}
    assert len(own) == 17 and all(r["rate_key"] == r["heading"] + "/" + r["rate_heading"] for r in rows)
    japan = own["9903.94.05/9903.94.43"]
    assert (japan["rate_kind"], japan["points"], japan["countries"], japan["what"], japan["status"]) == \
        ("total", 15.0, "JPN", "Parts of passenger vehicles and light trucks", "in force")
    assert "products of Japan" in japan["rate_description"] and "less than 15 percent" in japan["rate_description"]
    assert (own["9903.94.01/9903.94.51"]["countries"], own["9903.94.01/9903.94.51"]["points"]) == ("EU", 15.0)
    assert (own["9903.76.02/9903.76.20"]["rate_kind"], own["9903.76.02/9903.76.20"]["points"]) == ("additive", 10.0)
    assert "9903.94.01/9903.94.31" not in own          # the UK's cars: "certain entries", within a quota
    facts = {(r["heading"], r["partner_iso3"], r["product_group"]): r for r in built["tables"]["list_coverage"]}
    assert facts["9903.94.05", "JPN", "Transportation"]["rate_key"] == "9903.94.05/9903.94.43"
    assert facts["9903.94.05", "DEU", "Transportation"]["rate_key"] == "9903.94.05/9903.94.53"
    mexico = facts["9903.94.05", "MEX", "Transportation"]
    assert (mexico["rate_key"], mexico["rate_kind"], mexico["points"]) == ("9903.94.05/9903.94.05", "additive", 25.0)
    assert facts["9903.76.02", "GBR", "Wood"]["rate_heading"] == "9903.76.20"


def test_each_refresh_counts_the_headings_in_the_schedule_added_and_ended(built):
    """All 637 headings were first recorded on 2026-12-01 and none was added or ended since. The ordinary lines
    were first recorded on 2026-12-09, so the first date has no count for them."""
    headings = read_csv(HISTORY / "headings.csv")
    lines = read_csv(HISTORY / "ordinary_lines.csv")
    rows = {r["refreshed_on"]: r for r in built["tables"]["refreshes"]}
    for date, row in rows.items():
        assert row["headings_in_schedule"] == sum(held_on(r, date) for r in headings) == 637
    first, second, third = (rows[day(d)] for d in ("2026-12-01", "2026-12-09", "2026-12-10"))
    assert (first["is_first_record"], second["is_first_record"]) == (True, False)
    assert (first["headings_added"], first["headings_ended"]) == (None, None)
    assert (second["headings_added"], second["headings_ended"], third["headings_added"], third["headings_ended"]) == \
        (0, 0, 0, 0)
    assert (first["ordinary_lines_in_schedule"], second["ordinary_lines_in_schedule"]) == (None, len(lines))
    assert (second["ordinary_lines_added"], third["ordinary_lines_added"], third["ordinary_lines_ended"]) == (None, 0, 0)


def stored_bound(reporter, group):
    return next(r for r in read_csv(DATA / "wits" / "bound.csv") if (r["reporter"], r["product_group"]) == (reporter, group))


def fact(built, reporter, group, date="2026-12-10"):
    return next(f for f in built["tables"]["rates"] if (f["refresh_date"], f["reporter_iso3"], f["partner_iso3"],
                                                        f["product_group"]) == (day(date), reporter, "WLD", group))


def test_two_overhang_figures_worked_out_by_hand(built):
    """data/wits/bound.csv: Mexico, manufactured products, 2022: bound 34.97, MFN 6.12, 100% of lines bound, so
    34.97 - 6.12 = 28.85 points of room. Brazil, all products, 2022: bound 31.47, MFN 13.5, 99.98% bound (above
    the 99 needed), so 31.47 - 13.50 = 17.97 points."""
    assert stored_bound("MEX", "Manufactured products") == {
        "reporter": "MEX", "product_group": "Manufactured products", "year": "2022", "bound_simple": "34.97",
        "bound_lines_share": "100.0", "mfn_simple": "6.12"}
    assert stored_bound("BRA", "All Products") == {
        "reporter": "BRA", "product_group": "All Products", "year": "2022", "bound_simple": "31.47",
        "bound_lines_share": "99.98", "mfn_simple": "13.5"}
    mexico, brazil = fact(built, "MEX", "Manufactured products"), fact(built, "BRA", "All Products")
    assert (mexico["binding"], mexico["overhang"], mexico["bound_year"]) == ("fully bound", 28.85, 2022)
    assert (brazil["binding"], brazil["overhang"], brazil["bound_year"]) == ("fully bound", 17.97, 2022)
    # The bound rates were first stored on 2026-12-10; the earlier dates have no bound rate and no overhang.
    before = fact(built, "BRA", "All Products", "2026-12-09")
    assert (before["bound_simple"], before["binding"], before["overhang"]) == (None, None, None)


def test_india_is_partly_bound_so_the_extract_gives_no_overhang(built):
    india = fact(built, "IND", "All Products")
    assert (india["binding"], india["overhang"], india["unbound_lines_share"]) == ("partly bound", None, 25.61)


def test_the_committed_extract_is_the_one_the_committed_history_gives(built):
    """data/tableau/tariff_history.hyper must be rebuilt whenever data/history/ changes."""
    committed = read_extract(COMMITTED)
    for table, rows in built["tables"].items():
        assert committed[table] == rows, table


# The workbook.

def extract_columns():
    """{table: set of columns}, read from the committed extract with the Hyper API."""
    pytest.importorskip("tableauhyperapi")
    return {table: set(rows[0]) for table, rows in read_extract(COMMITTED).items()}


def bracketed(text):
    return re.findall(r"\[([^\]]+)\]", text)


def test_the_workbook_names_only_tables_and_columns_of_the_extract():
    columns = extract_columns()
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    sources = root.findall("datasources/datasource")
    assert [d.get("name") for d in sources] == ["federated.tariff_history", "federated.list_coverage",
                                                "federated.usmca_claims", "federated.list_triples",
                                                "federated.list_sets", "federated.reconciliation",
                                                "federated.partner_measures", "federated.quota_fill",
                                                "federated.bound_groups"]
    fields, used_tables = {}, set()
    for datasource in sources:
        connection = datasource.find("connection/named-connections/named-connection/connection")
        assert (connection.get("class"), connection.get("dbname"), connection.get("schema")) == \
            ("hyper", COMMITTED.name, "Extract")
        tables = datasource.findall(".//relation[@type='table']")
        used_tables |= {t.get("name") for t in tables}
        for table in tables:
            assert bracketed(table.get("table")) == ["Extract", table.get("name")]
        # Every join clause and every mapped field names a column of its table.
        pairs = [bracketed(e.get("op")) for e in datasource.iter("expression") if e.get("op") != "="]
        pairs += [bracketed(m.get("value")) for m in datasource.findall("connection/cols/map")]
        assert pairs and all(column in columns[table] for table, column in pairs), pairs
        # The fields of a data source are the mapped ones and the calculations; calculations use mapped fields.
        mapped = {bracketed(m.get("key"))[0] for m in datasource.findall("connection/cols/map")}
        calculated = {bracketed(c.get("name"))[0] for c in datasource.findall("column")
                      if c.find("calculation") is not None}
        for column in datasource.iter("column"):
            name = bracketed(column.get("name"))[0]
            assert name in mapped | calculated, name
            if column.find("calculation") is not None:
                assert set(bracketed(column.find("calculation").get("formula"))) <= mapped, name
        fields[datasource.get("name")] = mapped | calculated
    # Between them the nine data sources read every table of the extract.
    assert sorted(used_tables) == sorted(columns)
    # The sheets: every field on a shelf, in a filter, an encoding or a column instance is one of those.
    sheets = root.findall("worksheets/worksheet")
    assert [s.get("name") for s in sheets] == ["Overhang by country and group", "Applied against bound over time",
                                               "Headings added or ended per refresh",
                                               "Share of trade on each product list", "USMCA claimed share by month",
                                               "Trade on all three of three product lists",
                                               "Trade in each exclusive part of a set of lists",
                                               "From the IMF figure to the Comtrade codes",
                                               "Share of US goods on a WTO notice's list",
                                               "UK cars within and beyond the quota by month",
                                               "Room under the bindings, trade-weighted on US goods"]
    for sheet in sheets:
        used = [i.get("column") for i in sheet.iter("column-instance")]
        used += [c.get("name") for c in sheet.iter("column") if c.get("name")]
        for element in list(sheet.iter("rows")) + list(sheet.iter("cols")) + list(sheet.iter("filter")) + \
                list(sheet.iter("color")) + list(sheet.iter("text")) + list(sheet.findall(".//slices/column")):
            text = element.text if element.tag in ("rows", "cols", "column") else element.get("column")
            used += ["[%s]" % part.split(":")[1] for part in bracketed(text or "") if ":" in part]
        assert used, sheet.get("name")
        source = sheet.find("table/view/datasources/datasource").get("name")
        assert all(bracketed(u)[0] in fields[source] for u in used), (sheet.get("name"), used)


def test_the_overhang_sheet_shows_only_fully_bound_groups_against_the_world():
    sheet = next(s for s in ElementTree.parse(str(WORKBOOK)).getroot().findall("worksheets/worksheet")
                 if s.get("name") == "Overhang by country and group")
    members = {f.get("column").split(":")[1]: f.find("groupfilter").get("member") for f in sheet.iter("filter")}
    assert members == {"Calculation_latest_refresh": "true", "partner_iso3": '"WLD"', "binding": '"fully bound"'}


# The third fact: USMCA claims by month.

def census_month(year, month, partner):
    """(imports, dollars entered free under USMCA) of one stored Census month in chapters 1 to 97, added up in
    plain Python: program S or S+ and a rate provision that is not dutiable (the seed rate_provisions)."""
    kinds = {r["rate_provision"]: r["kind"] for r in read_csv(DATA.parent / "warehouse" / "seeds" / "rate_provisions.csv")}
    imports = claimed = 0.0
    for r in read_csv(DATA / "census" / "usmca_monthly" / ("%d-%02d.csv" % (year, month))):
        if r["partner"] == partner and r["hs6"][:2] <= "97":
            imports += float(r["value_usd"])
            if r["program"] in ("S", "S+") and kinds[r["rate_provision"]] != "dutiable":
                claimed += float(r["value_usd"])
    return imports, claimed


def claims_by_month(built, partner, scope="all"):
    """{month: (imports, claimed)} of the fact over every product group."""
    out = {}
    for f in built["tables"]["usmca_claims"]:
        if (f["partner_iso3"], f["scope"]) == (partner, scope):
            imports, claimed = out.get(f["month"], (0.0, 0.0))
            out[f["month"]] = (imports + f["imports_usd"], claimed + f["claimed_usd"])
    return out


def test_the_usmca_fact_holds_every_month_of_both_partners(built):
    facts = built["tables"]["usmca_claims"]
    months = sorted({f["month"] for f in facts})
    assert (months[0], months[-1], len(months)) == (day("2025-04-01"), day("2026-10-01"), 19)
    # 16 groups on the whole trade, off the steel list and off the truck parts list; off note 52's lists, the groups
    # usmca_claimed_share has (one per partner is on the lists whole), every month each.
    pooled = read_csv(HISTORY / "usmca_claimed_share.csv")
    scopes = ("all", "note52", "9903.82.02", "9903.74.08")
    groups = sum(r["scope"] in scopes and r["as_of"] == "2026-12-11" for r in pooled)
    assert groups == 2 * 16 + 2 * 15 + 2 * 2 * 16
    assert {f["scope"] for f in facts} == set(scopes)
    assert len(facts) == built["counts"]["usmca_claims"] == groups * 19
    assert all(0 <= f["claimed_share"] <= 1 and f["claimed_usd"] <= f["imports_usd"] + 0.01 for f in facts)


def test_canadas_claimed_share_by_month_matches_the_stored_census_files(built):
    """The figures of the issue: Canada's claims were 84.4% of its trade in December 2025 and 69.4% in October
    2026. Each month of the fact, over every group, is the stored file's sum to the cent per group."""
    monthly = claims_by_month(built, "CAN")
    for (year, month), share in (((2025, 12), 0.844), ((2026, 10), 0.694)):
        imports, claimed = census_month(year, month, "CAN")
        got = monthly[datetime.date(year, month, 1)]
        assert got[0] == pytest.approx(imports, abs=0.01 * 16) and got[1] == pytest.approx(claimed, abs=0.01 * 16)
        assert round(got[1] / got[0], 3) == share
    mexico = claims_by_month(built, "MEX")[datetime.date(2026, 10, 1)]
    assert round(mexico[1] / mexico[0], 3) == 0.710


def test_the_usmca_fact_adds_up_to_the_windows_kept_in_the_history(built):
    """data/history/usmca_claimed_share_recent.csv: per partner, scope and group, the window 'all months' is the
    fact's 19 months added up and 'latest 12 months' its last 12; latest_month_share is October 2026's share."""
    recent = [r for r in read_csv(HISTORY / "usmca_claimed_share_recent.csv") if r["scope"] in ("all", "note52")]
    assert recent
    facts = built["tables"]["usmca_claims"]
    last12 = sorted({f["month"] for f in facts})[-12:]
    for row in recent:
        if row["window_name"] == "weighted":
            continue
        mine = [f for f in facts if (f["partner_iso3"], f["scope"], f["product_group"]) ==
                (row["partner"], row["scope"], row["product_group"])
                and (row["window_name"] == "all months" or f["month"] in last12)]
        assert sum(f["imports_usd"] for f in mine) == pytest.approx(float(row["imports_usd"]), abs=0.01 * 19)
        assert sum(f["claimed_usd"] for f in mine) == pytest.approx(float(row["claimed_usd"]), abs=0.01 * 19)
        october = next(f for f in mine if f["month"] == day("2026-10-01"))
        if row["latest_month_share"]:
            assert october["claimed_share"] == pytest.approx(float(row["latest_month_share"]), abs=1e-8)


def test_the_claims_sheet_shows_the_whole_trade_by_month_and_country():
    sheet = next(s for s in ElementTree.parse(str(WORKBOOK)).getroot().findall("worksheets/worksheet")
                 if s.get("name") == "USMCA claimed share by month")
    members = {f.get("column").split(":")[1]: f.find("groupfilter").get("member") for f in sheet.iter("filter")}
    assert members == {"scope": '"all"'}
    assert sheet.find("table/cols").text == "[federated.usmca_claims].[none:month:qk]"
    assert sheet.find("table/rows").text == "[federated.usmca_claims].[usr:Calculation_claimed_share:qk]"
    assert sheet.find(".//encodings/color").get("column") == "[federated.usmca_claims].[none:country_name:nk]"
    formula = sheet.find(".//column[@name='[Calculation_claimed_share]']/calculation").get("formula")
    assert formula == "SUM([claimed_usd]) / SUM([imports_usd])"


# The app.

def test_the_what_changed_page_links_to_the_extract_and_the_workbook(browser, client):
    page = browser.text("/changes")
    assert '<a href="/download/tariff_history.hyper">' in page and '<a href="/download/tariff_history.twb">' in page
    response = client.get("/download/tariff_history.hyper")
    assert response.status_code == 200 and "attachment" in response.headers["Content-Disposition"]
    assert response.get_data() == COMMITTED.read_bytes()
    response = client.get("/download/tariff_history.twb")
    assert response.status_code == 200 and response.get_data() == WORKBOOK.read_bytes()
    assert client.get("/download/manifest.json").status_code == 404
    assert client.get("/download/..%2Fmanifest.json").status_code == 404


# The fourth fact: three lists at once.

def test_the_three_list_fact_reads_back_as_the_mart_of_the_build(built):
    """The extract's list_triples holds the newest date of list_triple_overlap row for row, read back with the
    Hyper API, and each row's seven parts add up to its dollars on any of the three."""
    facts = built["tables"]["list_triples"]
    history = read_csv(built["history"] / "list_triple_overlap.csv")
    newest = max(r["as_of"] for r in history)
    mart = {(r["heading_a"], r["heading_b"], r["heading_c"], r["partner"], r["product_group"]): r
            for r in history if r["as_of"] == newest}
    assert len(facts) == len(mart) == built["counts"]["list_triples"] > 0
    parts = ("a_only_usd", "b_only_usd", "c_only_usd", "ab_only_usd", "ac_only_usd", "bc_only_usd", "abc_usd")
    for f in facts:
        row = mart[f["heading_a"], f["heading_b"], f["heading_c"], f["partner_iso3"], f["product_group"]]
        assert f["set_key"] == "%s + %s + %s" % (f["heading_a"], f["heading_b"], f["heading_c"])
        assert f["as_of"] == day(newest) and f["on_all_three"] == row["on_all_three"]
        assert [f[p] for p in parts] == [float(row[p]) for p in parts]
        assert abs(sum(f[p] for p in parts) - f["union_usd"]) <= 0.04
    # China, Metals, metals + list 3 + car parts: the dollars on all three, counted once.
    china = next(f for f in facts if (f["set_key"], f["partner_iso3"], f["product_group"])
                 == ("9903.82.02 + 9903.88.03 + 9903.94.05", "CHN", "Metals"))
    assert (china["abc_usd"], china["charged"], china["on_all_three_points"]) == (
        float(mart["9903.82.02", "9903.88.03", "9903.94.05", "CHN", "Metals"]["abc_usd"]), "B C", 50.0)


def test_the_three_list_sheet_shows_the_share_on_all_three_by_set_and_country():
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    sheet = next(s for s in root.findall("worksheets/worksheet")
                 if s.get("name") == "Trade on all three of three product lists")
    assert sheet.find("table/cols").text == "[federated.list_triples].[none:country_name:nk]"
    assert "[federated.list_triples].[none:set_key:nk]" in sheet.find("table/rows").text
    assert sheet.find(".//encodings/text").get("column") == \
        "[federated.list_triples].[usr:Calculation_all_three_share:qk]"
    formula = sheet.find(".//column[@name='[Calculation_all_three_share]']/calculation").get("formula")
    assert formula == "SUM([abc_usd]) / SUM([imports_usd])"          # dollars over dollars, never an average
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.list_triples")
    again = source.find("column[@name='[Calculation_counted_again]']/calculation").get("formula")
    assert again == "SUM([ab_only_usd]) + SUM([ac_only_usd]) + SUM([bc_only_usd]) + 2 * SUM([abc_usd])"


# The fifth fact: any number of lists.

def test_the_list_set_fact_reads_back_as_the_mart_of_the_build(built):
    """The extract's list_sets holds the newest date of list_set_overlap row for row, read back with the Hyper API;
    each set's parts add up to its dollars on any of its lists, and China's set of four is there."""
    facts = built["tables"]["list_sets"]
    history = read_csv(built["history"] / "list_set_overlap.csv")
    newest = max(r["as_of"] for r in history)
    mart = {(r["list_set"], r["partner"], r["product_group"], int(r["mask"])): r for r in history if r["as_of"] == newest}
    assert len(facts) == len(mart) == built["counts"]["list_sets"] > 0
    sums = {}
    for f in facts:
        row = mart[f["list_set"], f["partner_iso3"], f["product_group"], f["mask"]]
        assert f["set_key"] == f["list_set"].replace(" ", " + ") and f["part_key"] == row["part"].replace(" ", " + ")
        assert (f["as_of"], f["part_usd"], f["on_part"]) == (day(newest), float(row["part_usd"]), row["on_part"])
        key = f["list_set"], f["partner_iso3"], f["product_group"]
        sums[key] = (sums.get(key, (0.0, f["union_usd"]))[0] + f["part_usd"], f["union_usd"])
    assert all(abs(total - union) < 0.005 * 32 for total, union in sums.values())
    four = [f for f in facts if f["lists"] == 4 and f["partner_iso3"] == "CHN" and f["mask"] == 15]
    assert {f["set_key"] for f in four} >= {"9903.74.08 + 9903.82.02 + 9903.88.03 + 9903.94.05"}


def test_the_list_set_sheet_shows_the_dollars_of_each_part_by_set_and_country():
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    sheet = next(s for s in root.findall("worksheets/worksheet")
                 if s.get("name") == "Trade in each exclusive part of a set of lists")
    assert sheet.find("table/cols").text == "[federated.list_sets].[none:country_name:nk]"
    assert "[federated.list_sets].[none:part_key:nk]" in sheet.find("table/rows").text
    assert sheet.find(".//encodings/text").get("column") == "[federated.list_sets].[sum:part_usd:qk]"
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.list_sets")
    again = source.find("column[@name='[Calculation_counted_again]']/calculation").get("formula")
    assert again == "SUM(([part_lists] - 1) * [part_usd])"      # a part on k lists is counted k - 1 times too many



def test_the_reconciliation_fact_reads_back_as_the_stored_mart(built):
    """The extract's reconciliation holds comtrade_imf_reconciliation row for row, read back with the Hyper API and
    set against data/comtrade/comtrade_imf_reconciliation.csv (which the same build writes); each partner's
    steps run from its IMF figure to its codes."""
    facts = built["tables"]["reconciliation"]
    stored = read_csv(DATA / "comtrade" / "comtrade_imf_reconciliation.csv")
    assert len(facts) == len(stored) == built["counts"]["reconciliation"] == 7 * 203
    for fact, row in zip(facts, stored):
        assert (fact["partner_iso3"], fact["step"], fact["bridge"], fact["usd"], fact["start_usd"], fact["end_usd"],
                fact["is_reason"]) == (row["partner"], int(row["step"]), row["bridge"], int(row["usd"]),
                                       int(row["start_usd"]), int(row["end_usd"]), row["is_reason"] == "true")
    first = {f["partner_iso3"]: f for f in facts if f["step"] == 1}
    last = {f["partner_iso3"]: f for f in facts if f["step"] == 7}
    assert all(first[p]["start_usd"] == first[p]["imf_usd"] and last[p]["end_usd"] == last[p]["codes_usd"]
               for p in first)
    # Fiji (by hand in docs/HOW_IT_WORKS.md): $259,519,979 at the IMF, plus $99,478,650 of freight and insurance.
    fiji = {f["bridge"]: f for f in facts if f["partner_iso3"] == "FJI"}
    assert (fiji["valuation_basis"]["start_usd"], fiji["valuation_basis"]["usd"], fiji["valuation_basis"]["end_usd"]) \
        == (259299981, 99478650, 358778631) and fiji["valuation_basis"]["is_reason"]


def test_the_waterfall_sheet_draws_one_partner_a_page_from_each_steps_end_back_to_its_start():
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    sheet = next(s for s in root.findall("worksheets/worksheet")
                 if s.get("name") == "From the IMF figure to the Comtrade codes")
    assert sheet.find(".//mark").get("class") == "GanttBar"
    assert sheet.find("table/cols").text == "[federated.reconciliation].[sum:end_usd:qk]"
    assert sheet.find("table/rows").text == \
        "([federated.reconciliation].[none:step:ok] / [federated.reconciliation].[none:label:nk])"
    assert sheet.find("table/pages/column").text == "[federated.reconciliation].[none:country_name:nk]"
    assert sheet.find(".//encodings/size").get("column") == \
        "[federated.reconciliation].[usr:Calculation_bar_size:qk]"
    assert sheet.find(".//encodings/color").get("column") == "[federated.reconciliation].[none:is_reason:nk]"
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.reconciliation")
    # A Gantt bar starts at its position (where the step ends) and runs by its size: minus the bridge reaches back
    # to where the step started.
    assert source.find("column[@name='[Calculation_bar_size]']/calculation").get("formula") == "-SUM([usd])"


# The seventh fact: partner measures against US goods notified to the WTO.

def test_the_partner_measures_fact_is_the_mart_with_the_notice_as_a_dimension(built):
    facts = built["tables"]["partner_measures"]
    mart = read_csv(HISTORY / "partner_measures_on_us.csv")
    newest = max(r["as_of"] for r in mart)
    assert len(facts) == sum(r["as_of"] == newest for r in mart)
    (germany,) = [f for f in facts if (f["partner_iso3"], f["symbol"], f["product_group"])
                  == ("DEU", "G/L/1237/Suppl.1", "Minerals")]
    assert germany["listed_usd"] == 111876214 and germany["exports_usd"] == 375055496
    assert germany["extra_points"] == pytest.approx(25 * 111876214 / 375055496, abs=1e-5)
    # The fact carries both sides with their basis (issue 162): the partner's CN lines, Schedule B's lines and the
    # 6-digit match. Germany's Miscellaneous under Suppl.2: 6.55% on the CN lines, 6.88% on Schedule B's, whose one
    # line for optical fibres (9001.10) counts whole.
    assert {(f["basis"], f["basis_us"]) for f in facts} == {("CN lines, partner side", "Schedule B lines, US side")}
    (misc,) = [f for f in facts if (f["partner_iso3"], f["symbol"], f["product_group"])
               == ("DEU", "G/L/1237/Suppl.2", "Miscellaneous")]
    assert round(misc["listed_usd"] / misc["exports_usd"] * 100, 2) == 6.55
    assert round(misc["listed_usd_us"] / misc["exports_usd"] * 100, 2) == 6.88
    assert misc["listed_usd_upper"] == misc["listed_usd_us"] and misc["undecided_usd_us"] == 27097360
    source = next(d for d in ElementTree.parse(str(WORKBOOK)).getroot().findall("datasources/datasource")
                  if d.get("name") == "federated.partner_measures")
    assert source.find("column[@name='[Calculation_share_listed_us]']/calculation").get("formula") == \
        "SUM([listed_usd_us]) / SUM([exports_usd]) * 100"
    assert {m.get("key") for m in source.iter("map")} >= {"[basis]", "[basis_us]", "[listed_usd_us]"}
    notices = {n["symbol"]: n for n in built["tables"]["wto_notices"]}
    assert len(notices) == 18 and {f["symbol"] for f in facts} <= set(notices)
    assert notices["G/L/1574"]["notice_rate"] is None and notices["G/L/1574"]["lists_products"] is True


# The eighth fact: the UK's car quota filled month by month.

def test_the_quota_fact_reads_back_as_the_mart_with_each_month_marked(built):
    """The fact holds the 12 months of 2026 as data/powerbi/tableau_quota_fill.csv does: January to October marked
    actual (Census's 2026 counts), November and December stand-in (2025's), the figures running to 2026-10-31; 94,122
    cars within the quota and none beyond, and quarter 4's room 25,000 plus quarter 2's 1,589 unused."""
    facts = built["tables"]["quota_fill"]
    exported = read_csv(DATA / "powerbi" / "tableau_quota_fill.csv")
    assert len(facts) == len(exported) == 12
    assert [f["within_vehicles"] for f in facts] == [int(r["within_vehicles"]) for r in exported]
    assert [f["basis"] for f in facts] == ["actual"] * 10 + ["stand-in"] * 2
    assert [f["source_year"] for f in facts][9:] == [2026, 2025, 2025]
    assert {f["actual_through"] for f in facts} == {datetime.date(2026, 10, 31)}
    assert sum(f["within_vehicles"] for f in facts) == 94122 and sum(f["beyond_vehicles"] for f in facts) == 0
    assert facts[0]["month"] == datetime.date(2026, 1, 1) and facts[9]["room"] == 26589


def tableau_quota(sheet_rows):
    """The workbook's quota formulas over rows of the fact, in Python: the share of dollars within
    (SUM([within_usd]) / SUM([census_usd]) * 100), the share of the year's limit used
    (SUM([within_vehicles]) / MAX([annual_limit]) * 100) and the date the figures run to (MAX([actual_through]))."""
    return (sum(r["within_usd"] for r in sheet_rows) / sum(r["census_usd"] for r in sheet_rows) * 100,
            sum(r["within_vehicles"] for r in sheet_rows) / max(r["annual_limit"] for r in sheet_rows) * 100,
            max(r["actual_through"] for r in sheet_rows))


def test_the_quota_formulas_follow_the_country_page_within_a_hundredth_of_a_point(built):
    """Over the year the workbook's formulas on the extract give 100.00% of the dollars within and 94.12% of the
    year's limit used, the figures running to 2026-10-31; over the ten actual months 79.18% of the limit. Each is the
    country page's figure (store.quota_year) within 0.01 points."""
    from tariffatlas.store import default_store
    facts = built["tables"]["quota_fill"]
    share, used, through = tableau_quota(facts)
    page = default_store().quota_year("GBR", "9903.94.31")
    assert abs(share - page["within_share"]) < 0.01 and round(share, 2) == 100.0
    assert abs(used - page["year_used"]) < 0.01 and round(used, 2) == 94.12
    assert through == page["actual_through"] == datetime.date(2026, 10, 31)
    actual = [f for f in facts if f["basis"] == "actual"]
    assert round(tableau_quota(actual)[1], 2) == round(page["actual_vehicles"] / page["annual_limit"] * 100, 2) == 79.18


def test_the_quota_sheet_draws_the_cars_within_by_month_and_divides_summed_dollars():
    sheet = next(s for s in ElementTree.parse(str(WORKBOOK)).getroot().findall("worksheets/worksheet")
                 if s.get("name") == "UK cars within and beyond the quota by month")
    assert sheet.find("table/cols").text == "[federated.quota_fill].[none:month:qk]"
    assert sheet.find("table/rows").text == "[federated.quota_fill].[sum:within_vehicles:qk]"
    assert sheet.find(".//encodings/color").get("column") == "[federated.quota_fill].[none:basis:nk]"
    formula = sheet.find(".//column[@name='[Calculation_share_within]']/calculation").get("formula")
    assert formula == "SUM([within_usd]) / SUM([census_usd]) * 100"
    source = next(d for d in ElementTree.parse(str(WORKBOOK)).getroot().findall("datasources/datasource")
                  if d.get("name") == "federated.quota_fill")
    formulas = {c.get("name"): c.find("calculation").get("formula") for c in source.findall("column")
                if c.find("calculation") is not None}
    assert formulas["[Calculation_year_used]"] == "SUM([within_vehicles]) / MAX([annual_limit]) * 100"
    assert formulas["[Calculation_figures_to]"] == "MAX([actual_through])"


# The ninth fact: bound rates by product group from the bound rate of every tariff line.

OVERHANG_FORMULA = (
    "IF SUM([bound_rated_usd]) / SUM([weighted_usd]) >= SUM([mfn_rated_kusd]) / SUM([mfn_weight_kusd]) "
    "AND SUM([non_ad_valorem_usd]) <= 0.1 * SUM([matched_usd]) "
    "THEN SUM([bound_rated_usd]) / SUM([weighted_usd]) - SUM([mfn_rated_kusd]) / SUM([mfn_weight_kusd]) END")


def tableau_overhang(rows):
    """OVERHANG_FORMULA over `rows` of the fact, in Python: Tableau's SUM skips nulls, and a division by a zero
    sum, or an IF whose test fails, is null."""
    def total(field):
        return sum(r[field] for r in rows if r[field] is not None)
    if not total("weighted_usd") or not total("mfn_weight_kusd"):
        return None
    bound = total("bound_rated_usd") / total("weighted_usd")
    applied = total("mfn_rated_kusd") / total("mfn_weight_kusd")
    if bound >= applied and total("non_ad_valorem_usd") <= 0.1 * total("matched_usd"):
        return bound - applied
    return None


def test_the_bound_fact_reads_back_as_the_mart_of_the_build(built):
    """The fact holds the newest date of data/history/bound_rates_by_group.csv row for row: 646 rows, the 16
    groups and All Products of the 38 places whose Schedule was read."""
    facts = built["tables"]["bound_groups"]
    history = read_csv(built["history"] / "bound_rates_by_group.csv")
    newest = [r for r in history if r["as_of"] == max(h["as_of"] for h in history)]
    assert len(facts) == len(newest) == 646 and len({f["place_iso3"] for f in facts}) == 38
    mart = {(r["place"], r["product_group"]): r for r in newest}
    for fact in facts:
        row = mart[fact["place_iso3"], fact["product_group"]]
        assert (fact["lines"], fact["unbound_lines"], fact["binding"]) == \
            (int(row["lines"]), int(row["unbound_lines"]), row["binding"])
        for field in ("bound_simple", "bound_weighted", "weighted_usd", "overhang_simple", "overhang_weighted"):
            assert fact[field] == (pytest.approx(float(row[field]), abs=1e-6) if row[field] else None), field


def test_the_bound_sheet_gives_the_marts_overhang_for_one_row_and_sums_over_the_eu(built):
    """The workbook's trade-weighted overhang, worked in Python from the fact: for every single place and group it
    is the mart's overhang_weighted (blank where the mart's is); over the EU's 27 members and one group it is the
    same as for one of them, since they share the EU's Schedule, and over all of them it divides summed dollars."""
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.bound_groups")
    formula = source.find("column[@name='[Calculation_overhang_weighted]']/calculation").get("formula")
    assert formula == OVERHANG_FORMULA
    sheet = next(s for s in root.findall("worksheets/worksheet")
                 if s.get("name") == "Room under the bindings, trade-weighted on US goods")
    assert sheet.find("table/rows").text == "[federated.bound_groups].[none:country_name:nk]"
    assert sheet.find("table/cols").text == "[federated.bound_groups].[none:product_group:nk]"
    facts = built["tables"]["bound_groups"]
    for fact in facts:
        got = tableau_overhang([fact])
        want = fact["overhang_weighted"]
        assert (got is None and want is None) or got == pytest.approx(want, abs=1e-4), \
            (fact["place_iso3"], fact["product_group"], got, want)
    eu = [f for f in facts if f["schedule"] == "EUN" and f["product_group"] == "Chemicals"]
    assert len(eu) == 27
    # 27 members' dollars on one Schedule: a sum over a sum, not the mean of 27 overhangs.
    bound = sum(f["bound_rated_usd"] for f in eu) / sum(f["weighted_usd"] for f in eu)
    applied = sum(f["mfn_rated_kusd"] for f in eu) / sum(f["mfn_weight_kusd"] for f in eu)
    assert tableau_overhang(eu) == (pytest.approx(bound - applied) if bound >= applied else None)
    germany = next(f for f in eu if f["place_iso3"] == "DEU")
    assert germany["mfn_weighted_us"] == 1.53 and round(germany["bound_weighted"], 2) == 3.55
    assert tableau_overhang([germany]) == pytest.approx(germany["overhang_weighted"], abs=1e-4)
    assert round(germany["overhang_weighted"], 2) == 2.02
    # Before the HS correlation the Schedule's lines carried only the dollars under codes it prints: 1.08%, below the
    # MFN rate, so no overhang.
    assert round(germany["bound_weighted_direct"], 2) == 1.08


OVERHANG_AVE_FORMULA = (
    "IF SUM([bound_ave_rated_usd]) / SUM([bound_ave_weight_usd]) >= SUM([mfn_ave_rated_kusd]) / SUM([mfn_ave_weight_kusd]) "
    "AND SUM([unconverted_usd]) <= 0.1 * SUM([matched_usd]) "
    "THEN SUM([bound_ave_rated_usd]) / SUM([bound_ave_weight_usd]) - SUM([mfn_ave_rated_kusd]) / SUM([mfn_ave_weight_kusd]) END")


def tableau_overhang_ave(rows):
    """OVERHANG_AVE_FORMULA over `rows` of the fact, in Python, with Tableau's SUM skipping nulls."""
    def total(field):
        return sum(r[field] for r in rows if r[field] is not None)
    if not total("bound_ave_weight_usd") or not total("mfn_ave_weight_kusd"):
        return None
    bound = total("bound_ave_rated_usd") / total("bound_ave_weight_usd")
    applied = total("mfn_ave_rated_kusd") / total("mfn_ave_weight_kusd")
    if bound >= applied and total("unconverted_usd") <= 0.1 * total("matched_usd"):
        return bound - applied
    return None


def test_the_bound_sheets_equivalents_give_switzerlands_share_and_room_as_the_mart(built):
    """The fact's columns with the equivalents of the duties per 100 kg: the workbook's share of US goods with one
    and its overhang with them, worked in Python, are the mart's ave_share and overhang_weighted_ave on each of
    Switzerland's rows (31.01% over all products, no room there; Food Products 3.85 points), and a place with no
    equivalent gets its plain trade-weighted figures back."""
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.bound_groups")
    formula = source.find("column[@name='[Calculation_overhang_weighted_ave]']/calculation").get("formula")
    assert formula == OVERHANG_AVE_FORMULA
    assert source.find("column[@name='[Calculation_ave_share]']/calculation").get("formula") == \
        "100 * SUM([ave_usd]) / SUM([exports_usd])"
    mapped = {m.get("key") for m in source.findall("connection/cols/map")}
    assert {"[ave_usd]", "[ave_fallback_usd]", "[bound_ave_rated_usd]", "[bound_ave_weight_usd]", "[unconverted_usd]",
            "[mfn_ave_rated_kusd]", "[mfn_ave_weight_kusd]"} <= mapped
    facts = built["tables"]["bound_groups"]
    swiss = {f["product_group"]: f for f in facts if f["place_iso3"] == "CHE"}
    assert len(swiss) == 17
    for group, fact in swiss.items():
        got, want = tableau_overhang_ave([fact]), fact["overhang_weighted_ave"]
        assert (got is None and want is None) or got == pytest.approx(want, abs=1e-4), (group, got, want)
        assert 100 * fact["ave_usd"] / fact["exports_usd"] == pytest.approx(fact["ave_share"], abs=1e-4)
    whole = swiss["All Products"]
    assert round(100 * whole["ave_usd"] / whole["exports_usd"], 2) == 31.01
    assert round(100 * whole["ave_fallback_usd"] / whole["exports_usd"], 2) == 27.17
    assert tableau_overhang_ave([whole]) is None
    assert round(tableau_overhang_ave([swiss["Food Products"]]), 2) == 3.85
    australia = next(f for f in facts if f["place_iso3"] == "AUS" and f["product_group"] == "All Products")
    assert australia["ave_usd"] == 0.0
    assert tableau_overhang_ave([australia]) == pytest.approx(tableau_overhang([australia]), abs=1e-4)


def test_the_bound_sheets_shares_are_sums_over_sums_and_add_up_to_100(built):
    """The three calculated shares of the bound data source divide summed dollars, and over any set of rows (one
    place, the EU's 27 members, everything) they add up to 100: every dollar is matched directly, through the HS
    correlation or not at all."""
    root = ElementTree.parse(str(WORKBOOK)).getroot()
    source = next(d for d in root.findall("datasources/datasource") if d.get("name") == "federated.bound_groups")
    formulas = {name: source.find("column[@name='[Calculation_%s_share]']/calculation" % name).get("formula")
                for name in ("direct", "correlated", "unmatched")}
    assert formulas == {name: "100 * SUM([%s_usd]) / SUM([exports_usd])" % name
                        for name in ("direct", "correlated", "unmatched")}
    facts = [f for f in built["tables"]["bound_groups"] if f["product_group"] != "All Products"]
    for rows in ([f for f in facts if f["place_iso3"] == "MEX"], [f for f in facts if f["schedule"] == "EUN"], facts):
        shares = [100 * sum(f["%s_usd" % n] for f in rows) / sum(f["exports_usd"] for f in rows)
                  for n in ("direct", "correlated", "unmatched")]
        assert sum(shares) == pytest.approx(100.0)
    mexico = [f for f in built["tables"]["bound_groups"] if (f["place_iso3"], f["product_group"]) == ("MEX", "All Products")]
    assert round(100 * mexico[0]["unmatched_usd"] / mexico[0]["exports_usd"], 2) == 0.07

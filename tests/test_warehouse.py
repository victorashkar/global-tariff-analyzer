"""The dbt project in warehouse/ on two refreshes made by hand, three chapter 99 headings each.

Between them one heading is added (9903.05.22), one ended (9903.05.21) and one re-rated from 10 to 15
points (9903.05.20); one ordinary line goes from 6.8% to 7%. The fourth heading, in an action marked ended,
does not change. Vietnam's bound average for all products goes from 11.38 to 11.50 with the second refresh of
the bound rates; its manufactured products do not change. dbt runs here, so these tests need
warehouse/requirements.txt installed (CI installs it).
"""
import reconciliation_inputs  # noqa: E402
import csv
import json
import shutil

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

from tariffatlas.history import History                         # noqa: E402
from tariffatlas.paths import DATA                              # noqa: E402

STORED_DOCUMENTS = DATA / "federal_register" / "documents.jsonl"

PROGRAMS = [
    {"id": "test-ended", "name": "An action that has ended", "ranges": [["9903.01.01", "9903.01.99"]],
     "status": "ended", "evidence": [{"document": "2026-00002", "quote": "shall no longer be in effect"}]},
    {"id": "test-live", "name": "An action in force", "ranges": [["9903.05.20", "9903.05.29"]],
     "status": "in force", "evidence": [{"document": "2026-00001", "quote": "shall impose a tariff"},
                                        {"document": "2026-00003", "quote": "on or after"}]}]


def heading(htsno, points, countries):
    general = "The duty provided in the applicable subheading + %g%%" % points
    return {"htsno": htsno, "description": "Articles the product of %s" % " ".join(countries), "general": general,
            "kind": "additive", "points": float(points), "countries": countries,
            "url": "https://hts.usitc.gov/search?query=" + htsno}


def line(htsno, general):
    return {"htsno": htsno, "indent": 1, "description": "Line " + htsno, "units": ["No."], "general": general,
            "special": "Free (AU,KR)", "other": "20%"}


# One line of a real EU act, 2025/1564 Annex V (soya beans, 1201 90 00, 25% from 1 December 2025), with the act's
# own dates as read from it and none of the suspensions the EU adopted: what the snapshot would record had the EU
# applied it, with the notice that notified it, G/L/1237/Suppl.2 (25%; its stored row), and its line in the
# schedule (US and EU codes agree to 6 digits; the test wto_lines_are_real_hs_codes looks for it). Read on 20 November 2025 the line is pending;
# read on 5 December 2025, in force.
ENACTED_ACT = {"member": "the European Union", "act": "2025/1564", "celex": "32025R1564", "kind": "measures",
               "title": "COMMISSION IMPLEMENTING REGULATION (EU) 2025/1564", "adopted": "2025-07-24",
               "published": "2025-07-24", "in_force_from": "2025-07-25", "repealed_by": "", "repealed_from": "",
               "repeal_quote": "", "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025R1564"}
ENACTED_ANNEX = {"act": "2025/1564", "annex": "V", "applies_from": "2025-12-01", "rates_named": "25", "lines": 1,
                 "quote": "an additional ad valorem duty of a rate of 25% on imports of products listed in Annex V, "
                          "as specified therein, from 1 December 2025"}
ENACTED_LINE = {"member": "the European Union", "act": "2025/1564", "annex": "V", "code": "12019000", "taric": "",
                "hs6": "120190", "printed": "25 %", "extra_rate": "25"}


NOTICE = next(r for r in csv.DictReader((DATA / "wto" / "notices.csv").open(newline="", encoding="utf-8"))
              if r["symbol"] == "G/L/1237/Suppl.2")
NOTICE_LINE = {"symbol": "G/L/1237/Suppl.2", "member": "the European Union", "annex": "II", "code": "12019000",
               "line": "1201 90 00", "hs6": "120190", "extra_rate": "25.0"}


def write_enacted(folder):
    from tariffatlas import enacted, wto_refresh
    from tariffatlas.sources import eu_acts, wto
    (folder / "wto").mkdir(parents=True, exist_ok=True)
    for path, fields, row in ((folder / "wto" / "notices.csv", wto.NOTICE_FIELDS, NOTICE),
                              (folder / "wto" / "notice_lines.csv", wto_refresh.LINE_FIELDS, NOTICE_LINE)):
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerow(row)
    out = folder / "enacted"
    out.mkdir(parents=True, exist_ok=True)
    for name, fields, rows in ((enacted.ACTS, eu_acts.ACT_FIELDS, [ENACTED_ACT]),
                               (enacted.ANNEXES, eu_acts.ANNEX_FIELDS, [ENACTED_ANNEX]),
                               (enacted.LINES, eu_acts.LINE_FIELDS, [ENACTED_LINE]),
                               (enacted.SUSPENSIONS, eu_acts.SUSPENSION_FIELDS, [])):
        with (out / name).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


def write_refresh(folder, dates, headings, lines, bound_all=11.38):
    (folder / "hts").mkdir(parents=True)
    (folder / "wits").mkdir()
    manifest = {name: {"files": [], "retrieved": day} for name, day in dates.items()}
    manifest["census"] = {"files": [], "retrieved": dates["comtrade"], "months": "2025-04 to 2025-12"}
    manifest["census_hts10"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest["wto_notifications"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest["us_exports"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest["eurostat_cn8"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest.setdefault("enacted", {"files": [], "retrieved": dates["comtrade"]})
    manifest["census_exports_sb8"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest["bound_lines"] = {"files": [], "retrieved": dates["comtrade"]}
    manifest["hs_correlation"] = {"files": [], "retrieved": dates["comtrade"]}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    # The seed stacking_rules quotes stored Federal Register documents; the build reads them from here.
    (folder / "federal_register").mkdir(exist_ok=True)
    shutil.copy(STORED_DOCUMENTS, folder / "federal_register" / "documents.jsonl")
    shutil.copy(STORED_DOCUMENTS.with_name("document_parts.jsonl"), folder / "federal_register" / "document_parts.jsonl")
    shutil.copytree(STORED_DOCUMENTS.parent.parent / "fta_origin", folder / "fta_origin")
    # The registry names the countries of the Tableau dimension tableau_countries (tests/test_tableau.py).
    (folder / "countries.csv").write_text("iso3,numeric,name,wits_code,wits_year\nVNM,704,Vietnam,VNM,2023\n")
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": headings}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines))
    # No product lists and no trade by code: the mart scenario_list_coverage is built empty (tests/test_list_coverage.py
    # builds it on a list of its own).
    (folder / "hts" / "lists.csv").write_text("list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n")
    (folder / "hts" / "list_codes.csv").write_text("list_key,heading,title,entry,hts_prefix\n")
    (folder / "comtrade").mkdir()
    (folder / "comtrade" / "us_imports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    # No Census imports either: the mart usmca_claimed_share is built empty (tests/test_usmca_claimed_share.py).
    (folder / "census").mkdir()
    (folder / "census" / "usmca_monthly").mkdir(parents=True, exist_ok=True)
    (folder / "census" / "usmca_monthly" / "2025-04.csv").write_text("year,month,partner,hs6,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n")
    (folder / "census" / "imports_hts10_ch44_87_94.csv").write_text("partner,year,hts10,value_usd\n")
    (folder / "census" / "imports_hs6_ch44_87_94.csv").write_text("partner,year,hs6,value_usd\n")
    if "enacted" in dates:
        write_enacted(folder)
    reconciliation_inputs.write_empty(folder)
    (folder / "hts" / "note52_lists.csv").write_text("subdivision,heading,lifts,hts_prefix,entry,condition_text\n")
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted,"
        "mfn_duty_free_share,ahs_duty_free_share\n"
        "VNM,WLD,2023,All Products,1000,9.5,5.1,9.6,5.2,34.5,47.25\n")
    (folder / "wits" / "bound.csv").write_text(
        "reporter,product_group,year,bound_simple,bound_lines_share,mfn_simple\n"
        "VNM,All Products,2022,%s,93.82,9.65\n"
        "VNM,Manufactured products,2022,10.78,98.68,8.66\n" % bound_all)
    return folder


FIRST = {"hts": "2026-01-05", "fedreg": "2026-01-05", "chapters": "2026-01-05", "wits": "2026-01-05",
         "wits_bound": "2026-01-05", "lists": "2026-01-05", "comtrade": "2026-01-05", "enacted": "2025-11-20"}
SECOND = {"hts": "2026-02-10", "fedreg": "2026-01-20", "chapters": "2026-02-10", "wits": "2026-01-05",
          "wits_bound": "2026-02-10", "lists": "2026-01-05", "comtrade": "2026-01-05", "enacted": "2025-12-05"}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("refreshes")
    history = root / "history"
    first = write_refresh(root / "first", FIRST,
                          [heading("9903.01.10", 25, ["CHN"]), heading("9903.05.20", 10, ["VNM"]),
                           heading("9903.05.21", 12.5, ["THA"])],
                          [line("0101.30.00", "6.8%"), line("0201.10.05", "4%"), line("1201.90.00", "Free")])
    second = write_refresh(root / "second", SECOND,
                           [heading("9903.01.10", 25, ["CHN"]), heading("9903.05.20", 15, ["VNM"]),
                            heading("9903.05.22", 10, ["IDN"])],
                           [line("0101.30.00", "7%"), line("0201.10.05", "4%"), line("1201.90.00", "Free")],
                           bound_all=11.5)
    warehouse.record(first, history)
    changes = warehouse.record(second, history, start_date="2026-01-05", end_date="2026-02-10")
    return {"first": first, "second": second, "history": history, "changes": changes}


def summary(rows):
    return [(r["part"], r["htsno"], r["change"], r["field"], r["before_value"], r["after_value"],
             r["before_points"], r["after_points"]) for r in rows]


def test_the_mart_lists_exactly_one_added_one_ended_one_re_rated_heading_and_one_changed_line(built):
    plus = "The duty provided in the applicable subheading + %s%%"
    assert summary(built["changes"]) == [
        ("chapter 99", "9903.05.20", "re-rated", "rate", plus % 10, plus % 15, 10.0, 15.0),
        ("chapter 99", "9903.05.21", "ended", "rate", plus % 12.5, "", 12.5, None),
        ("chapter 99", "9903.05.22", "added", "rate", "", plus % 10, None, 10.0),
        ("ordinary", "0101.30.00", "rate text changed", "general", "6.8%", "7%", None, None)]
    # The dates come from the manifests: the headings' later date is the schedule's (Feb 10), not the
    # Federal Register's (Jan 20); every change took effect on the second refresh.
    assert {str(r["effective_on"]) for r in built["changes"]} == {"2026-02-10"}
    assert {r["start_date"].isoformat() for r in built["changes"]} == {"2026-01-05"}
    assert [r["documents"] for r in built["changes"][:3]] == ["2026-00001 2026-00003"] * 3


def test_the_history_files_hold_each_period_with_its_dates(built):
    with (built["history"] / "headings.csv").open() as handle:
        rows = [(r["htsno"], r["valid_from"], r["valid_to"], r["points"], r["status"]) for r in csv.DictReader(handle)]
    assert rows == [("9903.01.10", "2026-01-05", "", "25.0", "ended"),
                    ("9903.05.20", "2026-01-05", "2026-02-10", "10.0", "in force"),
                    ("9903.05.20", "2026-02-10", "", "15.0", "in force"),
                    ("9903.05.21", "2026-01-05", "2026-02-10", "12.5", "in force"),
                    ("9903.05.22", "2026-02-10", "", "10.0", "in force")]
    with (built["history"] / "wits_rates.csv").open() as handle:
        rows = [("%s/%s/%s" % (r["reporter"], r["partner"], r["product_group"]), r["valid_from"], r["valid_to"],
                 r["mfn_simple"], r["mfn_duty_free_share"], r["bound_year"], r["bound_simple"], r["bound_lines_share"])
                for r in csv.DictReader(handle)]
    # The WITS table did not change, but the bound rates were refreshed on Feb 10, so the all-products row of
    # Vietnam and the world gets a new period then; the manufactured row, a bound-only row, does not.
    assert rows == [("VNM/WLD/All Products", "2026-01-05", "2026-02-10", "9.6", "34.5", "2022", "11.38", "93.82"),
                    ("VNM/WLD/All Products", "2026-02-10", "", "9.6", "34.5", "2022", "11.5", "93.82"),
                    ("VNM/WLD/Manufactured products", "2026-01-05", "", "", "", "2022", "10.78", "98.68")]


def test_the_snapshot_shows_a_line_going_from_pending_to_in_force(built):
    """Issue 186: 2025/1564's soya beans (Annex V, 25% from 1 December 2025), read on 20 November 2025 and again on
    5 December 2025 with no suspension: the snapshot partner_measure_lines_history keeps the line pending, with the
    date it applies from as the reason, until the second refresh, and in force from it."""
    with (built["history"] / "partner_measure_lines.csv").open() as handle:
        rows = [(r["code"], r["valid_from"], r["valid_to"], r["status"], r["act"], r["annexes"], r["enacted_rate"],
                 r["applies_from"], r["reason"], r["notices"], r["notified_rate"]) for r in csv.DictReader(handle)]
    assert rows == [
        ("12019000", "2025-11-20", "2025-12-05", "enacted, pending", "2025/1564", "V", "25.0", "2025-12-01",
         "applies from 2025-12-01", "G/L/1237/Suppl.2", "25.0"),
        ("12019000", "2025-12-05", "", "in force", "2025/1564", "V", "25.0", "2025-12-01", "", "G/L/1237/Suppl.2",
         "25.0")]


def test_the_app_reader_gives_the_same_list_as_the_dbt_model(built):
    import datetime
    history = History.load(built["history"])
    ours = [dict(zip(("part", "htsno", "change", "field", "before_value", "after_value", "before_points",
                      "after_points"), c.row()[:8])) for c in
            history.changes_between(datetime.date(2026, 1, 5), datetime.date(2026, 2, 10))]
    assert summary(ours) == summary(built["changes"])
    assert history.dates() == [datetime.date(2026, 1, 5), datetime.date(2026, 2, 10)]


def test_a_second_run_on_the_same_refresh_date_leaves_the_history_as_it_was(built):
    before = {p.name: p.read_text() for p in built["history"].iterdir()}
    again = warehouse.record(built["second"], built["history"], start_date="2026-01-05", end_date="2026-02-10")
    assert {p.name: p.read_text() for p in built["history"].iterdir()} == before
    assert summary(again) == summary(built["changes"])


def test_a_refresh_dated_before_the_history_is_refused(built):
    with pytest.raises(warehouse.WarehouseError, match="later than the refresh date 2026-01-05"):
        warehouse.record(built["first"], built["history"])


def test_dbt_gives_the_committed_headings_the_status_the_app_gives_them(store, tmp_path):
    """The SQL copy of programs.heading_status agrees with the Python one on all stored headings."""
    warehouse.record(history_dir=tmp_path)
    with (tmp_path / "headings.csv").open() as handle:
        dbt_status = {r["htsno"]: r["status"] for r in csv.DictReader(handle)}
    assert dbt_status == {h["htsno"]: h["program"]["status"] for h in store.headings}


def test_the_period_test_fails_a_history_where_one_heading_has_two_open_periods(built, tmp_path):
    history = tmp_path / "history"
    history.mkdir()
    rows = (built["history"] / "headings.csv").read_text().splitlines()
    overlapping = rows[1].replace("9903.01.10,2026-01-05,", "9903.01.10,2026-01-04,")
    (history / "headings.csv").write_text("\n".join(rows[:2] + [overlapping] + rows[2:]) + "\n")
    with pytest.raises(warehouse.WarehouseError, match="valid_periods"):
        warehouse.record(built["second"], history)


@pytest.fixture(scope="module")
def overhang(tmp_path_factory):
    """The binding_overhang mart built by dbt from the stored data/wits/bound.csv."""
    import duckdb
    folder = tmp_path_factory.mktemp("stored")
    warehouse.record(history_dir=folder / "history", database=folder / "history.duckdb")
    with duckdb.connect(str(folder / "history.duckdb")) as connection:
        cursor = connection.execute("select * from main.binding_overhang")
        names = [d[0] for d in cursor.description]
        return {(r[0], r[1]): dict(zip(names, r)) for r in cursor.fetchall()}


def stored_bound(reporter, group):
    with (DATA / "wits" / "bound.csv").open() as handle:
        return next(r for r in csv.DictReader(handle) if r["reporter"] == reporter and r["product_group"] == group)


def test_overhang_of_mexico_and_brazil_worked_out_by_hand(overhang):
    """data/wits/bound.csv: Mexico, all products, 2022: bound 34.99, MFN 7.24, 99.98% of lines bound;
    Brazil, manufactured products, 2022: bound 30.59, MFN 15.14, 100% bound. By hand: 34.99 - 7.24 = 27.75 and
    30.59 - 15.14 = 15.45 points of room before either breaks its bindings."""
    assert stored_bound("MEX", "All Products") == {"reporter": "MEX", "product_group": "All Products", "year": "2022",
                                                   "bound_simple": "34.99", "bound_lines_share": "99.98",
                                                   "mfn_simple": "7.24"}
    assert stored_bound("BRA", "Manufactured products")["bound_simple"] == "30.59"
    assert stored_bound("BRA", "Manufactured products")["mfn_simple"] == "15.14"
    mexico, brazil = overhang["MEX", "All Products"], overhang["BRA", "Manufactured products"]
    assert (mexico["binding"], mexico["overhang"], mexico["year"]) == ("fully bound", 27.75, 2022)
    assert (brazil["binding"], brazil["overhang"], brazil["year"]) == ("fully bound", 15.45, 2022)


def test_india_has_unbound_lines_so_no_overhang(overhang):
    """India, all products, 2021: 74.39% of lines bound, so 100 - 74.39 = 25.61% have no ceiling at all."""
    india = overhang["IND", "All Products"]
    assert (india["binding"], india["overhang"], india["unbound_lines_share"]) == ("partly bound", None, 25.61)
    assert india["gap_of_averages"] == round(51.96 - 14.85, 2)


def test_a_bound_average_below_the_applied_one_is_not_read_as_negative_room(overhang):
    """Germany's (the EU's) manufactured products, 2021: 100% bound, bound average 4.0 and MFN average 4.1."""
    germany = overhang["DEU", "Manufactured products"]
    assert (germany["binding"], germany["overhang"], germany["gap_of_averages"]) == ("not comparable", None, -0.1)
    assert all(r["overhang"] is None or r["overhang"] >= 0 for r in overhang.values())


def test_the_app_judges_every_stored_row_as_the_dbt_mart_does(overhang, store):
    ours = {(iso, r["product_group"]): r for iso in store.bound for r in store.bindings(iso)}
    assert set(ours) == set(overhang)
    for key, row in overhang.items():
        assert (ours[key]["binding"], ours[key]["overhang"], ours[key]["gap_of_averages"]) == \
            (row["binding"], row["overhang"], row["gap_of_averages"]), key


def test_the_tableau_extract_counts_the_heading_added_and_the_one_ended_on_the_second_refresh(built, tmp_path):
    """The two hand-made refreshes in the Tableau extract: 9903.05.22 added and 9903.05.21 ended on Feb 10, so
    three headings are in the schedule on both dates. Vietnam's groups are 93.82% and 98.68% bound, both under
    the 99 a full binding needs, so neither has an overhang."""
    pytest.importorskip("tableauhyperapi")
    import datetime
    import shutil
    import tableau_extract
    from test_tableau import read_extract
    shutil.copytree(built["history"], tmp_path / "history")
    tableau_extract.build(tmp_path / "x.hyper", data_dir=built["second"], history_dir=tmp_path / "history")
    tables = read_extract(tmp_path / "x.hyper")
    refreshes = [(r["refreshed_on"], r["headings_in_schedule"], r["headings_added"], r["headings_ended"],
                  r["ordinary_lines_added"], r["ordinary_lines_ended"]) for r in tables["refreshes"]]
    assert refreshes == [(datetime.date(2026, 1, 5), 3, None, None, None, None),
                         (datetime.date(2026, 2, 10), 3, 1, 1, 0, 0)]
    rates = [(r["refresh_date"].isoformat(), r["product_group"], r["bound_simple"], r["binding"], r["overhang"])
             for r in tables["rates"]]
    assert rates == [("2026-01-05", "All Products", 11.38, "partly bound", None),
                     ("2026-01-05", "Manufactured products", 10.78, "partly bound", None),
                     ("2026-02-10", "All Products", 11.5, "partly bound", None),
                     ("2026-02-10", "Manufactured products", 10.78, "partly bound", None)]
    assert [(r["country_iso3"], r["country_name"]) for r in tables["countries"]] == [("VNM", "Vietnam"),
                                                                                     ("WLD", "World")]

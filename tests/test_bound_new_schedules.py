"""The five Schedules of issue 185: Switzerland, Australia, Viet Nam, Chinese Taipei (Taiwan on the map) and the UK.

One line of each Schedule read, checked by hand against the row of its CTS page (tests/data/wto/
cts_new_schedules_lines.html, cut whole from the pages read on 2026-12-19) and the head of the page that names its
HS edition (tests/data/wto/cts_<member>_part1-section2_head.html):

    Schedule        line          what                                   final bound duty          edition
    Switzerland     7108.13.00    gold, other semi-manufactured forms     320.00 Fr./100 kg brut    HS2007
    Australia       8704.10       dumpers for off-highway use             5%                        HS2012
    Viet Nam        0802.51.00    almonds, in shell                       15%                       HS2017
    Chinese Taipei  1001.99.00    other wheat and meslin                  6.5%                      HS2017

(0802.51 is "almonds, in shell" in HS2017; its row prints only "- - In shell" under the heading.) The UK's page
names no edition and both parts of its table have no rows: its Schedule is not consolidated in the CTS yet.

One trade-weighted average by hand from three lines of Viet Nam's Schedule (all Vegetable, chapters 6 to 15), with
what the US sold Viet Nam under each code in 2025 (UN Comtrade, data/wto/us_exports_bound_hs6.csv):

    line          what                         bound    US goods, 2025     rate x dollars
    1201.90.00    soya beans, other            5%       $580,684,606       2,903,423,030
    0802.51.00    almonds, in shell            15%      $392,072,969       5,881,094,535
    0802.12.00    almonds, shelled             10%      $215,374,817       2,153,748,170
                                                        $1,188,132,392     10,938,265,735

    simple           (5 + 15 + 10) / 3                     = 10%
    trade-weighted   10,938,265,735 / 1,188,132,392       = 9.2063%  (the 15% almonds weigh a third of the dollars)
    WITS, Viet Nam, Vegetable, 2023: MFN simple 14.54%, MFN on US goods 4.54%
    gaps             10 - 14.54 = -4.54 (no room: not taken alike), 9.2063 - 4.54 = 4.6663 points of room
"""
import csv
import json
import shutil

import pytest

from tariffatlas import bound_refresh
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import cts
from test_bound_rates import spark  # noqa: F401  (the module's Spark session, a fixture)

WTO = DATA / "wto"
FIXTURES = ROOT / "tests" / "data" / "wto"
NEW = {"CHE": "switzerland", "AUS": "australia", "VNM": "viet-nam", "TWN": "chinese-taipei"}
HAND = {
    "CHE": ("71081300", "710813", "320.00 Fr./100 kg brut", "non ad valorem", None, "HS2007"),
    "AUS": ("870410", "870410", "5%", "ad valorem", 5.0, "HS2012"),
    "VNM": ("08025100", "080251", "15%", "ad valorem", 15.0, "HS2017"),
    "TWN": ("10019900", "100199", "6.5%", "ad valorem", 6.5, "HS2017"),
}
THREE = [("1201.90.00", "12019000", "120190", 5.0, 580684606), ("0802.51.00", "08025100", "080251", 15.0, 392072969),
         ("0802.12.00", "08021200", "080212", 10.0, 215374817)]
VNM_VEGETABLE_MFN = (14.54, 4.54)


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# One line of each new Schedule against its CTS page.

def test_one_line_of_each_new_schedule_is_stored_as_its_cts_page_prints_it():
    printed = {r["line"]: r for r in cts.parse((FIXTURES / "cts_new_schedules_lines.html").read_text(), "", "")}
    stored = {(r["schedule"], r["line"]): r for r in read(WTO / "bound_lines.csv") if r["schedule"] in NEW}
    editions = {r["schedule"]: r for r in read(WTO / bound_refresh.EDITIONS)}
    for schedule, (line, hs6, text, kind, rate, edition) in HAND.items():
        page = printed[line]
        assert (page["hs6"], page["bound_text"], page["kind"], page["bound_rate"]) == (hs6, text, kind, rate)
        row = stored[schedule, line]
        assert (row["hs6"], row["bound_text"], row["kind"]) == (hs6, text, kind), schedule
        assert row["bound_rate"] == ("" if rate is None else str(rate)) and row["description"] == page["description"]
        head = (FIXTURES / ("cts_%s_part1-section2_head.html" % NEW[schedule])).read_text()
        assert cts.edition(head) == (edition, "Harmonized System version HS %s" % edition[2:])
        assert editions[schedule]["hs_edition"] == edition
        assert editions[schedule]["url"] == cts.PAGE % (NEW[schedule], "part1-section2")
    # Australia prints the 6-digit code alone; Viet Nam and Chinese Taipei add two zeros; Switzerland prints its
    # own 8-digit line, bound per 100 kg gross like most of its Schedule.
    assert printed["71081300"]["description"] == "- - sous autres formes mi -ouvrées"


def test_the_new_schedules_are_stored_whole_with_their_places_and_kinds():
    lines = read(WTO / "bound_lines.csv")
    counts = {s: {k: 0 for k in ("ad valorem", "non ad valorem", "unbound")} for s in NEW}
    for r in lines:
        if r["schedule"] in counts:
            counts[r["schedule"]][r["kind"]] += 1
    assert counts == {"CHE": {"ad valorem": 1432, "non ad valorem": 6963, "unbound": 81},
                      "AUS": {"ad valorem": 5848, "non ad valorem": 55, "unbound": 216},
                      "VNM": {"ad valorem": 8179, "non ad valorem": 20, "unbound": 0},
                      "TWN": {"ad valorem": 8971, "non ad valorem": 174, "unbound": 0}}
    # Every ad valorem line of Switzerland's is bound at 0%: its duties are per 100 kg gross.
    assert {r["bound_rate"] for r in lines if r["schedule"] == "CHE" and r["kind"] == "ad valorem"} == {"0.0"}
    places = {(r["schedule"], r["place"]) for r in read(WTO / "bound_places.csv")}
    assert {("CHE", "CHE"), ("AUS", "AUS"), ("VNM", "VNM"), ("TWN", "TWN")} <= places and len(places) == 38
    exported = {r["partner"] for r in read(WTO / "us_exports_bound_hs6.csv")}
    assert set(NEW) <= exported


def test_the_uk_is_asked_for_but_its_cts_pages_print_no_schedule_so_it_is_not_stored():
    assert bound_refresh.SCHEDULES["united-kingdom"] == ("GBR", ("GBR",))
    head = (FIXTURES / "cts_united-kingdom_part1-section2_head.html").read_text()
    with pytest.raises(Exception, match="HS version"):
        cts.edition(head)
    assert "GBR" not in {r["schedule"] for r in read(WTO / "bound_lines.csv")}
    assert "GBR" not in {r["place"] for r in read(WTO / "bound_places.csv")}
    manifest = json.loads((DATA / "manifest.json").read_text())["bound_lines"]
    assert manifest["not_read"] == {"united-kingdom": "GBR"} and len(manifest["schedules"]) == 12


def test_an_empty_schedule_fails_alone_and_leaves_nothing_staged(tmp_path):
    def nothing(member, code, part, **kwargs):
        return []
    with pytest.raises(bound_refresh.Unconsolidated, match="united-kingdom"):
        bound_refresh.read_schedule("united-kingdom", tmp_path, log=lambda *_: None, fetch=nothing,
                                    fetch_edition=lambda *a, **k: pytest.fail("no edition is asked for"))
    assert list(tmp_path.iterdir()) == []


def test_merging_with_nothing_staged_writes_the_stored_files_back_byte_for_byte(tmp_path):
    (tmp_path / "wto").mkdir()
    names = ("bound_lines.csv", "bound_editions.csv", "bound_places.csv")
    for name in names:
        shutil.copy(WTO / name, tmp_path / "wto" / name)
    report = bound_refresh.merge(tmp_path, tmp_path / "staged", log=lambda *_: None)
    assert report["read"] == [] and report["missing"] == ["GBR"] and len(report["kept"]) == 12
    for name in names:
        assert (tmp_path / "wto" / name).read_bytes() == (WTO / name).read_bytes(), name


# Three lines of Viet Nam's Schedule by hand, from the stored files, through the Spark job and the dbt mart.

def test_three_lines_of_viet_nam_worked_by_hand_from_the_stored_lines_and_exports():
    lines = {r["line"]: r for r in read(WTO / "bound_lines.csv") if r["schedule"] == "VNM"}
    exports = {r["hs6"]: int(r["value_usd"]) for r in read(WTO / "us_exports_bound_hs6.csv") if r["partner"] == "VNM"}
    for _, line, hs6, rate, usd in THREE:
        assert float(lines[line]["bound_rate"]) == rate and lines[line]["kind"] == "ad valorem"
        assert sum(1 for r in lines.values() if r["hs6"] == hs6) == 1
        assert exports[hs6] == usd
    rated = sum(rate * usd for *_, rate, usd in THREE)
    dollars = sum(usd for *_, usd in THREE)
    assert (rated, dollars) == (10938265735, 1188132392)
    assert sum(rate for *_, rate, _ in THREE) / 3 == 10.0
    assert round(rated / dollars, 4) == 9.2063
    wits = {(r["partner"], r["group"]): r for r in read(DATA / "wits" / "tariffs.csv") if r["reporter"] == "VNM"}
    assert (float(wits["WLD", "Vegetable"]["mfn_simple"]), float(wits["USA", "Vegetable"]["mfn_weighted"])) == \
        VNM_VEGETABLE_MFN
    assert round(rated / dollars - VNM_VEGETABLE_MFN[1], 4) == 4.6663


def _three_line_rows():
    return [("VVV", "part1-section1a", line, hs6, "", "%g%%" % rate, "ad valorem", rate) for _, line, hs6, rate, _ in
            THREE]


def test_the_spark_job_gives_the_three_lines_worked_by_hand(spark, store):
    from tariffatlas.spark import bound_rates as job
    lines = spark.createDataFrame(_three_line_rows(), job.LINE_SCHEMA)
    places = spark.createDataFrame([("VVV", "VVV")], job.PLACE_SCHEMA)
    exports = spark.createDataFrame([("VVV", 2025, hs6, float(usd)) for _, _, hs6, _, usd in THREE], job.EXPORT_SCHEMA)
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    rows = {r.product_group: r for r in job.bound_groups(lines, places, exports, groups).collect()}
    assert set(rows) == {"Vegetable", "All Products"}
    for row in rows.values():
        assert (row.lines, row.ad_valorem_lines, row.weighted_usd) == (3, 3, 1188132392.0)
        assert row.bound_simple == pytest.approx(10.0) and row.bound_weighted == pytest.approx(10938265735 / 1188132392)


def test_the_dbt_mart_gives_the_three_lines_and_the_room_on_us_goods(tmp_path):
    """A scratch build of bound_rates_by_group on the three lines, with Viet Nam's own WITS averages for the group:
    the simple gap is negative (no room), the trade-weighted one is 4.67 points of room."""
    import duckdb

    import warehouse
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    (data / "wto").mkdir(parents=True)
    (data / "wits").mkdir()
    (data / "hs").mkdir()
    shutil.copy(DATA / "manifest.json", data / "manifest.json")
    for name in ("hs6_codes.csv", "wco_table_ii.jsonl"):
        shutil.copy(DATA / "hs" / name, data / "hs" / name)
    bound_refresh._write_csv(data / "wto" / "bound_lines.csv",
                             [dict(zip(cts.FIELDS, row)) for row in _three_line_rows()], cts.FIELDS)
    (data / "wto" / "bound_places.csv").write_text("schedule,place\nVVV,VVV\n")
    (data / "wto" / "bound_editions.csv").write_text("schedule,hs_edition,quote,url\nVVV,HS2017,,\n")
    (data / "wto" / "us_exports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    (data / "wto" / "us_exports_bound_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("VVV,2025,%s,%d\n" % (hs6, usd) for _, _, hs6, _, usd in THREE))
    header = "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted," \
             "mfn_duty_free_share,ahs_duty_free_share\n"
    simple, on_us = VNM_VEGETABLE_MFN
    (data / "wits" / "tariffs.csv").write_text(header + "VVV,WLD,2023,Vegetable,1,,,%s,,,\n"
                                                        "VVV,USA,2023,Vegetable,1,,,,%s,,\n" % (simple, on_us))
    database = tmp_path / "build.duckdb"
    warehouse.dbt("build", "--select", "+bound_rates_by_group", "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=tmp_path / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.bound_rates_by_group where product_group = 'Vegetable'")
        names = [d[0] for d in cursor.description]
        (row,) = [dict(zip(names, r)) for r in cursor.fetchall()]
    assert (row["lines"], row["bound_simple"], row["weighted_usd"]) == (3, 10.0, 1188132392.0)
    assert row["bound_weighted"] == pytest.approx(10938265735 / 1188132392, abs=1e-6)  # the mart keeps 6 decimals
    assert (row["mfn_simple"], row["mfn_weighted_us"], row["binding"]) == (14.54, 4.54, "fully bound")
    assert row["gap_simple"] == pytest.approx(-4.54) and row["overhang_simple"] is None
    assert round(row["overhang_weighted"], 4) == 4.6663


# What the new places show.

def test_the_new_places_all_products_from_the_kept_history():
    """The newest date of the mart's history, all products, for each new place: the averages, the room and why
    there is none where there is none."""
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    newest = max(r["as_of"] for r in history)
    whole = {r["place"]: r for r in history if r["as_of"] == newest and r["product_group"] == "All Products"}
    figures = {p: tuple(round(float(whole[p][f]), 2) if whole[p][f] else None
                        for f in ("bound_simple", "bound_weighted", "mfn_weighted_us", "overhang_weighted",
                                  "unmatched_share"))
               for p in NEW}
    assert figures == {"AUS": (9.69, 6.08, 2.3, 3.78, 0.01), "VNM": (14.11, 5.53, 3.05, 2.48, 0.04),
                       "CHE": (0.0, 0.0, 0.58, None, 0.01), "TWN": (6.67, 1.95, None, None, 1.48)}
    assert whole["AUS"]["binding"] == "partly bound" and whole["VNM"]["binding"] == "fully bound"
    assert whole["TWN"]["binding"] == "no applied rate"
    # Switzerland: 35.86% of what it buys from the US is on lines bound per 100 kg, more than 1 dollar in 10.
    che = whole["CHE"]
    assert round(100 * float(che["non_ad_valorem_usd"]) / float(che["matched_usd"]), 2) == 35.86


def test_the_map_and_the_country_pages_show_the_new_places(client, browser, store):
    data = {c["iso3"]: c for c in client.get("/api/map?metric=overhang_us").get_json()["countries"].values()}
    assert data["AUS"]["value"] == 3.78 and data["VNM"]["value"] == 2.48
    assert data["AUS"]["period"] == "WTO Schedule of Australia, US exports 2025"
    assert data["TWN"]["value"] is None and data["TWN"]["why"] == "WITS has no MFN average of the group"
    assert data["CHE"]["value"] is None and "36% of the dollars are on lines bound per unit" in \
        store.line_bindings.total("CHE")["why_weighted"]
    assert data["GBR"]["value"] is None and "G/MA/TAR/RS/570" in data["GBR"]["why"]
    html = browser.text("/country/VNM")
    assert "By product group, from the bound rate of every tariff line" in html and "2.48 pts" in html
    assert "printed in HS2017" in browser.text("/country/TWN")
    assert "under reservations" in browser.text("/country/GBR")

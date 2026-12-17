"""Bound rates by the 16 WITS product groups from the bound rate of every tariff line (issue 151): the CTS parser on a
stored page, a group of four lines (one unbound) worked by hand through the PySpark job and the dbt mart, a real
country's group worked from the stored lines, and the app's table and map measure.

The group worked by hand: four tariff lines, each its own 6-digit code, and a fifth code the Schedule does not print.

    line      bound duty   what the place buys from the US under it
    A  10%    ad valorem   $100
    B  20%    ad valorem   $300
    C  30%    ad valorem   $600
    D         unbound      $1,000
    (code E, not in the Schedule)  $500

    simple average           (10 + 20 + 30) / 3                              = 20%
    trade-weighted average   (100 x 10 + 300 x 20 + 600 x 30) / (100 + 300 + 600) = 25,000 / 1,000 = 25%
    WITS's MFN averages      12% simple, 18% on US goods weighted
    overhang                 20 - 12 = 8 points simple, 25 - 18 = 7 points trade-weighted

The unbound line is counted (1 line of 4, so the group is partly bound) and its $1,000 kept out of both averages;
code E's $500 is in what the place buys (exports_usd = $2,500) but on no line (matched_usd = $2,000).
"""
import csv
import json
import os
import shutil
import subprocess
import sys
from collections import Counter

import pytest

from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import cts

SAMPLE = ROOT / "tests" / "data" / "wto" / "cts_japan_part1-section2_page23.html"
WTO = DATA / "wto"
CLOSE = 0.01

HAND_LINES = [("ZZZ", "part1-section2", "84011000", "840110", "A", "10%", "ad valorem", 10.0),
              ("ZZZ", "part1-section2", "84012000", "840120", "B", "20%", "ad valorem", 20.0),
              ("ZZZ", "part1-section2", "84013000", "840130", "C", "30%", "ad valorem", 30.0),
              ("ZZZ", "part1-section2", "84014000", "840140", "D", "Unbound", "unbound", None)]
HAND_EXPORTS = [("ZZZ", 2025, "840110", 100.0), ("ZZZ", 2025, "840120", 300.0), ("ZZZ", 2025, "840130", 600.0),
                ("ZZZ", 2025, "840140", 1000.0), ("ZZZ", 2025, "840150", 500.0)]
HAND_GROUP = "Mach and Elec"
HAND_MFN = {"simple": 12.0, "weighted_us": 18.0}


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# The parser, on a stored page of the WTO's CTS.

def test_the_parser_reads_the_lines_of_a_stored_cts_page_and_skips_the_headings():
    """Page 23 of Japan's Part I Section II as the CTS pages returned it: 25 rows, of which 16 are tariff lines (the
    others are subheadings such as '----- Other:', which have no line details). Japan prints the 6-digit code in the
    first column and the line's suffix in TLS, so 2710.11 with suffix 04 is the line 27101104."""
    text = SAMPLE.read_text(encoding="utf-8")
    assert cts.total_rows(text) == 9580
    rows = cts.parse(text, "JPN", "part1-section2")
    assert len(rows) == 16 and len(set(r["line"] for r in rows)) == 16
    assert Counter(r["kind"] for r in rows) == {"ad valorem": 6, "unbound": 9, "non ad valorem": 1}
    assert rows[0] == {"schedule": "JPN", "part": "part1-section2", "line": "27101104", "hs6": "271011",
                       "description": "------ Tripropylene", "bound_text": "0%", "kind": "ad valorem",
                       "bound_rate": 0.0}
    (per_unit,) = [r for r in rows if r["kind"] == "non ad valorem"]
    assert (per_unit["line"], per_unit["bound_text"], per_unit["bound_rate"]) == ("27101111", "3,033yen/kl", None)
    assert [r["line"] for r in rows if r["kind"] == "unbound"][:2] == ["27101108", "27101112"]
    assert not any(r["description"].endswith(":") for r in rows)
    assert {r["hs6"] for r in rows} == {"271011", "271019"}


@pytest.mark.parametrize("printed, kind, rate", [
    ("3.8%", "ad valorem", 3.8), ("35", "ad valorem", 35.0), ("0%", "ad valorem", 0.0), ("Free", "ad valorem", 0.0),
    ("12,5%", "ad valorem", 12.5), ("Unbound", "unbound", None), ("U", "unbound", None), ("", "unbound", None),
    ("3,033yen/kl", "non ad valorem", None), ("8.3 + 25.7 €/100 kg/net", "non ad valorem", None),
    ("40.5% or 1,570won/kg, whichever is the greater", "non ad valorem", None),
    ("256.1%, but not < 36.67$/hl", "non ad valorem", None)])
def test_each_way_a_bound_duty_is_printed_is_read_as_its_kind(printed, kind, rate):
    assert cts.bound_duty(printed) == (kind, rate)


# The group of four lines, by hand and through the Spark job and the dbt mart.

def test_a_group_of_four_lines_one_unbound_worked_by_hand():
    rated = [(rate, usd) for (_, _, _, _, _, _, kind, rate), (_, _, _, usd) in zip(HAND_LINES, HAND_EXPORTS)
             if kind == "ad valorem"]
    simple = sum(rate for rate, _ in rated) / len(rated)
    weighted = sum(rate * usd for rate, usd in rated) / sum(usd for _, usd in rated)
    assert simple == 20.0 and weighted == 25.0
    assert sum(usd for _, usd in rated) == 1000.0
    assert simple - HAND_MFN["simple"] == 8.0 and weighted - HAND_MFN["weighted_us"] == 7.0


@pytest.fixture(scope="module")
def spark():
    from test_ordinary_rates import java_runs
    pytest.importorskip("pyspark", reason="pip install -r spark/requirements.txt")
    from tariffatlas.spark import covered_shares
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    session = covered_shares.session("tests")
    yield session
    session.stop()


def test_the_spark_job_gives_the_hand_worked_group(spark, store):
    from tariffatlas.spark import bound_rates as job
    lines = spark.createDataFrame(HAND_LINES, job.LINE_SCHEMA)
    places = spark.createDataFrame([("ZZZ", "ZZZ")], job.PLACE_SCHEMA)
    exports = spark.createDataFrame(HAND_EXPORTS, job.EXPORT_SCHEMA)
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    rows = {r.product_group: r.asDict() for r in job.bound_groups(lines, places, exports, groups).collect()}
    assert set(rows) == {HAND_GROUP, "All Products"}
    for row in rows.values():
        assert (row["lines"], row["ad_valorem_lines"], row["unbound_lines"], row["non_ad_valorem_lines"]) == (4, 3, 1, 0)
        assert row["bound_simple"] == pytest.approx(20.0) and row["bound_weighted"] == pytest.approx(25.0)
        assert (row["exports_usd"], row["matched_usd"], row["weighted_usd"], row["unbound_usd"]) == \
            (2500.0, 2000.0, 1000.0, 1000.0)
        assert row["year"] == 2025


def test_two_lines_of_one_code_share_its_dollars_evenly(spark, store):
    """A code with two lines, 10% and unbound, bought for $800: each line carries $400, so $400 weights the 10% and
    $400 is on the unbound line."""
    from tariffatlas.spark import bound_rates as job
    lines = spark.createDataFrame([("ZZZ", "p", "8401100010", "840110", "", "10%", "ad valorem", 10.0),
                                   ("ZZZ", "p", "8401100020", "840110", "", "Unbound", "unbound", None)],
                                  job.LINE_SCHEMA)
    rows = job.bound_groups(lines, spark.createDataFrame([("ZZZ", "ZZZ")], job.PLACE_SCHEMA),
                            spark.createDataFrame([("ZZZ", 2025, "840110", 800.0)], job.EXPORT_SCHEMA),
                            spark.createDataFrame(store.book.wits_groups(),
                                                  "first_chapter string, last_chapter string, product_group string"))
    (whole,) = [r for r in rows.collect() if r.product_group == "All Products"]
    assert (whole.weighted_usd, whole.unbound_usd, whole.bound_weighted) == (400.0, 400.0, 10.0)


def hand_data(folder):
    """A data folder holding only the hand-worked group: the stored manifest, the four lines, the place, its US
    exports and WITS's two MFN averages."""
    (folder / "wto").mkdir(parents=True)
    (folder / "wits").mkdir()
    shutil.copy(DATA / "manifest.json", folder / "manifest.json")
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest.setdefault("bound_lines", {"retrieved": manifest["us_exports"]["retrieved"]})
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with (folder / "wto" / "bound_lines.csv").open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(cts.FIELDS)
        out.writerows(["" if v is None else v for v in line] for line in HAND_LINES)
    (folder / "wto" / "bound_places.csv").write_text("schedule,place\nZZZ,ZZZ\n")
    (folder / "wto" / "us_exports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    (folder / "wto" / "us_exports_bound_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % (p, y, c, v) for p, y, c, v in HAND_EXPORTS))
    header = "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted," \
             "mfn_duty_free_share,ahs_duty_free_share\n"
    rows = []
    for group in (HAND_GROUP, "All Products"):
        rows.append("ZZZ,WLD,2023,%s,5000,,,%s,,," % (group, HAND_MFN["simple"]))
        rows.append("ZZZ,USA,2023,%s,1,,,,%s,," % (group, HAND_MFN["weighted_us"]))
    (folder / "wits" / "tariffs.csv").write_text(header + "\n".join(rows) + "\n")


def test_the_dbt_mart_gives_the_hand_worked_group_and_its_overhangs(tmp_path):
    """A scratch build of bound_rates_by_group on the hand-worked group alone: the same averages as the Spark job,
    WITS's MFN averages beside them and the overhangs 8 and 7 points; the group is partly bound (1 line in 4)."""
    import duckdb

    import warehouse
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    hand_data(data)
    database = tmp_path / "build.duckdb"
    warehouse.dbt("build", "--select", "+bound_rates_by_group", "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=tmp_path / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.bound_rates_by_group order by product_group")
        names = [d[0] for d in cursor.description]
        built = {r[names.index("product_group")]: dict(zip(names, r)) for r in cursor.fetchall()}
    assert set(built) == {HAND_GROUP, "All Products"}
    for row in built.values():
        assert (row["lines"], row["ad_valorem_lines"], row["unbound_lines"]) == (4, 3, 1)
        assert row["bound_simple"] == 20.0 and row["bound_weighted"] == 25.0
        assert (row["exports_usd"], row["matched_usd"], row["weighted_usd"], row["unbound_usd"]) == \
            (2500.0, 2000.0, 1000.0, 1000.0)
        assert (row["mfn_simple"], row["mfn_weighted_us"]) == (12.0, 18.0)
        assert row["binding"] == "partly bound"
        assert (row["gap_simple"], row["gap_weighted"]) == (8.0, 7.0)
        assert row["overhang_simple"] == 8.0 and row["overhang_weighted"] == 7.0


def test_the_spark_job_reads_descriptions_with_quotes_and_commas_as_csv_writer_wrote_them(spark, store, tmp_path):
    """Descriptions such as 'Of a kind used in "tyres", other' are quoted with doubled quotes; read with Spark's
    default backslash escape they shift the line's kind into another column (243 lines of the stored file have one)."""
    from tariffatlas.spark import bound_rates as job
    folder = tmp_path / "wto"
    folder.mkdir()
    lines = [("ZZZ", "p", "40111000", "401110", 'Of a kind used on "motor cars", other', "10%", "ad valorem", 10.0),
             ("ZZZ", "p", "40112000", "401120", '"Buses", lorries, and the like', "Unbound", "unbound", None)]
    with (folder / "bound_lines.csv").open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(cts.FIELDS)
        out.writerows(["" if v is None else v for v in line] for line in lines)
    (folder / "bound_places.csv").write_text("schedule,place\nZZZ,ZZZ\n")
    (folder / "us_exports_bound_hs6.csv").write_text("partner,year,hs6,value_usd\nZZZ,2025,401110,50\n")
    found = job.inputs(spark, store, tmp_path)
    assert [(r.line, r.kind, r.bound_rate) for r in found[0].orderBy("line").collect()] == \
        [("40111000", "ad valorem", 10.0), ("40112000", "unbound", None)]
    (whole,) = [r for r in job.bound_groups(*found).collect() if r.product_group == "All Products"]
    assert (whole.ad_valorem_lines, whole.unbound_lines, whole.bound_weighted) == (1, 1, 10.0)


def test_the_spark_job_over_the_stored_lines_gives_the_stored_groups_for_india(spark, store):
    """The job run here on India's Schedule alone gives data/wto/bound_groups.csv's rows of India."""
    from tariffatlas.spark import bound_rates as job
    rows = {r.product_group: r.asDict() for r in job.bound_groups(*job.inputs(spark, store, DATA, ["IND"])).collect()}
    stored = {r["product_group"]: r for r in read(WTO / "bound_groups.csv") if r["place"] == "IND"}
    assert set(rows) == set(stored) and len(rows) == 17
    for group, row in rows.items():
        for field in ("lines", "ad_valorem_lines", "non_ad_valorem_lines", "unbound_lines"):
            assert row[field] == int(stored[group][field]), (group, field)
        for field in ("bound_simple", "bound_weighted", "exports_usd", "matched_usd", "weighted_usd"):
            want = float(stored[group][field]) if stored[group][field] else None
            assert (row[field] is None and want is None) or row[field] == pytest.approx(want, abs=CLOSE), field


# One real group by hand: India, Fuels (HS chapter 27), the example of docs/HOW_IT_WORKS.md.

def test_indias_fuels_worked_by_hand_from_the_stored_lines_and_exports():
    """India's Schedule has 44 lines in chapter 27: 40 unbound (crude oil, gas, propane among them) and 4 bound at a
    rate: 2701.12.00.01 coking coal at 20%, 2701.12.00.02 other bituminous coal at 55%, 2701.19.00.01 at 25% and
    2704.00.00 coke at 25%. Simple: (20 + 55 + 25 + 25) / 4 = 31.25%. The US sold India $2,521,301,569 under
    2701.12, shared evenly by its two lines ($1,260,650,784.50 each), nothing under 2701.19 and $19,129 under 2704.00,
    so the trade-weighted bound is (1,260,650,784.50 x 20 + 1,260,650,784.50 x 55 + 19,129 x 25) / 2,521,320,698 =
    37.50%: the dear 55% line weighs as much as the 20% one, and the 25% line nobody traded weighs nothing. WITS's
    MFN averages are 4.57% (simple) and 1.56% (on US goods): overhangs of 26.68 and 35.94 points, on the 4 bound
    lines only; $11.6bn of the $14.1bn India bought from the US in the group was on unbound lines ($11.51bn) or under
    2710.12 ($0.11bn), which the Schedule does not print."""
    lines = [r for r in read(WTO / "bound_lines.csv") if r["schedule"] == "IND" and r["line"].startswith("27")]
    exports = {r["hs6"]: float(r["value_usd"]) for r in read(WTO / "us_exports_bound_hs6.csv")
               if r["partner"] == "IND" and r["hs6"].startswith("27")}
    assert len(lines) == 44 and Counter(r["kind"] for r in lines) == {"unbound": 40, "ad valorem": 4}
    rated = sorted((r["line"], float(r["bound_rate"])) for r in lines if r["kind"] == "ad valorem")
    assert rated == [("2701120001", 20.0), ("2701120002", 55.0), ("2701190001", 25.0), ("27040000", 25.0)]
    assert sum(rate for _, rate in rated) / 4 == 31.25
    assert exports["270112"] == 2521301569 and "270119" not in exports and exports["270400"] == 19129
    per_line = exports["270112"] / 2
    weighted = (per_line * 20 + per_line * 55 + 19129 * 25) / (exports["270112"] + 19129)
    assert per_line == 1260650784.5 and round(weighted, 2) == 37.50
    (mart,) = [r for r in read(DATA / "history" / "bound_rates_by_group.csv")
               if (r["place"], r["product_group"]) == ("IND", "Fuels")]
    assert float(mart["bound_simple"]) == 31.25 and float(mart["bound_weighted"]) == pytest.approx(weighted, abs=1e-6)
    assert (float(mart["mfn_simple"]), float(mart["mfn_weighted_us"])) == (4.57, 1.56)
    assert mart["binding"] == "partly bound" and int(mart["unbound_lines"]) == 40
    assert float(mart["overhang_simple"]) == 26.68
    assert float(mart["overhang_weighted"]) == pytest.approx(weighted - 1.56, abs=1e-6)
    assert round(float(mart["overhang_weighted"]), 2) == 35.94
    assert float(mart["exports_usd"]) == sum(exports.values()) == 14144892728
    assert exports["271012"] == 111655477 and not any(r["hs6"] == "271012" for r in lines)
    assert float(mart["unbound_usd"]) == 11511916553 and float(mart["weighted_usd"]) == exports["270112"] + 19129
    assert float(mart["exports_usd"]) - float(mart["matched_usd"]) == exports["271012"]


def test_the_mart_holds_the_spark_job_and_its_rules_on_the_stored_data():
    """The kept history is the Spark job's file on every count, average and dollar; the overhangs follow the rule:
    a fully or partly bound group, a gap not negative, at most 1 line (or dollar) in 10 bound per unit."""
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    newest = {(r["place"], r["product_group"]): r for r in history if r["as_of"] == max(h["as_of"] for h in history)}
    spark_rows = {(r["place"], r["product_group"]): r for r in read(WTO / "bound_groups.csv")}
    assert set(newest) == set(spark_rows) and len(newest) == 578
    for key, row in newest.items():
        other = spark_rows[key]
        assert [row[f] for f in ("lines", "unbound_lines")] == [other[f] for f in ("lines", "unbound_lines")]
        for field in ("bound_simple", "bound_weighted", "weighted_usd"):
            assert (row[field] or None) == (other[field] or None) or \
                float(row[field]) == pytest.approx(float(other[field]), abs=CLOSE), (key, field)
        for gap, overhang, per_unit, whole in (("gap_simple", "overhang_simple", "non_ad_valorem_lines", "lines"),
                                               ("gap_weighted", "overhang_weighted", "non_ad_valorem_usd",
                                                "matched_usd")):
            room = row["binding"] in ("fully bound", "partly bound") and row[gap] != "" and float(row[gap]) >= 0 \
                and float(row[per_unit]) * 10 <= float(row[whole])
            assert (row[overhang] != "") == room, (key, overhang)
            if room:
                assert row[overhang] == row[gap]
    # Japan, all products: its bound average on what it buys from the US is below WITS's rate on US goods.
    japan = newest["JPN", "All Products"]
    assert float(japan["gap_weighted"]) < 0 and japan["overhang_weighted"] == ""
    assert round(float(newest["DEU", "All Products"]["overhang_weighted"]), 2) == 0.26


# The app: the country page's table, the map's measure and the API.

def test_the_country_page_shows_every_group_worked_from_the_lines(browser, store):
    html = browser.text("/country/IND")
    assert "By product group, from the bound rate of every tariff line" in html
    assert "India is bound by India&#39;s WTO Schedule: 5368 tariff lines" in html or \
        "India is bound by India's WTO Schedule: 5368 tariff lines" in html
    rows = store.bound_by_line("IND")
    assert [r["product_group"] for r in rows][:2] == ["All Products", "Animal"] and len(rows) == 17
    fuels = next(r for r in rows if r["product_group"] == "Fuels")
    assert round(fuels["overhang_weighted"], 2) == 35.94 and fuels["why"] is None
    assert "35.94 pts" in html
    japan = browser.text("/country/JPN")
    whole = store.bound_by_line("JPN")[0]
    assert whole["overhang_weighted"] is None and "2.03 points below the applied one" in whole["why_weighted"]
    assert "No trade-weighted overhang over all products: the bound average is 2.03 points below" in japan
    # A place whose Schedule has not been read says so, and names the Schedules read.
    assert "Schedule has not been read line by line" in browser.text("/country/GBR")


def test_the_map_measure_is_the_trade_weighted_overhang_with_a_reason_where_there_is_none(client, store):
    data = {c["iso3"]: c for c in client.get("/api/map?metric=overhang_us").get_json()["countries"].values()}
    assert data["DEU"]["value"] == 0.26 and data["DEU"]["period"] == "WTO Schedule of the European Union, US exports 2025"
    # Belgium shares the EU's Schedule but buys other goods from the US: its own weights, its own figure.
    assert data["BEL"]["value"] == round(store.line_bindings.total("BEL")["overhang_weighted"], 2) == 0.54
    assert data["IND"]["value"] == round(store.line_bindings.total("IND")["overhang_weighted"], 2) == 31.08
    assert data["JPN"]["value"] is None and "below the applied one" in data["JPN"]["why"]
    assert data["USA"]["value"] is None and data["GBR"]["value"] is None and "not been read" in data["GBR"]["why"]
    valued = [iso3 for iso3, c in data.items() if c["value"] is not None]
    assert len(valued) == sum(1 for iso3 in store.line_bindings.places
                              if store.line_bindings.total(iso3)["overhang_weighted"] is not None)


def test_the_api_gives_the_rows_of_the_mart(client):
    rows = client.get("/api/country/MEX").get_json()["bindings_by_line"]
    assert len(rows) == 17 and rows[0]["product_group"] == "All Products"
    assert round(rows[0]["overhang_weighted"], 2) == 29.59 and rows[0]["binding"] == "fully bound"

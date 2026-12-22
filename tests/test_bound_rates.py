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

# Three codes Mexico buys from the US that its Schedule, printed in HS2007, does not print: Mexico's own lines and its
# 2025 purchases, given to a place YYY whose Schedule holds those lines alone.
#
#   2710.12 light oils, $15,762,492,205: HS2007's 2710.11 (one line, 35%) went to 2710.12 and in part to 2710.20 in
#           HS2012 (WCO Table II 2007-2012, page 13). A split (1:n): 2710.12 takes 2710.11's bound, 35%.
#   4011.90 other tyres, $145,207,491: HS2012's 4011.69 and 4011.99 both went to 4011.90 in HS2017 (Table II
#           2012-2017, page 12), unchanged from HS2007. A merge (n:1) of codes bound differently: 4011.69 at 35%,
#           4011.99 on three lines at 20%, 35% and 35%. The range is 20% to 35%; 4011.90 is taken at 35%, flagged
#           'merged, bounds differ' (sharing it evenly over the four lines would give (35 + 20 + 35 + 35) / 4 = 31.25%).
#   8807.30 aircraft parts, $46,340,130: HS2017's 8803.30 became 8807.30 in HS2022 (Table II 2017-2022, page 22).
#           Renumbered (1:1): 35%.
#
# All $15,954,039,826 is matched through the correlation, none directly, none left unmatched; $145,207,491 of it on
# the merged code. Trade-weighted: (15,762,492,205 + 145,207,491 + 46,340,130) x 35 / 15,954,039,826 = 35%. Simple,
# over the Schedule's six lines as printed: (35 + 35 + 20 + 35 + 35 + 35) / 6 = 32.5%.
CONVERTED_LINES = [("YYY", "part1-section2", "271011", "271011", "Aceites livianos", "35%", "ad valorem", 35.0),
                   ("YYY", "part1-section2", "401169", "401169", "Los demas", "35%", "ad valorem", 35.0),
                   ("YYY", "part1-section2", "40119901", "401199", "METRO", "20%", "ad valorem", 20.0),
                   ("YYY", "part1-section2", "40119902", "401199", "Superior a 35 cm", "35%", "ad valorem", 35.0),
                   ("YYY", "part1-section2", "40119999", "401199", "Demas", "35%", "ad valorem", 35.0),
                   ("YYY", "part1-section2", "880330", "880330", "Las demas partes", "35%", "ad valorem", 35.0)]
CONVERTED_EXPORTS = [("YYY", 2025, "271012", 15762492205.0), ("YYY", 2025, "401190", 145207491.0),
                     ("YYY", 2025, "880730", 46340130.0)]
CONVERTED_USD = 15762492205 + 145207491 + 46340130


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


# The four Schedules added in issue 197, two lines of each checked by hand against a stored page of its CTS: the
# line as the page prints it, what the parser reads from it and the row of data/wto/bound_lines.csv.
#
#   Switzerland, Section II page 194 (French, duties in francs per 100 kg gross): 7108.12.00 gold in other unwrought
#     forms, "0%"; 7108.13.00 gold in semi-manufactured forms, "320.00 Fr./100 kg brut", a duty per unit, so no rate.
#   Australia, Section II page 211: 8407.90.02 other engines of a kind used with vehicles of 8701.20 or 8702 to 8705,
#     "15%"; 8408.90 other engines, "Unbound".
#   Viet Nam, Section I-A page 19: 0802.51.00 pistachios in shell, "15%"; 0802.32.00 shelled walnuts, "30%".
#   Taiwan, Penghu, Kinmen and Matsu, Section II page 226: 5209.11.00 plain-weave cotton fabric of 85% cotton or more,
#     unbleached, over 200 g/m2, "7.5%"; 5209.31.00 the same dyed, "10%".
NEW_PAGES = [
    ("cts_switzerland_part1-section2_page194.html", "CHE", "part1-section2", 9336,
     {"71081200": ("- - sous autres formes brutes", "0%", "ad valorem", 0.0),
      "71081300": ("- - sous autres formes mi -ouvrées", "320.00 Fr./100 kg brut", "non ad valorem", None)}),
    ("cts_australia_part1-section2_page211.html", "AUS", "part1-section2", 7565,
     {"84079002": (None, "15%", "ad valorem", 15.0), "840890": ("- Other engines", "Unbound", "unbound", None)}),
    ("cts_viet-nam_part1-section1a_page19.html", "VNM", "part1-section1a", 1578,
     {"08025100": ("- - In shell", "15%", "ad valorem", 15.0), "08023200": ("- - Shelled", "30%", "ad valorem", 30.0)}),
    ("cts_chinese-taipei_part1-section2_page226.html", "TWN", "part1-section2", 14213,
     {"52091100": (None, "7.5%", "ad valorem", 7.5), "52093100": (None, "10%", "ad valorem", 10.0)}),
]


@pytest.mark.parametrize("page, schedule, part, total, wanted", NEW_PAGES, ids=[p[1] for p in NEW_PAGES])
def test_two_lines_of_each_new_schedule_checked_by_hand_against_its_cts_page(page, schedule, part, total, wanted):
    text = (ROOT / "tests" / "data" / "wto" / page).read_text(encoding="utf-8")
    assert cts.total_rows(text) == total
    found = {r["line"]: r for r in cts.parse(text, schedule, part)}
    stored = {r["line"]: r for r in read(WTO / "bound_lines.csv") if r["schedule"] == schedule and r["line"] in wanted}
    for line, (description, printed, kind, rate) in wanted.items():
        row = found[line]
        assert (row["bound_text"], row["kind"], row["bound_rate"], row["hs6"]) == (printed, kind, rate, line[:6])
        assert description is None or row["description"] == description
        assert printed in text
        kept = stored[line]
        assert (kept["part"], kept["bound_text"], kept["kind"], kept["bound_rate"]) == \
            (part, printed, kind, "" if rate is None else str(rate))


def test_the_four_new_schedules_are_stored_with_their_editions_and_places():
    """Each Schedule with the HS edition the head of its CTS page names, and the place on the map it binds."""
    editions = {r["schedule"]: r for r in read(WTO / "bound_editions.csv")}
    assert {s: editions[s]["hs_edition"] for s in ("CHE", "AUS", "VNM", "TWN")} == {
        "CHE": "HS2007", "AUS": "HS2012", "VNM": "HS2017", "TWN": "HS2017"}
    assert editions["TWN"]["url"] == "https://ttd.wto.org/en/data/cts/chinese-taipei/part1-section2"
    assert editions["VNM"]["quote"] == "Harmonized System version HS 2017"
    assert {(r["schedule"], r["place"]) for r in read(WTO / "bound_places.csv")} >= {
        ("CHE", "CHE"), ("AUS", "AUS"), ("VNM", "VNM"), ("TWN", "TWN")}
    assert "GBR" not in {r["place"] for r in read(WTO / "bound_places.csv")}
    counts = Counter((r["schedule"], r["kind"]) for r in read(WTO / "bound_lines.csv"))
    assert {s: sum(n for (c, _), n in counts.items() if c == s) for s in ("CHE", "AUS", "VNM", "TWN")} == {
        "CHE": 8476, "AUS": 6119, "VNM": 8199, "TWN": 9145}
    # Switzerland binds most of its lines in francs per 100 kg: 6,963 of 8,476 lines carry no rate to average.
    assert (counts["CHE", "ad valorem"], counts["CHE", "non ad valorem"], counts["CHE", "unbound"]) == (1432, 6963, 81)
    assert read(WTO / "bound_gaps.csv") == []
    exports = Counter(r["partner"] for r in read(WTO / "us_exports_bound_hs6.csv"))
    assert {p: exports[p] for p in ("CHE", "AUS", "VNM", "TWN")} == {"CHE": 2577, "AUS": 3749, "VNM": 2700,
                                                                    "TWN": 3252}


# Viet Nam's trade-weighted bound worked on paper from three of its lines, each the only line of its code, with what
# the US sold Viet Nam under each in 2025 (all three in the Vegetable group, HS chapters 6 to 15):
#
#   line        goods                   bound    US exports 2025    bound x exports
#   1201.90.00  soya beans, other        5%      $580,684,606       2,903,423,030
#   0802.51.00  pistachios in shell     15%      $392,072,969       5,881,094,535
#   0808.10.00  apples                  10%       $52,884,912         528,849,120
#                                                $1,025,642,487     9,313,366,685
#
#   trade-weighted  9,313,366,685 / 1,025,642,487 = 9.0805%      simple  (5 + 15 + 10) / 3 = 10%
#
# Soya beans weigh most, so the weighted bound is below the simple one.
VNM_THREE = {"12019000": ("120190", 5.0, 580684606), "08025100": ("080251", 15.0, 392072969),
             "08081000": ("080810", 10.0, 52884912)}


def test_three_lines_of_viet_nam_worked_on_paper_from_the_stored_lines_and_exports():
    lines = {r["line"]: r for r in read(WTO / "bound_lines.csv") if r["schedule"] == "VNM"}
    exports = {r["hs6"]: int(r["value_usd"]) for r in read(WTO / "us_exports_bound_hs6.csv") if r["partner"] == "VNM"}
    for line, (hs6, rate, usd) in VNM_THREE.items():
        assert (lines[line]["hs6"], lines[line]["kind"], float(lines[line]["bound_rate"])) == (hs6, "ad valorem", rate)
        assert exports[hs6] == usd and sum(r["hs6"] == hs6 for r in lines.values()) == 1
    total = 580684606 + 392072969 + 52884912
    weighted = (580684606 * 5 + 392072969 * 15 + 52884912 * 10) / total
    assert total == 1025642487 and 580684606 * 5 + 392072969 * 15 + 52884912 * 10 == 9313366685
    assert round(weighted, 4) == 9.0805


def test_the_spark_job_gives_viet_nams_three_lines_as_worked_on_paper(spark, store):
    """The Spark job on the three stored lines and their stored exports alone (Viet Nam's Schedule is HS2017, but
    all three codes are the same in HS2022, so all is matched directly)."""
    from tariffatlas.spark import bound_rates as job
    lines, places, exports, groups, editions, chained = job.inputs(spark, store, DATA, ["VNM"])
    three = lines.where(lines.line.isin(list(VNM_THREE)))
    bought = exports.where(exports.hs6.isin([hs6 for hs6, _, _ in VNM_THREE.values()]))
    rows = {r.product_group: r for r in job.bound_groups(three, places, bought, groups, editions, chained).collect()}
    assert set(rows) == {"Vegetable", "All Products"}
    for row in rows.values():
        assert (row.lines, row.ad_valorem_lines, row.bound_simple) == (3, 3, pytest.approx(10.0))
        assert row.bound_weighted == pytest.approx(9313366685 / 1025642487, abs=1e-9)
        assert (row.exports_usd, row.direct_usd, row.correlated_usd, row.unmatched_usd) == \
            (1025642487.0, 1025642487.0, 0.0, 0.0)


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


def spark_chains(spark):
    from tariffatlas.paths import HS_CORRELATIONS
    from tariffatlas.spark import bound_rates as job
    pairs = spark.read.csv(str(HS_CORRELATIONS), header=True).select("from_edition", "to_edition", "from_hs6", "to_hs6")
    codes = spark.read.csv(str(DATA / "hs" / "hs6_codes.csv"), header=True, schema=job.CODE_SCHEMA)
    return job.chains(pairs, codes)


def test_the_spark_job_converts_the_three_codes_worked_by_hand(spark, store):
    """The split, the merge and the renumbering of CONVERTED_LINES, through the Spark job's walk and rules."""
    from tariffatlas.spark import bound_rates as job
    lines = spark.createDataFrame(CONVERTED_LINES, job.LINE_SCHEMA)
    places = spark.createDataFrame([("YYY", "YYY")], job.PLACE_SCHEMA)
    exports = spark.createDataFrame(CONVERTED_EXPORTS, job.EXPORT_SCHEMA)
    editions = spark.createDataFrame([("YYY", "HS2007", "", "")], job.EDITION_SCHEMA)
    chained = spark_chains(spark)
    walked = {(r.hs6, r.hs2022) for r in chained.where("edition = 'HS2007'").collect()
              if r.hs6 in ("271011", "401169", "401199", "880330")}
    assert walked == {("271011", "271012"), ("271011", "271020"), ("401169", "401190"), ("401199", "401190"),
                      ("880330", "880730")}
    traded = {(r.hs6, r.kind, r.bound_rate, r.bound_low, r.differ, r.line_usd, r.matched, r.sources)
              for r in job.trade_lines(lines, places, exports, editions, chained).collect()}
    assert traded == {("271012", "ad valorem", 35.0, 35.0, 0, 15762492205.0, "correlation", 1),
                      ("401190", "ad valorem", 35.0, 20.0, 1, 145207491.0, "correlation", 2),
                      ("880730", "ad valorem", 35.0, 35.0, 0, 46340130.0, "correlation", 1)}
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    (whole,) = [r for r in job.bound_groups(lines, places, exports, groups, editions, chained).collect()
                if r.product_group == "All Products"]
    assert (whole.lines, whole.bound_simple, whole.bound_weighted) == (6, pytest.approx(32.5), pytest.approx(35.0))
    assert (whole.exports_usd, whole.direct_usd, whole.correlated_usd, whole.unmatched_usd, whole.merged_usd) == \
        (CONVERTED_USD, 0.0, CONVERTED_USD, 0.0, 145207491.0)
    assert whole.bound_weighted_direct is None
    # Without the editions nothing is correlated: the $15.95bn is unmatched, as it was before.
    (before,) = [r for r in job.bound_groups(lines, places, exports, groups).collect() if r.product_group == "All Products"]
    assert (before.matched_usd, before.unmatched_usd, before.bound_weighted) == (0.0, CONVERTED_USD, None)


def hand_data(folder):
    """A data folder holding only the hand-worked group and the three converted codes: the stored manifest, the
    lines, the places, their HS editions, their US exports, WITS's two MFN averages of ZZZ and the stored HS codes
    and WCO tables."""
    (folder / "wto").mkdir(parents=True)
    (folder / "wits").mkdir()
    shutil.copy(DATA / "manifest.json", folder / "manifest.json")
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest.setdefault("bound_lines", {"retrieved": manifest["us_exports"]["retrieved"]})
    manifest.setdefault("bound_unit_aves", {"retrieved": manifest["us_exports"]["retrieved"]})
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with (folder / "wto" / "bound_lines.csv").open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(cts.FIELDS)
        out.writerows(["" if v is None else v for v in line] for line in HAND_LINES)
        out.writerows(["" if v is None else v for v in line] for line in CONVERTED_LINES)
    (folder / "wto" / "bound_places.csv").write_text("schedule,place\nZZZ,ZZZ\nYYY,YYY\n")
    # ZZZ's Schedule is printed in the trade's edition, so nothing of it is correlated; YYY's in HS2007, as Mexico's.
    (folder / "wto" / "bound_editions.csv").write_text(
        "schedule,hs_edition,quote,url\nZZZ,HS2022,,\nYYY,HS2007,Harmonized System version HS 2007,\n")
    (folder / "wto" / "us_exports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    (folder / "wto" / "us_exports_bound_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % (p, y, c, v)
                                                 for p, y, c, v in HAND_EXPORTS + CONVERTED_EXPORTS))
    # No Schedule here binds a duty per 100 kg: the weights and exchange rates are empty, and so is int_bound_unit_aves.
    (folder / "wto" / "us_exports_bound_weights.csv").write_text(
        "partner,year,hs6,value_usd,net_wgt_kg,net_wgt_estimated\n")
    (folder / "wto" / "bound_exchange_rates.csv").write_text("place,currency,year,national_per_usd,source\n")
    (folder / "hs").mkdir()
    for name in ("hs6_codes.csv", "wco_table_ii.jsonl"):
        shutil.copy(DATA / "hs" / name, folder / "hs" / name)
    header = "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted," \
             "mfn_duty_free_share,ahs_duty_free_share\n"
    rows = []
    for group in (HAND_GROUP, "All Products"):
        rows.append("ZZZ,WLD,2023,%s,5000,,,%s,,," % (group, HAND_MFN["simple"]))
        rows.append("ZZZ,USA,2023,%s,1,,,,%s,," % (group, HAND_MFN["weighted_us"]))
    (folder / "wits" / "tariffs.csv").write_text(header + "\n".join(rows) + "\n")


def test_the_dbt_mart_gives_the_hand_worked_group_and_its_overhangs(tmp_path):
    """A scratch build of bound_rates_by_group on the hand-worked group and the three converted codes: the same
    averages as the Spark job, WITS's MFN averages beside them and the overhangs 8 and 7 points; the group is partly
    bound (1 line in 4). YYY's three codes are matched through the correlation as worked out above."""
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
        fetched = [dict(zip(names, r)) for r in cursor.fetchall()]
    built = {r["product_group"]: r for r in fetched if r["place"] == "ZZZ"}
    built_yyy = [r for r in fetched if r["place"] == "YYY"]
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
        assert (row["direct_usd"], row["correlated_usd"], row["unmatched_usd"]) == (2000.0, 0.0, 500.0)
    converted = {r["product_group"]: r for r in built_yyy}
    assert set(converted) == {"Fuels", "Plastic or Rubber", "Transportation", "All Products"}
    whole = converted["All Products"]
    assert (whole["lines"], whole["bound_simple"], whole["bound_weighted"]) == (6, 32.5, 35.0)
    assert (whole["exports_usd"], whole["direct_usd"], whole["correlated_usd"], whole["unmatched_usd"]) == \
        (CONVERTED_USD, 0.0, CONVERTED_USD, 0.0)
    assert (whole["merged_usd"], whole["correlated_share"], whole["bound_weighted_direct"]) == (145207491.0, 100.0, None)
    assert converted["Plastic or Rubber"]["merged_usd"] == converted["Plastic or Rubber"]["exports_usd"] == 145207491.0
    with duckdb.connect(str(database)) as connection:
        found = connection.execute(
            "select hs6, matched, old_codes, sources, kind, bound_rate, bound_low, differ, line_usd "
            "from main.int_bound_trade_lines where place = 'YYY' order by hs6").fetchall()
    assert found == [("271012", "correlation", "271011", 1, "ad valorem", 35.0, 35.0, 0, 15762492205.0),
                     ("401190", "correlation", "401169 401199", 2, "ad valorem", 35.0, 20.0, 1, 145207491.0),
                     ("880730", "correlation", "880330", 1, "ad valorem", 35.0, 35.0, 0, 46340130.0)]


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
        for field in ("bound_simple", "bound_weighted", "exports_usd", "matched_usd", "weighted_usd", "direct_usd",
                      "correlated_usd", "unmatched_usd", "merged_usd", "bound_weighted_direct"):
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
    lines only; $11.6bn of the $14.1bn India bought from the US in the group was on unbound lines: $11.51bn under codes
    the Schedule prints, and $0.11bn under 2710.12, which it does not print (India's Schedule is HS2007) but which
    the WCO's correlation leads back to 2710.11, printed unbound (27101100). Nothing is left unmatched."""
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
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    (mart,) = [r for r in history if (r["place"], r["product_group"]) == ("IND", "Fuels")
               and r["as_of"] == max(h["as_of"] for h in history)]
    assert float(mart["bound_simple"]) == 31.25 and float(mart["bound_weighted"]) == pytest.approx(weighted, abs=1e-6)
    assert (float(mart["mfn_simple"]), float(mart["mfn_weighted_us"])) == (4.57, 1.56)
    assert mart["binding"] == "partly bound" and int(mart["unbound_lines"]) == 40
    assert float(mart["overhang_simple"]) == 26.68
    assert float(mart["overhang_weighted"]) == pytest.approx(weighted - 1.56, abs=1e-6)
    assert round(float(mart["overhang_weighted"]), 2) == 35.94
    assert float(mart["exports_usd"]) == sum(exports.values()) == 14144892728
    assert exports["271012"] == 111655477 and not any(r["hs6"] == "271012" for r in lines)
    assert float(mart["unbound_usd"]) == 11511916553 + exports["271012"]
    assert float(mart["weighted_usd"]) == exports["270112"] + 19129
    assert float(mart["correlated_usd"]) == exports["271012"] and float(mart["unmatched_usd"]) == 0
    assert float(mart["exports_usd"]) == float(mart["matched_usd"])


def test_the_mart_holds_the_spark_job_and_its_rules_on_the_stored_data():
    """The kept history is the Spark job's file on every count, average and dollar; the overhangs follow the rule:
    a fully or partly bound group, a gap not negative, at most 1 line (or dollar) in 10 bound per unit."""
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    newest = {(r["place"], r["product_group"]): r for r in history if r["as_of"] == max(h["as_of"] for h in history)}
    spark_rows = {(r["place"], r["product_group"]): r for r in read(WTO / "bound_groups.csv")}
    assert set(newest) == set(spark_rows) and len(newest) == 646
    assert {p for p, _ in newest} >= {"CHE", "AUS", "VNM", "TWN"}
    for key, row in newest.items():
        other = spark_rows[key]
        assert [row[f] for f in ("lines", "unbound_lines")] == [other[f] for f in ("lines", "unbound_lines")]
        for field in ("bound_simple", "bound_weighted", "weighted_usd", "direct_usd", "correlated_usd", "unmatched_usd",
                      "merged_usd", "bound_weighted_direct"):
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
    assert round(float(newest["DEU", "All Products"]["overhang_weighted"]), 2) == 1.11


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
    assert whole["overhang_weighted"] is None and "2.21 points below the applied one" in whole["why_weighted"]
    assert "No trade-weighted overhang over all products: the bound average is 2.21 points below" in japan
    # A place whose Schedule has not been read says so, and names the Schedules read; the UK's page says why.
    britain = browser.text("/country/GBR")
    assert "Schedule has not been read line by line" in britain
    assert "own WTO Schedule has no rows in the Consolidated Tariff Schedules yet" in britain
    assert "Viet Nam and the Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu" in britain


@pytest.mark.parametrize("iso3, lines, schedule", [
    ("CHE", 8476, "Switzerland"), ("AUS", 6119, "Australia"), ("VNM", 8199, "Viet Nam"),
    ("TWN", 9145, "the Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu")])
def test_the_four_new_places_have_their_table_instead_of_not_read(browser, store, iso3, lines, schedule):
    html = browser.text("/country/%s" % iso3)
    assert "By product group, from the bound rate of every tariff line" in html
    assert "Schedule has not been read line by line" not in html
    assert ("WTO Schedule: %d tariff lines" % lines) in html and schedule in html
    assert len(store.bound_by_line(iso3)) == 17


def test_the_map_gives_the_four_new_places_a_figure_or_the_reason_for_none(client):
    """Australia and Viet Nam get the trade-weighted overhang. Switzerland binds most of what it buys from the US per
    unit (36% of the dollars, semi-manufactured gold at 320 francs per 100 kg among them); with the equivalents of its
    duties per 100 kg (issue 212) 31.01% of the dollars are converted and its bound average falls below the applied
    one, so it gets that reason with the share converted; Taiwan has no MFN average in WITS, so there is nothing to
    take the bound from."""
    data = {c["iso3"]: c for c in client.get("/api/map?metric=overhang_us").get_json()["countries"].values()}
    assert data["AUS"]["value"] == 3.78 and data["AUS"]["period"] == "WTO Schedule of Australia, US exports 2025"
    assert data["VNM"]["value"] == 2.48 and "bound 5.53% trade-weighted, MFN 3.05% on US goods" in data["VNM"]["note"]
    assert data["CHE"]["value"] is None
    assert data["CHE"]["why"].startswith("with equivalents of the duties per 100 kg on 31.01% of US goods")
    assert "the bound average is 0.36 points below the applied one" in data["CHE"]["why"]
    assert data["TWN"]["value"] is None and data["TWN"]["why"] == "WITS has no MFN average of the group"
    assert "not been read" not in " ".join(data[p].get("why") or "" for p in ("CHE", "AUS", "VNM", "TWN"))
    assert "No results found" in data["GBR"]["why"]


def test_the_map_measure_is_the_trade_weighted_overhang_with_a_reason_where_there_is_none(client, store):
    data = {c["iso3"]: c for c in client.get("/api/map?metric=overhang_us").get_json()["countries"].values()}
    assert data["DEU"]["value"] == 1.11 and data["DEU"]["period"] == "WTO Schedule of the European Union, US exports 2025"
    assert "matched 74.1% directly, 25.8% through the HS correlation, 0.0% unmatched" in data["DEU"]["note"]
    # Belgium shares the EU's Schedule but buys other goods from the US: its own weights, its own figure.
    assert data["BEL"]["value"] == round(store.line_bindings.total("BEL")["overhang_weighted"], 2) == 1.25
    assert data["IND"]["value"] == round(store.line_bindings.total("IND")["overhang_weighted"], 2) == 31.28
    assert data["JPN"]["value"] is None and "below the applied one" in data["JPN"]["why"]
    assert data["USA"]["value"] is None and data["GBR"]["value"] is None and "not been read" in data["GBR"]["why"]
    valued = [iso3 for iso3, c in data.items() if c["value"] is not None]
    assert len(valued) == sum(1 for iso3 in store.line_bindings.places
                              if store.line_bindings.total(iso3)["overhang_weighted"] is not None)


def test_the_api_gives_the_rows_of_the_mart(client):
    rows = client.get("/api/country/MEX").get_json()["bindings_by_line"]
    assert len(rows) == 17 and rows[0]["product_group"] == "All Products"
    assert round(rows[0]["overhang_weighted"], 2) == 29.74 and rows[0]["binding"] == "fully bound"
    assert (round(rows[0]["direct_share"], 2), round(rows[0]["correlated_share"], 2),
            round(rows[0]["unmatched_share"], 2)) == (88.72, 11.21, 0.07)

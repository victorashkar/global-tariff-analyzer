"""Ad valorem equivalents of Switzerland's bound duties set per 100 kg (issue 212): three Swiss lines converted by
hand from the stored files, the fallbacks for weights Comtrade estimates or lacks, the plain Python, the PySpark job
and the dbt model agreeing on every line, the IMF's exchange rate read from a stored answer, and the overhang the app
shows with the share of US goods converted.

The three lines worked by hand, at the IMF's 2025 average of 0.8313558333 francs per dollar (IMF.STA:ER, XDC_USD,
PA_RT), with AVE = 100 x francs per 100 kg / (dollars per 100 kg x francs per dollar) (WTO, TN/MA/20, paragraph 6):

    line 2207.1000  undenatured ethyl alcohol, 35.00 Fr./100 kg brut; US exports under 2207.10: $13,654,068 for
                    22,277,386 kg, weight reported            -> $61.2912 per 100 kg; 35 / (61.2912 x 0.8313558) = 68.69%
    line 3304.9900  beauty or make-up preparations, 88.00 Fr./100 kg brut; under 3304.99: $72,639,991 for 1,179,068
                    kg, weight reported                       -> $6,160.7974 per 100 kg; 88 / (6,160.7974 x 0.8313558)
                                                                 = 1.72%
    line 2710.1995  other petroleum oils, 8.00 Fr./100 kg brut; under 2710.19: $59,216,298 for 33,102,567.696 kg,
                    the weight estimated by Comtrade, so the unit value is the heading's over the codes with a
                    reported weight (TN/MA/20, paragraph 13(b)): 2710.12 alone, $23,352,878 for 38,206,905 kg
                                                              -> $61.1221 per 100 kg; 8 / (61.1221 x 0.8313558) = 15.74%
                    (at the code's own estimated weight, $178.8873 per 100 kg, it would be 5.38%: a heading mixes
                    light oils with lubricants, a limit the docs state)
"""
import csv
import os

import pytest

from tariffatlas import bound_unit_aves as rules
from tariffatlas.paths import DATA, ROOT

WTO = DATA / "wto"
RATE = 0.8313558333333335
HAND = {
    ("220710", "22071000"): {"duty": 35.0, "value": 13654068.0, "kg": 22277386.0, "basis": "reported",
                             "per_100kg": 61.2912, "ave": 68.69},
    ("330499", "33049900"): {"duty": 88.0, "value": 72639991.0, "kg": 1179068.0, "basis": "reported",
                             "per_100kg": 6160.7974, "ave": 1.72},
    ("271019", "27101995"): {"duty": 8.0, "value": 23352878.0, "kg": 38206905.0, "basis": "heading",
                             "per_100kg": 61.1221, "ave": 15.74},
}


def stored():
    return {(r["hs6"], r["line"]): r for r in rules.read_output(WTO / rules.OUTPUT)}


def test_the_stored_exchange_rate_is_the_imfs_2025_average_read_from_its_answer():
    """tests/data/imf/exchange_rate_answer.xml is the IMF's answer for Switzerland, 2023 to 2025, unchanged."""
    from tariffatlas.sources import imf
    answer = (ROOT / "tests" / "data" / "imf" / "exchange_rate_answer.xml").read_text()
    assert imf.exchange_rates(answer) == {("CHE", 2023): 0.89849, ("CHE", 2024): 0.8804408333333332,
                                          ("CHE", 2025): RATE}
    assert imf.exchange_rate_url(["CHE"], 2025) == \
        "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,ER/CHE.XDC_USD.PA_RT.A?startPeriod=2025"
    assert rules.read_rates(DATA) == {("CHE", 2025): ("CHF", RATE)}
    with pytest.raises(ValueError):
        imf.exchange_rates(answer.replace('TYPE_OF_TRANSFORMATION="PA_RT"', 'TYPE_OF_TRANSFORMATION="EOP_RT"'))


def test_three_swiss_lines_converted_by_hand():
    """Rate, exchange rate, unit value and equivalent of the three lines of the module's docstring, worked from the
    numbers as printed, then found in the stored file the PySpark job wrote."""
    rows = stored()
    for (hs6, line), hand in HAND.items():
        per_100kg = 100 * hand["value"] / hand["kg"]
        assert round(per_100kg, 4) == hand["per_100kg"]
        ave = 100 * hand["duty"] / (per_100kg * RATE)
        assert round(ave, 2) == hand["ave"] and rules.ave(hand["duty"], per_100kg, RATE) == pytest.approx(ave)
        row = rows[(hs6, line)]
        assert row["bound_text"] == "%.2f Fr./100 kg brut" % hand["duty"] and row["duty_per_100kg"] == hand["duty"]
        assert (row["basis"], row["currency"], row["year"], row["matched"]) == (hand["basis"], "CHF", 2025, "direct")
        assert row["national_per_usd"] == pytest.approx(RATE, abs=1e-10)
        assert row["unit_value_per_100kg"] == pytest.approx(hand["per_100kg"], abs=0.0001)
        assert row["ave"] == pytest.approx(ave, abs=1e-6)
    # 2710.19's own weight is Comtrade's estimate: the heading's unit value is taken, the code's own kept beside it.
    petroleum = rows[("271019", "27101995")]
    assert petroleum["net_wgt_estimated"] == "true" and petroleum["value_usd"] == 59216298.0
    own = 100 * 59216298.0 / 33102567.696
    assert round(own, 4) == 178.8873 and round(rules.ave(8.0, own, RATE), 2) == 5.38


def test_each_line_is_its_stored_cts_row_bound_per_100kg():
    """Every converted line is a line of Switzerland's Schedule in data/wto/bound_lines.csv, kept there as non ad
    valorem with no rate, printed exactly as the duty converted."""
    with (WTO / "bound_lines.csv").open(newline="", encoding="utf-8") as handle:
        printed = {r["line"]: r for r in csv.DictReader(handle) if r["schedule"] == "CHE"}
    rows = stored()
    assert len(rows) == 3302
    for (hs6, line), row in rows.items():
        cts = printed[line]
        assert (cts["kind"], cts["bound_rate"], cts["bound_text"]) == ("non ad valorem", "", row["bound_text"])
        assert rules.duty_per_100kg("CHE", cts["bound_text"]) == row["duty_per_100kg"]


def test_the_fallbacks_follow_tn_ma_20_and_are_kept_apart():
    """A code with its own reported weight on $7,500 or more is valued on it; below $7,500 or with an estimated
    weight, on its heading's reported codes (paragraph 13(b)); with no heading to go to, on its own estimated weight;
    with no weight at all, not at all."""
    weights = [
        {"partner": "CHE", "hs6": "040610", "value_usd": 20000.0, "net_wgt_kg": 1000.0, "net_wgt_estimated": False},
        {"partner": "CHE", "hs6": "040620", "value_usd": 30000.0, "net_wgt_kg": 3000.0, "net_wgt_estimated": False},
        {"partner": "CHE", "hs6": "040630", "value_usd": 9000.0, "net_wgt_kg": 100.0, "net_wgt_estimated": True},
        {"partner": "CHE", "hs6": "040640", "value_usd": 5000.0, "net_wgt_kg": 10.0, "net_wgt_estimated": False},
        {"partner": "CHE", "hs6": "050100", "value_usd": 8000.0, "net_wgt_kg": 400.0, "net_wgt_estimated": True},
        {"partner": "CHE", "hs6": "050210", "value_usd": 8000.0, "net_wgt_kg": None, "net_wgt_estimated": False},
    ]
    headings = rules.heading_values(weights)
    assert headings == {("CHE", "0406"): (50000.0, 4000.0)}
    found = [rules.unit_value(w, headings) for w in weights]
    assert found == [("reported", 2000.0), ("reported", 1000.0), ("heading", 1250.0), ("heading", 1250.0),
                     ("estimated", 2000.0), (None, None)]
    # Cheese at 1,000 francs per 100 kg on the heading's $1,250 per 100 kg, at 0.8 francs a dollar: 100%.
    assert rules.ave(1000.0, 1250.0, 0.8) == 100.0
    assert rules.duty_per_100kg("CHE", "8.00 Fr./100 kg brut") == 8.0
    assert rules.duty_per_100kg("CHE", "120.00 Fr./ pièce") is None
    assert rules.duty_per_100kg("EUN", "8.00 Fr./100 kg brut") is None


def test_python_gives_the_spark_jobs_file_line_by_line():
    """tariffatlas/bound_unit_aves.py over the stored files, with the app's own walk of the HS editions in SQLite,
    gives every line of data/wto/bound_unit_aves.csv (the PySpark job's file): the same lines, bases and reasons,
    the unit value within a cent and the AVE within 0.000001 points."""
    from tariffatlas.store import Store
    store = Store()
    mine = {(r["hs6"], r["line"]): r for r in rules.unit_aves(DATA, store.line_bindings.conversion.chain)}
    theirs = stored()
    assert set(mine) == set(theirs)
    for key, row in theirs.items():
        assert (mine[key]["basis"], mine[key]["reason"], mine[key]["matched"]) == \
            (row["basis"], row["reason"], row["matched"]), key
        if row["ave"] is None:
            assert mine[key]["ave"] is None
            continue
        assert mine[key]["unit_value_per_100kg"] == pytest.approx(row["unit_value_per_100kg"], abs=0.01)
        assert mine[key]["ave"] == pytest.approx(row["ave"], abs=1e-6)
    counts = rules.summary(list(mine.values()))
    assert counts == {"reported": 637, "heading": 642, "estimated": 1768, "none: no weight": 255}
    assert sum(r["matched"] == "correlation" for r in mine.values()) == 247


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


def test_the_spark_job_converts_a_small_schedule_worked_by_hand(spark):
    """Two lines of one cheese code, 1,000 and 50 francs per 100 kg, an ad valorem line and a line per piece: only
    the two per 100 kg get a row. The code's weight is estimated, so its heading's reported code sets the unit value,
    $20,000 for 1,000 kg = $2,000 per 100 kg; at 0.8 francs a dollar 1,000 francs is 100 x 1,000 / (2,000 x 0.8) =
    62.5% and 50 francs 3.125%."""
    from tariffatlas.spark import bound_rates as base
    from tariffatlas.spark import bound_unit_aves as job
    lines = spark.createDataFrame([
        ("CHE", "p", "04069011", "040690", "", "1000.00 Fr./100 kg brut", "non ad valorem", None),
        ("CHE", "p", "04069019", "040690", "", "50.00 Fr./100 kg brut", "non ad valorem", None),
        ("CHE", "p", "04061000", "040610", "", "0%", "ad valorem", 0.0),
        ("CHE", "p", "01011011", "010110", "", "120.00 Fr./ pièce", "non ad valorem", None)], base.LINE_SCHEMA)
    places = spark.createDataFrame([("CHE", "CHE")], base.PLACE_SCHEMA)
    weights = spark.createDataFrame([("CHE", 2025, "040690", 9000.0, 100.0, "true"),
                                     ("CHE", 2025, "040610", 20000.0, 1000.0, "false"),
                                     ("CHE", 2025, "010110", 9000.0, 100.0, "false")], job.WEIGHT_SCHEMA)
    rates = spark.createDataFrame([("CHE", "CHF", 2025, 0.8, "")], job.RATE_SCHEMA)
    rows = {r.line: r.asDict() for r in job.unit_aves(lines, places, weights, rates, None, None).collect()}
    assert set(rows) == {"04069011", "04069019"}
    assert rows["04069011"]["basis"] == "heading" and rows["04069011"]["unit_value_per_100kg"] == 2000.0
    assert rows["04069011"]["ave"] == pytest.approx(62.5) and rows["04069019"]["ave"] == pytest.approx(3.125)
    assert rows["04069011"]["matched"] == "direct" and rows["04069011"]["reason"] == ""


def test_the_spark_job_over_the_stored_files_gives_the_stored_file(spark, tmp_path):
    """The job's run over data/ writes the same rows as data/wto/bound_unit_aves.csv (written by the job on
    the refresh)."""
    from tariffatlas.spark import bound_unit_aves as job
    rows = [r.asDict() for r in job.unit_aves(*job.inputs(spark, DATA)).collect()]
    rules.write(rows, tmp_path / rules.OUTPUT)
    assert (tmp_path / rules.OUTPUT).read_text() == (WTO / rules.OUTPUT).read_text()


def test_the_dbt_model_gives_the_spark_file_within_a_cent(tmp_path):
    """A scratch build of int_bound_unit_aves with everything upstream and the Spark file's staging model: the tests
    int_bound_unit_aves_match_the_spark_job (within a cent) and bound_unit_aves_quote_their_cts_rows pass, and the
    model holds the three hand-worked lines."""
    import duckdb

    import warehouse
    pytest.importorskip("dbt.cli.main")
    database = tmp_path / "build.duckdb"
    result = warehouse.dbt("build", "--select", "+int_bound_unit_aves", "stg_bound_unit_aves_spark",
                           "--indirect-selection", "cautious", data_dir=DATA.resolve(),
                           history_dir=tmp_path / "history", database=database)
    ran = {r.node.name: str(r.status) for r in result.results}
    assert ran["int_bound_unit_aves_match_the_spark_job"] == "pass"
    assert ran["bound_unit_aves_quote_their_cts_rows"] == "pass"
    with duckdb.connect(str(database)) as connection:
        found = {(hs6, line): (basis, unit_value, ave) for hs6, line, basis, unit_value, ave in connection.execute(
            "select hs6, line, basis, unit_value_per_100kg, ave from main.int_bound_unit_aves").fetchall()}
    assert len(found) == 3302
    for key, hand in HAND.items():
        basis, unit_value, ave = found[key]
        assert basis == hand["basis"] and round(unit_value, 4) == hand["per_100kg"] and round(ave, 2) == hand["ave"]


def test_the_mart_counts_the_equivalents_as_python_does_for_switzerland(store):
    """The mart's figures with equivalents (data/history/bound_rates_by_group.csv, newest date) worked again in Python
    from the app's walk of the HS editions (each code's dollars shared evenly among its lines) and the stored AVEs:
    the dollars with an equivalent, by basis, and the trade-weighted bound rate with them, within a cent and 0.01
    points, over all products and every group."""
    conversion = store.line_bindings.conversion
    lines = conversion.connection().execute(
        "SELECT t.hs6, t.line, t.kind, t.bound_rate, t.line_usd, g.product_group FROM bound_trade_line AS t "
        "JOIN product_group AS g ON substr(t.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter "
        "WHERE t.place = 'CHE'").fetchall()
    aves = {(r["hs6"], r["line"]): r for r in rules.read_output(WTO / rules.OUTPUT) if r["ave"] is not None}
    sums = {}
    for hs6, line, kind, rate, usd, group in lines:
        for key in (group, "All Products"):
            s = sums.setdefault(key, {"weighted": 0.0, "rated": 0.0, "ave": 0.0, "reported": 0.0})
            if kind == "ad valorem":
                s["weighted"] += usd
                s["rated"] += usd * rate
            elif kind == "non ad valorem" and (hs6, line) in aves:
                s["ave"] += usd
                s["rated"] += usd * aves[(hs6, line)]["ave"]
                if aves[(hs6, line)]["basis"] == "reported":
                    s["reported"] += usd
    rows = {r["product_group"]: r for r in store.line_bindings.rows("CHE")}
    for group, s in sums.items():
        row = rows[group]
        assert row["ave_usd"] == pytest.approx(s["ave"], abs=0.01), group
        assert row["ave_reported_usd"] == pytest.approx(s["reported"], abs=0.01), group
        if s["ave"]:
            assert row["bound_weighted_ave"] == pytest.approx(s["rated"] / (s["weighted"] + s["ave"]), abs=0.01)
    whole = rows["All Products"]
    assert (round(whole["ave_share"], 2), round(whole["ave_fallback_share"], 2)) == (31.01, 27.17)
    assert round(100 * whole["non_ad_valorem_usd"] / whole["exports_usd"], 2) == 35.85
    assert (round(whole["bound_weighted_ave"], 2), whole["mfn_weighted_us"]) == (0.22, 0.58)
    assert whole["overhang_weighted_ave"] is None and "0.36 points below" in whole["why_ave"]
    room = {g: round(r["overhang_weighted_ave"], 2) for g, r in rows.items() if r["overhang_weighted_ave"] is not None}
    assert room == {"Food Products": 3.85, "Fuels": 15.61, "Stone and Glass": 0.1, "Transportation": 1.05,
                    "Vegetable": 0.27}
    # Before the equivalents none of Switzerland's groups had a trade-weighted overhang.
    assert all(r["overhang_weighted"] is None for r in rows.values())
    # A place with no line per 100 kg has none of the new figures.
    assert store.line_bindings.total("AUS")["bound_weighted_ave"] is None


def test_the_map_and_the_country_page_show_switzerlands_figures_with_the_share_converted(client, store):
    from tariffatlas.web import mapdata
    found = mapdata.value(store, "overhang_us", "CHE")
    assert found["value"] is None
    assert found["why"].startswith("with equivalents of the duties per 100 kg on 31.01% of US goods (3.84% on their "
                                   "own reported weight, 27.17% on a heading's or an estimated one), bound 0.22% "
                                   "trade-weighted against an MFN rate on US goods of 0.58%")
    assert mapdata.value(store, "overhang_us", "AUS")["value"] == 3.78
    page = client.get("/country/CHE").get_data(as_text=True)
    assert 'id="unit-aves"' in page and "<strong>31.01%</strong>" in page
    assert "0.8314 CHF per dollar in 2025" in page and "TN/MA/20" in page
    assert "3.85 pts" in page
    # The largest code first: semi-manufactured gold (7108.13), 320.00 Fr./100 kg brut on its heading's unit value.
    assert "<td>71081300</td><td>320.00 Fr./100 kg brut</td><td>7108.13</td>" in page and "0.0030%" in page
    assert 'id="unit-aves"' not in client.get("/country/AUS").get_data(as_text=True)

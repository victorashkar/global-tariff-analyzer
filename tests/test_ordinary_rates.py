"""The ordinary US rate on a partner's imports by product group: by hand on a small schedule, in Spark and in the
SQLite query, and the two against each other on the stored data."""
import csv
import os
import subprocess

import pytest

from tariffatlas.tariff_book import TariffBook

GROUPS = [("01", "05", "Animal"), ("06", "15", "Vegetable"), ("84", "85", "Mach and Elec"),
          ("90", "99", "Miscellaneous")]
RELEASE = {"name": "test", "title": "test", "start": "2026-01-01", "retrieved": "2026-01-01", "description": "test"}


def line(htsno, general):
    return {"htsno": htsno, "indent": 0, "description": "test", "units": [], "general": general, "special": "",
            "other": ""}


# Three subheadings, two groups (test 1), and the rates that are not ad valorem (test 2).
SCHEDULE = [line("0409.00.00", "1.9¢/kg"),
            line("0709.99.05", "30.9¢/kg + 14.9%"), line("0709.99.10", "11.3%"), line("0709.99.14", "Free"),
            line("0805.10.00", "Free"),
            line("8504.40.95", "1.5%")]
TRADE = [
    # Test 1. AAA: three subheadings in two groups. 0709.99 here has only the line 0709.99.10 in AAA's schedule
    # (SCHEDULE_AAA below), so its trade is not split.
    ("AAA", 2023, "070999", 1000.0), ("AAA", 2023, "080510", 3000.0), ("AAA", 2023, "850440", 2000.0),
    ("AAA", 2022, "080510", 9000.0),                         # an older year: ignored
    # Test 2. BBB: a specific rate, a compound rate next to two ad valorem ones, and a code with no line.
    ("BBB", 2023, "040900", 900.0), ("BBB", 2023, "070999", 600.0), ("BBB", 2023, "999999", 100.0)]
SCHEDULE_AAA = [line("0709.99.10", "11.3%"), line("0805.10.00", "Free"), line("8504.40.95", "1.5%")]

# Worked by hand.
#
# AAA, 2023 (three subheadings, two groups):
#   0709.99.10  Vegetable      $1,000   11.3%
#   0805.10.00  Vegetable      $3,000   Free = 0%
#   8504.40.95  Mach and Elec  $2,000   1.5%
#   Vegetable:     simple   = (11.3 + 0) / 2                      = 5.65%
#                  weighted = (1,000 x 11.3 + 3,000 x 0) / 4,000  = 11,300 / 4,000 = 2.825%
#                  The free oranges are three quarters of the trade, so the weighted average is half the simple one.
#   Mach and Elec: simple = weighted = 1.5% (one subheading)
AAA = [("Vegetable", 4000.0, 4000.0, 0.0, 0.0, 2, 0, 5.65, 2.825),
       ("Mach and Elec", 2000.0, 2000.0, 0.0, 0.0, 1, 0, 1.5, 1.5)]
#
# BBB, 2023:
#   0409.00.00 (honey)  $900, one subheading at 1.9¢/kg: specific, so Animal has no ad valorem trade and no average.
#   0709.99      $600 over three subheadings, $200 each:
#                .05 30.9¢/kg + 14.9% (compound: not averaged), .10 11.3%, .14 Free
#                Vegetable: ad valorem $400, other $200 (a third of the group's trade)
#                simple = (11.3 + 0) / 2 = 5.65%; weighted = (200 x 11.3 + 200 x 0) / 400 = 5.65%
#   999999       $100, no line in the schedule: Miscellaneous, unmatched, no average.
BBB = [("Animal", 900.0, 0.0, 900.0, 0.0, 0, 1, None, None),
       ("Vegetable", 600.0, 400.0, 200.0, 0.0, 2, 1, 5.65, 5.65),
       ("Miscellaneous", 100.0, 0.0, 0.0, 100.0, 0, 0, None, None)]
BBB_LISTED = [("Animal", "04090000", "1.9¢/kg", 900.0), ("Vegetable", "07099905", "30.9¢/kg + 14.9%", 200.0)]


def rounded(rows):
    return [tuple(round(x, 6) if isinstance(x, float) else x for x in r) for r in rows]


def book(schedule, partners):
    b = TariffBook(schedule, RELEASE)
    b.add_trade([{"partner": p, "year": y, "hs6": h, "value_usd": v} for p, y, h, v in TRADE if p in partners])
    return b


# -- SQLite ------------------------------------------------------------------

def without_basis(rows):
    """The rows without their last column, fob_to_cif, which is None in a book with no Comtrade totals."""
    assert all(r[-1] is None for r in rows)
    return [r[:-1] for r in rows]


def test_the_sql_query_by_hand_three_subheadings_two_groups():
    assert without_basis(rounded(book(SCHEDULE_AAA, {"AAA"}).ordinary_rates("AAA", 2023))) == AAA


def test_the_sql_query_counts_specific_and_compound_rates_apart():
    assert without_basis(rounded(book(SCHEDULE, {"BBB"}).ordinary_rates("BBB", 2023))) == BBB


def test_each_row_gives_the_ratio_the_aves_are_scaled_by():
    """AAA's totals: $1,250 at CIF and $1,000 at FOB, so fob_to_cif = 1,000 / 1,250 = 0.8 on every group; the
    averages themselves do not move (every dollar of AAA would be scaled by the same 0.8)."""
    b = book(SCHEDULE_AAA, {"AAA"})
    b.add_valuation_basis([{"partner": "AAA", "year": "2023", "cif_usd": "1250", "fob_usd": "1000"}])
    found = rounded(b.ordinary_rates("AAA", 2023))
    assert [r[:-1] for r in found] == AAA and [r[-1] for r in found] == [0.8, 0.8]


# Each code's own ratio, by hand. Census's lines of AAA in 2023: 0709.99 $600 of customs value on $1,000 CIF (0.6,
# heavy, cheap vegetables), 0805.10 none, 8504.40 $1,960 on $2,000 (0.98, dear transformers). AAA's totals give 0.8,
# which 0805.10 takes. Vegetable: (1,000 x 0.6 + 3,000 x 0.8) / 4,000 = 3,000 / 4,000 = 0.75; Mach and Elec: 0.98.
# The averages themselves stay on the CIF trade.
AAA_CHARGES = [("AAA", 2023, "070999", 600, 1000), ("AAA", 2023, "850440", 1960, 2000)]


def test_each_group_takes_the_ratio_of_its_own_codes_by_hand():
    b = book(SCHEDULE_AAA, {"AAA"})
    b.add_valuation_basis([{"partner": "AAA", "year": "2023", "cif_usd": "1250", "fob_usd": "1000"}])
    b.add_census_charges(AAA_CHARGES)
    found = rounded(b.ordinary_rates("AAA", 2023))
    assert [r[:-1] for r in found] == AAA and [r[-1] for r in found] == [0.75, 0.98]
    assert [(h, round(r, 6), basis) for h, _, r, basis in b.freight_by_code("AAA", 2023)] == [
        ("070999", 0.6, "census"), ("080510", 0.8, "partner"), ("850440", 0.98, "census")]


def test_the_spark_job_takes_the_ratio_of_its_own_codes_by_hand(spark):
    from tariffatlas.spark import ordinary_rates as job
    from tariffatlas.tariff_book import digits
    trade = spark.createDataFrame([t for t in TRADE if t[0] == "AAA"],
                                  "partner string, year int, hs6 string, value_usd double")
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in SCHEDULE_AAA],
                                  "code string, general string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    freight = spark.createDataFrame([("AAA", 2023, "070999", 0.6, "census"), ("AAA", 2023, "080510", 0.8, "partner"),
                                     ("AAA", 2023, "850440", 0.98, "census")],
                                    "partner string, year int, hs6 string, fob_to_cif double, basis string")
    averages, _ = job.ordinary_rates(trade, lines, groups, None, freight)
    assert as_tuples(averages.collect(), basis=True) == [r + (ratio,) for r, ratio in zip(AAA, (0.75, 0.98))]


def test_only_free_and_a_plain_percentage_are_ad_valorem():
    """A percentage of part of the value (the lead content) is not a rate on the goods' value: not averaged."""
    b = TariffBook([line("2607.00.00", "2.5% on the value of the lead content"), line("2601.11.00", " 6% ")],
                   RELEASE)
    b.add_trade([{"partner": "AAA", "year": 2023, "hs6": "260700", "value_usd": 50.0},
                 {"partner": "AAA", "year": 2023, "hs6": "260111", "value_usd": 150.0}])
    assert without_basis(rounded(b.ordinary_rates("AAA", 2023))) == [
        ("Minerals", 200.0, 150.0, 50.0, 0.0, 1, 1, 6.0, 6.0)]


# -- Spark -------------------------------------------------------------------

def java_runs():
    java = os.path.join(os.environ["JAVA_HOME"], "bin", "java") if os.environ.get("JAVA_HOME") else "java"
    try:
        return subprocess.run([java, "-version"], capture_output=True).returncode == 0
    except OSError:
        return False


@pytest.fixture(scope="module")
def spark():
    pytest.importorskip("pyspark", reason="pip install -r spark/requirements.txt")
    from tariffatlas.spark import covered_shares
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    session = covered_shares.session("tests")
    yield session
    session.stop()


def spark_run(spark, schedule, partners):
    from tariffatlas.spark import ordinary_rates as job
    trade = spark.createDataFrame([t for t in TRADE if t[0] in partners],
                                  "partner string, year int, hs6 string, value_usd double")
    from tariffatlas.tariff_book import digits
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in schedule], "code string, general string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    averages, listed = job.ordinary_rates(trade, lines, groups)
    return averages.collect(), listed.collect()


def as_tuples(rows, basis=False):
    return rounded([(r.product_group, r.imports_usd, r.ad_valorem_usd, r.other_usd, r.unmatched_usd,
                     r.ad_valorem_lines, r.other_lines, r.simple_average, r.weighted_average)
                    + ((r.fob_to_cif,) if basis else ()) for r in rows])


def test_the_spark_job_by_hand_three_subheadings_two_groups(spark):
    averages, listed = spark_run(spark, SCHEDULE_AAA, {"AAA"})
    assert {r.year for r in averages} == {2023}
    assert as_tuples(averages) == AAA and listed == []


def test_the_spark_job_counts_and_lists_specific_and_compound_rates(spark):
    averages, listed = spark_run(spark, SCHEDULE, {"BBB"})
    assert as_tuples(averages) == BBB
    assert [(r.product_group, r.subheading, r.rate, r.trade_usd) for r in listed] == BBB_LISTED


@pytest.fixture(scope="module")
def stored(spark, store):
    from tariffatlas.spark import covered_shares, ordinary_rates as job
    trade = covered_shares.inputs(spark, store)[0]
    averages, listed = job.ordinary_rates(*job.inputs(spark, store, trade))
    return averages.collect(), listed.collect()


def test_the_spark_job_and_the_sql_query_agree_to_a_hundredth_of_a_point(stored, store):
    """Every stored partner and group: the same dollars (to a cent) and line counts, and averages within 0.01
    points of each other."""
    averages, _ = stored
    partners = sorted({r.partner for r in averages})
    assert len(partners) == 217 and "TWN" in partners
    for partner in partners:
        spark = [r for r in averages if r.partner == partner]
        sqlite = store.book.ordinary_rates(partner, spark[0].year)
        assert [r.product_group for r in spark] == [r[0] for r in sqlite], partner
        for a, b in zip(as_tuples(spark, basis=True), sqlite):
            assert a[1:5] == pytest.approx(b[1:5], abs=0.01) and a[5:7] == b[5:7], (partner, a[0])
            for x, y in zip(a[7:], b[7:]):
                assert (x is None and y is None) or abs(x - y) < 0.01, (partner, a[0])


def test_the_listed_subheadings_add_up_to_the_trade_not_averaged(stored):
    averages, listed = stored
    for r in averages:
        rows = [o for o in listed if (o.partner, o.product_group) == (r.partner, r.product_group)]
        assert len(rows) == r.other_lines
        assert sum(o.trade_usd for o in rows) == pytest.approx(r.other_usd, abs=0.01)


def test_the_committed_files_are_what_the_job_writes(stored, tmp_path):
    """The columns this job writes; the four AVE columns, blank here, are unit_values.py's (tests/test_unit_values.py)."""
    from tariffatlas.spark import ordinary_rates as job
    rates, other = tmp_path / "rates.csv", tmp_path / "other.csv"
    job.write(*stored, rates, other)
    own = job.FIELDS[:12]

    def read(path, keep=None):
        with path.open(newline="", encoding="utf-8") as handle:
            return [{k: v for k, v in r.items() if keep is None or k in keep} for r in csv.DictReader(handle)]
    assert all(r[k] == "" for r in read(rates) for k in job.FIELDS[12:])
    assert job.FIELDS[11] == "fob_to_cif" and all(r["fob_to_cif"] != "" for r in read(rates))
    for fresh, committed, numbers in ((read(rates, own), read(job.RATES_OUT, own), own[3:]),
                                      (read(other), read(job.OTHER_OUT), ("trade_usd",))):
        assert len(fresh) == len(committed)
        for a, b in zip(fresh, committed):
            assert {k: v for k, v in a.items() if k not in numbers} == {k: v for k, v in b.items() if k not in numbers}
            for k in numbers:
                assert (a[k] == b[k] == "") or float(a[k]) == pytest.approx(float(b[k]), abs=0.011)


# -- The stored figures and the pages -----------------------------------------

def test_taiwans_own_mix_gives_a_lower_rate_on_electronics_than_all_origins(store):
    """Machinery and electronics are $61.5 billion of the $87.6 billion Taiwan sold the US by code in 2023, at
    0.29% weighted over its own subheadings against 0.94% over all origins (WITS)."""
    own = store.ordinary_rates("TWN")
    assert len(own) == 16 and {r["year"] for r in own.values()} == {2023}
    mach = own["Mach and Elec"]
    assert round(mach["imports_usd"]) == 61521518693 and round(mach["weighted_average"], 2) == 0.29
    assert store.table("USA", "WLD").rows["Mach and Elec"]["mfn_weighted"] == 0.94
    assert round(sum(r["imports_usd"] for r in own.values()) / 1e9, 1) == 87.6


def test_taiwans_groups_use_its_own_weighted_rate(store):
    from tariffatlas import analysis
    heading = analysis.default_heading(store, "TWN")
    cover = analysis.code_coverage(store, "TWN", heading)
    groups, skipped = analysis.groups_from_code_trade(store, "TWN", heading["kind"], heading["points"],
                                                      analysis.excepted_groups(heading), cover)
    by_group = {g["group"]: g for g in groups}
    own = store.ordinary_rates("TWN")
    column = {"subheading": "weighted_average_with_ave_hts8", "code": "weighted_average_with_ave"}
    assert all(g["with_ave"] and g["old_rate"] == pytest.approx(own[name][column[own[name]["scenario_basis"]]] / 100)
               for name, g in by_group.items())
    assert by_group["Footwear"]["measure"] == "own trade by code"
    assert (by_group["Footwear"]["ave_basis"], by_group["Food Products"]["ave_basis"]) == ("subheading", "code")
    fuels, food = own["Fuels"], own["Food Products"]
    assert by_group["Fuels"]["other_share"] == pytest.approx((fuels["other_usd"] - fuels["ave_hts8_usd"])
                                                             / fuels["imports_usd"])
    assert by_group["Food Products"]["other_share"] == pytest.approx((food["other_usd"] - food["ave_usd"])
                                                                     / food["imports_usd"])
    assert "Metals" in dict(skipped)


def test_taiwan_now_has_a_country_scenario_from_its_trade_by_code(store):
    from tariffatlas import analysis
    result = analysis.analyse(store, "TWN", draws=10)
    assert result["rates_from"] == "trade by code" and result["imports"]["groups"]
    assert "Ordinary (column 1 general) rate" in result["imports"]["citation"]["source"]


def test_the_taiwan_page_states_the_source_of_its_averages(browser):
    html = browser.text("/country/TWN")
    assert "Source of these averages" in html and "tariffatlas/spark/ordinary_rates.py" in html
    assert "not the US MFN average over all origins" in html
    assert "0409.00.00" in html or "specific, compound or other rate" in html
    exported = browser.text("/export/ordinary/TWN.csv")
    assert exported.splitlines()[0].startswith("product_group,year,imports_usd")
    assert "Mach and Elec,2023,61521518693.0" in exported

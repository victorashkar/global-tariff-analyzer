"""The Spark job of covered shares: by hand on a small table, and against the SQLite query on the stored data."""
import os
import subprocess

import pytest

pytest.importorskip("pyspark", reason="pip install -r spark/requirements.txt")

from tariffatlas.spark import covered_shares as job          # noqa: E402


def java_runs():
    java = os.path.join(os.environ["JAVA_HOME"], "bin", "java") if os.environ.get("JAVA_HOME") else "java"
    try:
        return subprocess.run([java, "-version"], capture_output=True).returncode == 0
    except OSError:
        return False


@pytest.fixture(scope="module")
def spark():
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    session = job.session("tests")
    yield session
    session.stop()


GROUPS = [("06", "15", "Vegetable"), ("84", "85", "Mach and Elec"), ("90", "99", "Miscellaneous")]


def test_shares_by_hand(spark):
    """Two partners, each under its own heading. AAA is measured against H1, BBB against H2.

    Subheadings: 0805.10 has one (0805.10.00); 0709.99 has three (.05, .10, .14); 8471.30 has one (8471.30.01);
    999999 has none.
    Lists lifting H1: 0805.10 (no condition), 0709.99.05 (no condition), '' = every code (with a condition).
    Lists lifting H2: 0709.99.05 (no condition), 0709 (with a condition).

    AAA, 2023 (its 2022 row is an older year and is ignored):
      0805.10  $600: its one subheading is listed (the condition of '' does not matter then)  listed 600
      0709.99  $300: .05 listed; .10 and .14 only under ''              listed 100, conditional 200
      8471.30 $1000: only under ''                                      conditional 1000
      Vegetable      imports 900, listed 700, conditional 200: covered 1 - 700/900 = 0.222222222,
                     if conditions are met 0.222222222 - 200/900 = 0
      Mach and Elec  imports 1000, listed 0, conditional 1000: covered 1, if met 0
    BBB, 2023:
      0805.10   $50: the 0805.10 entry lifts H1 only                    nothing
      0709.99  $900: .05 listed (0709 too, but listed wins); .10, .14 under 0709   listed 300, conditional 600
      8471.30  $400: nothing                                            nothing
      999999   $100: no line in the schedule, so covered                nothing
      Vegetable      imports 950, listed 300, conditional 600: covered 1 - 300/950 = 0.684210526,
                     if met 0.684210526 - 600/950 = 0.052631579
      Mach and Elec  imports 400: covered 1;  Miscellaneous  imports 100: covered 1
    CCC has trade but no heading, so no row.
    """
    trade = spark.createDataFrame([
        ("AAA", 2023, "080510", 600.0), ("AAA", 2023, "070999", 300.0), ("AAA", 2023, "847130", 1000.0),
        ("AAA", 2022, "080510", 5000.0),
        ("BBB", 2023, "080510", 50.0), ("BBB", 2023, "070999", 900.0), ("BBB", 2023, "847130", 400.0),
        ("BBB", 2023, "999999", 100.0), ("CCC", 2023, "080510", 70.0)],
        "partner string, year int, hs6 string, value_usd double")
    headings = spark.createDataFrame([("AAA", "H1"), ("BBB", "H2")], "partner string, heading string")
    lists = spark.createDataFrame([
        ("H1", "080510", ""), ("H1", "07099905", ""), ("H1", "", "goods entered free under an agreement"),
        ("H2", "07099905", ""), ("H2", "0709", "for use in an approved process")],
        "heading string, hts_prefix string, condition_text string")
    subheadings = spark.createDataFrame([(c,) for c in ("08051000", "07099905", "07099910", "07099914", "84713001")],
                                        "sub8 string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")

    rows = [r.asDict() for r in job.covered_shares(trade, headings, lists, subheadings, groups).collect()]
    got = [(r["partner"], r["year"], r["heading"], r["product_group"], r["imports_usd"], round(r["listed_usd"], 6),
            round(r["conditional_usd"], 6), round(r["covered_share"], 9),
            round(r["covered_share_if_conditions_met"], 9)) for r in rows]
    assert got == [
        ("AAA", 2023, "H1", "Vegetable", 900.0, 700.0, 200.0, 0.222222222, 0.0),
        ("AAA", 2023, "H1", "Mach and Elec", 1000.0, 0.0, 1000.0, 1.0, 0.0),
        ("BBB", 2023, "H2", "Vegetable", 950.0, 300.0, 600.0, 0.684210526, 0.052631579),
        ("BBB", 2023, "H2", "Mach and Elec", 400.0, 0.0, 0.0, 1.0, 1.0),
        ("BBB", 2023, "H2", "Miscellaneous", 100.0, 0.0, 0.0, 1.0, 1.0)]


@pytest.fixture(scope="module")
def stored(spark, store):
    """The job's rows on the committed data."""
    return job.covered_shares(*job.inputs(spark, store)).collect()


def test_the_spark_result_equals_the_sqlite_query_to_the_dollar(stored, store):
    """exempt_trade.sql, run by SQLite on the same stored data, gives the same dollars for Canada, Mexico and
    China, group by group."""
    from tariffatlas import analysis
    for iso3 in ("CAN", "MEX", "CHN"):
        heading = analysis.default_heading(store, iso3)["htsno"]
        sqlite = {g: (round(t), round(l), round(c)) for g, t, l, c in store.book.exempt_trade(iso3, 2023, heading)}
        spark = {r.product_group: (round(r.imports_usd), round(r.listed_usd), round(r.conditional_usd))
                 for r in stored if r.partner == iso3}
        assert len(sqlite) == 16 and spark == sqlite, iso3


def test_the_committed_file_is_what_the_job_writes(stored, tmp_path):
    """Within a cent: Spark may add a group's dollars in another order on a machine with another number of cores."""
    import csv
    path = tmp_path / "covered_shares.csv"
    job.write(stored, path)

    def read(p):
        with p.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    fresh, committed = read(path), read(job.OUT)
    assert len(fresh) == len(committed) == 1306
    for a, b in zip(fresh, committed):
        assert [a[f] for f in job.FIELDS[:4]] == [b[f] for f in job.FIELDS[:4]]
        for field in job.FIELDS[4:]:
            assert float(a[field]) == pytest.approx(float(b[field]), abs=0.011)

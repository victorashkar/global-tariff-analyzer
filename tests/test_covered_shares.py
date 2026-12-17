"""The Spark job of covered shares: by hand on a small table, and against the SQLite query on the stored data."""
import os
import subprocess

import pytest

pytest.importorskip("pyspark", reason="pip install -r spark/requirements.txt")

from tariffatlas.spark import covered_shares as job          # noqa: E402
from tariffatlas.spark import covered_shares_hts10 as by_line  # noqa: E402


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
    assert {(r["basis"], r["lines_usd"]) for r in rows} == {("even split", 0.0)}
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


def test_the_committed_file_is_what_the_two_steps_write(stored, tmp_path):
    """Within a cent: Spark may add a group's dollars in another order on a machine with another number of cores.
    covered_shares writes every partner on the even split; covered_shares_hts10 then rewrites Canada's and Mexico's
    rows (test_databricks_bundle runs the two entry points and checks those), so the other partners' rows are the
    first step's as committed."""
    import csv
    path = tmp_path / "covered_shares.csv"
    job.write(stored, path)

    def read(p):
        with p.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    fresh, committed = read(path), read(job.OUT)
    assert len(fresh) == len(committed) == 1337
    assert {r["partner"] for r in committed if r["basis"] != "even split"} == {"CAN", "MEX"}
    for a, b in zip(fresh, committed):
        assert [a[f] for f in job.FIELDS[:4]] == [b[f] for f in job.FIELDS[:4]]
        if a["partner"] in ("CAN", "MEX"):
            assert float(a["imports_usd"]) == pytest.approx(float(b["imports_usd"]), abs=0.011)
            continue
        assert a["basis"] == b["basis"] == "even split" and b["lines_usd"] == "0.00"
        for field in job.FIELDS[4:9]:
            assert float(a[field]) == pytest.approx(float(b[field]), abs=0.011)


def test_one_code_whose_lines_are_partly_listed_by_hand(spark):
    """One partner, AAA under heading H1, whose 10-digit lines Census gives by month; BBB has none and is left out.

    The lists lifting H1: 9031.80.40 (no condition) and '' = every code (with a condition). 9031.80 has two
    subheadings in the schedule, .40 (listed) and .80 (not), so the even split lists half of it whatever is traded.
    Census's lines of the latest 2 months (September and October 2026; August's $5,000 lies before the window):

        line            on the list   September   October     dollars   share of the code
        9031.80.4000    yes                  40        60         100       100 / 1,000 = 0.1
        9031.80.8060    no                  100       200         300
        9031.80.8085    no                  250       350         600
        9031.80                                                 1,000

        even split  listed share = 1 subheading / 2       = 0.5     conditional (the rest, under '') 0.5
        by line     listed share = $100 / $1,000          = 0.1     conditional $900 / $1,000         0.9

    On Comtrade's $2,000 of 9031.80 the even split lists $1,000 and the lines $200. 8471.30 ($500) has no line in
    the window, so it keeps the even split: its one subheading 8471.30.01 is not listed, all of it conditional.

        Miscellaneous (chapters 90 to 99)  imports 2,000, listed 200, conditional 1,800: covered 1 - 200/2,000 = 0.9
                                           (0.5 on the even split), 0 if the condition is met; lines_usd 2,000
        Mach and Elec (84 and 85)          imports 500, listed 0, conditional 500: covered 1, 'even split'
    """
    trade = spark.createDataFrame([
        ("AAA", 2023, "903180", 2000.0), ("AAA", 2023, "847130", 500.0), ("BBB", 2023, "903180", 900.0)],
        "partner string, year int, hs6 string, value_usd double")
    headings = spark.createDataFrame([("AAA", "H1"), ("BBB", "H1")], "partner string, heading string")
    lists = spark.createDataFrame([("H1", "90318040", ""), ("H1", "", "goods entered free under an agreement")],
                                  "heading string, hts_prefix string, condition_text string")
    subheadings = spark.createDataFrame([(c,) for c in ("90318040", "90318080", "84713001")], "sub8 string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    lines = spark.createDataFrame([
        (2026, 8, "AAA", "9031804000", 5000.0),
        (2026, 9, "AAA", "9031804000", 40.0), (2026, 9, "AAA", "9031808060", 100.0),
        (2026, 9, "AAA", "9031808085", 250.0),
        (2026, 10, "AAA", "9031804000", 60.0), (2026, 10, "AAA", "9031808060", 200.0),
        (2026, 10, "AAA", "9031808085", 350.0)],
        "year int, month int, partner string, hts10 string, value_usd double")

    codes, totals = by_line.covered_shares_hts10(trade, headings, lists, subheadings, groups, lines, months=2)
    got = {r.hs6: r.asDict() for r in codes.collect()}
    assert set(got) == {"847130", "903180"}
    code = got["903180"]
    assert (code["partner"], code["basis"], code["imports_usd"], code["subheadings"], code["listed_subheadings"],
            code["lines"], code["line_usd"], code["line_listed_usd"]) == \
        ("AAA", "10-digit lines", 2000.0, 2, 1, 3, 1000.0, 100.0)
    assert code["even_listed_share"] == 0.5 and code["line_listed_share"] == pytest.approx(0.1)
    assert code["listed_share"] == pytest.approx(0.1) and code["conditional_share"] == pytest.approx(0.9)
    assert (code["first_month"], code["last_month"]) == ("2026-09", "2026-10")
    other = got["847130"]
    assert (other["basis"], other["lines"], other["line_listed_share"], other["listed_share"],
            other["conditional_share"]) == ("even split", 0, None, 0.0, 1.0)

    rows = [(r.product_group, r.imports_usd, round(r.listed_usd, 6), round(r.conditional_usd, 6),
             round(r.covered_share, 9), round(r.covered_share_if_conditions_met, 9), r.basis, r.lines_usd)
            for r in totals.collect()]
    assert rows == [("Mach and Elec", 500.0, 0.0, 500.0, 1.0, 0.0, "even split", 0.0),
                    ("Miscellaneous", 2000.0, 200.0, 1800.0, 0.9, 0.0, "10-digit lines", 2000.0)]


def test_canadas_measuring_instruments_9031_80_by_line_on_the_stored_files(store):
    """The worked code of HOW_IT_WORKS, from the committed files. Canada's imports of 9031.80 (other measuring and
    checking instruments) over November 2025 to October 2026, by line (data/census/usmca_monthly_hts10/):

        9031.80.4000  electron beam microscopes for semiconductor wafers   note 52(b), 9903.05.86     532,942
        9031.80.8060  other, for testing electrical characteristics       only (d), civil aircraft  8,009,470
        9031.80.8070  other                                                only (d), civil aircraft  6,989,502
        9031.80.8085  other                                                only (d), civil aircraft  321,426,065
        9031.80                                                                                       336,957,979

        even split  1 of 2 subheadings (9031.80.40 listed, 9031.80.80 not)  = 0.5
        by line     532,942 / 336,957,979                                     = 0.001581627

    On Comtrade's 2023 $265,155,950 of the code, the even split takes $132,577,975 off Canada's heading and the lines
    $419,378 (265,155,950 x 532,942 / 336,957,979 = 419,377.94), $132,158,597 less. Canada's Miscellaneous group
    (chapters 90 to 97, $12,118,916,043) had $416,164,680 listed (covered 0.965659909); this code alone would bring it
    to $284,006,083 (0.976565059), and with the other three partly listed codes of chapter 90 (9030.90, 9031.49 and
    9031.90, $98,307,026 less between them) it was $185,699,057 listed, covered 0.984676925, when only the 13 claim
    chapters were read by line. Read by line in every chapter, one more code of the group moves, 9601.90 (worked
    ivory, bone and the like: 1 of its 4 subheadings listed, but none of Canada's $4,394,780 of lines), $793,529.75
    less, so the group has $184,905,527.30 listed, covered 0.984742404."""
    import csv
    from tariffatlas.paths import DATA
    months = ["2025-%02d" % m for m in (11, 12)] + ["2026-%02d" % m for m in range(1, 11)]
    dollars = {}
    for month in months:
        with (DATA / "census" / "usmca_monthly_hts10" / ("%s.csv" % month)).open(newline="") as handle:
            for r in csv.DictReader(handle):
                if r["partner"] == "CAN" and r["hts10"].startswith("903180"):
                    dollars[r["hts10"]] = dollars.get(r["hts10"], 0) + int(r["value_usd"])
    assert dollars == {"9031804000": 532942, "9031808060": 8009470, "9031808070": 6989502, "9031808085": 321426065}
    total = sum(dollars.values())
    assert total == 336957979 and round(532942 / total, 9) == 0.001581627

    with (DATA / "comtrade" / "covered_share_codes.csv").open(newline="") as handle:
        code = next(r for r in csv.DictReader(handle) if r["partner"] == "CAN" and r["hs6"] == "903180")
    assert (code["basis"], code["subheadings"], code["listed_subheadings"], code["even_listed_share"], code["lines"],
            code["line_usd"], code["line_listed_usd"], code["line_listed_share"]) == \
        ("10-digit lines", "2", "1", "0.500000000", "4", "336957979", "532942", "0.001581627")
    assert float(code["imports_usd"]) == 265155950
    assert round(265155950 * 0.5, 2) == 132577975 and round(265155950 * 532942 / total) == 419378
    assert round(265155950 * 0.5 - 265155950 * 532942 / total) == 132158597

    with (DATA / "comtrade" / "covered_share_codes.csv").open(newline="") as handle:
        chapter90 = [r for r in csv.DictReader(handle) if r["partner"] == "CAN" and "90" <= r["hs6"][:2] <= "97"]
    even = sum(float(r["imports_usd"]) * float(r["even_listed_share"]) for r in chapter90)
    alone = even - 132577975 + 265155950 * 532942 / total
    assert round(even) == 416164680 and round(alone) == 284006083
    assert round(1 - alone / 12118916043, 9) == 0.976565059
    moved = {r["hs6"]: float(r["imports_usd"]) * (float(r["even_listed_share"]) - float(r["listed_share"]))
             for r in chapter90 if r["listed_share"] != r["even_listed_share"]}
    assert sorted(moved) == ["903090", "903149", "903180", "903190", "960190"]
    assert round(sum(v for k, v in moved.items() if k not in ("903180", "960190"))) == 98307026
    assert round(moved["960190"], 2) == 793529.75
    misc = store.covered_shares("CAN", "9903.05.29")["Miscellaneous"]
    assert misc["imports_usd"] == 12118916043 and round(misc["listed_usd"], 2) == 184905527.30
    assert round(misc["covered_share"], 9) == 0.984742404


def test_the_share_of_canadas_miscellaneous_group_the_duty_reaches_on_the_country_page(store):
    """HOW_IT_WORKS: with the latest 12 months of claims (82.45% of the trade off note 52's lists claimed) and 89.51%
    of the group off the car and wood lists, the duty reaches covered x (1 - claimed) x off the lists of the group:
    0.984742404 x 0.175530425 x 0.895123829 = 15.47% by line in every chapter, against 15.17% with the even split's
    0.965659909, $93.8 million more of the group's $31.27 billion."""
    from tariffatlas import analysis, impact
    groups, _, source = analysis.inbound_groups(store, "CAN", "additive", 25.0)
    (misc,) = [g for g in groups if g["group"] == "Miscellaneous"]
    assert source == "WITS" and round(misc["imports"]) == 31268105770
    assert (misc["cover_high"], misc["cover_low"]) == (0.984742404, 0.0)
    assert round(misc["claimed_share"], 4) == 0.8245 and round(misc["off_vehicles_wood"], 4) == 0.8951
    by_line = impact.group_coverage(misc, 0.75, 0.5)
    even = impact.group_coverage(dict(misc, cover_high=0.965659909), 0.75, 0.5)
    assert round(by_line, 4) == 0.1547 and round(even, 4) == 0.1517
    assert round((by_line - even) * misc["imports"] / 1e6, 1) == 93.8

"""USMCA claims read by 10-digit line in every chapter: the Spark job usmca_claims_hts10, the incremental dbt model
usmca_claims_monthly_hts10_all, and the scope 'note52' taking a partly listed code's claims line by line outside the 13
chapters of usmca_line_chapters.

Worked by hand from the stored files (data/census/usmca_monthly_hts10_all/, November 2025 to October 2026):

Canada's 2827.39, chlorides "Other", chapter 28 (outside the 13 chapters). Note 52(b) lists 2827.39.25 (of tin),
.45 (barium), .60 (cobalt), .65 (zinc) and .90 (other, its lines .10 of lithium and .50 other), entries lifting
9903.05.29; the chlorides of titanium (.30), tungsten (.40) and iron (.55) are off the list. Canada sold the US no
barium, cobalt or zinc chloride in the 12 months. Over the 12 months (imports, claimed free under USMCA):

    2827.39.25.00 tin         listed        $16,637       $16,637
    2827.39.90.10 lithium     listed       $309,926      $256,524
    2827.39.90.50 other       listed    $67,375,068   $21,813,939     (of which $45,561,129 dutiable, not claimed)
    2827.39.30.00 titanium    off        $6,416,717    $6,416,717
    2827.39.40.00 tungsten    off        $1,218,109    $1,077,709
    2827.39.55.00 iron        off        $5,622,437    $5,622,437
    code                                $80,958,894   $35,203,963     43.48% claimed

Off note 52's lists (scope 'note52') the code keeps its unlisted lines: $13,257,263 of imports, 16.38% of the code.

    before (by code)   claims spread over the code's dollars: 35,203,963 x 13,257,263 / 80,958,894 = $5,764,755
                       claimed, share 43.48%, the code's own
    after (by line)    the unlisted lines' own claims: 6,416,717 + 1,077,709 + 5,622,437 = $13,116,863, share 98.94%

The listed line "other" is mostly dutiable and unclaimed (it needs no claim: note 52 lifts the duty either way), and
spreading its low claim rate over the unlisted titanium and iron chlorides made them look 43% claimed when 99% were.
Over all 77 codes of the two partners split this way, Canada's Chemicals off note 52's lists go from 92.61% claimed to
92.71% over the latest 12 months, and Canada's central lost sales on the country page from $6,554,189,987 to
$6,552,201,482; Mexico's from $16,405,883,258 to $16,405,758,475.

On a refresh made by hand (the one of tests/test_note52_lines_all_chapters.py, with a code split the same way):

    CAN 2827.39   .30.00 (off the list)        April S 18 300                May S 18 100
                  .90.50 (note 52(b), 28273990) April S 18 100, 0 61 500      May S 18 100, 0 61 100

    off the list   imports 400, claimed 400;   listed   imports 800, claimed 200;   code 1,200 and 600 (50%)
    listed share by line = 800 / 1,200 = 2/3
    before, by code: off the lists keeps 1,200 / 3 = 400 of imports and 600 / 3 = 200 claimed: 50%
    after, by line:  off the lists keeps 400 of imports and 400 claimed: 100%

so Canada's Chemicals off note 52 (scope 'note52') is 400 and 400, while the whole group (scope 'all') keeps 1,200 and
600. The Spark job writes the same sums as the model to the cent; a Spark file a cent and a half off on one line stops
the build; and a month that leaves the files leaves the incremental model too.
"""
import csv
import shutil
from collections import defaultdict
from pathlib import Path

import pytest

from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census
from tariffatlas.spark import usmca_claims_hts10

ALL_FOLDER = DATA / "census" / census.HTS10_ALL_FOLDER
SPARK_FILE = DATA / "census" / usmca_claims_hts10.OUTPUT
VALUES = ("imports_usd", "claimed_usd", "claimed_dutiable_usd", "program_free_usd", "dutiable_usd")


def plain_sums(folder):
    """The Spark job's rule in plain Python: {(year, month, partner, hts10): [imports, claimed, claimed but dutiable,
    program free, dutiable]} from the monthly files of `folder`."""
    sums = defaultdict(lambda: [0.0] * 5)
    for path in sorted(Path(folder).glob("*.csv")):
        with path.open(newline="", encoding="utf-8") as handle:
            for r in csv.DictReader(handle):
                value = float(r["value_usd"])
                usmca, dutiable = r["program"] in ("S", "S+"), r["kind"] == "dutiable"
                row = sums[int(r["year"]), int(r["month"]), r["partner"], r["hts10"]]
                row[0] += value
                row[1] += value if usmca and not dutiable else 0.0
                row[2] += value if usmca and dutiable else 0.0
                row[3] += value if r["kind"] == "program" else 0.0
                row[4] += value if dutiable else 0.0
    return sums


@pytest.fixture(scope="module")
def stored_lines():
    """Canada's lines of 2827.39 over the stored months: {hts10: (imports, claimed)}."""
    lines = defaultdict(lambda: [0, 0])
    for path in sorted(ALL_FOLDER.glob("*.csv")):
        with path.open(newline="", encoding="utf-8") as handle:
            for r in csv.DictReader(handle):
                if r["partner"] == "CAN" and r["hts10"].startswith("282739"):
                    lines[r["hts10"]][0] += int(r["value_usd"])
                    if r["program"] in ("S", "S+") and r["kind"] != "dutiable":
                        lines[r["hts10"]][1] += int(r["value_usd"])
    return {k: tuple(v) for k, v in lines.items()}


def test_the_stored_months_are_the_latest_12(stored_lines):
    assert [p.stem for p in sorted(ALL_FOLDER.glob("*.csv"))] == [
        "2025-11", "2025-12"] + ["2026-%02d" % m for m in range(1, 11)]


def test_canadas_other_chlorides_worked_by_hand_before_and_after(stored_lines):
    """2827.39: note 52(b) lists 2827.39.25, .45, .60, .65 and .90 and not the rest; off the lists the claimed share is
    43.48% when the code's claims are spread over its dollars and 98.94% read line by line."""
    with (DATA / "hts" / "note52_lists.csv").open(newline="", encoding="utf-8") as handle:
        entries = {r["hts_prefix"] for r in csv.DictReader(handle)
                   if r["hts_prefix"].startswith("282739") and "9903.05.29" in r["lifts"].split()}
    assert entries == {"28273925", "28273945", "28273960", "28273965", "28273990"}
    assert stored_lines == {"2827392500": (16637, 16637), "2827399010": (309926, 256524),
                            "2827399050": (67375068, 21813939), "2827393000": (6416717, 6416717),
                            "2827394000": (1218109, 1077709), "2827395500": (5622437, 5622437)}
    listed = {k: v for k, v in stored_lines.items() if any(k.startswith(e) for e in entries)}
    off = {k: v for k, v in stored_lines.items() if k not in listed}
    imports, claimed = (sum(v[i] for v in stored_lines.values()) for i in (0, 1))
    off_imports, off_claimed = (sum(v[i] for v in off.values()) for i in (0, 1))
    assert (imports, claimed, off_imports, off_claimed) == (80958894, 35203963, 13257263, 13116863)
    before = claimed * off_imports / imports
    assert round(before) == 5764755 and round(100 * before / off_imports, 2) == 43.48
    assert round(100 * off_claimed / off_imports, 2) == 98.94
    assert round(100 * off_imports / imports, 2) == 16.38


def test_the_committed_spark_file_is_the_stored_lines_summed_by_month_and_line():
    """data/census/usmca_claims_hts10_all.csv, written by the Spark job, holds every month, partner and line of the
    stored files once, with the sums of the job's rule worked out here in plain Python, to the cent."""
    expected = plain_sums(ALL_FOLDER)
    with SPARK_FILE.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert tuple(reader.fieldnames) == usmca_claims_hts10.FIELDS
        rows = list(reader)
    assert len(rows) == len(expected) == 176391
    keys = [(int(r["year"]), int(r["month"]), r["partner"], r["hts10"]) for r in rows]
    assert keys == sorted(keys) and set(keys) == set(expected)
    for r, key in zip(rows, keys):
        assert r["hs6"] == r["hts10"][:6]
        assert [float(r[f]) for f in VALUES] == pytest.approx(expected[key], abs=0.005), key
    claimed = sum(float(r["claimed_usd"]) for r in rows)
    assert round(claimed) == 743909852529 and round(sum(float(r["imports_usd"]) for r in rows)) == 995478566781


def test_the_country_page_shares_and_lost_sales_after_the_change():
    """Off note 52's lists over the latest 12 months, Canada's Chemicals 92.71% claimed (92.61% before) and the
    central lost sales $6.55 billion for Canada (6,552,201,482; 6,554,189,987 before) and $16.41 billion for Mexico."""
    from tariffatlas import analysis
    from tariffatlas.store import default_store
    store = default_store()
    chemicals = store.usmca_recent("CAN", "note52", "latest 12 months")["Chemicals"]
    assert (chemicals["imports_usd"], chemicals["claimed_usd"]) == (10861593495.0, 10070271688.0)
    assert round(100 * chemicals["claimed_share"], 2) == 92.71
    canada = analysis.analyse(store, "CAN")["imports"]["central"]["lost_sales"]
    mexico = analysis.analyse(store, "MEX")["imports"]["central"]["lost_sales"]
    assert canada == pytest.approx(6552201482, abs=1) and mexico == pytest.approx(16405758475, abs=1)


# -- Spark in local mode -----------------------------------------------------------------------------------------------

def spark_or_skip():
    import os
    from test_ordinary_rates import java_runs
    pytest.importorskip("pyspark")
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")


@pytest.fixture(scope="module")
def spark():
    spark_or_skip()
    from tariffatlas.spark import covered_shares
    session = covered_shares.session("tests")
    yield session
    session.stop()


def test_the_spark_job_sums_a_line_worked_by_hand(spark):
    """One line in one month: S 18 program 300 (claimed, free), S 69 dutiable 200 (claimed but dutiable), 0 61
    dutiable 100 (no claim), 0 10 free 50 (free at the general rate): imports 650, claimed 300, claimed but dutiable
    200, program free 300, dutiable 300."""
    rows = [(2026, 3, "CAN", "8704600090", "S", "18", "program", 300.0, 0.0, 0.0),
            (2026, 3, "CAN", "8704600090", "S", "69", "dutiable", 200.0, 200.0, 0.0),
            (2026, 3, "CAN", "8704600090", "0", "61", "dutiable", 100.0, 100.0, 0.0),
            (2026, 3, "CAN", "8704600090", "0", "10", "free", 50.0, 0.0, 0.0),
            (2026, 3, "MEX", "0101210010", "S+", "10", "free", 40.0, 0.0, 0.0)]
    from tariffatlas.spark.covered_shares_hts10 import LINE_SCHEMA
    (can, mex) = usmca_claims_hts10.claims_by_line(spark.createDataFrame(rows, LINE_SCHEMA)).collect()
    assert (can.partner, can.hts10, can.hs6) == ("CAN", "8704600090", "870460")
    assert [getattr(can, f) for f in VALUES] == [650.0, 300.0, 200.0, 300.0, 300.0]
    # S+ is a USMCA claim too; a claim on a good free at the general rate counts as claimed.
    assert [getattr(mex, f) for f in VALUES] == [40.0, 40.0, 0.0, 0.0, 0.0]


def test_the_entry_point_writes_the_committed_file_again_byte_for_byte(tmp_path):
    """spark/jobs/usmca_claims_hts10.py, started from another folder with --base on a copy of the stored months."""
    import os
    import subprocess
    import sys
    import filecmp
    spark_or_skip()
    shutil.copytree(ALL_FOLDER, tmp_path / "census" / census.HTS10_ALL_FOLDER)
    env = dict(os.environ, PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1")
    done = subprocess.run([sys.executable, str(ROOT / "spark" / "jobs" / "usmca_claims_hts10.py"), "--base",
                           str(tmp_path)], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "176391 lines of CAN, MEX by month (2025-11 to 2026-10, 12 months)" in done.stdout
    assert filecmp.cmp(tmp_path / "census" / usmca_claims_hts10.OUTPUT, SPARK_FILE, shallow=False)


# -- dbt, on a refresh made by hand ------------------------------------------------------------------------------------

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)
import test_note52_lines_all_chapters as lines_test             # noqa: E402
import test_usmca_claimed_share as base                         # noqa: E402

SPLIT_LINES = {(2025, 4): [("CAN", "2827393000", "S", "18", "program", 300),
                           ("CAN", "2827399050", "S", "18", "program", 100),
                           ("CAN", "2827399050", "0", "61", "dutiable", 500)],
               (2025, 5): [("CAN", "2827393000", "S", "18", "program", 100),
                           ("CAN", "2827399050", "S", "18", "program", 100),
                           ("CAN", "2827399050", "0", "61", "dutiable", 100)]}
SPLIT_CODES = {(2025, 4): [("CAN", "282739", "S", "18", "program", 400), ("CAN", "282739", "0", "61", "dutiable", 500)],
               (2025, 5): [("CAN", "282739", "S", "18", "program", 200), ("CAN", "282739", "0", "61", "dutiable", 100)]}


def write_lines(folder, year, month, rows):
    path = folder / "census" / census.HTS10_ALL_FOLDER / census.monthly_name(year, month)
    path.write_text(",".join(census.HTS10_MONTHLY_FIELDNAMES) + "\n" + "".join(
        "%d,%d,%s,%s,%s,%s,%s,%d,%d,0\n" % ((year, month) + row + ((row[5] if row[4] == "dutiable" else 0),))
        for row in rows))


def write_refresh(folder):
    """The refresh of test_usmca_claimed_share with 2827.39 added to both months' 6-digit files, note 52(b)'s entry
    2827.39.90, and both months written by 10-digit number in every chapter."""
    months = {key: base.MONTHS[key] + SPLIT_CODES[key] for key in base.MONTHS}
    base.write_refresh(folder, months=months)
    with (folder / "hts" / "note52_lists.csv").open("a") as handle:
        handle.write('(b),9903.05.86,9903.05.29 9903.05.55,28273990,2827.39.90,""\n')
    for path in (folder / "census" / census.HTS10_ALL_FOLDER).glob("*.csv"):
        path.unlink()
    for key, rows in lines_test.ALL_LINES.items():
        write_lines(folder, *key, rows + SPLIT_LINES[key])
    return folder


def query(database, sql):
    import duckdb
    with duckdb.connect(str(database)) as connection:
        return connection.execute(sql).fetchall()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """One build of the refresh, after the Spark job has summed its lines (the dbt test then holds the two together)."""
    import os
    from test_ordinary_rates import java_runs
    root = tmp_path_factory.mktemp("claims_all")
    data = write_refresh(root / "data")
    ran_spark = False
    if java_runs():
        from tariffatlas.spark import covered_shares
        session = covered_shares.session("tests")
        try:
            usmca_claims_hts10.run(session, None, data)
        finally:
            session.stop()
        ran_spark = True
    elif os.environ.get("CI"):
        pytest.fail("Spark needs Java 17 or 21 and CI must have it")
    warehouse.record(data, root / "history", database=root / "full.duckdb")
    return root, base.read_mart(root / "history"), ran_spark


def test_the_split_code_is_read_line_by_line_off_note_52(built):
    root, mart, _ = built
    assert query(root / "full.duckdb", "select partner, hts10, on_note52 from main.int_usmca_note52_split_lines "
                                       "order by hts10") == [("CAN", "2827393000", False), ("CAN", "2827399050", True)]
    # After: off note 52's lists Canada's Chemicals are the unlisted line alone, claimed in full.
    assert base.figures(mart["CAN", "note52", "Chemicals"])[:3] == (400, 400, 1.0)
    # The whole group keeps every dollar of the code.
    assert base.figures(mart["CAN", "all", "Chemicals"])[:3] == (1200, 600, 0.5)


def test_before_the_code_spread_its_claims_over_its_dollars(built):
    """The code's part in int_usmca_scopes keeps 1 - 2/3 of it off note 52's lists; set on the code's claims, as
    int_usmca_claims_parts read it before, it gives 400 of imports and 200 claimed, 50%."""
    root, _, _ = built
    ((kept, imports, claimed),) = query(root / "full.duckdb", """
        select s.kept, sum(m.imports_usd * s.kept), sum(m.claimed_usd * s.kept)
        from main.int_usmca_scopes as s
        join main.usmca_claims_monthly as m on m.partner = s.partner and m.hs6 = s.part
        where s.partner = 'CAN' and s.scope = 'note52' and s.part = '282739'
        group by s.kept""")
    assert kept == pytest.approx(1 / 3) and imports == pytest.approx(400) and claimed == pytest.approx(200)
    # No month of 282739 is read by code any more: both are held by line.
    assert query(root / "full.duckdb", "select count(*) from main.int_usmca_claims_parts "
                                       "where partner = 'CAN' and part = '282739'") == [(0,)]


def test_the_model_holds_every_line_of_every_chapter_once(built):
    root, _, _ = built
    rows = query(root / "full.duckdb", "select year, month, partner, hts10, imports_usd, claimed_usd "
                                       "from main.usmca_claims_monthly_hts10_all where hts10 like '2827%' "
                                       "order by 1, 2, 4")
    assert rows == [(2025, 4, "CAN", "2827393000", 300, 300), (2025, 4, "CAN", "2827399050", 600, 100),
                    (2025, 5, "CAN", "2827393000", 100, 100), (2025, 5, "CAN", "2827399050", 200, 100)]
    assert query(root / "full.duckdb", "select count(*), count(distinct year * 100 + month) "
                                       "from main.usmca_claims_monthly_hts10_all") == [(17, 2)]


def test_the_spark_file_matches_the_model_and_one_off_by_more_than_a_cent_stops_the_build(built, tmp_path):
    root, _, ran_spark = built
    if not ran_spark:
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    with (root / "data" / "census" / usmca_claims_hts10.OUTPUT).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 17 and {r["hts10"]: r["claimed_usd"] for r in rows if r["month"] == "4"}["2827399050"] == \
        "100.00"
    data = tmp_path / "data"
    shutil.copytree(root / "data", data)
    text = (data / "census" / usmca_claims_hts10.OUTPUT).read_text()
    assert ",2827399050,282739,600.00,100.00," in text
    (data / "census" / usmca_claims_hts10.OUTPUT).write_text(
        text.replace(",2827399050,282739,600.00,100.00,", ",2827399050,282739,600.00,100.02,", 1))
    with pytest.raises(warehouse.WarehouseError, match="usmca_claims_hts10_all_match_the_spark_job"):
        warehouse.record(data, tmp_path / "history", database=tmp_path / "bad.duckdb")


def test_a_month_that_leaves_the_files_leaves_the_model(built, tmp_path):
    """Built again on the kept database after April's file of every chapter is gone: the post-hook deletes April
    from the incremental model, and April's 2827.39 is read by code again."""
    root, _, _ = built
    data = tmp_path / "data"
    shutil.copytree(root / "data", data)
    (data / "census" / census.HTS10_ALL_FOLDER / census.monthly_name(2025, 4)).unlink()
    spark_file = data / "census" / usmca_claims_hts10.OUTPUT
    spark_file.write_text("".join(line for line in spark_file.read_text().splitlines(True)
                                  if not line.startswith("2025,4,")))
    database = tmp_path / "kept.duckdb"
    shutil.copy(root / "full.duckdb", database)
    warehouse.record(data, tmp_path / "history", database=database, keep_database=True)
    assert query(database, "select distinct year, month from main.usmca_claims_monthly_hts10_all") == [(2025, 5)]
    assert query(database, "select year, month, part from main.int_usmca_claims_parts "
                           "where partner = 'CAN' and hs6 = '282739' order by 1, 2, 3") == [
        (2025, 4, "282739"), (2025, 5, "2827393000"), (2025, 5, "2827399050")]

"""The Spark job of list sets against the dbt mart list_set_overlap: on the four-list refresh worked by hand in
tests/test_list_set_overlap.py, and on the stored data, part by part."""
import csv
import os
import shutil

import pytest

from tariffatlas.paths import DATA
from tariffatlas.spark import list_sets as job

KEYS = ("list_set", "partner", "product_group", "mask")
TEXT = ("lists", "year", "part", "part_lists", "codes", "on_part", "charged_headings", "one_of", "cap_heading")


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def newest(rows):
    day = max(r["as_of"] for r in rows)
    return [r for r in rows if r["as_of"] == day]


def agree(spark_rows, mart_rows):
    """Both have the same parts; every amount within a cent (the two sum the same products in another order before
    rounding), every share within 1e-9, and the rule, headings and fixed points the same. Returns the number of
    parts and of amounts that differ by the cent."""
    ours = {tuple(r[k] for k in KEYS): r for r in spark_rows}
    theirs = {tuple(r[k] for k in KEYS): r for r in mart_rows}
    assert set(ours) == set(theirs)
    cents = 0
    for key, mart in theirs.items():
        spark = ours[key]
        for field in ("part_usd", "union_usd", "imports_usd"):
            gap = abs(float(spark[field]) - float(mart[field]))
            assert gap <= 0.0101, (key, field, spark[field], mart[field])
            cents += gap > 0
        assert abs(float(spark["part_share"]) - float(mart["part_share"])) <= 1e-9
        assert [spark[f] for f in TEXT] == [mart[f] for f in TEXT], key
        assert (float(spark["part_points"]) if spark["part_points"] else None) == (
            float(mart["part_points"]) if mart["part_points"] else None), key
    return len(theirs), cents


def test_the_sets_are_every_set_of_a_units_lists_whose_pairs_are_all_ruled():
    rules = {("A", "B"): "both add", ("A", "C"): "both add", ("B", "C"): "A only", ("A", "D"): "both add",
             ("B", "D"): "both add", ("C", "D"): "both add"}
    # A unit on A B C D gives 6 pairs, 4 triples and the set of four; one on A B E only (A, B), since E pairs with none.
    sets = job.sets_of([("A", "B", "C", "D"), ("A", "B", "E")], rules)
    assert sorted(sets) == ["A B", "A B C", "A B C D", "A B D", "A C", "A C D", "A D", "B C", "B C D", "B D", "C D"]


def test_a_heading_that_names_eu_reaches_each_member_nation():
    assert job.reaches("", "CHN") and job.reaches("CHN", "CHN") and not job.reaches("CHN", "DEU")
    assert job.reaches("CHE EU JPN", "DEU") and job.reaches("CHE EU JPN", "JPN") and not job.reaches("CHE EU", "GBR")


def test_the_committed_spark_output_agrees_with_the_committed_mart():
    """data/list_sets/parts.csv, written by the job, against data/history/list_set_overlap.csv of the same date."""
    parts, cents = agree(read(DATA / "list_sets" / "parts.csv"), newest(read(DATA / "history" / "list_set_overlap.csv")))
    assert parts == 11059
    assert cents < parts * 3 * 0.05


# -- with Spark ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def spark():
    pytest.importorskip("pyspark", reason="pip install -r spark/requirements.txt")
    from test_covered_shares import java_runs
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    from tariffatlas.spark.covered_shares import session
    started = session("tests")
    yield started
    started.stop()


def test_the_job_gives_the_hand_counted_parts_of_four_lists(spark, tmp_path):
    """The refresh of tests/test_list_set_overlap.py built with dbt, then the job on the files that build wrote to
    data/list_sets/: China's ten parts of the four lists to the dollar, and every part of every smaller set as the
    mart has it."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    from test_list_set_overlap import FOUR, write_four

    from tariffatlas.store import Store
    warehouse.record(write_four(tmp_path / "data"), tmp_path / "history")
    message = job.run(spark, Store(), tmp_path / "data")
    rows = read(tmp_path / "data" / "list_sets" / "parts.csv")
    assert message.startswith("%d parts of " % len(rows))
    four = {(r["product_group"], int(r["mask"])): float(r["part_usd"]) for r in rows if r["list_set"] == FOUR}
    assert four == {("Metals", 2): 500.0, ("Metals", 4): 400.0, ("Metals", 6): 700.0, ("Metals", 14): 100.0,
                    ("Metals", 15): 100.0, ("Transportation", 1): 1000.0, ("Transportation", 5): 1000.0,
                    ("Transportation", 11): 2500.0, ("Transportation", 13): 2500.0, ("Plastic or Rubber", 9): 300.0}
    agree(rows, newest(read(tmp_path / "history" / "list_set_overlap.csv")))
    duty = sum(float(r["part_usd"]) * float(r["part_points"]) / 100 for r in rows if r["list_set"] == FOUR)
    assert round(duty, 2) == 3675.00


def test_the_job_on_the_stored_data_agrees_with_the_mart_on_every_part(spark, tmp_path):
    """The job on a copy of data/list_sets and the trade by code: the 11,059 parts of the 66 sets for 205 partners,
    each within a cent of the dbt mart's."""
    from tariffatlas.store import Store
    shutil.copytree(DATA / "list_sets", tmp_path / "list_sets")
    (tmp_path / "list_sets" / "parts.csv").unlink()
    (tmp_path / "comtrade").mkdir()
    shutil.copy(DATA / "comtrade" / "us_imports_hs6.csv", tmp_path / "comtrade" / "us_imports_hs6.csv")
    assert job.run(spark, Store(), tmp_path).startswith("11059 parts of 66 sets for 205 partners")
    parts, _ = agree(read(tmp_path / "list_sets" / "parts.csv"), newest(read(DATA / "history" / "list_set_overlap.csv")))
    assert parts == 11059


def test_the_partner_list_limits_the_job_to_those_partners(spark, tmp_path):
    from tariffatlas.store import Store
    shutil.copytree(DATA / "list_sets", tmp_path / "list_sets")
    (tmp_path / "comtrade").mkdir()
    shutil.copy(DATA / "comtrade" / "us_imports_hs6.csv", tmp_path / "comtrade" / "us_imports_hs6.csv")
    job.run(spark, Store(), tmp_path, ["CHN"])
    rows = read(tmp_path / "list_sets" / "parts.csv")
    assert {r["partner"] for r in rows} == {"CHN"}
    assert {r["lists"] for r in rows} == {"2", "3", "4"}

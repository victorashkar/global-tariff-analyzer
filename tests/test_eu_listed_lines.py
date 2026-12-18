"""The EU's notified lists matched line by line (issue 150): one code worked by hand, the PySpark job eu_listed_lines,
and the dbt mart partner_measures_on_us, which takes the exact share for the EU's members and keeps the 6-digit upper
bound, marked as such, for any partner without Eurostat's lines.

The code worked by hand is 9001.10, optical fibres, fibre bundles and cables, in Germany's imports from the US in
2025 (data/eurostat/imports_from_us_cn8.csv, Eurostat's Comext). It has two CN lines:

    9001 10 10  image conductor cables            EUR    297,170   printed in G/L/1237/Suppl.2 at 25%
    9001 10 90  other (optical fibres and cables) EUR 24,095,484   not printed there
                                                  EUR 24,392,654

US exports to Germany under 9001.10 in 2025 were $27,097,360 (data/wto/us_exports_hs6.csv, UN Comtrade).

    6-digit match (upper bound)   one line is printed, so the whole code counts:  $27,097,360, 100% of the code
    8-digit lines (exact)         297,170 / 24,392,654 = 1.2183% of the code:     $330,120.80

The difference, $26,767,239.20, is all of the difference in Germany's Miscellaneous group under Suppl.2: the listed
dollars fall from $550,579,259 to $523,812,019.80 of $7,998,337,276, the covered share from 6.88% to 6.55% and the
points of duty the notice would add from 1.72 to 1.64.
"""
import csv
import filecmp
import os
import shutil
import subprocess
import sys

import pytest

from tariffatlas import measures
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import wto

EU = DATA / "eurostat"
SUPPL2 = "G/L/1237/Suppl.2"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def mart():
    rows = read(DATA / "history" / "partner_measures_on_us.csv")
    newest = max(r["as_of"] for r in rows)
    return [r for r in rows if r["as_of"] == newest]


def mart_row(mart, partner, symbol, group):
    (row,) = [r for r in mart if (r["partner"], r["symbol"], r["product_group"]) == (partner, symbol, group)]
    return row


def test_one_code_with_a_listed_and_an_unlisted_line_worked_by_hand():
    lines = {r["cn8"]: int(r["value_eur"]) for r in read(EU / "imports_from_us_cn8.csv")
             if r["partner"] == "DEU" and r["hs6"] == "900110"}
    assert lines == {"90011010": 297170, "90011090": 24095484}
    printed = {r["code"]: r["extra_rate"] for r in read(DATA / "wto" / "notice_lines.csv")
               if r["symbol"] == SUPPL2 and r["hs6"] == "900110"}
    assert printed == {"90011010": "25.0"}
    (exports,) = [float(r["value_usd"]) for r in read(DATA / "wto" / "us_exports_hs6.csv")
                  if (r["partner"], r["hs6"]) == ("DEU", "900110")]
    assert exports == 27097360

    upper_share = 1.0                                   # a printed line makes the whole code listed
    exact_share = 297170 / (297170 + 24095484)
    assert round(exact_share * 100, 4) == 1.2183
    assert exports * upper_share == 27097360
    assert round(exports * exact_share, 2) == 330120.80
    assert round(exports * (upper_share - exact_share), 2) == 26767239.20


def test_the_spark_codes_file_gives_the_code_as_by_hand():
    (row,) = [r for r in read(EU / "listed_codes.csv")
              if (r["symbol"], r["partner"], r["hs6"]) == (SUPPL2, "DEU", "900110")]
    assert row["product_group"] == "Miscellaneous"
    assert (row["lines"], row["listed_lines"], row["unrated_lines"]) == ("2", "1", "0")
    assert (row["imports_eur"], row["listed_eur"]) == ("24392654.00", "297170.00")
    assert row["rated_eur"] == "74292.50" and row["listed_share"] == "0.012182766"


def test_the_mart_takes_the_exact_share_of_germanys_miscellaneous_and_keeps_the_upper_bound_beside_it(mart):
    row = mart_row(mart, "DEU", SUPPL2, "Miscellaneous")
    assert row["basis"] == "CN lines, partner side" and int(row["codes_listed"]) == int(row["codes_on_lines"]) == 28
    assert float(row["exports_usd"]) == 7998337276
    assert float(row["listed_usd_upper"]) == 550579259
    assert float(row["listed_usd"]) == pytest.approx(550579259 - 26767239.20, abs=0.01)
    assert float(row["listed_usd"]) == pytest.approx(523812019.80, abs=0.01)
    assert float(row["covered_share_upper"]) == pytest.approx(550579259 / 7998337276 * 100, abs=1e-6)
    assert round(float(row["covered_share_upper"]), 2) == 6.88 and round(float(row["covered_share"]), 2) == 6.55
    # Every listed line of Suppl.2 is at 25%, so the points are 25 times the covered share.
    assert float(row["extra_points"]) == pytest.approx(25 * 523812019.80 / 7998337276, abs=1e-6)
    assert round(float(row["extra_points_upper"]), 2) == 1.72 and round(float(row["extra_points"]), 2) == 1.64


def test_germanys_rate_on_us_goods_carries_the_exact_points(store, mart):
    """The map's and the country page's notified extra duty is the sum of the rated notices' exact points: for Germany
    over all products 0.120645 + 1.593375 = 1.71 points, where the 6-digit match gave 0.126917 + 1.613853 = 1.74."""
    points, symbols = store.partner_measures.added("DEU")
    exact = [float(mart_row(mart, "DEU", s, "All Products")["extra_points"]) for s in symbols]
    upper = [float(mart_row(mart, "DEU", s, "All Products")["extra_points_upper"]) for s in symbols]
    assert symbols == ["G/L/1237/Suppl.1", SUPPL2]
    assert points == pytest.approx(sum(exact), abs=1e-9)
    assert round(sum(exact), 2) == 1.71 and round(sum(upper), 2) == 1.74
    assert measures.view(store, "DEU")["rows"][0]["added"] == pytest.approx(points, abs=1e-6)


def test_every_eu_row_is_exact_and_never_above_the_six_digit_match(mart):
    assert {r["partner"] for r in mart} == set(wto.EU)
    assert {r["basis"] for r in mart} == {"CN lines, partner side"}
    for r in mart:
        assert float(r["listed_usd"]) <= float(r["listed_usd_upper"]) + 0.01
        assert int(r["codes_on_lines"]) <= int(r["codes_listed"])
        if r["extra_points"]:
            assert float(r["extra_points"]) <= float(r["extra_points_upper"]) + 1e-6


def test_the_mart_agrees_with_the_spark_codes_within_a_cent(mart):
    """Each EU row's listed dollars worked out of the Spark job's codes (listed_codes.csv: a code's euros and its
    printed lines' euros) and the US exports by code: every code listed at 6 digits counts its dollars times
    listed_eur / imports_eur where Eurostat has its lines, whole where it has none."""
    codes = {(r["symbol"], r["partner"], r["hs6"]): (float(r["listed_eur"]), float(r["imports_eur"]))
             for r in read(EU / "listed_codes.csv")}
    listed6 = {}
    for r in read(DATA / "wto" / "notice_lines.csv"):
        listed6.setdefault(r["symbol"], set()).add(r["hs6"])
    exports = [r for r in read(DATA / "wto" / "us_exports_hs6.csv") if float(r["value_usd"]) > 0]
    sums = {}
    for symbol, codes6 in listed6.items():
        for r in exports:
            if r["hs6"] not in codes6:
                continue
            share = codes.get((symbol, r["partner"], r["hs6"]))
            usd = float(r["value_usd"]) * (share[0] / share[1] if share else 1.0)
            key = (r["partner"], symbol)
            sums[key] = sums.get(key, 0.0) + usd
    whole = [r for r in mart if r["product_group"] == "All Products"]
    assert len(whole) == 27 * 3
    for r in whole:
        assert float(r["listed_usd"]) == pytest.approx(sums.get((r["partner"], r["symbol"]), 0.0), abs=0.01), \
            (r["partner"], r["symbol"])


def test_the_spark_groups_add_up_from_its_codes_in_euros():
    """listed_groups.csv: each group's exact euros are its codes' printed lines, and 'All Products' the groups; the
    6-digit match counts more wherever a listed code has unlisted lines. Germany under Suppl.2 over all goods: EUR
    3,710,964,473 exact, EUR 3,770,358,096 by 6-digit code."""
    groups = read(EU / "listed_groups.csv")
    codes = read(EU / "listed_codes.csv")
    for symbol, partner in {(r["symbol"], r["partner"]) for r in groups}:
        mine = [r for r in groups if (r["symbol"], r["partner"]) == (symbol, partner)]
        (whole,) = [r for r in mine if r["product_group"] == "All Products"]
        for field in ("imports_eur", "upper_eur", "listed_eur"):
            assert sum(float(r[field]) for r in mine if r is not whole) == pytest.approx(float(whole[field]), abs=0.5)
        listed = sum(float(c["listed_eur"]) for c in codes if (c["symbol"], c["partner"]) == (symbol, partner))
        assert float(whole["listed_eur"]) == pytest.approx(listed, abs=0.5)
        assert float(whole["listed_eur"]) <= float(whole["upper_eur"])
    (germany,) = [r for r in groups if (r["symbol"], r["partner"], r["product_group"]) == (SUPPL2, "DEU",
                                                                                         "All Products")]
    assert (germany["listed_eur"], germany["upper_eur"]) == ("3710964473.00", "3770358096.00")


def test_the_spark_job_runs_as_a_plain_script_and_writes_germanys_rows_again(tmp_path):
    """spark/jobs/eu_listed_lines.py, started from another folder with --base on a copy of the CN lines and the
    notices' lines and --partners DEU, writes Germany's rows of the committed files again, line for line."""
    from test_ordinary_rates import java_runs
    pytest.importorskip("pyspark")
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    for folder, name in (("eurostat", "imports_from_us_cn8.csv"), ("wto", "notice_lines.csv")):
        (tmp_path / folder).mkdir(exist_ok=True)
        shutil.copy(DATA / folder / name, tmp_path / folder / name)
    env = dict(os.environ, PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1")
    done = subprocess.run([sys.executable, str(ROOT / "spark" / "jobs" / "eu_listed_lines.py"), "--base",
                           str(tmp_path), "--partners", "DEU"], cwd=tmp_path, env=env, capture_output=True,
                          text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "of 1 places" in done.stdout
    for name in ("listed_codes.csv", "listed_groups.csv"):
        fresh = (tmp_path / "eurostat" / name).read_text().splitlines()
        committed = (EU / name).read_text().splitlines()
        assert fresh[0] == committed[0]
        assert fresh[1:] == [line for line in committed[1:] if ",DEU," in line], name
    assert not filecmp.cmp(tmp_path / "eurostat" / "listed_codes.csv", EU / "listed_codes.csv", shallow=False)


def test_the_mart_marks_a_partner_without_cn_lines_as_the_upper_bound(tmp_path):
    """A scratch build of partner_measures_on_us and its tests on Germany's and France's US exports with Eurostat's
    lines and Census's Schedule B lines for Germany alone: Germany's rows are exact on both sides and the same as the
    committed mart's, France's are marked '6-digit upper bound' on both sides with every figure equal to the 6-digit
    one."""
    import duckdb

    import warehouse
    data = tmp_path / "data"
    for name in ("manifest.json", "wto/notices.csv", "wto/notice_lines.csv"):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)
    for name, keep in (("wto/us_exports_hs6.csv", ("DEU,", "FRA,")), ("eurostat/imports_from_us_cn8.csv", ("DEU,",)),
                       ("census/exports_sb8.csv", ("DEU,",)), ("census/exports_hs6.csv", ("DEU,",))):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        lines = (DATA / name).read_text().splitlines()
        (data / name).write_text("\n".join([lines[0]] + [x for x in lines[1:] if x.startswith(keep)]) + "\n")
    database = tmp_path / "build.duckdb"
    warehouse.dbt("build", "--select", "+partner_measures_on_us", "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=tmp_path / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.partner_measures_on_us order by partner, symbol, product_group")
        names = [d[0] for d in cursor.description]
        built = [dict(zip(names, row)) for row in cursor.fetchall()]
    assert {r["partner"] for r in built} == {"DEU", "FRA"}
    france = [r for r in built if r["partner"] == "FRA"]
    assert {r["basis"] for r in france} == {"6-digit upper bound"} and {r["codes_on_lines"] for r in france} == {0}
    assert {r["basis_us"] for r in france} == {"6-digit upper bound"} and {r["codes_on_sb_lines"] for r in france} == {0}
    for r in france:
        assert r["listed_usd"] == r["listed_usd_upper"] and r["covered_share"] == r["covered_share_upper"]
        assert r["listed_usd_us"] == r["listed_usd_upper"] and r["share_gap"] == 0
        assert r["extra_points"] == r["extra_points_upper"]
    committed = read(DATA / "history" / "partner_measures_on_us.csv")
    newest = max(r["as_of"] for r in committed)
    stored = {(r["symbol"], r["product_group"]): r for r in committed if r["as_of"] == newest and r["partner"] == "DEU"}
    germany = [r for r in built if r["partner"] == "DEU"]
    assert {r["basis"] for r in germany} == {"CN lines, partner side"} and len(germany) == len(stored)
    for r in germany:
        kept = stored[(r["symbol"], r["product_group"])]
        assert r["listed_usd"] == pytest.approx(float(kept["listed_usd"]), abs=0.01)
        assert r["listed_usd_upper"] == pytest.approx(float(kept["listed_usd_upper"]), abs=0.01)
        assert r["listed_usd_us"] == pytest.approx(float(kept["listed_usd_us"]), abs=0.01)
        assert r["basis_us"] == kept["basis_us"] == "Schedule B lines, US side"
    (fibres,) = [r for r in germany if (r["symbol"], r["product_group"]) == (SUPPL2, "Miscellaneous")]
    assert fibres["listed_usd_upper"] - fibres["listed_usd"] == pytest.approx(26767239.20, abs=0.01)


def test_the_country_page_says_the_share_is_line_by_line_with_the_six_digit_match_in_brackets(client):
    page = client.get("/country/DEU").get_data(as_text=True)
    assert "line by line: each listed 6-digit code counts only the part its printed 8-digit lines hold" in page
    assert "(6-digit 6.88%)" in page and "Eurostat's Comext (read 2026-12-16)" in page
    assert "the share is an upper bound" not in page

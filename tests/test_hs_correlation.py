"""The WTO Schedules' HS editions converted to the trade's (issue 161): the WCO's Table II read into the seed
hs_correlations, the edition of each Schedule read from its CTS page, the walk from an edition to HS2022 in SQLite
(the app), and the bound rates it gives against the Spark job's and the dbt mart's.

The three codes worked by hand (Mexico's Schedule is HS2007; its own lines and US exports of 2025):

    2710.12  split       HS2007 2710.11 (one line, 35%) went to 2710.12 and in part to 2710.20   35%, $15,762,492,205
    4011.90  merged      HS2012 4011.69 (35%) and 4011.99 (20%, 35%, 35%) both went to 4011.90   35% (20% to 35%,
                         'merged, bounds differ'), $145,207,491
    8807.30  renumbered  HS2017 8803.30 became 8807.30                                           35%, $46,340,130

tests/test_bound_rates.py works the same three through the Spark job and the dbt mart.
"""
import csv
import json
from collections import Counter

import pytest

from tariffatlas import bound_refresh
from tariffatlas.paths import DATA, HS_CORRELATIONS, ROOT
from tariffatlas.sources import cts, hs_correlation

CLOSE = 0.01
HEAD = ROOT / "tests" / "data" / "wto" / "cts_mexico_part1-section2_head.html"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def stored():
    return hs_correlation.read_stored(DATA / "hs" / hs_correlation.TEXTS)


@pytest.fixture(scope="module")
def codes():
    out = {}
    for r in read(DATA / "hs" / hs_correlation.CODES):
        out.setdefault(r["edition"], set()).add(r["hs6"])
    return out


@pytest.fixture(scope="module")
def seed():
    return read(HS_CORRELATIONS)


@pytest.fixture(scope="module")
def conversion(store):
    return store.line_bindings.conversion


# The reader, on the stored pages of the WCO's four tables.

def test_the_seed_is_what_the_reader_reads_from_the_stored_pages(stored, codes, seed):
    """3,244 pairs from the 100 stored pages: the seed row for row, so a dbt test that finds each row on its page
    also checks the reader."""
    assert sorted(stored) == ["2002-2007", "2007-2012", "2012-2017", "2017-2022"]
    assert sum(len(pages) for pages in stored.values()) == 100
    rows = hs_correlation.seed_rows(stored, codes)
    assert len(rows) == len(seed) == 3244
    assert [{k: str(v) for k, v in r.items()} for r in rows] == seed


def test_every_pair_joins_two_codes_of_its_editions(seed, codes):
    """Every old code is a code of the old edition and every new code one of the new edition, as UN Comtrade lists
    them: a code read from the wrong column, or a misprint not caught, would fail here."""
    for r in seed:
        assert r["from_hs6"] in codes[r["from_edition"]], r
        assert r["to_hs6"] in codes[r["to_edition"]], r
    assert Counter(r["from_edition"] for r in seed) == {"HS2002": 1193, "HS2007": 617, "HS2012": 661, "HS2017": 773}


def test_an_old_code_printed_beside_the_middle_of_its_new_codes_takes_its_own(seed):
    """In the 2007-2012 table (page 4) 0303.80 (livers and roes) is printed level with the last of its new codes,
    0303.90, below the long list of 0303.79's: the new codes go to the entry of their own paragraph, so 0303.79 keeps
    its eleven and 0303.80 has 0303.90 alone."""
    of = lambda old: sorted(r["to_hs6"] for r in seed if (r["from_edition"], r["from_hs6"]) == ("HS2007", old))
    assert of("030380") == ["030390"]
    assert len(of("030379")) == 11 and "030390" not in of("030379")


def test_the_tables_misprints_are_read_as_the_codes_they_stand_for_and_noted(seed):
    noted = {(r["from_printed"], r["to_printed"]): (r["to_hs6"], r["note"]) for r in seed if r["note"]}
    assert noted == {
        ("0712.39", "0712,34"): ("071234", "printed 0712,34 with a comma"),
        ("2933.39", "28933.34"): ("293334", "misprinted 28933.34 in the table, read as 2933.34"),
        ("8704.31", "ex8704,51"): ("870451", "printed 8704,51 with a comma")}


def test_rows_of_words_are_kept_apart_and_not_made_pairs(stored):
    """The 2017-2022 table sends parts of many headings ('Applicable subheadings, in particular in headings 84.13,
    ...') to the new flat panel display modules of 85.24: no old code, so no pair."""
    parsed = hs_correlation.parse(stored["2017-2022"])
    words = {r["to_hs6"] for r in parsed.skipped}
    assert {"852411", "852412", "852419", "852491", "852492", "852499", "854151", "854159"} <= words
    assert not any(p["to_hs6"].startswith("8524") for p in parsed.pairs)
    assert len(parsed.skipped) == 16 and len(hs_correlation.parse(stored["2012-2017"]).skipped) == 5


def test_the_relation_of_each_pair_within_its_table(seed):
    """A split, a merge and a renumbering of the three codes worked by hand, as the tables print them."""
    rows = {(r["from_edition"], r["from_hs6"], r["to_hs6"]): r for r in seed}
    split = rows["HS2007", "271011", "271012"]
    assert (split["relation"], split["to_printed"], split["page"]) == ("1:n", "2710.12", "13")
    assert rows["HS2007", "271011", "271020"]["to_printed"] == "ex2710.20"
    for old in ("401169", "401199"):
        merged = rows["HS2012", old, "401190"]
        assert (merged["relation"], merged["partial"], merged["to_printed"]) == ("n:1", "1", "ex4011.90")
    renumbered = rows["HS2017", "880330", "880730"]
    assert (renumbered["relation"], renumbered["from_printed"], renumbered["to_printed"], renumbered["page"]) == \
        ("1:1", "8803.30", "8807.30", "22")


def test_relations_count_a_code_that_keeps_its_number_as_a_source():
    """2017's 0307.21 goes to 0307.21 in part, and 0307.91 to 0307.21 in part too: 0307.21 takes from two codes."""
    pairs = [{"from_hs6": "030721", "to_hs6": "030721"}, {"from_hs6": "030791", "to_hs6": "030721"},
             {"from_hs6": "030791", "to_hs6": "030791"}, {"from_hs6": "999910", "to_hs6": "999920"}]
    kinds = hs_correlation.relations(pairs, {"030721", "030791", "999910", "999920"})
    assert kinds == {("030721", "030721"): "n:1", ("030791", "030721"): "n:n", ("030791", "030791"): "1:n",
                     ("999910", "999920"): "n:1"}


# The edition of each Schedule.

def test_the_cts_page_says_which_hs_edition_its_schedule_is_in():
    assert cts.edition(HEAD.read_text(encoding="utf-8")) == ("HS2007", "Harmonized System version HS 2007")
    with pytest.raises(Exception, match="HS version"):
        cts.edition("<dl><dt>Schedule number</dt><dd>LXXVII</dd></dl>")


def test_the_stored_editions_of_the_twelve_schedules(tmp_path):
    stored = {r["schedule"]: r for r in read(DATA / "wto" / bound_refresh.EDITIONS)}
    assert {s: r["hs_edition"] for s, r in stored.items()} == {
        "EUN": "HS2002", "JPN": "HS2002", "CHN": "HS2002", "IND": "HS2007", "MEX": "HS2007", "BRA": "HS2007",
        "CAN": "HS2012", "KOR": "HS2012", "CHE": "HS2007", "AUS": "HS2012", "VNM": "HS2017", "TWN": "HS2017"}
    assert all(r["quote"] == "Harmonized System version HS %s" % r["hs_edition"][2:] for r in stored.values())
    # The refresh step writes the same file from the pages it fetches (here, the stored head for each): the read
    # stages the edition beside the lines, and the merge writes it.
    head = HEAD.read_text(encoding="utf-8")

    def fetch(member, code, pause):
        found, quote = cts.edition(head)
        return {"schedule": code, "hs_edition": found, "quote": quote, "url": cts.PAGE % (member, cts.PARTS[1])}

    def lines(member, code, part, **kwargs):
        return [{"schedule": code, "part": part, "line": "27101100", "hs6": "271011", "description": "x",
                 "bound_text": "35%", "kind": "ad valorem", "bound_rate": 35.0}]
    (tmp_path / "wto").mkdir()
    only = {"mexico": ("MEX", ("MEX",))}
    done = bound_refresh.read_schedule("mexico", tmp_path / "staged", schedules=only, log=lambda *_: None,
                                       fetch=lines, fetch_edition=fetch)
    assert done == {"schedule": "MEX", "lines": 2, "kinds": {"ad valorem": 2, "non ad valorem": 0, "unbound": 0},
                    "hs_edition": "HS2007"}
    assert bound_refresh.merge(tmp_path, tmp_path / "staged", schedules=only, log=lambda *_: None) == {
        "read": ["MEX"], "kept": [], "missing": [], "lines": 2}
    assert read(tmp_path / "wto" / bound_refresh.EDITIONS) == [
        {"schedule": "MEX", "hs_edition": "HS2007", "quote": "Harmonized System version HS 2007",
         "url": "https://ttd.wto.org/en/data/cts/mexico/part1-section2"}]


def test_every_printed_code_is_a_code_of_its_schedules_edition(codes):
    """The Schedules print their edition's codes (Canada adds its national chapters 98 and 99), so the edition read
    from the CTS page is the one their lines follow."""
    editions = {r["schedule"]: r["hs_edition"] for r in read(DATA / "wto" / bound_refresh.EDITIONS)}
    printed = {}
    for r in read(DATA / "wto" / "bound_lines.csv"):
        printed.setdefault(r["schedule"], set()).add(r["hs6"])
    for schedule, found in printed.items():
        outside = {c for c in found - codes[editions[schedule]] if c[:2] not in ("98", "99")}
        assert not outside, (schedule, sorted(outside)[:5])


# The walk in SQLite (the app).

def test_every_walk_ends_on_a_live_hs2022_code(conversion, codes):
    db = conversion.connection()
    ends = {row[0] for row in db.execute("SELECT DISTINCT hs2022 FROM hs_chain")}
    assert ends <= codes["HS2022"]
    walked = {(e, c) for e, c in db.execute("SELECT DISTINCT edition, hs6 FROM hs_chain")}
    dead = {(e, c) for e in ("HS2002", "HS2007", "HS2012", "HS2017") for c in codes[e]} - walked
    # The codes the tables leave without a successor: HS2017's 3002.19, deleted as empty; 8541.50, which every edition
    # from 2002 to 2017 has and whose goods the 2017-2022 table sends to 8541.51 and 8541.59 by a row of words; 4823.12
    # and 4823.19, which UN Comtrade lists in HS2002 and the 2002-2007 table does not name; and 2916.36, which it lists
    # in HS2007 alone. The dbt test hs_chains_end_on_live_codes allows the same five.
    assert dead == {("HS2017", "300219"), ("HS2002", "854150"), ("HS2007", "854150"), ("HS2012", "854150"),
                    ("HS2017", "854150"), ("HS2002", "482312"), ("HS2002", "482319"), ("HS2007", "291636")}


def test_the_three_codes_walk_as_worked_by_hand(conversion):
    assert conversion.chain("HS2007", "271011") == [("271012", "271011 > 271012 > 271012 > 271012"),
                                                    ("271020", "271011 > 271020 > 271020 > 271020")]
    assert conversion.chain("HS2007", "401169") == [("401190", "401169 > 401169 > 401190 > 401190")]
    assert conversion.chain("HS2007", "401199") == [("401190", "401199 > 401199 > 401190 > 401190")]
    assert conversion.chain("HS2007", "880330") == [("880730", "880330 > 880330 > 880330 > 880730")]


def test_the_app_puts_mexicos_three_codes_on_its_lines_as_worked_by_hand(conversion):
    found = {r["hs6"]: r for r in conversion.converted("MEX", limit=1000)}
    assert found["271012"] == {"hs6": "271012", "value_usd": 15762492205.0, "old_codes": "271011", "how": "split",
                               "kind": "ad valorem", "bound_low": 35.0, "bound_high": 35.0, "flag": ""}
    assert found["401190"] == {"hs6": "401190", "value_usd": 145207491.0, "old_codes": "401169 401199",
                               "how": "merged", "kind": "ad valorem", "bound_low": 20.0, "bound_high": 35.0,
                               "flag": "merged, bounds differ"}
    assert found["880730"] == {"hs6": "880730", "value_usd": 46340130.0, "old_codes": "880330", "how": "renumbered",
                               "kind": "ad valorem", "bound_low": 35.0, "bound_high": 35.0, "flag": ""}
    db = conversion.connection()
    (merged,) = db.execute("SELECT line, kind, bound_rate, bound_low, differ, line_usd FROM bound_trade_line "
                           "WHERE place = 'MEX' AND hs6 = '401190'").fetchall()
    assert merged == (None, "ad valorem", 35.0, 20.0, 1, 145207491.0)


# The three engines agree.

def test_sqlite_and_spark_agree_within_a_hundredth_on_every_places_weighted_bound(conversion):
    """The app's walk in SQLite and the PySpark job's file (data/wto/bound_groups.csv) on every place and group: the
    trade-weighted bound with and without the correlation within 0.01 points, the dollars within a cent."""
    app = conversion.by_group()
    spark = {(r["place"], r["product_group"]): r for r in read(DATA / "wto" / "bound_groups.csv")}
    places = {p for p, _ in spark}
    assert len(places) == 38 and all((p, "All Products") in app for p in places)
    assert {"CHE", "AUS", "VNM", "TWN"} <= places
    compared = 0
    for key, mine in app.items():
        theirs = spark[key]
        for field in ("bound_weighted", "bound_weighted_direct"):
            want = float(theirs[field]) if theirs[field] else None
            assert (mine[field] is None and want is None) or mine[field] == pytest.approx(want, abs=CLOSE), \
                (key, field)
        for field in ("exports_usd", "direct_usd", "correlated_usd", "unmatched_usd"):
            assert mine[field] == pytest.approx(float(theirs[field]), abs=CLOSE), (key, field)
        compared += 1
    assert compared == 645


def test_the_mart_keeps_the_dollars_of_the_spark_job_on_every_row():
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    newest = {(r["place"], r["product_group"]): r for r in history if r["as_of"] == max(h["as_of"] for h in history)}
    spark = {(r["place"], r["product_group"]): r for r in read(DATA / "wto" / "bound_groups.csv")}
    assert set(newest) == set(spark)
    for key, row in newest.items():
        for field in ("direct_usd", "correlated_usd", "unmatched_usd", "merged_usd"):
            assert float(row[field]) == pytest.approx(float(spark[key][field]), abs=CLOSE), (key, field)
        assert float(row["direct_share"] or 0) + float(row["correlated_share"] or 0) + \
            float(row["unmatched_share"] or 0) == pytest.approx(100.0 if float(row["exports_usd"]) else 0.0, abs=1e-3)


# What the correlation changed.

def test_the_unmatched_share_falls_for_each_of_the_eight_schedules():
    """The history keeps the mart before the correlation (2026-12-16, every matched dollar direct) and after it.
    Pooled over the places each Schedule binds, the share of US goods on no line falls from 5% to 34% to under
    0.12%, and it falls for every one of the 34 places of the eight Schedules read then (the four read since were
    read with the correlation from the start)."""
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    before = {r["place"]: r for r in history if r["as_of"] == "2026-12-16" and r["product_group"] == "All Products"}
    after = {r["place"]: r for r in history if r["as_of"] == max(h["as_of"] for h in history)
             and r["product_group"] == "All Products" and r["place"] in before}
    assert set(before) == set(after) and len(after) == 34
    pooled = {}
    for place, row in after.items():
        old = before[place]
        assert float(row["unmatched_share"]) < float(old["unmatched_share"]), place
        assert float(old["correlated_share"]) == 0 and float(old["direct_share"]) == pytest.approx(
            float(row["direct_share"]), abs=1e-3)
        totals = pooled.setdefault(row["schedule"], [0.0, 0.0, 0.0])
        totals[0] += float(row["exports_usd"])
        totals[1] += float(old["unmatched_usd"])
        totals[2] += float(row["unmatched_usd"])
    shares = {s: (round(100 * b / e, 2), round(100 * a / e, 2)) for s, (e, b, a) in pooled.items()}
    assert shares == {"EUN": (21.93, 0.06), "JPN": (20.90, 0.11), "CHN": (34.13, 0.07), "IND": (5.26, 0.03),
                      "CAN": (7.93, 0.01), "MEX": (11.28, 0.07), "KOR": (6.10, 0.07), "BRA": (14.85, 0.02)}


@pytest.mark.parametrize("place, unmatched, correlated, weighted, direct_only, overhang", [
    ("MEX", (11.28, 0.07), 11.21, 35.25, 35.10, 29.74),
    ("IND", (5.26, 0.03), 5.23, 37.38, 37.18, 31.28),
    ("KOR", (6.10, 0.07), 6.03, 28.29, 30.03, 14.69)])
def test_the_figures_the_changelog_states_for_mexico_india_and_korea(place, unmatched, correlated, weighted,
                                                                      direct_only, overhang):
    history = read(DATA / "history" / "bound_rates_by_group.csv")
    rows = {r["as_of"]: r for r in history if (r["place"], r["product_group"]) == (place, "All Products")}
    old, new = rows["2026-12-16"], rows[max(rows)]
    assert (round(float(old["unmatched_share"]), 2), round(float(new["unmatched_share"]), 2)) == unmatched
    assert round(float(new["correlated_share"]), 2) == correlated
    assert (round(float(new["bound_weighted"]), 2), round(float(new["bound_weighted_direct"]), 2)) == \
        (weighted, direct_only)
    assert round(float(old["bound_weighted"]), 2) == direct_only
    assert round(float(new["overhang_weighted"]), 2) == overhang
    changelog = next(bullet for bullet in (ROOT / "CHANGELOG.md").read_text().split("\n- ")
                     if bullet.startswith("Bound rates by line now match"))
    stated = changelog[changelog.index({"MEX": "Mexico:", "IND": "India:", "KOR": "Korea:"}[place]):]
    stated = " ".join(stated.split())
    assert "unmatched %.2f%% to %.2f%%" % unmatched in stated and "%.2f points" % overhang in stated


def test_the_country_page_names_the_edition_and_the_three_shares(browser):
    html = browser.text("/country/MEX")
    assert "Codes the Schedule prints in an older HS edition" in html
    assert "printed in HS2007" in html and "Harmonized System version HS 2007" in html
    assert "<strong>88.72%</strong> is under codes the Schedule prints" in html
    assert "<strong>11.21%</strong> under codes it does not print" in html
    assert "<strong>0.07%</strong> is still unmatched" in html
    assert "would be 35.10% instead of 35.25%" in html
    assert "<td>2710.12</td>" in html and "<td>2710.11</td><td>split</td>" in html
    assert "merged, bounds differ" in html
    # A place whose Schedule has not been read has no such section.
    assert "Codes the Schedule prints in an older HS edition" not in browser.text("/country/GBR")

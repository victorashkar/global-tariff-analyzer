"""The USMCA claims of Canada and Mexico by 10-digit number: the files of data/census/usmca_monthly_hts10/, the
incremental dbt model usmca_claims_monthly_hts10, and the claimed share the marts read off the passenger-vehicle
list where a 6-digit code is split between that list and the goods off it.

A refresh made by hand. The passenger-vehicle list (heading 9903.94.01, US note 33(b), in force) names 8704.21.01,
one of the two subheadings of 8704.21 in this schedule (8704.21.01 and 8704.21.90), so code 870421 is half on the
list on the even split of int_list_units. The steel list of 9903.82.02 and note 52(b) are those of
test_usmca_claimed_share (730630 half on each). Census imports from Canada (program, rate provision, dollars):

                                         April 2025   May 2025
    8704.21.01.00  on the car list    S 69 dutiable      900                claimed, but the car pays its own duty
                                      S 18 program       100        200     claimed and free
    8704.21.90.00  off the list       S 18 program       300                claimed and free
                                      0 61 dutiable      200        100     no claim
    7306.30        (by code only)     S 19 program       250        350
                                      0 69 dutiable      400

The 6-digit file of each month holds the same dollars by code (870421: S 69 900, S 18 400, 0 61 200 in April; S 18
200, 0 61 100 in May).

By hand, Canada's Transportation, both months:

    on the car list     imports 1,200   claimed free   300 (25%)    claimed but dutiable 900
    off the car list    imports   600   claimed free   300 (50%)
    whole group         imports 1,800   claimed free   600 (33.3%)

The country-wide duty reaches only the trade off the car list (its goods pay heading 9903.94.01 instead), so the
share that meets the USMCA condition is 50%. By code, the old reading took the code's 33.3% for the trade off the
list as well: off the list it counted half the code, 900 of imports and 300 claimed. Line by line the marts give
scope 'note52' and scope '9903.94.01' 600 of imports and 300 claimed, 0.5; scope 'all' keeps 1,800 and 600.
Metals, which has no 10-digit file, is read by code as before (730630 half on note 52's list: 500 and 300).

Run month by month, April alone and then May added (twice), both monthly models and the mart are those of one build
of both months to the dollar; a 10-digit file that does not add up to its month's 6-digit file stops the build.
"""
import csv
import json
from collections import defaultdict

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import census

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)
import test_usmca_claimed_share as base                         # noqa: E402

HEADINGS = base.HEADINGS + [
    {"htsno": "9903.94.01", "description": "Passenger vehicles and light trucks, as specified in U.S. note 33",
     "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
     "countries": [], "url": "https://hts.usitc.gov/search?query=9903.94.01"}]
PROGRAMS = base.PROGRAMS + [
    {"id": "s232-autos", "name": "Passenger vehicles", "ranges": [["9903.94.01", "9903.94.99"]],
     "status": "in force", "evidence": [{"document": "2026-00001", "quote": "shall apply"}]}]
LINES = base.LINES + ["8704.21.01", "8704.21.90"]

APRIL_LINES = [("CAN", "8704210100", "S", "69", "dutiable", 900), ("CAN", "8704210100", "S", "18", "program", 100),
               ("CAN", "8704219000", "S", "18", "program", 300), ("CAN", "8704219000", "0", "61", "dutiable", 200)]
MAY_LINES = [("CAN", "8704210100", "S", "18", "program", 200), ("CAN", "8704219000", "0", "61", "dutiable", 100)]
METALS = {(2025, 4): [("CAN", "730630", "S", "19", "program", 250), ("CAN", "730630", "0", "69", "dutiable", 400)],
          (2025, 5): [("CAN", "730630", "S", "19", "program", 350)]}
LINE_MONTHS = {(2025, 4): APRIL_LINES, (2025, 5): MAY_LINES}


def by_code(lines):
    """The 6-digit rows of a month's lines: added up by partner, code, program and rate provision."""
    sums = defaultdict(int)
    for partner, hts10, program, provision, kind, value in lines:
        sums[partner, hts10[:6], program, provision, kind] += value
    return [key + (value,) for key, value in sorted(sums.items())]


def write_lines(folder, year, month, rows):
    path = folder / "census" / census.HTS10_MONTHLY_FOLDER / census.monthly_name(year, month)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(",".join(census.HTS10_MONTHLY_FIELDNAMES) + "\n" + "".join(
        "%d,%d,%s,%s,%s,%s,%s,%d,%d,0\n" % ((year, month) + row + ((row[5] if row[4] == "dutiable" else 0),))
        for row in rows))


def write_month(folder, year, month, lines=None):
    """Both files of a month: the 6-digit file (Metals and the lines added up by code) and the 10-digit one."""
    lines = LINE_MONTHS[year, month] if lines is None else lines
    base.write_month(folder, year, month, METALS[year, month] + by_code(LINE_MONTHS[year, month]))
    write_lines(folder, year, month, lines)


def write_refresh(folder, months=tuple(LINE_MONTHS)):
    base.write_refresh(folder, months={})
    for path in (folder / "census" / census.HTS10_MONTHLY_FOLDER).glob("*.csv"):
        path.unlink()
    for year, month in months:
        write_month(folder, year, month)
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": HEADINGS}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [], "general": "Free",
                    "special": "", "other": ""}) + "\n" for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n"
        "33b,9903.94.01,33,(b),Passenger vehicles and light trucks,(b) apply to,,,,,\n")
    (folder / "hts" / "list_codes.csv").write_text(
        "list_key,heading,title,entry,hts_prefix\n16c,9903.82.02,(iv) Derivative steel articles,7306.30.10,73063010\n"
        "33b,9903.94.01,(b),8704.21.01,87042101\n")
    return folder


def read_lines(database):
    import duckdb
    with duckdb.connect(str(database)) as connection:
        return connection.execute(
            "select * from main.usmca_claims_monthly_hts10 order by year, month, partner, hts10").fetchall()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("usmca_hts10")
    warehouse.record(write_refresh(root / "data"), root / "history", database=root / "full.duckdb")
    return base.read_mart(root / "history"), read_lines(root / "full.duckdb"), base.read_monthly(root / "full.duckdb")


def figures(row):
    return tuple(float(row[f]) for f in ("imports_usd", "claimed_usd", "claimed_dutiable_usd", "dutiable_usd"))


def test_the_whole_group_keeps_every_dollar_of_the_code(built):
    mart = built[0]
    assert figures(mart["CAN", "all", "Transportation"]) == (1800, 600, 900, 1200)
    assert float(mart["CAN", "all", "Transportation"]["claimed_share"]) == round(600 / 1800, 9)


def test_off_the_car_list_the_claimed_share_is_that_of_the_lines_off_it(built):
    mart = built[0]
    for scope in ("note52", "9903.94.01", "9903.82.02"):
        row = mart["CAN", scope, "Transportation"]
        assert figures(row) == (600, 300, 0, 300), scope
        assert float(row["claimed_share"]) == 0.5


def test_a_code_without_a_10_digit_file_is_read_by_code_as_before(built):
    mart = built[0]
    assert figures(mart["CAN", "all", "Metals"]) == (1000, 600, 0, 400)
    assert figures(mart["CAN", "note52", "Metals"]) == (500, 300, 0, 200)
    assert figures(mart["CAN", "9903.82.02", "Metals"]) == (500, 300, 0, 200)


def test_the_monthly_model_holds_one_row_per_month_partner_and_line(built):
    lines = built[1]
    assert len(lines) == len({row[:4] for row in lines}) == 4
    # (year, month, partner, hts10, hs6, imports, claimed, claimed dutiable, free under 18 or 19, dutiable)
    assert (2025, 4, "CAN", "8704210100", "870421", 1000, 100, 900, 100, 900) in lines
    assert (2025, 5, "CAN", "8704219000", "870421", 100, 0, 0, 0, 100) in lines


def test_month_by_month_twice_gives_the_models_and_the_mart_of_one_build_to_the_dollar(built, tmp_path):
    full_mart, full_lines, full_codes = built
    data, history, database = tmp_path / "data", tmp_path / "history", tmp_path / "kept.duckdb"
    write_refresh(data, months=[(2025, 4)])
    warehouse.record(data, history, database=database, keep_database=True)
    april = base.read_mart(history)
    assert figures(april["CAN", "note52", "Transportation"]) == (500, 300, 0, 200)
    write_month(data, 2025, 5)
    for _ in range(2):
        warehouse.record(data, history, database=database, keep_database=True)
        assert read_lines(database) == full_lines
        assert base.read_monthly(database) == full_codes
        assert base.read_mart(history) == full_mart


def test_a_10_digit_file_that_does_not_add_up_to_its_6_digit_file_stops_the_build(tmp_path):
    data = write_refresh(tmp_path / "data")
    write_lines(data, 2025, 5, MAY_LINES[:1])
    with pytest.raises(warehouse.WarehouseError, match="usmca_claims_hts10_add_up_to_hs6"):
        warehouse.record(data, tmp_path / "history")


# -- The stored files --------------------------------------------------------------------------------------------

FOLDER = DATA / "census" / census.HTS10_MONTHLY_FOLDER


def read(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def test_there_is_a_10_digit_file_for_every_month_of_6_digit_codes():
    six = sorted(p.name for p in (DATA / "census" / census.MONTHLY_FOLDER).glob("*.csv"))
    assert sorted(p.name for p in FOLDER.glob("*.csv")) == six and six[0] == "2025-04.csv" and len(six) == 19
    entry = json.loads((DATA / "manifest.json").read_text())["census_monthly_hts10"]
    assert entry["months"] == "2025-04 to 2026-10" and entry["chapters"] == ["44", "87", "94"]
    assert entry["files"] == ["data/census/%s/%s" % (census.HTS10_MONTHLY_FOLDER, name) for name in six]


@pytest.mark.parametrize("name", ["2025-04.csv", "2026-10.csv"])
def test_a_stored_months_lines_add_up_to_its_6_digit_file_to_the_dollar(name):
    """The same check as the dbt test usmca_claims_hts10_add_up_to_hs6, in plain Python, on two stored months."""
    lines, codes = defaultdict(int), defaultdict(int)
    for r in read(FOLDER / name):
        assert r["hts10"][:2] in census.LIST_CHAPTERS and len(r["hts10"]) == 10
        lines[r["partner"], r["hts10"][:6], r["program"], r["rate_provision"]] += int(r["value_usd"])
    for r in read(DATA / "census" / census.MONTHLY_FOLDER / name):
        if r["hs6"][:2] in census.LIST_CHAPTERS:
            codes[r["partner"], r["hs6"], r["program"], r["rate_provision"]] += int(r["value_usd"])
    assert dict(lines) == dict(codes)


def car_list():
    return [r["hts_prefix"] for r in read(DATA / "hts" / "list_codes.csv") if r["heading"] == "9903.94.01"]


def test_canadas_passenger_cars_worked_by_hand_from_october_2026():
    """Canada, October 2026, chapter 87, from data/census/usmca_monthly_hts10/2026-10.csv. A line is on the car list
    when an entry of heading 9903.94.01 (17 subheadings of 8703 and 8704) is a prefix of its number; a dollar is
    claimed free when its program is S or S+ and its rate provision is not dutiable.

        on the car list    imports $2,403,424,997   claimed free   $143,164,821  (5.96%)
                                                    claimed but dutiable $2,237,823,102 (93.11%)
        off the list       imports $1,429,710,947   claimed free   $994,677,758  (69.57%)
        chapter 87         imports $3,833,135,944   claimed free $1,137,842,579  (29.68%)

    Cars are nearly all claimed, but the claim does not lift their own section 232 duty, so they enter dutiable.
    A share read by code over chapter 87 would set 29.68% against the trade off the car list, where 69.57% is
    claimed free."""
    entries = car_list()
    assert len(entries) == 17
    sums = {True: [0, 0, 0], False: [0, 0, 0]}
    for r in read(FOLDER / "2026-10.csv"):
        if r["partner"] != "CAN" or r["hts10"][:2] != "87":
            continue
        on = any(r["hts10"].startswith(e) for e in entries)
        value = int(r["value_usd"])
        sums[on][0] += value
        if r["program"] in census.USMCA:
            sums[on][1 if r["kind"] != "dutiable" else 2] += value
    assert sums[True] == [2403424997, 143164821, 2237823102]
    assert sums[False][:2] == [1429710947, 994677758]
    assert round(sums[True][1] / sums[True][0] * 100, 2) == 5.96
    assert round(sums[False][1] / sums[False][0] * 100, 2) == 69.57
    assert round((sums[True][1] + sums[False][1]) / (sums[True][0] + sums[False][0]) * 100, 2) == 29.68


def test_how_it_works_gives_the_october_2026_figures():
    from tariffatlas.paths import ROOT
    doc = (ROOT / "docs" / "HOW_IT_WORKS.md").read_text(encoding="utf-8")
    section = doc.split("### Why the split matters: a car claimed but dutiable")[1].split("\n### ")[0]
    assert ("| Passenger cars and light trucks (on the car list) | $2,403,424,997 | $143,164,821 (5.96%) | "
            "$2,237,823,102 (93.11%) |") in section
    assert "| Everything else in chapter 87 (parts, trucks, trailers ...) | $1,429,710,947 | $994,677,758 (69.57%) | |" in section
    assert "| The chapter as one | $3,833,135,944 | $1,137,842,579 (29.68%) | |" in section
    assert "**71.09%** ($17,802,067,575 of $25,042,157,076)" in section and "**$6.56 billion**" in section

"""The dbt mart scenario_list_coverage on a refresh made by hand: one heading, two partners, three codes.

Heading 9903.82.02 (+50%, no country named, so it reaches every partner) has a list of three codes, one of
each length the notes print:

    7208          a 4-digit heading: every subheading under it is on the list
    7306.30.10    an 8-digit subheading: one of the two subheadings of 7306.30
    7326.90.8688  a 10-digit statistical line: one of the four lines of 7326.90.86

The schedule has these lines:

    7208.10.15, 7208.10.30                    both under 7208                          share 1 each
    7306.30.10, 7306.30.50                    the first named                          code 730630: (1 + 0) / 2 = 1/2
    7326.90.10                                not named                                share 0
    7326.90.86 with .10, .30, .88, .90        one line of four named                   share 1/4
                                              code 732690: (0 + 1/4) / 2 = 1/8
    8708.99.68                                not named (Transportation)               share 0
    nothing under 7208.99                     no subheading: named by its 4-digit prefix 7208, share 1

US imports by code, the latest year of each partner (Canada's 2022 row must be left out):

    Canada 2023   720810 $1,000   730630 $2,000   732690 $800    870899 $5,000      (2022: 720810 $9,999)
    Mexico 2023   720810 $300     732690 $1,600   720899 $100

By hand:

    Canada, Metals          imports 1,000 + 2,000 + 800 = 3,800
                            on the list 1,000 * 1 + 2,000 * 1/2 + 800 * 1/8 = 1,000 + 1,000 + 100 = 2,100
                            share 2,100 / 3,800 = 0.552631579, three codes named
    Canada, Transportation  imports 5,000, on the list 0, share 0
    Mexico, Metals          imports 300 + 1,600 + 100 = 2,000
                            on the list 300 * 1 + 1,600 * 1/8 + 100 * 1 = 300 + 200 + 100 = 600
                            share 600 / 2,000 = 0.3, three codes named
"""
import csv
import json

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

DAY = "2026-03-02"
PROGRAMS = [{"id": "s232-metals", "name": "Aluminum, steel, copper and derivatives",
             "ranges": [["9903.82.01", "9903.82.26"]], "status": "in force",
             "evidence": [{"document": "2026-00001", "quote": "shall apply"}]}]
HEADING = {"htsno": "9903.82.02", "description": "Articles of steel as provided for in U.S. note 16",
           "general": "The duty provided in the applicable subheading + 50%", "kind": "additive", "points": 50.0,
           "countries": [], "url": "https://hts.usitc.gov/search?query=9903.82.02"}
LINES = ["7208.10.15", "7208.10.30", "7306.30.10", "7306.30.50", "7326.90.10", "7326.90.86",
         "7326.90.86.10", "7326.90.86.30", "7326.90.86.88", "7326.90.86.90", "8708.99.68"]
TRADE = [("CAN", 2022, "720810", 9999), ("CAN", 2023, "720810", 1000), ("CAN", 2023, "730630", 2000),
         ("CAN", 2023, "732690", 800), ("CAN", 2023, "870899", 5000),
         ("MEX", 2023, "720810", 300), ("MEX", 2023, "732690", 1600), ("MEX", 2023, "720899", 100)]
CODES = [("(iii) Articles of steel", "7208"), ("(iv) Derivative steel articles", "7306.30.10"),
         ("(iv) Derivative steel articles", "7326.90.8688")]


def write_refresh(folder):
    (folder / "hts").mkdir(parents=True)
    (folder / "wits").mkdir()
    (folder / "comtrade").mkdir()
    names = ("hts", "fedreg", "chapters", "wits", "wits_bound", "lists", "comtrade")
    (folder / "manifest.json").write_text(json.dumps({n: {"files": [], "retrieved": DAY} for n in names}))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": [HEADING]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.\n")
    (folder / "hts" / "list_codes.csv").write_text("list_key,heading,title,entry,hts_prefix\n" + "".join(
        "16c,9903.82.02,%s,%s,%s\n" % (title, entry, entry.replace(".", "")) for title, entry in CODES))
    (folder / "comtrade" / "us_imports_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % row for row in TRADE))
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted,"
        "mfn_duty_free_share,ahs_duty_free_share\n")
    (folder / "wits" / "bound.csv").write_text("reporter,product_group,year,bound_simple,bound_lines_share,mfn_simple\n")
    return folder


@pytest.fixture(scope="module")
def mart(tmp_path_factory):
    root = tmp_path_factory.mktemp("lists")
    warehouse.record(write_refresh(root / "data"), root / "history")
    with (root / "history" / "scenario_list_coverage.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    return {(r["partner"], r["product_group"]): r for r in rows}, root


def test_the_mart_matches_the_shares_worked_out_by_hand(mart):
    rows, _ = mart
    assert sorted(rows) == [("CAN", "Metals"), ("CAN", "Transportation"), ("MEX", "Metals")]
    got = {key: (float(r["imports_usd"]), float(r["covered_usd"]), float(r["covered_share"]), int(r["codes_named"]))
           for key, r in rows.items()}
    assert got == {("CAN", "Metals"): (3800.0, 2100.0, 0.552631579, 3),
                   ("CAN", "Transportation"): (5000.0, 0.0, 0.0, 0),
                   ("MEX", "Metals"): (2000.0, 600.0, 0.3, 3)}
    assert 2100 / 3800 == pytest.approx(0.552631579, abs=5e-10)


def test_each_row_carries_its_date_heading_rate_and_status(mart):
    rows, _ = mart
    row = rows["CAN", "Metals"]
    assert (row["as_of"], row["heading"], row["note"], row["subdivision"], row["points"], row["rate_kind"],
            row["status"], row["year"]) == (DAY, "9903.82.02", "16", "(c)(i)-(v)", "50.0", "additive",
                                             "in force", "2023")


def test_a_second_build_on_the_same_date_replaces_its_rows(mart):
    _, root = mart
    before = (root / "history" / "scenario_list_coverage.csv").read_text()
    warehouse.record(root / "data", root / "history")
    assert (root / "history" / "scenario_list_coverage.csv").read_text() == before


def test_a_code_printed_on_two_sub_lists_of_one_heading_counts_once(tmp_path):
    folder = write_refresh(tmp_path / "data")
    with (folder / "hts" / "list_codes.csv").open("a") as handle:
        handle.write("16c,9903.82.02,(i) Articles of aluminum,7208,7208\n")
    # stg_list_codes keeps one row per heading and code, so the duplicate does not double the trade.
    warehouse.record(folder, tmp_path / "history")
    with (tmp_path / "history" / "scenario_list_coverage.csv").open() as handle:
        rows = {(r["partner"], r["product_group"]): r["covered_usd"] for r in csv.DictReader(handle)}
    assert rows["CAN", "Metals"] == "2100.0"


def test_the_seed_of_wits_groups_is_the_table_the_app_uses(store):
    from tariffatlas.paths import ROOT
    with (ROOT / "warehouse" / "seeds" / "wits_groups.csv").open() as handle:
        seed = [(r["first_chapter"], r["last_chapter"], r["product_group"]) for r in csv.DictReader(handle)]
    assert seed == [tuple(r) for r in store.book.wits_groups()]


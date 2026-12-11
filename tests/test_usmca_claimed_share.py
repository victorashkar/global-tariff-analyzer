"""The dbt mart usmca_claimed_share on a refresh made by hand, and the mart kept in data/history/.

One product list, heading 9903.82.02 (no country named, so it reaches both partners), names 7306.30.10, one of
the two subheadings of 7306.30 (7306.30.10 and 7306.30.50): code 730630 is half on the list, on the split of
int_list_units. Census imports, April to December (program, rate provision, kind, dollars):

    CAN 730630   S 19 program   600     claimed, free under chapter 99
                 0 69 dutiable  400
    CAN 870460   S 18 program   300     claimed
                 S 69 dutiable  500     claimed but dutiable: not counted as claimed
                 0 19 program   200     free under chapter 99 with no claim
    CAN 980100   0 10 free     1000     chapter 98 (US goods returned): left out of every group
    MEX 010121   S 10 free       50     claimed on a good free at the general rate
                 0 61 dutiable   50

By hand, whole groups (scope 'all'):

    CAN Metals          imports 1,000   claimed 600   share 0.6   free under 18 or 19: 600   dutiable 400
    CAN Transportation  imports 1,000   claimed 300   share 0.3   free under 18 or 19: 500   dutiable 500,
                        of which claimed 500
    MEX Animal          imports   100   claimed  50   share 0.5   free under 18 or 19:   0   dutiable  50

Off the list of 9903.82.02 (scope '9903.82.02'), each dollar of 730630 counts for 1 - 1/2:

    CAN Metals          imports 500     claimed 300   share 0.6
    CAN Transportation  and MEX Animal: unchanged, no code of theirs is on the list.
"""
import csv
import json

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

DAY = "2026-03-02"
MONTHS = "2025-04 to 2025-12"
HEADING = {"htsno": "9903.82.02", "description": "Articles of steel as provided for in U.S. note 16",
           "general": "The duty provided in the applicable subheading + 50%", "kind": "additive", "points": 50.0,
           "countries": [], "url": "https://hts.usitc.gov/search?query=9903.82.02"}
PROGRAMS = [{"id": "s232-metals", "name": "Aluminum, steel, copper and derivatives",
             "ranges": [["9903.82.01", "9903.82.26"]], "status": "in force",
             "evidence": [{"document": "2026-00001", "quote": "shall apply"}]}]
LINES = ["7306.30.10", "7306.30.50", "8704.60.00", "0101.21.00"]
CENSUS = [("CAN", "730630", "S", "19", "program", 600), ("CAN", "730630", "0", "69", "dutiable", 400),
          ("CAN", "870460", "S", "18", "program", 300), ("CAN", "870460", "S", "69", "dutiable", 500),
          ("CAN", "870460", "0", "19", "program", 200), ("CAN", "980100", "0", "10", "free", 1000),
          ("MEX", "010121", "S", "10", "free", 50), ("MEX", "010121", "0", "61", "dutiable", 50)]


def write_refresh(folder, census_rows=CENSUS):
    for sub in ("hts", "wits", "comtrade", "census"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    names = ("hts", "fedreg", "chapters", "wits", "wits_bound", "lists", "comtrade")
    manifest = {n: {"files": [], "retrieved": DAY} for n in names}
    manifest["census"] = {"files": [], "retrieved": DAY, "months": MONTHS}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "countries.csv").write_text("iso3,numeric,name,wits_code,wits_year\n")
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": [HEADING]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [], "general": "Free",
                    "special": "", "other": ""}) + "\n" for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,\n")
    (folder / "hts" / "list_codes.csv").write_text(
        "list_key,heading,title,entry,hts_prefix\n16c,9903.82.02,(iv) Derivative steel articles,7306.30.10,73063010\n")
    (folder / "comtrade" / "us_imports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    (folder / "census" / "usmca_imports_hs6.csv").write_text(
        "partner,hs6,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n" + "".join(
            "%s,%s,%s,%s,%s,%d,%d,0\n" % (row + ((row[5] if row[4] == "dutiable" else 0),)) for row in census_rows))
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted,"
        "mfn_duty_free_share,ahs_duty_free_share\n")
    (folder / "wits" / "bound.csv").write_text("reporter,product_group,year,bound_simple,bound_lines_share,mfn_simple\n")
    return folder


@pytest.fixture(scope="module")
def mart(tmp_path_factory):
    root = tmp_path_factory.mktemp("usmca")
    warehouse.record(write_refresh(root / "data"), root / "history")
    with (root / "history" / "usmca_claimed_share.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    return {(r["partner"], r["scope"], r["product_group"]): r for r in rows}, root


def figures(row):
    return tuple(float(row[f]) for f in ("imports_usd", "claimed_usd", "claimed_share", "program_free_usd",
                                         "dutiable_usd", "claimed_dutiable_usd"))


def test_the_mart_matches_the_shares_worked_out_by_hand(mart):
    rows, _ = mart
    assert sorted(rows) == [("CAN", "9903.82.02", "Metals"), ("CAN", "9903.82.02", "Transportation"),
                            ("CAN", "all", "Metals"), ("CAN", "all", "Transportation"),
                            ("MEX", "9903.82.02", "Animal"), ("MEX", "all", "Animal")]
    assert figures(rows["CAN", "all", "Metals"]) == (1000, 600, 0.6, 600, 400, 0)
    assert figures(rows["CAN", "all", "Transportation"]) == (1000, 300, 0.3, 500, 500, 500)
    assert figures(rows["MEX", "all", "Animal"]) == (100, 50, 0.5, 0, 50, 0)


def test_off_a_list_each_code_counts_for_the_share_the_list_does_not_name(mart):
    rows, _ = mart
    assert figures(rows["CAN", "9903.82.02", "Metals"]) == (500, 300, 0.6, 300, 200, 0)
    assert figures(rows["CAN", "9903.82.02", "Transportation"]) == figures(rows["CAN", "all", "Transportation"])
    assert figures(rows["MEX", "9903.82.02", "Animal"]) == figures(rows["MEX", "all", "Animal"])
    assert rows["CAN", "9903.82.02", "Metals"]["what"] == "Articles of steel"


def test_chapter_98_is_in_no_group(mart):
    rows, _ = mart
    assert not any(group == "Miscellaneous" for _, _, group in rows)


def test_each_row_carries_its_date_period_and_code_counts(mart):
    rows, _ = mart
    row = rows["CAN", "all", "Transportation"]
    assert (row["as_of"], row["months"], row["codes_claimed"], row["codes"]) == (DAY, MONTHS, "1", "1")


def test_a_rate_provision_census_does_not_define_fails_the_build(tmp_path):
    folder = write_refresh(tmp_path / "data", CENSUS + [("CAN", "870460", "0", "55", "free", 10)])
    with pytest.raises(warehouse.WarehouseError, match="stg_census_imports"):
        warehouse.record(folder, tmp_path / "history")


def test_the_kept_mart_holds_every_share_between_0_and_1_and_no_claim_above_imports():
    from tariffatlas.paths import DATA
    with (DATA / "history" / "usmca_claimed_share.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert {r["partner"] for r in rows} == {"CAN", "MEX"}
    for r in rows:
        assert 0 <= float(r["claimed_share"]) <= 1
        assert float(r["claimed_usd"]) <= float(r["imports_usd"]) + 0.01
        assert float(r["claimed_usd"]) + float(r["dutiable_usd"]) <= float(r["imports_usd"]) + 0.03

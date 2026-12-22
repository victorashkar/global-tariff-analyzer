"""The dbt models usmca_claims_monthly (incremental by month) and usmca_claimed_share on a refresh made by hand,
and the mart kept in data/history/.

One product list, heading 9903.82.02 (no country named, so it reaches both partners), names 7306.30.10, one of
the two subheadings of 7306.30 (7306.30.10 and 7306.30.50): code 730630 is half on the list, on the split of
int_list_units. The unconditional list of US note 52(b), which lifts 9903.05.29 (Canada) and 9903.05.55 (Mexico),
names 7306.30.50 (the other half of 730630), 7207.12.00 (all of 720712) and 2711.21.00 (all of 271121); it also
names the 10-digit line 8704.60.00.10, which is left out here (this refresh holds no 10-digit file of every chapter,
so trade is known by 6-digit code; tests/test_note52_lines_all_chapters.py adds those files and takes it out), and subdivision (d)'s civil-aircraft entry for 8704.60.00 has a condition, so it is no part of the
unconditional lists either. Census imports in two months (program, rate provision, kind, dollars):

                                  April 2025   May 2025
    CAN 730630   S 19 program        250          350     claimed, free under chapter 99
                 0 69 dutiable       400
    CAN 720712   0 10 free           500                  free at the general rate, no claim
    CAN 870460   S 18 program        300                  claimed
                 S 69 dutiable       200          300     claimed but dutiable: not counted as claimed
                 0 19 program                     200     free under chapter 99 with no claim
    CAN 271121   S 18 program        100                  claimed
                 0 10 free                        300
    CAN 980100   0 10 free          1000                  chapter 98 (US goods returned): left out of every group
    MEX 010121   S 10 free            50                  claimed on a good free at the general rate
                 0 61 dutiable                     50

By hand, both months added up, whole groups (scope 'all'):

    CAN Fuels           imports   400   claimed 100   share 0.25  free under 18 or 19: 100   dutiable   0
    CAN Metals          imports 1,500   claimed 600   share 0.4   free under 18 or 19: 600   dutiable 400
    CAN Transportation  imports 1,000   claimed 300   share 0.3   free under 18 or 19: 500   dutiable 500,
                        of which claimed 500
    MEX Animal          imports   100   claimed  50   share 0.5   free under 18 or 19:   0   dutiable  50

Off note 52's unconditional lists (scope 'note52'): 730630 counts for 1 - 1/2, 720712 and 271121 for 0, the rest
whole:

    CAN Fuels           nothing left: no row
    CAN Metals          imports 500   claimed 300   share 0.6   free under 18 or 19: 300   dutiable 200
    CAN Transportation  and MEX Animal: as the whole group.

The share that meets the condition off the lists, 0.6, is not the whole group's 0.4: the $500 of 720712 owe no
country-wide duty whether claimed or not, and nobody claimed them.

Off the list of 9903.82.02 (scope '9903.82.02'), each dollar of 730630 counts for 1 - 1/2:

    CAN Metals          imports 1,000 (500 + 500)   claimed 300   share 0.3

Run month by month, April alone and then May added (twice), usmca_claims_monthly and the mart are those of one
build of both months to the dollar.
"""
import reconciliation_inputs  # noqa: E402
import csv
import json
import shutil

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

from tariffatlas.paths import DATA                              # noqa: E402

STORED_DOCUMENTS = DATA / "federal_register" / "documents.jsonl"

DAY = "2026-03-02"
HEADINGS = [
    {"htsno": "9903.82.02", "description": "Articles of steel as provided for in U.S. note 16",
     "general": "The duty provided in the applicable subheading + 50%", "kind": "additive", "points": 50.0,
     "countries": [], "url": "https://hts.usitc.gov/search?query=9903.82.02"},
    {"htsno": "9903.05.29", "description": "Articles the product of Canada, as provided for in U.S. note 52",
     "general": "The duty provided in the applicable subheading + 10%", "kind": "additive", "points": 10.0,
     "countries": ["CAN"], "url": "https://hts.usitc.gov/search?query=9903.05.29"},
    {"htsno": "9903.05.55", "description": "Articles the product of Mexico, as provided for in U.S. note 52",
     "general": "The duty provided in the applicable subheading + 10%", "kind": "additive", "points": 10.0,
     "countries": ["MEX"], "url": "https://hts.usitc.gov/search?query=9903.05.55"}]
PROGRAMS = [{"id": "s232-metals", "name": "Aluminum, steel, copper and derivatives",
             "ranges": [["9903.82.01", "9903.82.26"]], "status": "in force",
             "evidence": [{"document": "2026-00001", "quote": "shall apply"}]}]
LINES = ["7306.30.10", "7306.30.50", "7207.12.00", "8704.60.00", "8704.60.00.10", "2711.21.00", "0101.21.00"]
NOTE52 = [("(b)", "9903.05.86", "73063050", "7306.30.50", ""), ("(b)", "9903.05.86", "72071200", "7207.12.00", ""),
          ("(b)", "9903.05.86", "27112100", "2711.21.00", ""),
          ("(b)", "9903.05.86", "8704600010", "8704.60.0010", ""),
          ("(d)", "9903.05.88", "87046000", "8704.60.00", "civil aircraft (all aircraft other than military)")]
APRIL = [("CAN", "730630", "S", "19", "program", 250), ("CAN", "730630", "0", "69", "dutiable", 400),
         ("CAN", "720712", "0", "10", "free", 500),
         ("CAN", "870460", "S", "18", "program", 300), ("CAN", "870460", "S", "69", "dutiable", 200),
         ("CAN", "271121", "S", "18", "program", 100),
         ("CAN", "980100", "0", "10", "free", 1000), ("MEX", "010121", "S", "10", "free", 50)]
MAY = [("CAN", "730630", "S", "19", "program", 350),
       ("CAN", "870460", "S", "69", "dutiable", 300), ("CAN", "870460", "0", "19", "program", 200),
       ("CAN", "271121", "0", "10", "free", 300), ("MEX", "010121", "0", "61", "dutiable", 50)]
MONTHS = {(2025, 4): APRIL, (2025, 5): MAY}


def write_month(folder, year, month, rows):
    path = folder / "census" / "usmca_monthly" / ("%d-%02d.csv" % (year, month))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("year,month,partner,hs6,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n" + "".join(
        "%d,%d,%s,%s,%s,%s,%s,%d,%d,0\n" % ((year, month) + row + ((row[5] if row[4] == "dutiable" else 0),))
        for row in rows))


def write_refresh(folder, months=MONTHS):
    for sub in ("hts", "wits", "comtrade", "census"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    names = ("hts", "fedreg", "chapters", "wits", "wits_bound", "lists", "comtrade")
    manifest = {n: {"files": [], "retrieved": DAY} for n in names}
    manifest["census"] = {"files": [], "retrieved": DAY}
    manifest["census_hts10"] = {"files": [], "retrieved": DAY}
    manifest["wto_notifications"] = {"files": [], "retrieved": DAY}
    manifest["us_exports"] = {"files": [], "retrieved": DAY}
    manifest["eurostat_cn8"] = {"files": [], "retrieved": DAY}
    manifest["census_exports_sb8"] = {"files": [], "retrieved": DAY}
    manifest["bound_lines"] = {"files": [], "retrieved": DAY}
    manifest["hs_correlation"] = {"files": [], "retrieved": DAY}
    manifest["bound_unit_aves"] = {"files": [], "retrieved": DAY}
    (folder / "census").mkdir(parents=True, exist_ok=True)
    (folder / "census" / "imports_hts10_ch44_87_94.csv").write_text("partner,year,hts10,value_usd\n")
    (folder / "census" / "imports_hs6_ch44_87_94.csv").write_text("partner,year,hs6,value_usd\n")
    reconciliation_inputs.write_empty(folder)
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    # The seed stacking_rules quotes stored Federal Register documents; the build reads them from here.
    (folder / "federal_register").mkdir(exist_ok=True)
    shutil.copy(STORED_DOCUMENTS, folder / "federal_register" / "documents.jsonl")
    shutil.copy(STORED_DOCUMENTS.with_name("document_parts.jsonl"), folder / "federal_register" / "document_parts.jsonl")
    shutil.copytree(STORED_DOCUMENTS.parent.parent / "fta_origin", folder / "fta_origin")
    (folder / "countries.csv").write_text("iso3,numeric,name,wits_code,wits_year\n")
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": HEADINGS}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [], "general": "Free",
                    "special": "", "other": ""}) + "\n" for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n")
    (folder / "hts" / "list_codes.csv").write_text(
        "list_key,heading,title,entry,hts_prefix\n16c,9903.82.02,(iv) Derivative steel articles,7306.30.10,73063010\n")
    (folder / "hts" / "note52_lists.csv").write_text(
        "subdivision,heading,lifts,hts_prefix,entry,condition_text\n" + "".join(
            '%s,%s,9903.05.29 9903.05.55,%s,%s,"%s"\n' % row for row in NOTE52))
    (folder / "comtrade" / "us_imports_hs6.csv").write_text("partner,year,hs6,value_usd\n")
    for (year, month), rows in months.items():
        write_month(folder, year, month, rows)
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted,"
        "mfn_duty_free_share,ahs_duty_free_share\n")
    (folder / "wits" / "bound.csv").write_text("reporter,product_group,year,bound_simple,bound_lines_share,mfn_simple\n")
    return folder


def read_mart(history):
    with (history / "usmca_claimed_share.csv").open() as handle:
        return {(r["partner"], r["scope"], r["product_group"]): r for r in csv.DictReader(handle)}


def read_monthly(database):
    import duckdb
    with duckdb.connect(str(database)) as connection:
        return connection.execute("select * from main.usmca_claims_monthly order by year, month, partner, hs6").fetchall()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """One build of both months, in a database kept so that its monthly table can be read."""
    root = tmp_path_factory.mktemp("usmca")
    warehouse.record(write_refresh(root / "data"), root / "history", database=root / "full.duckdb")
    return read_mart(root / "history"), read_monthly(root / "full.duckdb")


@pytest.fixture(scope="module")
def mart(built):
    return built[0]


def figures(row):
    return tuple(float(row[f]) for f in ("imports_usd", "claimed_usd", "claimed_share", "program_free_usd",
                                         "dutiable_usd", "claimed_dutiable_usd"))


def test_the_mart_matches_the_shares_worked_out_by_hand(mart):
    assert sorted(k for k in mart if k[1] == "all") == [
        ("CAN", "all", "Fuels"), ("CAN", "all", "Metals"), ("CAN", "all", "Transportation"), ("MEX", "all", "Animal")]
    assert figures(mart["CAN", "all", "Fuels"]) == (400, 100, 0.25, 100, 0, 0)
    assert figures(mart["CAN", "all", "Metals"]) == (1500, 600, 0.4, 600, 400, 0)
    assert figures(mart["CAN", "all", "Transportation"]) == (1000, 300, 0.3, 500, 500, 500)
    assert figures(mart["MEX", "all", "Animal"]) == (100, 50, 0.5, 0, 50, 0)


def test_off_note_52s_unconditional_lists_the_claimed_share_is_that_of_the_trade_left(mart):
    assert ("CAN", "note52", "Fuels") not in mart
    assert figures(mart["CAN", "note52", "Metals"]) == (500, 300, 0.6, 300, 200, 0)
    assert figures(mart["CAN", "note52", "Transportation"]) == figures(mart["CAN", "all", "Transportation"])
    assert figures(mart["MEX", "note52", "Animal"]) == figures(mart["MEX", "all", "Animal"])
    assert (mart["CAN", "note52", "Metals"]["list_key"], mart["CAN", "note52", "Metals"]["what"]) == (
        "52", "Off the unconditional lists of US note 52")
    assert mart["CAN", "note52", "Metals"]["codes"] == "1"


def test_off_a_product_list_each_code_counts_for_the_share_the_list_does_not_name(mart):
    assert figures(mart["CAN", "9903.82.02", "Metals"]) == (1000, 300, 0.3, 300, 200, 0)
    assert figures(mart["CAN", "9903.82.02", "Transportation"]) == figures(mart["CAN", "all", "Transportation"])
    assert figures(mart["MEX", "9903.82.02", "Animal"]) == figures(mart["MEX", "all", "Animal"])
    assert mart["CAN", "9903.82.02", "Metals"]["what"] == "Articles of steel"


def test_chapter_98_is_in_no_group(mart):
    assert not any(group == "Miscellaneous" for _, _, group in mart)


def test_each_row_carries_its_date_the_months_used_and_its_code_counts(mart):
    row = mart["CAN", "all", "Transportation"]
    assert (row["as_of"], row["months"], row["codes_claimed"], row["codes"]) == (DAY, "2025-04 to 2025-05", "1", "1")


def test_the_monthly_model_holds_one_row_per_month_partner_and_code(built):
    _, monthly = built
    keys = [row[:4] for row in monthly]
    assert len(keys) == len(set(keys)) == 10
    # (year, month, partner, hs6, imports, claimed, claimed dutiable, free under 18 or 19, dutiable)
    assert (2025, 4, "CAN", "730630", 650, 250, 0, 250, 400) in monthly
    assert (2025, 5, "CAN", "870460", 500, 0, 300, 200, 300) in monthly


def test_month_by_month_twice_gives_the_mart_of_one_build_to_the_dollar(built, tmp_path):
    full_mart, full_monthly = built
    data, history, database = tmp_path / "data", tmp_path / "history", tmp_path / "kept.duckdb"
    write_refresh(data, {(2025, 4): APRIL})
    warehouse.record(data, history, database=database, keep_database=True)
    april = read_mart(history)
    assert april["CAN", "all", "Metals"]["months"] == "2025-04 to 2025-04"
    assert figures(april["CAN", "all", "Metals"]) == (1150, 250, round(250 / 1150, 9), 250, 400, 0)
    write_month(data, 2025, 5, MAY)
    for _ in range(2):
        warehouse.record(data, history, database=database, keep_database=True)
        assert read_monthly(database) == full_monthly
        assert read_mart(history) == full_mart


def test_a_month_already_held_is_not_read_again_unless_reloaded(tmp_path):
    """April's file is changed after April was taken in. The next run adds May and leaves April as it was (it
    rebuilds nothing already held), and the test that every stored dollar is in the model stops the build before
    the mart, rather than let it differ from the files without a word; census_reload_from='2025-04' takes April
    in again and the build passes."""
    data, history, database = tmp_path / "data", tmp_path / "history", tmp_path / "kept.duckdb"
    write_refresh(data, {(2025, 4): APRIL})
    warehouse.record(data, history, database=database, keep_database=True)
    write_month(data, 2025, 4, APRIL + [("MEX", "010121", "0", "61", "dutiable", 900)])
    write_month(data, 2025, 5, MAY)
    with pytest.raises(warehouse.WarehouseError, match="usmca_claims_monthly_keeps_every_dollar"):
        warehouse.record(data, history, database=database, keep_database=True)
    held = {row[:4]: row[4] for row in read_monthly(database)}
    assert held[2025, 4, "MEX", "010121"] == 50 and held[2025, 5, "MEX", "010121"] == 50
    warehouse.record(data, history, database=database, keep_database=True, census_reload_from="2025-04")
    assert float(read_mart(history)["MEX", "all", "Animal"]["imports_usd"]) == 1000


def test_a_rate_provision_census_does_not_define_fails_the_build(tmp_path):
    folder = write_refresh(tmp_path / "data", {(2025, 4): APRIL + [("CAN", "870460", "0", "55", "free", 10)]})
    with pytest.raises(warehouse.WarehouseError, match="stg_census_imports"):
        warehouse.record(folder, tmp_path / "history")


def kept_rows():
    from tariffatlas.paths import DATA
    with (DATA / "history" / "usmca_claimed_share.csv").open() as handle:
        return list(csv.DictReader(handle))


def test_the_kept_mart_holds_every_share_between_0_and_1_and_no_claim_above_imports():
    rows = kept_rows()
    assert {r["partner"] for r in rows} == {"CAN", "MEX"}
    for r in rows:
        assert 0 <= float(r["claimed_share"]) <= 1
        assert float(r["claimed_usd"]) <= float(r["imports_usd"]) + 0.01
        assert float(r["claimed_usd"]) + float(r["dutiable_usd"]) <= float(r["imports_usd"]) + 0.03


def test_the_kept_mart_has_the_trade_off_note_52_for_every_group_with_any():
    rows = kept_rows()
    newest = max(r["as_of"] for r in rows)
    for partner in ("CAN", "MEX"):
        whole = {r["product_group"]: r for r in rows if r["as_of"] == newest and r["partner"] == partner
                 and r["scope"] == "all"}
        off = {r["product_group"]: r for r in rows if r["as_of"] == newest and r["partner"] == partner
               and r["scope"] == "note52"}
        assert off and set(off) <= set(whole)
        for group, row in off.items():
            assert float(row["imports_usd"]) <= float(whole[group]["imports_usd"]) + 0.01
            assert row["months"] == whole[group]["months"]

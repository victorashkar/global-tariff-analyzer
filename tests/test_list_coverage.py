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
import reconciliation_inputs  # noqa: E402
import csv
import json
import shutil

import pytest

from tariffatlas import analysis, impact
from tariffatlas.paths import DATA

STORED_DOCUMENTS = DATA / "federal_register" / "documents.jsonl"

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
    manifest = {n: {"files": [], "retrieved": DAY} for n in names}
    manifest["census"] = {"files": [], "retrieved": DAY, "months": "2025-04 to 2025-12"}
    manifest["census_hts10"] = {"files": [], "retrieved": DAY}
    manifest["wto_notifications"] = {"files": [], "retrieved": DAY}
    manifest["us_exports"] = {"files": [], "retrieved": DAY}
    manifest["eurostat_cn8"] = {"files": [], "retrieved": DAY}
    manifest["census_exports_sb8"] = {"files": [], "retrieved": DAY}
    manifest["bound_lines"] = {"files": [], "retrieved": DAY}
    manifest["hs_correlation"] = {"files": [], "retrieved": DAY}
    manifest["bound_unit_aves"] = {"files": [], "retrieved": DAY}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (folder / "census").mkdir()
    (folder / "census" / "usmca_monthly").mkdir(parents=True, exist_ok=True)
    (folder / "census" / "usmca_monthly" / "2025-04.csv").write_text("year,month,partner,hs6,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n")
    (folder / "census" / "imports_hts10_ch44_87_94.csv").write_text("partner,year,hts10,value_usd\n")
    (folder / "census" / "imports_hs6_ch44_87_94.csv").write_text("partner,year,hs6,value_usd\n")
    reconciliation_inputs.write_empty(folder)
    (folder / "hts" / "note52_lists.csv").write_text("subdivision,heading,lifts,hts_prefix,entry,condition_text\n")
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    # The seed stacking_rules quotes stored Federal Register documents; the build reads them from here.
    (folder / "federal_register").mkdir(exist_ok=True)
    shutil.copy(STORED_DOCUMENTS, folder / "federal_register" / "documents.jsonl")
    shutil.copy(STORED_DOCUMENTS.with_name("document_parts.jsonl"), folder / "federal_register" / "document_parts.jsonl")
    shutil.copytree(STORED_DOCUMENTS.parent.parent / "fta_origin", folder / "fta_origin")
    (folder / "countries.csv").write_text("iso3,numeric,name,wits_code,wits_year\n")
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": [HEADING]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n")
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


# -- the scenario ---------------------------------------------------------------

def test_a_25_point_list_duty_on_a_fifth_of_a_group_by_hand():
    """$100 of trade, 20% on the list at 25 points, nothing else, elasticity 1, full pass-through, no old duty.

    Listed slice: $20 at a price 1.25 times higher buys 1 / 1.25 = 0.8 as much, $16: $4 of sales lost, and the
    list duty is 25% of $16 = $4. The rest does not move.
    Spread over the group as 0.2 * 25 = 5 points: $100 / 1.05 = $95.24 is bought, $4.76 lost, and the duty is
    5% of $95.24 = $4.76. The list duty on a fifth of the trade is not a 5-point duty on the group."""
    sliced = impact.group_effect(100, 0.0, 0.0, elasticity=1, pass_through=1, coverage=1,
                                 list_share=0.2, list_rate=0.25)
    assert sliced["new_imports"] == pytest.approx(96.0)
    assert sliced["lost_sales"] == pytest.approx(4.0)
    assert sliced["list_duty"] == pytest.approx(4.0)
    assert sliced["extra_duty"] == pytest.approx(4.0)
    group = {"extra_rate": 0.0, "list_share": 0.2, "list_rate": 0.25}
    assert impact.averaged_extra(group, 1.0) == pytest.approx(0.05)
    spread = impact.slice_effect(100, 0.0, 0.05, 1, 1)
    assert spread["lost_sales"] == pytest.approx(100 - 100 / 1.05) == pytest.approx(4.7619, abs=1e-4)
    assert spread["extra_duty"] == pytest.approx(5 / 1.05)


def test_a_country_wide_duty_reaches_the_listed_slice_only_when_it_stacks():
    """10 points country-wide, 20% of $100 listed at 25 points, elasticity 1, full pass-through.
    Stacking: the listed $20 pays 35 points, so $20 / 1.35 is bought; the rest $80 / 1.10.
    Not stacking (section 232 goods kept out of the country-wide action): the listed $20 pays 25 points only."""
    stacked = impact.group_effect(100, 0.0, 0.10, 1, 1, 1, list_share=0.2, list_rate=0.25, list_stacks=True)
    apart = impact.group_effect(100, 0.0, 0.10, 1, 1, 1, list_share=0.2, list_rate=0.25, list_stacks=False)
    assert stacked["new_imports"] == pytest.approx(20 / 1.35 + 80 / 1.10)
    assert apart["new_imports"] == pytest.approx(20 / 1.25 + 80 / 1.10)
    assert stacked["list_duty"] == pytest.approx(0.25 * 20 / 1.35)
    assert impact.averaged_extra({"extra_rate": 0.10, "list_share": 0.2, "list_rate": 0.25,
                                  "list_stacks": False}, 1.0) == pytest.approx(0.10 + 0.05 - 0.02)


def test_without_a_list_part_the_effects_are_those_of_before():
    plain = impact.group_effect(100, 0.05, 0.10, 2.5, 0.95, 0.8)
    assert plain == impact.group_effect(100, 0.05, 0.10, 2.5, 0.95, 0.8, list_share=0.0, list_rate=0.25)
    assert plain["list_duty"] == 0.0


def test_the_stored_mart_offers_the_live_lists_that_reach_each_partner(store):
    # Twenty-six of the 31 lists reach China (the certified drones of note 43(d), 9903.08.23 and .24, name other
    # countries); 9903.91.04 (disposable face masks) ended on January 1, 2026, and the chassis and cranes
    # (9903.91.12 and .14) start on January 10, 2027.
    assert [p["heading"] for p in store.list_parts("CHN")] == [
        "9903.04.60", "9903.08.21", "9903.08.22", "9903.74.01", "9903.74.02", "9903.74.08", "9903.74.09",
        "9903.76.01", "9903.76.02", "9903.76.03", "9903.79.01", "9903.82.02", "9903.88.01", "9903.88.02", "9903.88.03", "9903.88.15", "9903.91.01",
        "9903.91.02", "9903.91.03", "9903.91.05", "9903.91.06", "9903.91.07", "9903.91.08", "9903.91.11",
        "9903.94.01", "9903.94.05"]
    # The section 301 lists name China only; Germany, an EU member, is reached by the certified drones of 9903.08.24
    # (note 43(d) names "the European Union"), and the United Kingdom by 9903.08.23 instead.
    assert [p["heading"] for p in store.list_parts("DEU")] == [
        "9903.04.60", "9903.08.21", "9903.08.22", "9903.08.24", "9903.74.01", "9903.74.02", "9903.74.08", "9903.74.09",
        "9903.76.01", "9903.76.02", "9903.76.03", "9903.79.01", "9903.82.02", "9903.94.01", "9903.94.05"]
    # Only the certified drones and certified truck parts wait for the user to state the note's condition.
    assert [p["heading"] for p in store.list_parts("DEU") if p["statement"]] == ["9903.08.24", "9903.74.09"]
    assert "9903.08.23" in [p["heading"] for p in store.list_parts("GBR")]
    assert "9903.08.24" not in [p["heading"] for p in store.list_parts("GBR")]
    # Puerto Rico's Comtrade file is the header alone (inside the US customs territory): no trade, no list part.
    assert store.list_parts("PRI") == []
    # Estonia came in with the run of 12 December 2026: 13 lists are offered for it, Germany's 15 but 9903.08.22 and
    # 9903.74.02, and the metals list names $2,390,043 of its trade.
    estonia = {p["heading"]: p for p in store.list_parts("EST")}
    assert {p["heading"] for p in store.list_parts("DEU")} - set(estonia) == {"9903.08.22", "9903.74.02"}
    assert round(sum(g["covered_usd"] for g in estonia["9903.82.02"]["groups"].values())) == 2390043


def test_section_232_goods_do_not_also_pay_the_country_wide_duty_but_section_301_goods_do(store):
    metals = analysis.analyse(store, "DEU", list_heading="9903.82.02", draws=100)
    china = analysis.analyse(store, "CHN", list_heading="9903.88.03", draws=100)
    assert metals["list_part"]["stacks"] is False and china["list_part"]["stacks"] is True
    # Metals is out of the country-wide action under the section 232 exception, so without a list part it is
    # skipped; with the metals list it comes back with the list duty only.
    plain = analysis.analyse(store, "DEU", draws=100)
    assert "Metals" in dict(plain["imports"]["skipped"])
    group = next(g for g in metals["imports"]["groups"] if g["group"] == "Metals")
    share = store.list_part("DEU", "9903.82.02")["groups"]["Metals"]["covered_share"]
    assert (group["extra_points"], group["list_points"], group["list_share"]) == (0.0, 50.0, share)


def test_the_list_part_applies_the_stored_share_to_each_group(store):
    result = analysis.analyse(store, "CHN", list_heading="9903.88.15", draws=100)
    part = store.list_part("CHN", "9903.88.15")
    for g in result["imports"]["groups"]:
        assert g.get("list_share", 0.0) == pytest.approx(part["groups"].get(g["group"], {}).get("covered_share", 0.0))
        assert g.get("list_points", 7.5) == 7.5
    summary = result["list_summary"]
    assert summary["listed_trade"] == pytest.approx(sum(g["imports"] * g.get("list_share", 0.0)
                                                        for g in result["imports"]["groups"]))
    assert summary["lost_sales"] < summary["averaged_lost_sales"]


def test_a_typed_list_rate_replaces_the_heading_rate(store):
    result = analysis.analyse(store, "MEX", list_heading="9903.94.01", list_points=15, draws=100)
    group = next(g for g in result["imports"]["groups"] if g.get("list_share"))
    assert (result["list_part"]["typed"], group["list_points"]) == (True, 15)


def test_a_typed_rate_keeps_the_kind_of_the_partners_own_heading(store):
    """Japan's cars pay 9903.94.41, 15% in all: a rate typed in for Japan is also a rate in all, so 20 typed on
    Transportation (old rate 2.40) adds 17.60 points."""
    result = analysis.analyse(store, "JPN", list_heading="9903.94.01", list_points=20, draws=100)
    group = next(g for g in result["imports"]["groups"] if g["group"] == "Transportation")
    assert result["list_part"]["rate_heading"] == "9903.94.41"
    assert group["list_points"] == pytest.approx(20 - 2.4)


def test_a_list_that_does_not_reach_the_partner_is_refused(store):
    with pytest.raises(ValueError, match="No live product list"):
        analysis.analyse(store, "DEU", list_heading="9903.88.03", draws=100)


def test_the_page_shows_the_share_on_the_list_and_the_duty_on_each_group(browser, store):
    page = browser.text("/country/DEU?list=9903.82.02")
    part = store.list_part("DEU", "9903.82.02")
    assert "Product-list part: heading" in page and "9903.82.02" in page and "U.S. note 16(c)(i)-(v)" in page
    assert "Share on the list" in page and "List duty collected" in page
    assert "%.1f%%" % (100 * part["groups"]["Metals"]["covered_share"]) in page
    assert "do not pay the country-wide duty" in page
    assert "scenario_list_coverage.csv dated %s" % store.list_coverage_date in page


def test_the_page_says_when_the_chosen_list_does_not_reach_the_country(browser):
    page = browser.text("/country/DEU?list=9903.88.03")
    assert "No live product list in the stored data reaches Germany under heading 9903.88.03" in page


def test_the_export_has_the_list_columns(browser, store):
    rows = browser.rows("/export/analysis/CHN.csv?list=9903.88.15")
    imports = [r for r in rows if r["side"] == "imports"]
    assert {r["list_heading"] for r in imports} == {"9903.88.15"}
    assert {r["list_points"] for r in imports if float(r["list_share"]) > 0} == {"7.5"}
    plain = browser.rows("/export/analysis/CHN.csv")
    assert {r["list_heading"] for r in plain} == {""}


def test_a_new_list_on_china_checked_by_hand_over_its_five_codes():
    """Heading 9903.91.06 (U.S. note 31(g), +25% from January 1, 2026): five 8-digit subheadings, 2504.10.10,
    2504.10.50 and 2504.90.00 (natural graphite), 8505.11.00 (permanent magnets of metal) and 8507.60.00
    (lithium-ion batteries). Each is the only subheading of its 6-digit code but 2504.10.10 and 2504.10.50, which
    are both of 2504.10's, so each code's whole trade is on the list. China's 2023 imports by code (UN Comtrade):

        Minerals       250410   111,664,882 + 250490 1,605,273                     = 113,270,155
        Mach and Elec  850511   445,485,216 + 850760 13,217,304,176                = 13,662,789,392
    """
    with (DATA / "comtrade" / "us_imports_hs6.csv").open() as handle:
        trade = {r["hs6"]: int(r["value_usd"]) for r in csv.DictReader(handle) if r["partner"] == "CHN"}
    assert (trade["250410"], trade["250490"], trade["850511"], trade["850760"]) == (
        111664882, 1605273, 445485216, 13217304176)
    with (DATA / "hts" / "list_codes.csv").open() as handle:
        assert [r["entry"] for r in csv.DictReader(handle) if r["heading"] == "9903.91.06"] == [
            "2504.10.10", "2504.10.50", "2504.90.00", "8505.11.00", "8507.60.00"]
    with (DATA / "history" / "scenario_list_coverage.csv").open() as handle:
        rows = {r["product_group"]: r for r in csv.DictReader(handle)
                if (r["as_of"], r["heading"], r["partner"]) == ("2026-12-11", "9903.91.06", "CHN")}
    assert float(rows["Minerals"]["covered_usd"]) == 111664882 + 1605273 == 113270155
    assert float(rows["Mach and Elec"]["covered_usd"]) == 445485216 + 13217304176 == 13662789392
    assert (rows["Minerals"]["codes_named"], rows["Mach and Elec"]["codes_named"]) == ("2", "2")
    assert sum(float(r["covered_usd"]) for r in rows.values()) == 13776059547
    assert (rows["Minerals"]["points"], rows["Minerals"]["rate_kind"]) == ("25.0", "additive")


def test_each_partner_pays_its_own_rate_on_a_list_one_rate_per_heading_and_partner():
    """The committed mart scenario_list_coverage on its newest date: every group of one heading and partner carries
    one rate, and 17 headings of a partner's own replace a list's rate somewhere; Japan's, the EU members', Korea's and Taiwan's car parts the 15% in all of their own headings
    (9903.94.43, .53, .63, .67), the UK's furniture 9903.76.20's 10 on top, Mexico's car parts and the UK's cars the
    list's 25 (9903.94.31, the UK's 7.5, is for "certain entries" within a quota). The dollars on the list are the
    same as on the date before, when every partner paid the list heading's rate."""
    from tariffatlas.countries import EU_MEMBERS
    with (DATA / "history" / "scenario_list_coverage.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    newest = [r for r in rows if r["as_of"] == "2026-12-12"]
    rates = {}
    for r in newest:
        rates.setdefault((r["heading"], r["partner"]), set()).add((r["rate_heading"], r["rate_kind"], r["points"]))
    assert all(len(found) == 1 for found in rates.values())
    rate = {key: next(iter(found)) for key, found in rates.items()}
    assert rate["9903.94.05", "JPN"] == ("9903.94.43", "total", "15.0")
    assert rate["9903.94.05", "KOR"] == ("9903.94.63", "total", "15.0")
    assert rate["9903.94.05", "TWN"] == ("9903.94.67", "total", "15.0")
    assert {rate["9903.94.05", m] for m in EU_MEMBERS} == {("9903.94.53", "total", "15.0")}
    assert rate["9903.94.01", "JPN"] == ("9903.94.41", "total", "15.0")
    assert rate["9903.76.02", "GBR"] == ("9903.76.20", "additive", "10.0")
    assert rate["9903.94.05", "MEX"] == ("9903.94.05", "additive", "25.0")
    assert rate["9903.94.01", "GBR"] == ("9903.94.01", "additive", "25.0")
    own = sorted({(k[0], f[0]) for k, f in rate.items() if f[0] != k[0]})
    assert len(own) == 17
    before = {(r["heading"], r["partner"], r["product_group"]): r["covered_usd"] for r in rows if r["as_of"] == "2026-12-11"}
    japan = [r for r in newest if (r["heading"], r["partner"]) == ("9903.94.05", "JPN")]
    assert all(before[r["heading"], r["partner"], r["product_group"]] == r["covered_usd"] for r in japan)
    assert {r["rate_heading"] for r in rows if r["as_of"] == "2026-12-11"} == {r["heading"] for r in rows
                                                                               if r["as_of"] == "2026-12-11"}

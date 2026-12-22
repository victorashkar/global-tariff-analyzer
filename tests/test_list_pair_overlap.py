"""The dbt mart list_pair_overlap on a refresh made by hand: two lists, one partner, five codes.

List A is heading 9903.82.02 (+50%, metals, note 16), list B heading 9903.94.05 (+25%, auto parts, note 33).
Neither names a country, so both reach Mexico. The schedule's lines and what each list names:

    code    lines of the schedule                     list A names         list B names         A      B      both
    720810  7208.10.15, 7208.10.30                    7208 (both lines)    nothing              1      0      0
    730630  7306.30.10, 7306.30.50                    7306.30.10           7306.30.50           1/2    1/2    0
    732690  7326.90.10, 7326.90.86 with the           7326.90.8688         7326.90.86 (whole)   1/8    1/2    1/8
            statistical lines .10 .30 .88 .90
    870899  8708.99.68, 8708.99.81                    8708.99.68           8708 (both lines)    1/2    1      1/2
    401110  4011.10.10, 4011.10.50                    nothing              4011.10.10           0      1/2    0

A code's trade is split evenly over its subheadings, and a subheading's over its statistical lines: in 732690
the line 7326.90.86.88 weighs 1/2 * 1/4 = 1/8, and it is on both lists (A names it, B names the whole of
7326.90.86). Mexico's 2023 imports, and by hand:

    Metals (720810 $1,000, 730630 $2,000, 732690 $800)          imports 3,800
        on A    1,000 + 1,000 + 100 = 2,100       on B    0 + 1,000 + 400 = 1,400       on both  0 + 0 + 100 = 100
        A only  2,100 - 100 = 2,000               B only  1,400 - 100 = 1,300           union    3,400
    Transportation (870899 $5,000)                              imports 5,000
        on A    2,500    on B 5,000    on both 2,500    A only 0    B only 2,500    union 5,000
    Plastic or Rubber (401110 $600)                             imports 600
        on A    0        on B 300      on both 0        A only 0    B only 300      union 300

In this made-up schedule neither heading's text excepts the other and lists.csv gives neither list a heading its
goods are not subject to, so on the overlap both add: 50 + 25 = 75 points. (The real note 33(f) says auto parts
"shall not be subject to" heading 9903.82.02; the test with parts_apart reads it like that.)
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
PROGRAMS = [
    {"id": "s232-metals", "name": "Aluminum, steel, copper and derivatives", "ranges": [["9903.82.01", "9903.82.26"]],
     "status": "in force", "evidence": [{"document": "2026-00001", "quote": "shall apply"}]},
    {"id": "s232-autos", "name": "Passenger vehicles, light trucks and parts", "ranges": [["9903.94.01", "9903.94.99"]],
     "status": "in force", "evidence": [{"document": "2026-00002", "quote": "shall apply"}]}]
METALS = {"htsno": "9903.82.02",
          "description": "Except as provided for in headings 9903.82.14, 9903.85.67 and 9903.85.68, articles of "
                         "aluminum, of steel or of copper and derivative aluminum or steel articles, as provided for in "
                         "subdivisions (c)(i)–(v) of U.S. note 16 to this subchapter",
          "general": "The duty provided in the applicable subheading + 50%", "kind": "additive", "points": 50.0,
          "countries": [], "url": ""}
PARTS = {"htsno": "9903.94.05",
         "description": "Except for products described in headings 9903.94.06, 9903.94.32, 9903.94.33, 9903.94.42 "
                        "and 9903.94.67, automobile parts, as provided for in subdivision (g) of U.S. note 33 to this "
                        "subchapter",
         "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
         "countries": [], "url": ""}
LINES = ["7208.10.15", "7208.10.30", "7306.30.10", "7306.30.50", "7326.90.10", "7326.90.86",
         "7326.90.86.10", "7326.90.86.30", "7326.90.86.88", "7326.90.86.90",
         "8708.99.68", "8708.99.81", "4011.10.10", "4011.10.50"]
TRADE = [("MEX", 2023, "720810", 1000), ("MEX", 2023, "730630", 2000), ("MEX", 2023, "732690", 800),
         ("MEX", 2023, "870899", 5000), ("MEX", 2023, "401110", 600)]
CODES = [("16c", "9903.82.02", "(iii) Articles of steel", "7208"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "7306.30.10"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "7326.90.8688"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "8708.99.68"),
         ("33g", "9903.94.05", "(g) Parts", "7306.30.50"),
         ("33g", "9903.94.05", "(g) Parts", "7326.90.86"),
         ("33g", "9903.94.05", "(g) Parts", "8708"),
         ("33g", "9903.94.05", "(g) Parts", "4011.10.10")]


def write_refresh(folder, metals=METALS, parts=PARTS, parts_apart=""):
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
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"},
                                                               "headings": [metals, parts]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n"
        "33g,9903.94.05,33,(g),Parts of passenger vehicles,Heading 9903.94.05 applies to parts.,,%s,,,\n" % parts_apart)
    (folder / "hts" / "list_codes.csv").write_text("list_key,heading,title,entry,hts_prefix\n" + "".join(
        "%s,%s,%s,%s,%s\n" % (key, heading, title, entry, entry.replace(".", ""))
        for key, heading, title, entry in CODES))
    (folder / "comtrade" / "us_imports_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % row for row in TRADE))
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted,"
        "mfn_duty_free_share,ahs_duty_free_share\n")
    (folder / "wits" / "bound.csv").write_text("reporter,product_group,year,bound_simple,bound_lines_share,mfn_simple\n")
    return folder


def build(root, **headings):
    warehouse.record(write_refresh(root / "data", **headings), root / "history")
    with (root / "history" / "list_pair_overlap.csv").open() as handle:
        return {r["product_group"]: r for r in csv.DictReader(handle)}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("pairs")
    return build(root), root


@pytest.fixture(scope="module")
def mart(built):
    return built[0]


def test_the_three_amounts_of_each_group_match_the_hand_count_to_the_dollar(mart):
    assert sorted(mart) == ["Metals", "Plastic or Rubber", "Transportation"]
    got = {group: tuple(float(r[name]) for name in ("imports_usd", "list_a_usd", "list_b_usd", "a_only_usd",
                                                    "b_only_usd", "both_usd", "union_usd"))
           for group, r in mart.items()}
    assert got == {"Metals": (3800.0, 2100.0, 1400.0, 2000.0, 1300.0, 100.0, 3400.0),
                   "Transportation": (5000.0, 2500.0, 5000.0, 0.0, 2500.0, 2500.0, 5000.0),
                   "Plastic or Rubber": (600.0, 0.0, 300.0, 0.0, 300.0, 0.0, 300.0)}


def test_shares_are_of_the_group_imports_and_the_parts_add_up_to_the_union(mart):
    metals = mart["Metals"]
    assert (float(metals["a_only_share"]), float(metals["b_only_share"]), float(metals["both_share"])) == (
        round(2000 / 3800, 9), round(1300 / 3800, 9), round(100 / 3800, 9))
    for row in mart.values():
        parts = float(row["a_only_usd"]) + float(row["b_only_usd"]) + float(row["both_usd"])
        assert parts == float(row["union_usd"])
    assert (mart["Metals"]["codes_on_both"], mart["Transportation"]["codes_on_both"]) == ("1", "1")


def test_each_list_in_the_pair_has_the_dollars_the_coverage_mart_gives_it_alone(built):
    mart, root = built
    with (root / "history" / "scenario_list_coverage.csv").open() as handle:
        alone = {(r["heading"], r["product_group"]): float(r["covered_usd"]) for r in csv.DictReader(handle)}
    for group, row in mart.items():
        assert float(row["list_a_usd"]) == alone["9903.82.02", group]
        assert float(row["list_b_usd"]) == alone["9903.94.05", group]


def test_two_additive_headings_that_do_not_except_each_other_add_on_the_overlap(mart):
    row = mart["Metals"]
    assert (row["heading_a"], row["heading_b"], row["points_a"], row["points_b"]) == (
        "9903.82.02", "9903.94.05", "50.0", "25.0")
    assert (row["on_both"], row["on_both_points"]) == ("both add", "75.0")
    assert "neither heading's text or note excepts the other" in row["on_both_basis"]


def test_a_heading_whose_text_excepts_the_other_list_gives_way_to_it(tmp_path):
    # If the auto parts heading excepted the metals heading, goods on both would pay the metals duty only.
    parts = dict(PARTS, description=PARTS["description"].replace("9903.94.06,", "9903.82.02, 9903.94.06,"))
    row = build(tmp_path, parts=parts)["Metals"]
    assert (row["on_both"], row["on_both_points"]) == ("A only", "50.0")
    assert row["on_both_basis"] == "heading 9903.94.05 excepts heading 9903.82.02 in its own text"
    assert row["both_usd"] == "100.0"                       # the dollars do not depend on the rule


def test_a_list_whose_note_says_its_goods_are_not_subject_to_the_other_pays_only_its_own_duty(tmp_path):
    # Note 33(f): auto parts "shall not be subject to" the metals duty of heading 9903.82.02 (stg_lists.not_subject_to).
    row = build(tmp_path, parts_apart="9903.01.01 9903.82.02 9903.82.04")["Metals"]
    assert (row["on_both"], row["on_both_points"]) == ("B only", "25.0")
    assert row["on_both_basis"] == "the note of heading 9903.94.05 says its goods are not subject to heading 9903.82.02"
    assert row["both_usd"] == "100.0"


def test_two_headings_that_except_each_other_are_not_settled(tmp_path):
    parts = dict(PARTS, description=PARTS["description"].replace("9903.94.06,", "9903.82.02, 9903.94.06,"))
    metals = dict(METALS, description=METALS["description"].replace("9903.82.14,", "9903.82.14, 9903.94.05,"))
    row = build(tmp_path, metals=metals, parts=parts)["Metals"]
    assert (row["on_both"], row["on_both_points"]) == ("not settled", "")


def test_the_committed_mart_never_counts_an_overlap_above_either_list():
    with (DATA / "history" / "list_pair_overlap.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    for r in rows:
        both, a, b = float(r["both_usd"]), float(r["list_a_usd"]), float(r["list_b_usd"])
        assert both <= min(a, b) + 0.01
        assert abs(float(r["a_only_usd"]) + float(r["b_only_usd"]) + both - float(r["union_usd"])) <= 0.02
        assert all(0 <= float(r[s]) <= 1 for s in ("a_only_share", "b_only_share", "both_share"))


# -- the scenario with two lists --------------------------------------------------

def test_three_listed_slices_by_hand():
    """$100 of trade, no old duty and no country-wide duty, elasticity 1, full pass-through. 20% is on the first
    list only (25 points), 10% on the second only (10 points), 5% on both (25 + 10 = 35 points), 65% on neither.

    Each slice's sales fall by its price rise: $20 / 1.25 = $16, $10 / 1.10 = $9.09, $5 / 1.35 = $3.70, and the
    $65 does not move: $93.79 is bought. The duty collected is 25% of $16 + 10% of $9.09 + 35% of $3.70
    = $4 + $0.91 + $1.30 = $6.21 (to the cent, 6.2054)."""
    from tariffatlas import impact
    slices = [(0.20, 0.25, True), (0.10, 0.10, True), (0.05, 0.35, True)]
    got = impact.group_effect(100, 0.0, 0.0, 1, 1, 1, slices=slices)
    assert got["new_imports"] == pytest.approx(65 + 20 / 1.25 + 10 / 1.10 + 5 / 1.35)
    assert got["new_imports"] == pytest.approx(93.79, abs=0.005)
    assert got["list_duty"] == pytest.approx(0.25 * 16 + 0.10 * 10 / 1.10 + 0.35 * 5 / 1.35)
    assert got["list_duty"] == pytest.approx(6.21, abs=0.005)
    # One slice given as slices is the single list of before.
    assert impact.group_effect(100, 0.02, 0.10, 2.5, 0.95, 0.8, slices=[(0.2, 0.25, False)]) == \
        impact.group_effect(100, 0.02, 0.10, 2.5, 0.95, 0.8, list_share=0.2, list_rate=0.25, list_stacks=False)
    group = {"extra_rate": 0.0, "list_slices": slices}
    assert impact.averaged_extra(group, 1.0) == pytest.approx(0.2 * 0.25 + 0.1 * 0.10 + 0.05 * 0.35)


def test_the_store_turns_the_marts_a_and_b_into_the_order_the_lists_were_chosen_in(store):
    with (DATA / "history" / "list_pair_overlap.csv").open() as handle:
        row = next(r for r in csv.DictReader(handle) if (r["as_of"], r["partner"], r["heading_a"], r["heading_b"],
                                                         r["product_group"]) == ("2026-12-11", "MEX", "9903.82.02",
                                                                                 "9903.94.05", "Metals"))
    ab = store.list_overlap("MEX", "9903.82.02", "9903.94.05")["groups"]["Metals"]
    ba = store.list_overlap("MEX", "9903.94.05", "9903.82.02")["groups"]["Metals"]
    assert ab["first_only_usd"] == ba["second_only_usd"] == float(row["a_only_usd"])
    assert ab["second_only_usd"] == ba["first_only_usd"] == float(row["b_only_usd"])
    assert ab["both_usd"] == ba["both_usd"] == float(row["both_usd"]) > 0
    assert store.list_overlap("DEU", "9903.82.02", "9903.88.01") is None    # list 1 names China only


def test_a_country_scenario_with_two_lists_charges_the_rule_of_the_notes_on_the_overlap(store):
    from tariffatlas import analysis
    result = analysis.analyse(store, "MEX", list_heading="9903.82.02", second_list="9903.94.05", draws=100)
    pair = result["list_pair"]
    # Note 33(f): auto parts "shall not be subject to" the metals duty, so a steel auto part pays 25 points only.
    assert (pair["on_both"], result["second_part"]["heading"]) == ("second only", "9903.94.05")
    metals = next(g for g in result["imports"]["groups"] if g["group"] == "Metals")
    shares = store.list_overlap("MEX", "9903.82.02", "9903.94.05")["groups"]["Metals"]
    assert (metals["first_only_share"], metals["second_only_share"], metals["both_share"]) == (
        shares["first_only_share"], shares["second_only_share"], shares["both_share"])
    assert (metals["list_points"], metals["second_points"], metals["both_points"]) == (50.0, 25.0, 25.0)
    assert metals["list_slices"][2] == (shares["both_share"], 0.25, pair["stacks"])
    # The trade on either list is the union, not the sum of the two lists.
    one = analysis.analyse(store, "MEX", list_heading="9903.82.02", draws=100)
    alone = next(g for g in one["imports"]["groups"] if g["group"] == "Metals")["list_share"]
    assert metals["list_share"] == pytest.approx(alone + shares["second_only_share"])
    summary = result["list_summary"]
    assert summary["counted_twice"] - summary["listed_trade"] == pytest.approx(summary["both_trade"])
    # Steel and the section 301 list 3 on China: no text or note excepts either, so both add, 50 + 25 points.
    china = analysis.analyse(store, "CHN", list_heading="9903.82.02", second_list="9903.88.03", draws=100)
    assert china["list_pair"]["on_both"] == "both add"
    metals = next(g for g in china["imports"]["groups"] if g["group"] == "Metals")
    assert (metals["list_points"], metals["second_points"], metals["both_points"]) == (50.0, 25.0, 75.0)


def test_the_country_page_cites_both_headings_and_the_rule_on_the_overlap(browser):
    page = browser.text("/country/MEX?list=9903.82.02&list2=9903.94.05")
    pair = page[page.index('id="list-pair"'):]
    assert 'href="https://hts.usitc.gov/search?query=9903.82.02"' in pair
    assert 'href="https://hts.usitc.gov/search?query=9903.94.05"' in pair
    assert "heading 9903.94.05's 25 points only: the note of heading 9903.94.05 says its goods are not subject to " \
        "heading 9903.82.02" in pair and "list_pair_overlap.csv" in pair
    assert '<option value="9903.94.05" selected>' in page
    same = browser.text("/country/MEX?list=9903.82.02&list2=9903.82.02")
    assert "Choose two different product lists." in same
    rows = browser.rows("/export/analysis/MEX.csv?list=9903.82.02&list2=9903.94.05")
    metals = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Metals")
    assert (metals["second_list_heading"], metals["both_points"]) == ("9903.94.05", "25.0")
    china = browser.text("/country/CHN?list=9903.82.02&list2=9903.88.03")
    assert "50 + 25 = 75 points" in china[china.index('id="list-pair"'):]


def test_mexicos_steel_springs_on_the_metals_and_car_parts_lists_pay_the_car_parts_duty_only():
    """The worked example of HOW_IT_WORKS.md, section 18: 7320.10 (leaf springs, $463,641,396) is on both lists
    whole; of 7320.20 (coil springs, $201,124,464) the car parts list names one of two subheadings. Note 33(f) says car
    parts "shall not be subject to" heading 9903.82.02, so the $564,203,628 on both pays 25 points, not 75."""
    with (DATA / "comtrade" / "us_imports_hs6.csv").open() as handle:
        trade = {r["hs6"]: int(r["value_usd"]) for r in csv.DictReader(handle) if r["partner"] == "MEX"}
    assert (trade["732010"], trade["732020"]) == (463641396, 201124464)
    with (DATA / "history" / "list_pair_overlap.csv").open() as handle:
        row = next(r for r in csv.DictReader(handle) if (r["as_of"], r["partner"], r["heading_a"], r["heading_b"],
                                                         r["product_group"]) == ("2026-12-11", "MEX", "9903.82.02",
                                                                                 "9903.94.05", "Metals"))
    assert float(row["both_usd"]) == 463641396 + 201124464 / 2 == 564203628
    assert (row["codes_on_both"], row["on_both"], row["on_both_points"]) == ("2", "B only", "25.0")
    assert row["on_both_basis"] == "the note of heading 9903.94.05 says its goods are not subject to heading 9903.82.02"
    assert (round(564203628 * 0.75), round(564203628 * 0.25)) == (423152721, 141050907)

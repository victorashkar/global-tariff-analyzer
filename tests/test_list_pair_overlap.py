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

Neither heading's text excepts the other, so on the overlap both add: 50 + 25 = 75 points.
"""
import csv
import json

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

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


def write_refresh(folder, metals=METALS, parts=PARTS):
    (folder / "hts").mkdir(parents=True)
    (folder / "wits").mkdir()
    (folder / "comtrade").mkdir()
    names = ("hts", "fedreg", "chapters", "wits", "wits_bound", "lists", "comtrade")
    (folder / "manifest.json").write_text(json.dumps({n: {"files": [], "retrieved": DAY} for n in names}))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "countries.csv").write_text("iso3,numeric,name,wits_code,wits_year\n")
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"},
                                                               "headings": [metals, parts]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.\n"
        "33g,9903.94.05,33,(g),Parts of passenger vehicles,Heading 9903.94.05 applies to parts.\n")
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
    assert "neither heading's text excepts the other" in row["on_both_basis"]


def test_a_heading_whose_text_excepts_the_other_list_gives_way_to_it(tmp_path):
    # If the auto parts heading excepted the metals heading, goods on both would pay the metals duty only.
    parts = dict(PARTS, description=PARTS["description"].replace("9903.94.06,", "9903.82.02, 9903.94.06,"))
    row = build(tmp_path, parts=parts)["Metals"]
    assert (row["on_both"], row["on_both_points"]) == ("A only", "50.0")
    assert row["on_both_basis"] == "heading 9903.94.05 excepts heading 9903.82.02 in its own text"
    assert row["both_usd"] == "100.0"                       # the dollars do not depend on the rule


def test_two_headings_that_except_each_other_are_not_settled(tmp_path):
    parts = dict(PARTS, description=PARTS["description"].replace("9903.94.06,", "9903.82.02, 9903.94.06,"))
    metals = dict(METALS, description=METALS["description"].replace("9903.82.14,", "9903.82.14, 9903.94.05,"))
    row = build(tmp_path, metals=metals, parts=parts)["Metals"]
    assert (row["on_both"], row["on_both_points"]) == ("not settled", "")


def test_the_committed_mart_never_counts_an_overlap_above_either_list():
    from tariffatlas.paths import DATA
    with (DATA / "history" / "list_pair_overlap.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    for r in rows:
        both, a, b = float(r["both_usd"]), float(r["list_a_usd"]), float(r["list_b_usd"])
        assert both <= min(a, b) + 0.01
        assert abs(float(r["a_only_usd"]) + float(r["b_only_usd"]) + both - float(r["union_usd"])) <= 0.02
        assert all(0 <= float(r[s]) <= 1 for s in ("a_only_share", "b_only_share", "both_share"))

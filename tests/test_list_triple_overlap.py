"""The dbt mart list_triple_overlap on a refresh made by hand: three lists, one partner, five codes.

List A is heading 9903.82.02 (+50%, metals, note 16), list B heading 9903.88.03 (+25%, section 301 list 3, China
only), list C heading 9903.94.05 (+25%, car parts, note 33). All three reach China. The schedule's lines and what
each list names:

    code    lines of the schedule                     A names          B names          C names          weight
    720810  7208.10.15, 7208.10.30                    7208 (both)      7208.10.15       nothing          1/2 each
    730630  7306.30.10, 7306.30.50                    7306.30.10       nothing          7306.30.50       1/2 each
    732690  7326.90.10, 7326.90.86 with the           7326.90.8688     7326.90 (all)    7326.90.86 (all) .10: 1/2,
            statistical lines .10 .30 .88 .90                                                            each line 1/8
    870899  8708.99.68, 8708.99.81                    8708.99.68       8708.99.81       8708 (both)      1/2 each
    401110  4011.10.10, 4011.10.50                    nothing          nothing          4011.10.10       1/2 each

So each unit sits in one of the seven parts:

    7208.10.30 A only, 7208.10.15 A and B         7306.30.10 A only, 7306.30.50 C only
    7326.90.10 B only, 7326.90.86.10 .30 .90 B and C, 7326.90.86.88 all three (the one unit all three name)
    8708.99.68 A and C, 8708.99.81 B and C        4011.10.10 C only, 4011.10.50 on none

China's 2023 imports, and by hand:

    Metals (720810 $1,000, 730630 $2,000, 732690 $800)                                     imports 3,800
        A only  500 + 1,000 = 1,500    B only 400      C only 1,000
        A and B 500    A and C 0       B and C 3/8 of 800 = 300      all three 1/8 of 800 = 100
        seven parts 1,500 + 400 + 1,000 + 500 + 0 + 300 + 100 = 3,800 = union (every Metals dollar is on a list)
        on A 1,000 + 1,000 + 100 = 2,100    on B 500 + 800 = 1,300    on C 1,000 + 300 + 100 = 1,400
    Transportation (870899 $5,000)        A and C 2,500, B and C 2,500, union 5,000; on A 2,500, B 2,500, C 5,000
    Plastic or Rubber (401110 $600)       C only 300, union 300

Added up list by list, Metals would count 2,100 + 1,300 + 1,400 = $4,800 of listed trade out of $3,800 of imports:
the $500 on A and B and the $300 on B and C twice, and the $100 on all three three times.

In this made-up schedule neither heading's text excepts another and lists.csv gives no list a heading its goods
are not subject to, so a good on all three pays 50 + 25 + 25 = 100 points. The real note 33(f) says car parts
"shall not be subject to" heading 9903.82.02; read like that (parts_apart), the metals duty drops off every good
also on the car parts list, and a good on all three pays 25 + 25 = 50.
"""
import csv

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)
from test_list_pair_overlap import METALS, PARTS, write_refresh  # noqa: E402

from tariffatlas.paths import DATA                              # noqa: E402

SECTION_301 = {"htsno": "9903.88.03",
               "description": "Except as provided in headings 9903.88.13, 9903.88.18, 9903.88.19, 9903.88.20 and "
                              "9903.88.21, articles the product of China, as provided for in U.S. note 20(e) to this "
                              "subchapter",
               "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
               "countries": ["CHN"], "url": ""}
LINES = ["7208.10.15", "7208.10.30", "7306.30.10", "7306.30.50", "7326.90.10", "7326.90.86",
         "7326.90.86.10", "7326.90.86.30", "7326.90.86.88", "7326.90.86.90",
         "8708.99.68", "8708.99.81", "4011.10.10", "4011.10.50"]
TRADE = [("CHN", 2023, "720810", 1000), ("CHN", 2023, "730630", 2000), ("CHN", 2023, "732690", 800),
         ("CHN", 2023, "870899", 5000), ("CHN", 2023, "401110", 600)]
CODES = [("16c", "9903.82.02", "(iii) Articles of steel", "7208"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "7306.30.10"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "7326.90.8688"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "8708.99.68"),
         ("20e", "9903.88.03", "List 3", "7208.10.15"),
         ("20e", "9903.88.03", "List 3", "7326.90"),
         ("20e", "9903.88.03", "List 3", "8708.99.81"),
         ("33g", "9903.94.05", "(g) Parts", "7306.30.50"),
         ("33g", "9903.94.05", "(g) Parts", "7326.90.86"),
         ("33g", "9903.94.05", "(g) Parts", "8708"),
         ("33g", "9903.94.05", "(g) Parts", "4011.10.10")]
PROGRAM_301 = {"id": "s301-china", "name": "Section 301, China", "ranges": [["9903.88.01", "9903.88.69"]],
               "status": "in force", "evidence": [{"document": "2026-00003", "quote": "shall apply"}]}

PART_NAMES = ("a_only", "b_only", "c_only", "ab_only", "ac_only", "bc_only", "abc")


def write_three(folder, parts_apart=""):
    """The two-list refresh of tests/test_list_pair_overlap.py with the section 301 list 3 as a third heading, and
    this module's lines, codes and trade."""
    import json
    write_refresh(folder, parts_apart=parts_apart)
    programs = json.loads((folder / "programs.json").read_text()) + [PROGRAM_301]
    (folder / "programs.json").write_text(json.dumps(programs))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"},
                                                               "headings": [METALS, SECTION_301, PARTS]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n"
        "20e,9903.88.03,20,(e),List 3,Heading 9903.88.03 applies to the products of list 3.,,,,,\n"
        "33g,9903.94.05,33,(g),Parts of passenger vehicles,Heading 9903.94.05 applies to parts.,,%s,,,\n"
        % parts_apart)
    (folder / "hts" / "list_codes.csv").write_text("list_key,heading,title,entry,hts_prefix\n" + "".join(
        "%s,%s,%s,%s,%s\n" % (key, heading, title, entry, entry.replace(".", ""))
        for key, heading, title, entry in CODES))
    (folder / "comtrade" / "us_imports_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % row for row in TRADE))
    return folder


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build(root, parts_apart=""):
    warehouse.record(write_three(root / "data", parts_apart), root / "history")
    return {r["product_group"]: r for r in read(root / "history" / "list_triple_overlap.csv")}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("triples")
    return build(root), root


@pytest.fixture(scope="module")
def mart(built):
    return built[0]


@pytest.fixture(scope="module")
def apart(tmp_path_factory):
    return build(tmp_path_factory.mktemp("triples_apart"), "9903.01.01 9903.82.02 9903.82.04")


def test_the_seven_parts_of_each_group_match_the_hand_count_to_the_dollar(mart):
    assert sorted(mart) == ["Metals", "Plastic or Rubber", "Transportation"]
    got = {group: tuple(float(r[name + "_usd"]) for name in PART_NAMES) for group, r in mart.items()}
    assert got == {"Metals": (1500.0, 400.0, 1000.0, 500.0, 0.0, 300.0, 100.0),
                   "Transportation": (0.0, 0.0, 0.0, 0.0, 2500.0, 2500.0, 0.0),
                   "Plastic or Rubber": (0.0, 0.0, 300.0, 0.0, 0.0, 0.0, 0.0)}
    lists = {group: tuple(float(r[name]) for name in ("imports_usd", "list_a_usd", "list_b_usd", "list_c_usd",
                                                      "union_usd")) for group, r in mart.items()}
    assert lists == {"Metals": (3800.0, 2100.0, 1300.0, 1400.0, 3800.0),
                     "Transportation": (5000.0, 2500.0, 2500.0, 5000.0, 5000.0),
                     "Plastic or Rubber": (600.0, 0.0, 0.0, 300.0, 300.0)}
    assert (mart["Metals"]["heading_a"], mart["Metals"]["heading_b"], mart["Metals"]["heading_c"]) == (
        "9903.82.02", "9903.88.03", "9903.94.05")
    assert mart["Metals"]["codes_on_all_three"] == "1" and mart["Transportation"]["codes_on_all_three"] == "0"


def test_the_seven_parts_add_up_to_the_union_and_each_list_counts_once(mart):
    for row in mart.values():
        parts = [float(row[name + "_usd"]) for name in PART_NAMES]
        assert all(0 <= p <= float(row["imports_usd"]) for p in parts)
        assert sum(parts) == float(row["union_usd"])
    metals = mart["Metals"]
    assert sum(float(metals["list_%s_usd" % s]) for s in "abc") == 4800.0       # 1,000 more than the imports
    assert float(metals["abc_share"]) == round(100 / 3800, 9)


def test_each_pair_of_the_three_agrees_with_the_pair_mart(built):
    mart, root = built
    pairs = {(r["heading_a"], r["heading_b"], r["product_group"]): r
             for r in read(root / "history" / "list_pair_overlap.csv")}
    for group, row in mart.items():
        for x, y, z in (("a", "b", "c"), ("a", "c", "b"), ("b", "c", "a")):
            pair = pairs.get((row["heading_" + x], row["heading_" + y], group))
            both = float(row[x + y + "_only_usd"]) + float(row["abc_usd"])
            x_alone = float(row[x + "_only_usd"]) + float(row["".join(sorted(x + z)) + "_only_usd"])
            y_alone = float(row[y + "_only_usd"]) + float(row["".join(sorted(y + z)) + "_only_usd"])
            if pair is None:
                assert (both, x_alone, y_alone) == (0.0, 0.0, 0.0)
            else:
                assert (both, x_alone, y_alone) == (float(pair["both_usd"]), float(pair["a_only_usd"]),
                                                    float(pair["b_only_usd"]))
                assert row["on_" + x + y] == pair["on_both"]
    # Metals: metals and car parts share only the unit on all three, $100; metals and list 3 share $600.
    metals = pairs["9903.82.02", "9903.94.05", "Metals"]
    assert (metals["both_usd"], pairs["9903.82.02", "9903.88.03", "Metals"]["both_usd"]) == ("100.0", "600.0")


def test_three_additive_headings_that_except_none_of_each_other_all_add(mart):
    row = mart["Metals"]
    assert (row["on_ab"], row["on_ac"], row["on_bc"]) == ("both add", "both add", "both add")
    assert (row["on_all_three"], row["charged"], row["one_of"], row["on_all_three_points"]) == (
        "all three add", "A B C", "", "100.0")


def test_a_heading_another_of_the_three_leaves_out_is_dropped_from_the_goods_on_all_three(apart):
    """Note 33(f): car parts are not subject to the metals duty, so a good on all three pays list 3 and car parts."""
    row = apart["Metals"]
    assert (row["on_ab"], row["on_ac"], row["on_bc"]) == ("both add", "B only", "both add")
    assert (row["on_all_three"], row["charged"], row["on_all_three_points"]) == ("two add", "B C", "50.0")
    assert row["on_all_three_basis"] == "A and B: both add; A and C: B only; B and C: both add"
    assert row["abc_usd"] == "100.0"                         # the dollars do not depend on the rule


def test_chinas_metals_duty_on_three_lists_worked_by_hand_to_the_dollar(apart):
    """Column 1 at 0, the rules of the real notes (parts_apart). Each part pays the rule of the lists it is on:

        A only       $1,500 x 50%             = $750
        B only         $400 x 25%             = $100
        C only       $1,000 x 25%             = $250
        A and B        $500 x (50 + 25)%      = $375
        B and C        $300 x (25 + 25)%      = $150
        all three      $100 x (25 + 25)%      =  $50   (car parts are not subject to the metals duty)
                                                -----
                                                $1,675

    List by list it would have been $2,100 x 50% + $1,300 x 25% + $1,400 x 25% = $1,725: the $50 more is the
    metals duty charged on the $100 on all three, which note 33(f) takes off."""
    from tariffatlas import analysis, store
    row = apart["Metals"]
    first, second, third = ({"points": p, "rate_kind": "additive", "stacks": True} for p in (50.0, 25.0, 25.0))
    triple = store.triple_view({"Metals": row}, ("9903.82.02", "9903.88.03", "9903.94.05"))
    slices = analysis.triple_slices(triple, "Metals", (first, second, third), 0.0)
    imports = float(row["imports_usd"])
    duty = sum(share * imports * rate for _, share, rate, _ in slices)
    assert round(duty, 2) == 1675.00
    assert round(2100 * 0.50 + 1300 * 0.25 + 1400 * 0.25, 2) == 1725.00


def test_the_committed_mart_keeps_its_parts_inside_the_union_and_the_imports():
    rows = read(DATA / "history" / "list_triple_overlap.csv")
    assert rows
    for r in rows:
        parts = [float(r[name + "_usd"]) for name in PART_NAMES]
        assert all(-0.01 <= p <= float(r["imports_usd"]) + 0.01 for p in parts)
        assert abs(sum(parts) - float(r["union_usd"])) <= 0.04
        assert float(r["union_usd"]) <= float(r["imports_usd"]) + 0.01


# -- the scenario with three lists --------------------------------------------------

def test_the_store_turns_the_marts_a_b_and_c_into_the_order_the_lists_were_chosen_in(store):
    row = next(r for r in read(DATA / "history" / "list_triple_overlap.csv")
               if (r["partner"], r["heading_a"], r["heading_b"], r["heading_c"], r["product_group"])
               == ("CHN", "9903.82.02", "9903.88.03", "9903.94.05", "Metals") and r["as_of"] == "2026-12-12")
    # Chosen as car parts, metals, list 3: car parts is role 0, metals 1, list 3 2.
    triple = store.list_triple("CHN", "9903.94.05", "9903.82.02", "9903.88.03")
    parts = triple["groups"]["Metals"]["parts"]
    assert parts[(1,)]["usd"] == float(row["a_only_usd"]) and parts[(2,)]["usd"] == float(row["b_only_usd"])
    assert parts[(0,)]["usd"] == float(row["c_only_usd"]) and parts[(1, 2)]["usd"] == float(row["ab_only_usd"])
    assert parts[(0, 1)]["usd"] == float(row["ac_only_usd"]) and parts[(0, 2)]["usd"] == float(row["bc_only_usd"])
    assert parts[(0, 1, 2)]["usd"] == float(row["abc_usd"]) > 0
    # Car parts are not subject to the metals duty: the pair (car parts, metals) is 'first only'; on all three the
    # car parts and list 3 headings are charged, metals not.
    assert triple["rules"] == {(0, 1): "first only", (0, 2): "both add", (1, 2): "both add"}
    assert (triple["on_all_three"], triple["charged"], triple["one_of"]) == ("two add", (0, 2), ())
    assert store.triple_thirds("CHN", "9903.82.02", "9903.94.05") == ["9903.74.08", "9903.88.03", "9903.88.15"]
    assert store.list_triple("DEU", "9903.82.02", "9903.88.03", "9903.94.05") is None   # list 3 names China only


def test_a_country_scenario_with_three_lists_charges_each_part_the_rule_of_its_lists(store):
    """China, Metals, at the headings' own rates: on metals only 50 points, list 3 only 25, car parts only 25; metals
    and list 3 add (75), car parts and list 3 add (50), car parts leaves metals out (25), and a good on all three
    pays car parts and list 3 (50). The listed share is the union of the three, not their sum."""
    from tariffatlas import analysis
    result = analysis.analyse(store, "CHN", list_heading="9903.82.02", second_list="9903.94.05",
                              third_list="9903.88.03", draws=100)
    triple = result["list_triple"]
    assert (result["third_part"]["heading"], triple["on_all_three"]) == ("9903.88.03", "two add")
    metals = next(g for g in result["imports"]["groups"] if g["group"] == "Metals")
    assert [round(rate * 100, 6) for _, rate, _ in metals["list_slices"]] == [50, 25, 25, 25, 75, 50, 50]
    row = triple["groups"]["Metals"]
    assert [share for share, _, _ in metals["list_slices"]] == [row["parts"][r]["share"] for r in
                                                                [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]]
    assert metals["list_share"] == pytest.approx(row["union_usd"] / row["imports_usd"], abs=1e-6)
    summary = result["list_summary"]
    assert summary["all_three_trade"] == pytest.approx(sum(
        g["imports"] * g["all_three_share"] for g in result["imports"]["groups"] if g.get("list_share")))
    assert summary["counted_twice"] > summary["listed_trade"]
    # Two lists of the same three give a smaller union in Metals: the third adds its goods on no other list.
    two = analysis.analyse(store, "CHN", list_heading="9903.82.02", second_list="9903.94.05", draws=100)
    alone = next(g for g in two["imports"]["groups"] if g["group"] == "Metals")["list_share"]
    assert metals["list_share"] == pytest.approx(alone + row["parts"][(2,)]["share"], abs=1e-6)


def test_a_third_list_must_differ_and_form_a_stored_set(store):
    from tariffatlas import analysis
    with pytest.raises(ValueError, match="Choose three different product lists"):
        analysis.analyse(store, "CHN", list_heading="9903.82.02", second_list="9903.94.05",
                         third_list="9903.82.02", draws=100)
    with pytest.raises(ValueError, match="name no good of China in common"):
        analysis.analyse(store, "CHN", list_heading="9903.82.02", second_list="9903.94.05",
                         third_list="9903.91.03", draws=100)


def test_the_country_page_offers_a_third_list_and_cites_the_rule_on_all_three(browser):
    page = browser.text("/country/CHN?list=9903.82.02&list2=9903.94.05&list3=9903.88.03")
    triple = page[page.index('id="list-triple"'):]
    assert 'href="https://hts.usitc.gov/search?query=9903.88.03"' in triple
    assert "heading 9903.94.05 + heading 9903.88.03; heading 9903.82.02 is not charged" in triple
    assert "A and B: both add; A and C: B only; B and C: both add" in triple and "list_triple_overlap.csv" in triple
    assert '<option value="9903.88.03" selected>' in page[page.index('name="list3"'):]
    assert "<th>On all three</th>" in page
    rows = browser.rows("/export/analysis/CHN.csv?list=9903.82.02&list2=9903.94.05&list3=9903.88.03")
    metals = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Metals")
    assert (metals["third_list_heading"], metals["all_three_points"]) == ("9903.88.03", "50.0")
    # With two lists only the third list is offered, not chosen; with one list it is not offered at all.
    two = browser.text("/country/CHN?list=9903.82.02&list2=9903.94.05")
    assert 'name="list3"' in two and 'id="list-triple"' not in two
    assert 'name="list3"' not in browser.text("/country/CHN?list=9903.82.02")

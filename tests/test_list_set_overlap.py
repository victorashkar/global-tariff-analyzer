"""The dbt mart list_set_overlap on a refresh made by hand: four lists, one partner, five codes.

In number order, so that the bits of the parts are:

    bit 1  T  heading 9903.74.08  +25%  parts of medium- and heavy-duty vehicles (note 38(i))
    bit 2  M  heading 9903.82.02  +50%  metals (note 16(c))
    bit 4  L  heading 9903.88.03  +25%  section 301 list 3, China only (note 20(f))
    bit 8  C  heading 9903.94.05  +25%  car parts (note 33(g))

All four reach China. As in the real notes 33(f) and 38, car parts and truck parts are "not subject to" the metals
duty (lists.csv not_subject_to 9903.82.02), and the seed stacking_rules has Proclamation 10984, clause (12): a part on
both the truck and the car parts list pays one of the two duties.

    code    lines of the schedule                    T names        M names          L names         C names
    720810  7208.10.15, 7208.10.30                   nothing        7208 (both)      7208.10.15      nothing
    732690  7326.90.10, 7326.90.86 with the          7326.90.8688   7326.90.86 (all) 7326.90 (all)   7326.90.8610,
            statistical lines .10 .30 .88 .90                                                        7326.90.8688
    870899  8708.99.68, 8708.99.81                   8708 (all)     8708.99.68       8708.99.81      8708.99 (both)
    870830  8708.30.10, 8708.30.50                   8708 (all)     nothing          8708.30.10      nothing
    401110  4011.10.10, 4011.10.50                   4011.10.10     nothing          nothing         4011.10.10

Each unit's part is the sum of the bits of the lists that name it:

    7208.10.15  M L      2+4   = 6      7326.90.86.10  M L C    2+4+8   = 14     8708.99.68  T M C  1+2+8 = 11
    7208.10.30  M        2              7326.90.86.30  M L      2+4     = 6      8708.99.81  T L C  1+4+8 = 13
    7326.90.10  L        4              7326.90.86.88  T M L C  1+2+4+8 = 15     8708.30.10  T L    1+4   = 5
                                        7326.90.86.90  M L      2+4     = 6      8708.30.50  T      1
    4011.10.10  T C      1+8   = 9      4011.10.50     on no list

China's 2023 imports: 720810 $1,000, 732690 $800, 870899 $5,000, 870830 $2,000, 401110 $600. A code's trade is split
evenly over its subheadings and a subheading's over its statistical lines (7326.90.86.88 weighs 1/2 x 1/4 = 1/8):

    Metals          part 2 (M)          500   (7208.10.30)
                    part 4 (L)          400   (7326.90.10)
                    part 6 (M L)        700   (7208.10.15 500, 7326.90.86.30 100, .90 100)
                    part 14 (M L C)     100   (7326.90.86.10)
                    part 15 (all four)  100   (7326.90.86.88)        five parts 1,800 = union = imports
    Transportation  part 1 (T)        1,000   (8708.30.50)
                    part 5 (T L)      1,000   (8708.30.10)
                    part 11 (T M C)   2,500   (8708.99.68)
                    part 13 (T L C)   2,500   (8708.99.81)           four parts 7,000 = union = imports
    Plastic or Rubber part 9 (T C)      300   (4011.10.10)           union 300 of imports 600

What a good in each part pays, the pair rules folded over its lists:

    part 1, 2, 4      one list                         25, 50, 25
    part 5   T L      both add                         25 + 25 = 50
    part 6   M L      both add                         50 + 25 = 75
    part 9   T C      one of the two (clause (12))     25
    part 11  T M C    M left out by T and by C; T and C one of the two                         25
    part 13  T L C    T and C one of the two, L on top: 'one of two, plus the others'          25 + 25 = 50
    part 14  M L C    M left out by C; L and C add: 'the others add'                            25 + 25 = 50
    part 15  all four M left out; T and C one of the two, L on top                              50

so with column 1 at zero China pays on the four lists

    Metals          500 x 50% + 400 x 25% + 700 x 75% + 100 x 50% + 100 x 50%   =   975
    Transportation  1,000 x 25% + 1,000 x 50% + 2,500 x 25% + 2,500 x 50%       = 2,625
    Plastic or Rubber 300 x 25%                                                 =    75
                                                                                  -----
                                                                                  3,675

where each list on its own would charge T 7,400 x 25% + M 3,900 x 50% + L 4,800 x 25% + C 5,500 x 25% = 6,375:
the goods on two, three or four lists counted again, and the metals duty on goods the car and truck parts notes keep
out of it.
"""
import csv
import json

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)
from test_list_pair_overlap import METALS, PARTS, write_refresh  # noqa: E402
from test_list_triple_overlap import PROGRAM_301, SECTION_301   # noqa: E402

from tariffatlas import list_sets                               # noqa: E402
from tariffatlas.paths import DATA                              # noqa: E402

TRUCK_PARTS = {"htsno": "9903.74.08",
               "description": "Medium- and heavy-duty vehicle parts, as provided for in subdivision (i) of U.S. note 38 "
                              "to this subchapter.",
               "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
               "countries": [], "url": ""}
PROGRAM_TRUCKS = {"id": "s232-trucks", "name": "Medium- and heavy-duty vehicles, parts and buses",
                  "ranges": [["9903.74.01", "9903.74.11"]], "status": "in force",
                  "evidence": [{"document": "2026-00004", "quote": "shall apply"}]}
LINES = ["7208.10.15", "7208.10.30", "7326.90.10", "7326.90.86", "7326.90.86.10", "7326.90.86.30", "7326.90.86.88",
         "7326.90.86.90", "8708.99.68", "8708.99.81", "8708.30.10", "8708.30.50", "4011.10.10", "4011.10.50"]
TRADE = [("CHN", 2023, "720810", 1000), ("CHN", 2023, "732690", 800), ("CHN", 2023, "870899", 5000),
         ("CHN", 2023, "870830", 2000), ("CHN", 2023, "401110", 600)]
CODES = [("38i", "9903.74.08", "(i) Parts", "7326.90.8688"),
         ("38i", "9903.74.08", "(i) Parts", "8708"),
         ("38i", "9903.74.08", "(i) Parts", "4011.10.10"),
         ("16c", "9903.82.02", "(iii) Articles of steel", "7208"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "7326.90.86"),
         ("16c", "9903.82.02", "(iv) Derivative steel articles", "8708.99.68"),
         ("20f", "9903.88.03", "List 3", "7208.10.15"),
         ("20f", "9903.88.03", "List 3", "7326.90"),
         ("20f", "9903.88.03", "List 3", "8708.99.81"),
         ("20f", "9903.88.03", "List 3", "8708.30.10"),
         ("33g", "9903.94.05", "(g) Parts", "7326.90.8610"),
         ("33g", "9903.94.05", "(g) Parts", "7326.90.8688"),
         ("33g", "9903.94.05", "(g) Parts", "8708.99"),
         ("33g", "9903.94.05", "(g) Parts", "4011.10.10")]
FOUR = "9903.74.08 9903.82.02 9903.88.03 9903.94.05"
POINTS = {"9903.74.08": 25.0, "9903.82.02": 50.0, "9903.88.03": 25.0, "9903.94.05": 25.0}


def write_four(folder):
    """The two-list refresh of tests/test_list_pair_overlap.py with list 3 and the truck parts as the third and
    fourth headings, and this module's lines, codes and trade."""
    write_refresh(folder)
    programs = json.loads((folder / "programs.json").read_text()) + [PROGRAM_301, PROGRAM_TRUCKS]
    (folder / "programs.json").write_text(json.dumps(programs))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"},
                                                               "headings": [TRUCK_PARTS, METALS, SECTION_301, PARTS]}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [],
                    "general": "Free" if len(code) == 10 else "", "special": "", "other": ""}) + "\n"
        for code in LINES))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "38i,9903.74.08,38,(i),Parts of medium- and heavy-duty vehicles,Heading 9903.74.08 applies to parts.,,"
        "9903.82.02,,,\n"
        "16c,9903.82.02,16,(c)(i)-(v),Articles of steel,Headings 9903.82.02 apply to the following lists.,,,,,\n"
        "20f,9903.88.03,20,(f),List 3,Heading 9903.88.03 applies to the products of list 3.,,,,,\n"
        "33g,9903.94.05,33,(g),Parts of passenger vehicles,Heading 9903.94.05 applies to parts.,,9903.82.02,,,\n")
    (folder / "hts" / "list_codes.csv").write_text("list_key,heading,title,entry,hts_prefix\n" + "".join(
        "%s,%s,%s,%s,%s\n" % (key, heading, title, entry, entry.replace(".", ""))
        for key, heading, title, entry in CODES))
    (folder / "comtrade" / "us_imports_hs6.csv").write_text(
        "partner,year,hs6,value_usd\n" + "".join("%s,%d,%s,%d\n" % row for row in TRADE))
    return folder


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("sets")
    warehouse.record(write_four(root / "data"), root / "history")
    return root


@pytest.fixture(scope="module")
def four(built):
    return {(r["product_group"], int(r["mask"])): r for r in read(built / "history" / "list_set_overlap.csv")
            if r["list_set"] == FOUR}


def test_the_parts_of_the_four_lists_match_the_hand_count_to_the_dollar(four):
    got = {key: float(r["part_usd"]) for key, r in four.items()}
    assert got == {("Metals", 2): 500.0, ("Metals", 4): 400.0, ("Metals", 6): 700.0, ("Metals", 14): 100.0,
                   ("Metals", 15): 100.0,
                   ("Transportation", 1): 1000.0, ("Transportation", 5): 1000.0, ("Transportation", 11): 2500.0,
                   ("Transportation", 13): 2500.0,
                   ("Plastic or Rubber", 9): 300.0}
    assert {key: four[key]["part"] for key in [("Metals", 15), ("Transportation", 11)]} == {
        ("Metals", 15): FOUR, ("Transportation", 11): "9903.74.08 9903.82.02 9903.94.05"}
    assert {(g, float(r["imports_usd"]), float(r["union_usd"])) for (g, _), r in four.items()} == {
        ("Metals", 1800.0, 1800.0), ("Transportation", 7000.0, 7000.0), ("Plastic or Rubber", 600.0, 300.0)}
    assert {r["lists"] for r in four.values()} == {"4"}


def test_the_parts_add_up_to_the_union_and_none_is_negative(built):
    rows = read(built / "history" / "list_set_overlap.csv")
    sums = {}
    for r in rows:
        assert float(r["part_usd"]) >= 0
        key = r["list_set"], r["product_group"]
        sums[key] = sums.get(key, 0.0) + float(r["part_usd"])
        assert float(r["union_usd"]) <= float(r["imports_usd"])
    assert all(abs(total - next(float(r["union_usd"]) for r in rows if (r["list_set"], r["product_group"]) == key))
               < 0.005 for key, total in sums.items())


def test_what_each_part_pays_is_the_pair_rules_folded_over_its_lists(four):
    rules = {mask: (r["on_part"], r["charged_headings"], r["one_of"], r["part_points"])
             for (group, mask), r in four.items()}
    assert rules == {
        1: ("one only", "9903.74.08", "", "25.0"),
        2: ("one only", "9903.82.02", "", "50.0"),
        4: ("one only", "9903.88.03", "", "25.0"),
        5: ("all add", "9903.74.08 9903.88.03", "", "50.0"),
        6: ("all add", "9903.82.02 9903.88.03", "", "75.0"),
        9: ("one of the two", "9903.74.08 9903.94.05", "9903.74.08 9903.94.05", "25.0"),
        11: ("one of the two", "9903.74.08 9903.94.05", "9903.74.08 9903.94.05", "25.0"),
        13: ("one of two, plus the others", "9903.74.08 9903.88.03 9903.94.05", "9903.74.08 9903.94.05", "50.0"),
        14: ("the others add", "9903.88.03 9903.94.05", "", "50.0"),
        15: ("one of two, plus the others", "9903.74.08 9903.88.03 9903.94.05", "9903.74.08 9903.94.05", "50.0")}


def test_chinas_duty_on_the_four_lists_worked_by_hand(four):
    duty = sum(float(r["part_usd"]) * float(r["part_points"]) / 100 for r in four.values())
    assert round(duty, 2) == 3675.00
    each_alone = 7400 * 0.25 + 3900 * 0.50 + 4800 * 0.25 + 5500 * 0.25
    assert each_alone == 6375.0
    # Each list's dollars are the parts it is in added up: T is in parts 1, 5, 9, 11, 13 and 15.
    headings = FOUR.split()
    on_list = {h: sum(float(r["part_usd"]) for (_, mask), r in four.items() if h in list_sets.members(mask, headings))
               for h in headings}
    assert on_list == {"9903.74.08": 7400.0, "9903.82.02": 3900.0, "9903.88.03": 4800.0, "9903.94.05": 5500.0}


def test_the_python_fold_gives_the_marts_rule_for_every_part(built, four):
    rules = {(r["heading_a"], r["heading_b"]): r["on_both"] for r in read(built / "data" / "list_sets" /
                                                                           "pair_rules.csv")}
    headings = FOUR.split()
    for (_, mask), row in four.items():
        rule = list_sets.fold(list_sets.members(mask, headings), rules)
        assert (rule["on_part"], " ".join(rule["charged"]), " ".join(rule["one_of"])) == (
            row["on_part"], row["charged_headings"], row["one_of"])
        effective = {h: POINTS[h] for h in list_sets.members(mask, headings)}
        assert list_sets.points(rule, effective) == float(row["part_points"])


def test_the_smaller_sets_of_the_four_are_the_pair_and_triple_marts_own(built):
    """Every set of three of the four is in list_triple_overlap and its parts are the same dollars."""
    sets = read(built / "history" / "list_set_overlap.csv")
    triples = read(built / "history" / "list_triple_overlap.csv")
    names = {1: "a_only", 2: "b_only", 4: "c_only", 3: "ab_only", 5: "ac_only", 6: "bc_only", 7: "abc"}
    compared = 0
    for t in triples:
        key = " ".join((t["heading_a"], t["heading_b"], t["heading_c"]))
        parts = {int(r["mask"]): float(r["part_usd"]) for r in sets
                 if r["list_set"] == key and r["product_group"] == t["product_group"]}
        assert {m: float(t[n + "_usd"]) for m, n in names.items()} == {m: parts.get(m, 0.0) for m in names}
        compared += 1
    assert compared >= 4
    assert {r["list_set"] for r in sets if r["lists"] == "4"} == {FOUR}


def test_the_spark_inputs_are_written_beside_the_data(built):
    folder = built / "data" / "list_sets"
    units = read(folder / "units.csv")
    assert {u["unit"] for u in units if u["heading"] == "9903.74.08"} == {
        "7326908688", "87089968", "87089981", "87083010", "87083050", "40111010"}
    rules = {(r["heading_a"], r["heading_b"]): r["on_both"] for r in read(folder / "pair_rules.csv")}
    assert rules[("9903.74.08", "9903.94.05")] == "one of the two"
    assert rules[("9903.82.02", "9903.94.05")] == "B only" and rules[("9903.74.08", "9903.82.02")] == "A only"


def test_the_committed_mart_agrees_with_the_pair_and_triple_marts():
    sets = read(DATA / "history" / "list_set_overlap.csv")
    assert {r["lists"] for r in sets} >= {"2", "3", "4"}
    newest = max(r["as_of"] for r in sets)
    pairs = {(r["heading_a"] + " " + r["heading_b"], r["partner"], r["product_group"]): r
             for r in read(DATA / "history" / "list_pair_overlap.csv") if r["as_of"] == newest}
    compared = 0
    by_group = {}
    for r in sets:
        if r["as_of"] == newest:
            by_group.setdefault((r["list_set"], r["partner"], r["product_group"]), {})[int(r["mask"])] = r
    for key, parts in by_group.items():
        if len(key[0].split()) == 2:
            pair = pairs[key]
            got = [float(parts[m]["part_usd"]) if m in parts else 0.0 for m in (1, 2, 3)]
            want = [float(pair[n]) for n in ("a_only_usd", "b_only_usd", "both_usd")]
            assert all(abs(g - w) <= 0.011 for g, w in zip(got, want))
            compared += 1
    assert compared > 1000


# -- the country scenario with four lists -------------------------------------------

CHOSEN = ("9903.94.05", "9903.82.02", "9903.88.03", "9903.74.08")      # car parts, metals, list 3, truck parts


def test_the_store_turns_the_marts_masks_into_the_order_the_lists_were_chosen_in(store):
    rows = [r for r in read(DATA / "history" / "list_set_overlap.csv") if r["partner"] == "CHN"
            and r["list_set"] == FOUR and r["product_group"] == "Metals"]
    rows = [r for r in rows if r["as_of"] == max(x["as_of"] for x in rows)]
    found = store.list_set("CHN", CHOSEN)
    # The mart's bits are in number order (truck parts 1, metals 2, list 3 4, car parts 8); chosen as car parts,
    # metals, list 3, truck parts the roles are 0, 1, 2, 3, so mask 9 (truck and car parts) is roles (0, 3).
    role = {h: CHOSEN.index(h) for h in CHOSEN}
    for r in rows:
        roles = tuple(sorted(role[h] for h in r["part"].split()))
        assert found["groups"]["Metals"]["parts"][roles]["usd"] == float(r["part_usd"])
        assert found["rules"][roles]["charged"] == tuple(sorted(role[h] for h in r["charged_headings"].split()))
    assert found["rules"][(0, 1, 2, 3)] == {"on_part": "one of two, plus the others", "charged": (0, 2, 3),
                                           "one_of": (0, 3)}
    assert store.set_nexts("CHN", CHOSEN[:3]) == ["9903.74.08"]
    assert store.list_set("DEU", CHOSEN) is None                              # list 3 names China only


def test_a_country_scenario_with_four_lists_charges_each_part_its_folded_rule(store):
    """China, Metals, at the headings' own rates (car parts 25, metals 50, list 3 25, truck parts 25, all additive).
    The goods on all four pay car parts + list 3 + truck parts less one of the mutually exclusive car and truck parts:
    25 + 25 + 25 - 25 = 50; metals is left out by both parts lists."""
    from tariffatlas import analysis
    result = analysis.analyse(store, "CHN", list_heading=CHOSEN[0], second_list=CHOSEN[1], third_list=CHOSEN[2],
                              more_lists=[CHOSEN[3]], draws=100)
    found = result["list_set"]
    metals = next(g for g in result["imports"]["groups"] if g["group"] == "Metals")
    points = [25.0, 50.0, 25.0, 25.0]
    for roles, share, rate, _ in metals["set_slices"]:
        assert share == found["groups"]["Metals"]["parts"][roles]["share"]
        assert rate * 100 == list_sets.points(found["rules"][roles], {r: points[r] for r in roles})
    assert metals["all_points"] == 50.0 and metals["all_lists_share"] > 0
    row = found["groups"]["Metals"]
    assert metals["list_share"] == pytest.approx(row["union_usd"] / row["imports_usd"], abs=1e-6)
    # Each part of the three lists is the part of the four without truck parts plus the one with it.
    triple = store.list_triple("CHN", *CHOSEN[:3])["groups"]["Metals"]["parts"]
    for roles, part in triple.items():
        alone = row["parts"].get(roles, {"share": 0.0})["share"]
        with_trucks = row["parts"].get(roles + (3,), {"share": 0.0})["share"]
        assert alone + with_trucks == pytest.approx(part["share"], abs=3e-9)
    # The fourth list adds to the union only its goods on no other of the four.
    three = analysis.analyse(store, "CHN", list_heading=CHOSEN[0], second_list=CHOSEN[1], third_list=CHOSEN[2],
                             draws=100)
    before = next(g for g in three["imports"]["groups"] if g["group"] == "Metals")["list_share"]
    assert metals["list_share"] == pytest.approx(before + row["parts"].get((3,), {"share": 0.0})["share"], abs=1e-6)
    summary = result["list_summary"]
    assert summary["counted_twice"] > summary["listed_trade"] > summary["all_lists_trade"] > 0


def test_a_fourth_list_must_differ_and_form_a_stored_set(store):
    from tariffatlas import analysis
    with pytest.raises(ValueError, match="Choose 4 different product lists"):
        analysis.analyse(store, "CHN", list_heading=CHOSEN[0], second_list=CHOSEN[1], third_list=CHOSEN[2],
                         more_lists=[CHOSEN[1]], draws=100)
    with pytest.raises(ValueError, match="name no good of China in common"):
        analysis.analyse(store, "CHN", list_heading=CHOSEN[0], second_list=CHOSEN[1], third_list=CHOSEN[2],
                         more_lists=["9903.91.03"], draws=100)


def test_the_country_page_takes_a_fourth_list_and_shows_its_parts(browser):
    url = "/country/CHN?list=9903.94.05&list2=9903.82.02&list3=9903.88.03&list4=9903.74.08"
    page = browser.text(url)
    lists = page[page.index('id="list-set"'):]
    assert 'href="https://hts.usitc.gov/search?query=9903.74.08"' in lists and "list_set_overlap.csv" in lists
    assert ("9903.94.05 + 9903.82.02 + 9903.88.03 + 9903.74.08</td><td>one of two, plus the others: heading "
            "9903.94.05 + heading 9903.88.03 + heading 9903.74.08, one of 9903.94.05 and 9903.74.08") in lists
    assert '<option value="9903.74.08" selected>' in page[page.index('name="list4"'):]
    assert "<th>On all 4</th>" in page and "<th>On 3 lists only</th>" in page
    rows = browser.rows("/export/analysis/CHN.csv?list=9903.94.05&list2=9903.82.02&list3=9903.88.03&list4=9903.74.08")
    metals = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Metals")
    assert (metals["more_list_headings"], metals["all_lists_points"]) == ("9903.74.08", "50.0")
    # With three lists the fourth is offered, not chosen.
    three = browser.text("/country/CHN?list=9903.94.05&list2=9903.82.02&list3=9903.88.03")
    assert 'name="list4"' in three and 'id="list-set"' not in three

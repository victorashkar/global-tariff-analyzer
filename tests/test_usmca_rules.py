"""Reading USMCA Annex 4-B into rules, on an excerpt of the stored annex.

tests/data/usmca_annex_4b_excerpt.txt is cut, unchanged, from data/usmca/chapter4_annexes.txt: chapters 1 to 4,
9 and 15, headings 40.01 to 40.06, 73.16 to 73.18, subheadings 8401.10 to 8408.20 and 8459.69 to 8459.70, and
headings 89.01 to 89.03. Each expectation below was read off the printed rule by hand.
"""
import re
from pathlib import Path

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import usmca

EXCERPT = Path(__file__).resolve().parent / "data" / "usmca_annex_4b_excerpt.txt"
STORED = DATA / "usmca" / "chapter4_annexes.txt"


@pytest.fixture(scope="module")
def rules():
    return {(r["first"], r["scope"]): r for r in usmca.parse(EXCERPT.read_text(encoding="utf-8"))}


def rule(rules, first, scope=""):
    return next(r for (code, words), r in rules.items() if code == first and words.startswith(scope))


def test_the_excerpt_is_cut_unchanged_from_the_stored_annex():
    stored = STORED.read_text(encoding="utf-8")
    for block in EXCERPT.read_text(encoding="utf-8").split("\n\n\n"):
        for part in block.split("\n\n"):
            assert part.strip() in stored


def test_a_chapter_shift_with_two_party_specific_exceptions(rules):
    # 04.05  A change to heading 04.05 from any other chapter, except from tariff item 1901.90.aa or 2106.90.dd.
    butter = rule(rules, "0405")
    assert (butter["first"], butter["last"], butter["level"], butter["rvc_role"]) == ("0405", "0405", "heading", "none")
    (only,) = butter["alternatives"]
    assert (only["shift"], only["except_from"], only["parsed"]) == (
        "chapter", [("190190aa", "190190aa"), ("210690dd", "210690dd")], True)
    assert only["text"].startswith("A change to heading 04.05 from any other chapter, except from tariff item 1901.90.aa")


def test_a_range_of_headings_with_an_exception(rules):
    fats = rule(rules, "1501")
    assert fats["last"] == "1518" and fats["chapter"] == "15"
    assert [(a["shift"], a["except_from"]) for a in fats["alternatives"]] == [("chapter", [("3823", "3823")])]


def test_value_content_as_the_other_way_to_qualify(rules):
    # 8402.90: a change from any other heading; or no required change, with 60% (transaction value) or 50% (net cost).
    boiler_parts = rule(rules, "840290")
    assert boiler_parts["rvc_role"] == "alternative"
    shift, value = boiler_parts["alternatives"]
    assert (shift["shift"], shift["rvc_transaction_value"], shift["rvc_net_cost"]) == ("heading", None, None)
    assert (value["shift"], value["rvc_transaction_value"], value["rvc_net_cost"], value["parsed"]) == (None, 60, 50, True)


def test_value_content_in_addition_to_the_shift(rules):
    for first in ("840710", "8903"):
        (only,) = rule(rules, first)["alternatives"]
        assert rule(rules, first)["rvc_role"] == "addition"
        assert (only["shift"], only["rvc_transaction_value"], only["rvc_net_cost"]) == ("heading", 60, 50)


def test_a_narrower_change_allowed_with_value_content(rules):
    # 40.05-40.06: from any other heading except 40.01; or from heading 40.01, whether or not there is also a
    # change from any other heading, with 35% (transaction value) or 25% (net cost).
    rubber = rule(rules, "4005")
    first, second = rubber["alternatives"]
    assert (first["shift"], first["except_from"], first["rvc_transaction_value"]) == ("heading", [("4001", "4001")], None)
    assert (second["shift"], second["also_from"], second["rvc_transaction_value"], second["rvc_net_cost"]) == (
        "heading", [("4001", "4001")], 35, 25)


def test_outside_the_group_and_within_the_group(rules):
    assert rule(rules, "840681")["alternatives"][0]["shift"] == "group"
    cinnamon = rule(rules, "090710")["alternatives"][0]
    assert (cinnamon["shift"], cinnamon["within"]) == ("chapter", "group")


def test_the_rule_in_force_after_a_transitional_one(rules):
    # 73.17 printed a rule "until January 1 2023" (except from heading 73.18), then the one in force since.
    nails = rule(rules, "7317")
    assert len(nails["alternatives"]) == 3 and "73.18" not in nails["text"]
    assert nails["alternatives"][0]["except_from"] == [("7208", "7229"), ("7301", "7326")]
    assert nails["alternatives"][1]["condition"].startswith("provided that at least 70 percent by weight")
    assert (nails["alternatives"][2]["rvc_transaction_value"], nails["alternatives"][2]["rvc_net_cost"]) == (75, 65)
    assert "Beginning on January 1, 2023" in nails["note"]


def test_one_rule_per_scope_with_the_vehicle_footnote(rules):
    light = rule(rules, "840820", "For a compression-ignition internal combustion piston")
    heavy = rule(rules, "840820", "For a good of subheading 8408.20 for use in a heavy truck")
    other = rule(rules, "840820", "For any other good of subheading 8408.20")
    assert [(r["alternatives"][0]["rvc_transaction_value"], r["alternatives"][0]["rvc_net_cost"]) for r in
            (light, heavy, other)] == [(85, 75), (80, 70), (60, 50)]
    assert light["alternatives"][0]["shift"] is None and heavy["alternatives"][0]["shift"] == "heading"
    assert light["vehicle_note"] and not rule(rules, "840290")["vehicle_note"]
    # "under the net cost method" with no "is used" is read too
    passenger = rule(rules, "840731", "For a good of heading 8407.31 through 8407.34 for use in a passenger")
    assert (passenger["alternatives"][0]["rvc_net_cost"], passenger["alternatives"][0]["rvc_transaction_value"]) == (75, None)


def test_words_that_do_not_fit_are_kept_and_marked(rules):
    lathe = rule(rules, "845970aa")
    assert lathe["level"] == "tariff item" and not any(a["parsed"] for a in lathe["alternatives"])
    assert "more than one of the following" in lathe["alternatives"][0]["condition"]
    bay_leaves = rule(rules, "091099")
    assert "thyme, bay leaves, or curry" in bay_leaves["note"]
    assert [a["parsed"] for a in bay_leaves["alternatives"]] == [False, False, False, True]
    assert bay_leaves["alternatives"][0]["applies_to"].startswith("bay leaves, crushed or ground")


def test_every_rule_of_the_excerpt_is_found(rules):
    printed = re.findall(r"^(\d{2}\.\d{2}|\d{4}\.\d{2}(?:\.[a-z]{2})?)\d*(?:\s*[-–]|\s+A change|\s+No|\s+For|\s*$)",
                         EXCERPT.read_text(encoding="utf-8"), re.M)
    # 58 codes or ranges start a rule; 8407.31-8407.34 and 8408.20 have three scopes each, so 62 rules
    assert len({first for first, _ in rules}) == 58 and len(rules) == 62
    assert {usmca.digits(code) for code in printed} == {first for first, _ in rules}


def test_code_ranges_carry_the_level_word_forward():
    text = "heading 51.06 through 51.13, 52.04 through 52.12, 53.10 through 53.11 or Chapter 54 through 55"
    assert usmca.code_ranges(text) == [("5106", "5113"), ("5204", "5212"), ("5310", "5311"), ("54", "55")]
    assert usmca.code_ranges("tariff item 1901.90.aa or 2106.90.dd") == [("190190aa", "190190aa"), ("210690dd", "210690dd")]


def test_the_excerpt_drops_page_furniture_and_mends_split_words():
    page = ("ANNEX 4-A\n(a) text\n4-A-2\nANNEX 4-B\nSection B: Product-Specific Rules of Origin\n"
            "4009.111 A change to subheading 4009.11 from any other he ading, except from\n"
            "1  If the good is for use in a vehicle of Chapter 87, the provisions of the Appendix to this Annex apply.\n"
            "4-B-31\nheading 40.10 through 40.17.\nSection C: Revised Tariff Items (HS 2012)\ntable\n")
    text = usmca.excerpt(page)
    assert "4-A-2" not in text and "If the good" not in text and "table" not in text
    (hose,) = usmca.parse(text)
    assert hose["first"] == "400911" and hose["vehicle_note"]
    assert hose["alternatives"][0]["except_from"] == [("4010", "4017")]


def test_the_stored_annex_gives_the_counts_the_readme_quotes():
    rules = usmca.parse(STORED.read_text(encoding="utf-8"))
    alternatives = [a for r in rules for a in r["alternatives"]]
    assert (len(rules), len(alternatives), sum(a["parsed"] for a in alternatives)) == (1037, 1417, 1239)
    roles = [r["rvc_role"] for r in rules]
    assert (roles.count("none"), roles.count("alternative"), roles.count("addition")) == (748, 269, 20)

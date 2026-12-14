"""USMCA tariff shift, de minimis and value content, worked by hand on rules of the stored annex excerpt.

The goods and their costs are invented; the rules are the annex's own words (tests/data/usmca_annex_4b_excerpt.txt).
Every percentage below is worked out in the comment next to it.
"""
import re
from pathlib import Path

import pytest

from tariffatlas.customs import tariff_shift
from tariffatlas.customs.regional_value import Costs
from tariffatlas.customs.tariff_shift import Material
from tariffatlas.paths import DATA
from tariffatlas.sources import usmca
from tariffatlas.tariff_book import TariffBook

EXCERPT = Path(__file__).resolve().parent / "data" / "usmca_annex_4b_excerpt.txt"


@pytest.fixture(scope="module")
def book():
    book = TariffBook([], {})
    book.add_origin_rules(usmca.parse(EXCERPT.read_text(encoding="utf-8")))
    return book


def assess(book, good, materials, costs, unlisted=0.0):
    return tariff_shift.assess(book, good, [Material(*m) for m in materials], costs, unlisted)


def ways(assessment):
    (rule,) = assessment.rules
    return rule.results


def test_a_heading_shift_that_passes(book):
    # 8402.90 (boiler parts): "A change to subheading 8402.90 from any other heading". Steel of 7308.90 is heading
    # 73.08, not 84.02, so it makes the change; no other material, so de minimis is not needed.
    found = assess(book, "8402.90", [("730890", 3000, "steel structure")], Costs(10000, 3000))
    first = ways(found)[0]
    assert first.status == "meets" and found.verdict == "meets"
    assert first.lines == ["steel structure (7308.90), $3,000: makes the change; 73.08 is another heading than 84.02."]
    assert first.alternative.text == "A change to subheading 8402.90 from any other heading"


def test_a_shift_blocked_by_an_exception(book):
    # 15.01-15.18: "from any other chapter, except from heading 38.23". Fatty acids of 3823.19 change chapter (38, not
    # 15) but are excepted. $1,500 of $10,000 is 15%, over the 10% de minimis, so margarine of 1517.10 fails.
    found = assess(book, "1517.10", [("382319", 1500, "fatty acids")], Costs(10000, 1500))
    (way,) = ways(found)
    assert way.status == "fails" and way.checks[0].passes is False
    assert way.checks[0].reason == "the rule excepts 38.23"
    assert way.failing_value == 1500 and way.de_minimis_limit == 1000
    assert "15.00% of the transaction value $10,000, more than 10% ($1,000)" in way.lines[-1]


def test_a_material_saved_by_de_minimis(book):
    # Boiler parts again, now with a $900 part of 8402.90 itself: it stays in heading 84.02, so it fails the shift.
    # $900 / $10,000 = 9%, no more than 10%: ignored (Article 4.12.1); the good meets the first way.
    found = assess(book, "8402.90", [("730890", 3000, "steel structure"), ("840290", 900, "boiler part")],
                   Costs(10000, 3900))
    first = ways(found)[0]
    assert first.status == "meets" and first.failing_value == 900
    assert [c.saved for c in first.checks] == [False, True]
    assert "worth $900, 9.00% of the transaction value $10,000, no more than 10%" in first.lines[-1]


def test_the_excepted_material_is_saved_by_de_minimis_when_small(book):
    # The same fatty acids at $800: 8% of $10,000. Annex 4-A does not name margarine (15.17): (e) lists goods of
    # 15.01-15.08, 15.12, 15.14 and 15.15, and (k) only materials of the good's own subheading. So de minimis saves it.
    found = assess(book, "1517.10", [("382319", 800, "fatty acids")], Costs(10000, 800))
    assert found.verdict == "meets" and ways(found)[0].checks[0].saved


def test_de_minimis_cannot_save_a_material_over_ten_percent(book):
    # The boiler part at $1,100: 11% of $10,000. The first way fails. The second asks 60% by transaction value:
    # (10,000 - 4,100) / 10,000 = 59% -- not met either.
    found = assess(book, "8402.90", [("730890", 3000, "steel structure"), ("840290", 1100, "boiler part")],
                   Costs(10000, 4100))
    first, second = ways(found)
    assert (first.status, second.status, found.verdict) == ("fails", "fails", "fails")
    assert "11.00% of the transaction value $10,000, more than 10% ($1,000)" in first.lines[-1]
    assert second.tests[0].score.content == pytest.approx(59.0)


def test_de_minimis_cannot_save_a_material_annex_4a_excludes(book):
    # Butter (0405.10) from imported cream (0401.40): both chapter 4, so no change of chapter. $500 is only 5% of
    # $10,000, but Annex 4-A (a) keeps de minimis from materials of 04.01-04.06 in goods of 04.01-04.06. The rule asks
    # no value content, so the butter does not originate though its content by transaction value is 95%.
    found = assess(book, "0405.10", [("040140", 500, "cream")], Costs(10000, 500))
    (way,) = ways(found)
    assert way.status == "fails" and found.verdict == "fails"
    letter, quote = way.checks[0].excluded[0]
    assert letter == "(a)" and quote.startswith("(a) a non-originating material of heading 04.01 through 04.06")
    assert way.lines[0] == "cream (0401.40), $500: does not make the change; chapter 4 is the good's own chapter."


def test_a_rule_that_needs_both_the_shift_and_value_content(book):
    # 89.03 (yachts, motorboats): "A change to heading 89.03 from any other heading, provided there is a regional
    # value content of not less than 60% (transaction value) or 50% (net cost)". Engine 8407.21 and fittings 7326.90
    # both change heading. Net cost = 9,000 - 1,000 = 8,000.
    costs = dict(total_cost=9000, excluded_costs=1000)
    short = assess(book, "8903.92", [("840721", 3000, "engine"), ("732690", 1500, "fittings")],
                   Costs(10000, 4500, **costs))
    # (10,000 - 4,500) / 10,000 = 55% < 60%; (8,000 - 4,500) / 8,000 = 43.75% < 50%
    (way,) = ways(short)
    assert all(c.passes for c in way.checks) and way.status == "fails"
    assert [round(t.score.content, 2) for t in way.tests] == [55.0, 43.75]
    enough = assess(book, "8903.92", [("840721", 3000, "engine"), ("732690", 500, "fittings")],
                    Costs(10000, 3500, **costs))
    # (10,000 - 3,500) / 10,000 = 65% >= 60%; (8,000 - 3,500) / 8,000 = 56.25% >= 50%
    assert enough.verdict == "meets" and [round(t.score.content, 2) for t in ways(enough)[0].tests] == [65.0, 56.25]


def test_value_content_is_waived_when_all_imports_are_ten_percent_or_less(book):
    # Article 4.12.3: $800 of non-originating materials is 8% of $10,000, so the 60% test is not needed.
    found = assess(book, "8903.92", [("840721", 800, "engine")], Costs(10000, 800))
    assert found.verdict == "meets" and ways(found)[0].tests == []
    assert "(Article 4.12.3)" in ways(found)[0].lines[-1]


def test_failing_the_shift_but_originating_by_value_content(book):
    # Boiler parts with a $2,000 part of 8402.90: 20%, too much for de minimis, so the first way fails; the second
    # asks no change and 60%: (10,000 - 3,000) / 10,000 = 70%.
    found = assess(book, "8402.90", [("730890", 1000, "steel structure"), ("840290", 2000, "boiler part")],
                   Costs(10000, 3000))
    first, second = ways(found)
    assert (first.status, second.status, found.verdict) == ("fails", "meets", "meets")
    assert second.lines[0].endswith("needs no change; this way asks for regional value content instead.")


def test_materials_without_a_code_count_against_de_minimis(book):
    # VNM $3,500, of which $3,000 is steel of 7308.90 and $500 has no code: 5% of $10,000, so it is ignored.
    found = assess(book, "8402.90", [("730890", 3000, "steel structure")], Costs(10000, 3500), unlisted=500)
    first = ways(found)[0]
    assert first.status == "meets" and first.failing_value == 500
    # Butter: Annex 4-A names goods of 04.05, so a material with no code cannot be saved.
    butter = assess(book, "0405.10", [], Costs(10000, 200), unlisted=200)
    assert butter.verdict == "fails" and "must be known" in ways(butter)[0].lines[-1]


def test_rules_for_parts_of_a_code_are_tested_one_by_one(book):
    # 8408.20 (diesel engines): 85% for a light truck with no change asked, 80% with a change of heading for a heavy
    # truck, 60% otherwise. Parts of 8409.91 worth $3,000 of $10,000 give 70%: only the third scope is met.
    found = assess(book, "8408.20", [("840991", 3000, "parts")], Costs(10000, 3000))
    assert [r.verdict for r in found.rules] == ["fails", "fails", "meets"] and found.verdict == "depends"
    assert all(r.rule.vehicle_note for r in found.rules)


def test_a_condition_or_a_described_good_is_left_to_the_reader(book):
    # 73.17, second way: from headings 72.08-72.29 or 73.01-73.26 "provided that at least 70 percent by weight of
    # the materials ... is originating". Wire of 7217.10 is allowed by code, but the weight test is not checked.
    found = assess(book, "7317.00", [("721710", 2000, "wire")], Costs(10000, 2000))
    first, second, third = ways(found)
    assert (first.status, second.status) == ("fails", "unchecked")
    assert "at least 70 percent by weight" in second.caveats[0]
    # third way: no change, 75% by transaction value: (10,000 - 2,000) / 10,000 = 80%
    assert third.status == "meets" and found.verdict == "meets"


def test_a_way_the_program_cannot_read_is_quoted_not_applied(book):
    found = assess(book, "8459.70", [("730890", 500)], Costs(10000, 500))
    (item,) = found.item_rules
    assert item.printed == "8459.70.aa" and not item.alternatives[0].parsed
    assert found.rules[0].rule.printed == "8459.70"


def test_textile_goods_get_no_de_minimis_by_value(store):
    # 6103.29 (ensembles of other textiles), from the full stored annex: chapter 52 cotton fabric is excepted.
    found = tariff_shift.assess(store.book, "6103.29", [Material("520812", 300, "cotton fabric")], Costs(10000, 300))
    (way,) = ways(found)
    # $300 is 3% of $10,000, which de minimis by value would forgive; a textile good is weighed instead, and no weight
    # was given (tests/test_textile_de_minimis.py weighs a shirt).
    assert way.status == "fails" and way.lines[-1].startswith(
        "De minimis by weight (Article 4.12.4 sends a textile or apparel good to Article 6.1.3): give the weight")


def test_a_rule_on_a_subheading_wins_over_its_heading_range(store):
    # 1901.10 has its own rule (from any other chapter) beside its tariff item 1901.10.aa.
    (rule,) = store.book.origin_rules("1901.10.00")
    assert rule.printed == "1901.10"
    # Given with 6 digits, the good may or may not be the item: its rule is listed, not applied.
    assert [(r.printed, applies) for r, applies, _ in store.book.origin_item_rules("190110")] == [("1901.10.aa", False)]


def test_every_annex_4a_quote_is_in_the_stored_annex():
    stored = re.sub(r"\s+", " ", (DATA / "usmca" / "chapter4_annexes.txt").read_text(encoding="utf-8"))
    typed = (Path(tariff_shift.__file__).parent.parent / "sql" / "usmca_de_minimis.sql").read_text(encoding="utf-8")
    quotes = set(re.findall(r"'(\([a-k]\) [^']+)'", typed))
    assert sorted(q[:3] for q in quotes) == ["(%s)" % letter for letter in "abcdefghijk"]
    assert all(q in stored for q in quotes)


@pytest.mark.parametrize("text,message", [
    ("7308.90", "write the code and the value"), ("73, 100", "HTS code of 6, 8 or 10 digits"),
    ("7308.90, ten", "is not a number"), ("7308.90, -5", "zero or more")])
def test_bad_material_lines_are_named(text, message):
    with pytest.raises(tariff_shift.ShiftError, match=message):
        tariff_shift.read_materials("\n" + text)

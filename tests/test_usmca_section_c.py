"""USMCA Annex 4-B Section C (which US lines each Party-specific tariff item stands for), the item's rule applied
to the good's US line, and accumulation, worked by hand. The same fork-lift truck through the workbook's formulas is
in tests/test_origin_workbook.py.

The rows checked by hand were read off the pages of the Chapter 4 PDF (4-B-182, 4-B-189 and 4-B-192) and are
the same in data/usmca/annex_4b_section_c.txt. The fork-lift truck is invented; its arithmetic is in the
comments and in docs/HOW_IT_WORKS.md.
"""
import re
from urllib.parse import urlencode

import pytest

from tariffatlas.customs import tariff_shift
from tariffatlas.customs.regional_value import Costs
from tariffatlas.customs.tariff_shift import Material
from tariffatlas.paths import DATA
from tariffatlas.sources import usmca
from tariffatlas.web import origin_pages

STORED = DATA / "usmca" / "annex_4b_section_c.txt"
ARTICLES = DATA / "usmca" / "articles_4_11_4_12.txt"


@pytest.fixture(scope="module")
def items():
    return {i["printed"]: i for i in usmca.parse_section_c(STORED.read_text(encoding="utf-8"))}


def printed(item, party):
    return [line["printed"] + (" (ex.)" if line["partial"] else "") for line in item[party]]


def test_the_row_count_is_the_number_of_item_rows_in_the_stored_text(items):
    text = STORED.read_text(encoding="utf-8")
    # A row of the table starts with its item in the first column (some pages are indented by five spaces).
    rows = re.findall(r"(?m)^\s{0,6}(\d{4}\.\d{2}\.[a-z]{2})\s{2,}", text)
    assert len(rows) == len(set(rows)) == len(items) == 140
    assert list(items) == rows
    # 26 pages, 4-B-182 to 4-B-207, as printed at the foot of each page.
    pages = re.findall(r"(?m)^\s*4-\s*B-(\d+)\s*$", text)
    assert text.count("\f") == 25 and pages == [str(n) for n in range(182, 208)]


def test_three_rows_read_by_hand(items):
    # 4-B-182: 1901.10.aa, one Canadian line, six US lines, one Mexican line.
    milk = items["1901.10.aa"]
    assert printed(milk, "canada") == ["1901.10.20"]
    assert printed(milk, "usa") == ["1901.10.05", "1901.10.15", "1901.10.30", "1901.10.35", "1901.10.40", "1901.10.45"]
    assert printed(milk, "mexico") == ["1901.10.01"]
    assert milk["description"] == "Containing over 10 percent by weight of milk solids"
    # 4-B-189: 7407.29.aa prints its Canadian lines above its own row, two of them marked "ex.".
    copper = items["7407.29.aa"]
    assert printed(copper, "canada") == ["7407.29.21 (ex.)", "7407.29.29 (ex.)", "7407.29.90"]
    assert printed(copper, "usa") == ["7407.29.16"] and printed(copper, "mexico") == ["7407.29.02", "7407.29.03"]
    assert copper["description"] == "Hollow profiles"
    # 4-B-192: the fork-lift trucks of the worked example; one US line, two Mexican lines.
    forklift = items["8427.10.aa"]
    assert (printed(forklift, "canada"), printed(forklift, "usa"), printed(forklift, "mexico")) == (
        ["8427.10.10"], ["8427.10.40"], ["8427.10.01", "8427.10.02"])
    assert forklift["description"] == "Rider-type, counterbalanced fork-lift trucks"


def test_headings_above_a_row_and_references_to_another_item(items):
    # "Fruit or vegetable juices, fortified with minerals or vitamins:" heads 2202.90.aa and .bb, not .cc.
    assert items["2202.90.aa"]["description"] == ("Fruit or vegetable juices, fortified with minerals or vitamins: "
                                                  "Of any single fruit or vegetable")
    assert items["2202.90.cc"]["description"] == "Beverages containing milk"
    assert items["7321.90.bb"]["description"].startswith("Parts: Of stoves or ranges (other than portable): Top surface")
    # 8414.59.aa sends Canada and Mexico to 8414.80.aa; the US has a line of its own.
    turbo = items["8414.59.aa"]
    assert (printed(turbo, "canada"), printed(turbo, "usa")) == (["see 8414.80.aa"], ["8414.59.30"])


def test_every_item_a_rule_names_is_in_the_table_but_three(items):
    # The three have their lines from HTSUS General Note 11 instead (tests/test_section_c_supplement.py).
    rules_text = usmca.annex_4b((DATA / "usmca" / "chapter4_annexes.txt").read_text(encoding="utf-8"))
    named = {usmca.digits(c) for c in re.findall(r"\d{4}\.\d{2}\.[a-z]{2}", rules_text)}
    table = {i["code"] for i in items.values()}
    # The annex names 8483.50.aa, 8529.90.cc and 8702.90.bb in its rules but gives them no row of the table.
    assert sorted(named - table) == ["848350aa", "852990cc", "870290bb"]
    assert len(named) == 118


def test_the_store_counts_the_table_and_the_lines_renumbered_since_2012(store):
    counts = store.book.origin_item_counts()
    # 236 US lines; 33 of them are no longer lines of the stored schedule (for example 8473.10.20 and 8473.10.40),
    # and the concordance of the change records follows all 33 to 45 lines of today (tests/test_section_c_concordance.py).
    assert counts == {"items": 140, "us_lines": 236, "us_lines_renumbered": 33, "us_lines_followed": 33,
                      "today_lines": 45, "supplement_items": 3, "supplement_us_lines": 8}
    (parts,) = [i for i in store.book.origin_items(code="847310") if i.printed == "8473.10.aa"]
    assert [(l.printed, l.in_schedule) for l in parts.us_lines] == [("8473.10.20", False), ("8473.10.40", False)]
    assert [[s.printed for s in l.today] for l in parts.us_lines] == [["8473.40.21"], ["8473.40.41"]]


def test_articles_4_11_and_4_12_are_stored_word_for_word():
    text = ARTICLES.read_text(encoding="utf-8")
    assert usmca.article_paragraph(text, "4.11", 2) == (
        "Each Party shall provide that an originating good or material of one or more of the Parties is considered "
        "as originating in the territory of another Party when used as a material in the production of a good in "
        "the territory of another Party.")
    assert usmca.article_paragraph(text, "4.12", 1).endswith("(b) of the total cost of the good, provided that the "
                                                             "good satisfies all other applicable requirements of this Chapter.")


# -- the item's rule applied ------------------------------------------------------------------------------

FORKLIFT = [Material("85015280", 2400, "traction motor"), Material("84312000", 3000, "mast assembly", "US"),
            Material("85076000", 6000, "lithium-ion battery"), Material("73259910", 1200, "cast iron counterweight"),
            Material("40129010", 600, "solid tyres")]
FORKLIFT_COSTS = Costs(30000, 13200, 0, 27000, 1500)


def test_the_item_rule_replaces_the_subheading_rule_for_its_us_line(store):
    found = tariff_shift.assess(store.book, "8427.10.40", FORKLIFT, FORKLIFT_COSTS)
    assert found.item.printed == "8427.10.aa" and [r.rule.printed for r in found.rules] == ["8427.10.aa"]
    first, second = found.rules[0].results
    # Way 1 excepts 85.01 and 8431.20: the motor ($2,400) and the mast ($3,000) fail, $5,400 = 18% of $30,000,
    # over the $3,000 of de minimis (10% of the higher of $30,000 and $27,000).
    assert first.status == "fails" and first.failing_value == 5400 and first.de_minimis_limit == 3000
    # Way 2 allows them but asks 60% by transaction value or 50% by net cost. VNM = 2,400 + 3,000 + 6,000 + 1,200
    # + 600 = 13,200. TV: (30,000 - 13,200) / 30,000 = 56.00%. NC = 27,000 - 1,500 = 25,500:
    # (25,500 - 13,200) / 25,500 = 48.24%. Both short.
    assert second.status == "fails"
    assert [round(t.score.content, 2) for t in second.tests] == [56.0, 48.24]
    assert found.verdict == "fails"


def test_another_line_of_the_subheading_keeps_the_subheading_rule(store):
    # 8427.10.80 (other electric trucks) is not a line of 8427.10.aa: the rule of 8427.10 excepts only 8431.20, so
    # the mast alone fails, $3,000 = 10% of $30,000, which de minimis forgives.
    found = tariff_shift.assess(store.book, "8427.10.80", FORKLIFT, FORKLIFT_COSTS)
    assert found.item is None and [r.rule.printed for r in found.rules] == ["8427.10"]
    assert found.verdict == "meets" and found.rules[0].results[0].failing_value == 3000
    assert [r.printed for r in found.item_rules] == ["8427.10.aa"]


def test_a_material_is_matched_on_the_us_lines_of_an_excepted_item(store):
    # 7321.11.aa (non-portable stoves, US 7321.11.30): "from any other subheading, except from tariff item 7321.90.aa,
    # 7321.90.bb or 7321.90.cc". A cooking chamber of 7321.90.10 is 7321.90.aa's US line: excepted. Other parts of
    # 7321.90.60 are no item's line: another subheading, so the change is made.
    found = tariff_shift.assess(store.book, "7321.11.30", [Material("73219010", 100, "cooking chamber"),
                                                           Material("73219060", 100, "other part")], Costs(1000, 200))
    (way,) = found.rules[0].results
    chamber, part = way.checks
    assert chamber.passes is False and "7321.90.10 is one of its US lines" in chamber.reason
    assert part.passes is True and part.reason == "7321.90 is another subheading than 7321.11"
    # The same part given with 6 digits is matched on the whole subheading, the stricter reading, and says so.
    six = tariff_shift.assess(store.book, "7321.11.30", [Material("732190", 100, "other part")], Costs(1000, 100))
    assert six.rules[0].results[0].checks[0].passes is False
    assert "the whole subheading is taken" in six.rules[0].results[0].checks[0].reason


def test_any_other_tariff_item_means_a_line_outside_the_goods_item(store):
    # 8406.90.bb (turbine blades, US 8406.90.40 and 8406.90.70): "A change to tariff item 8406.90.bb from any other
    # tariff item". A blade blank of 8406.90.70 is in the same item and fails; a rotor of 8406.90.20 (8406.90.aa) passes.
    found = tariff_shift.assess(store.book, "8406.90.40", [Material("84069070", 50, "blade blank"),
                                                           Material("84069020", 50, "rotor")], Costs(1000, 100))
    first = found.rules[0].results[0]
    assert [c.passes for c in first.checks] == [False, True]
    assert "is one of the US lines of tariff item 8406.90.bb" in first.checks[0].reason


@pytest.mark.parametrize("line,party,name", [
    ("8431.20, 3000, mast assembly, US", "US", "mast assembly"), ("8431.20, 3000, mast, Mexico", "MX", "mast"),
    ("8431.20, 3000, CA", "CA", ""), ("8431.20, 3000, steel structure", "", "steel structure")])
def test_a_last_field_marks_the_country_of_origin(line, party, name):
    (m,) = tariff_shift.read_materials(line)
    assert (m.party, m.name) == (party, name)


# -- the page and the workbook ----------------------------------------------------------------------------

def page_text(browser, **extra):
    html = browser.text("/origin?" + urlencode(dict(origin_pages.ITEM_EXAMPLE, **extra)))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_page_names_the_item_and_accumulation_changes_the_verdict(browser):
    without = page_text(browser)
    assert "Party-specific tariff item 8427.10.aa" in without and "Section A(c)" in without
    assert "The good does not meet the product-specific rule" in without
    assert "(30,000 - 13,200) / 30,000 = 56.00%" in without and "(25,500 - 13,200) / 25,500 = 48.24%" in without
    # With accumulation the US mast is originating: VNM 10,200. Way 1: only the motor fails, $2,400 = 8% <= 10%.
    # Way 2: (30,000 - 10,200) / 30,000 = 66.00% and (25,500 - 10,200) / 25,500 = 60.00%.
    accumulated = page_text(browser, accumulate="1")
    assert "The good meets the product-specific rule" in accumulated
    assert "Accumulation (Article 4.11.2): mast assembly (8431.20.00)" in accumulated
    assert "worth $2,400, 8.00% of the transaction value $30,000, no more than 10%" in accumulated
    assert "(30,000 - 10,200) / 30,000 = 66.00%" in accumulated and "(25,500 - 10,200) / 25,500 = 60.00%" in accumulated

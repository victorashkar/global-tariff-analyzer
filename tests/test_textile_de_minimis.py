"""De minimis by weight for a USMCA textile or apparel good (Article 4.12.4, which sends the good to Articles 6.1.2 and
6.1.3 of Chapter 6), worked by hand on an invented knitted cotton shirt and checked on the page, in the CSV export and
in the origin workbook through tests/formula_evaluator.py. The same shirt is worked in docs/HOW_IT_WORKS.md.

The shirt: men's knitted shirt of cotton, US line 6105.10.00, made in Mexico; transaction value $12.00, total cost
$10.00. Its rule (61.05-61.06) asks every non-originating material to come from another chapter, "except from ...
Chapter 54". The knitted body, the component that determines its classification (Chapter 61, Note 1), weighs 200 g.
Non-originating materials: nylon filament yarn of 5402.45 knitted into the body ($0.40) and plastic buttons of 9606.21
($0.30). The buttons change chapter; the nylon is of Chapter 54, excepted, so it fails. Article 6.1.3 lets it be
ignored if it weighs no more than 10% of the component, 20 g:

    16 g of nylon     16 / 200 =  8%  <= 10%   ignored: the shift is met (if the shirt is cut and sewn in the region)
    24 g of nylon     24 / 200 = 12%  >  10%   not ignored: the shirt does not originate
    16 g of spandex   16 / 200 =  8%  <= 10%, but elastomeric content 8% > 7% (14 g): not ignored

The value test of Article 4.12.1 would forgive the nylon at any weight ($0.40 is 3.3% of $12.00); it does not apply.
"""
import csv
import io
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import origin_workbook, tariff_shift
from tariffatlas.customs.regional_value import Costs
from tariffatlas.customs.tariff_shift import Material
from tariffatlas.paths import DATA
from tariffatlas.sources import usmca
from tariffatlas.web import origin_pages

CHAPTER6 = DATA / "usmca" / "chapter6_article_6_1.txt"
ARTICLES = DATA / "usmca" / "articles_4_11_4_12.txt"
SHIRT = "6105.10.00"
SHIRT_COSTS = Costs(12, 0.70, 0, 10, 0.5)
BUTTONS = Material("96062140", 0.30, "plastic buttons")
TEN = "if the total weight of all those fibers or yarns is not more than 10 percent of the total weight of that component"
SEVEN = "of which the total weight of elastomeric content may not exceed 7 percent of the total weight of the component"


def shirt(store, yarn, grams, weight=0.2):
    found = tariff_shift.assess(store.book, SHIRT, [Material(yarn, 0.40, "yarn", "", grams / 1000), BUTTONS],
                                SHIRT_COSTS, weight=weight)
    (rule,) = found.rules
    (way,) = rule.results
    return found, way


def test_the_articles_are_stored_word_for_word():
    text = CHAPTER6.read_text(encoding="utf-8")
    assert usmca.article_paragraph(ARTICLES.read_text(encoding="utf-8"), "4.12", 4) == (
        "With respect to a textile or apparel good, Articles 6.1.2 and 6.1.3 (Rules of Origin and Related Matters) "
        "apply in place of paragraph 1.")
    third = usmca.chapter6_paragraph(text, 3)
    assert third.startswith("A textile or apparel good classified in Chapters 61 through 63 of the Harmonized System "
                            "that contains non-originating fibers or yarns in the component of the good that determines "
                            "the tariff classification of the good")
    assert TEN in third and SEVEN in third
    second = usmca.chapter6_paragraph(text, 2)
    assert "Chapters 50 through 60 or heading 96.19" in second
    assert ("if the total weight of all those materials is not more than 10 percent of the total weight of the good, of "
            "which the total weight of elastomeric content may not exceed 7 percent of the total weight of the good") in second


def test_which_goods_and_which_paragraph():
    assert [tariff_shift.is_textile(c) for c in ("5208210000", "6105100000", "6307909800", "9619000000", "6401100000")] \
        == [True, True, True, True, False]
    assert [tariff_shift.textile_paragraph(c) for c in ("520821", "600110", "610510", "630790", "961900")] == [2, 2, 3, 3, 2]


def test_weights_and_the_elastomeric_mark_are_read_from_the_material_lines():
    nylon, spandex, buttons = tariff_shift.read_materials(
        "5402.45.00, 0.40, nylon filament yarn, 0.016 kg\n5402.44.00, 0.20, spandex, 12 g, MX\n"
        "9606.21.40, 0.30, buttons, horn, elastomeric")
    assert (nylon.name, nylon.weight, nylon.elastomeric) == ("nylon filament yarn", 0.016, False)
    # 5402.44 is the schedule's "Elastomeric" synthetic filament yarn: counted as elastomeric without the mark.
    assert (spandex.weight, spandex.party, spandex.elastomeric) == (0.012, "MX", True)
    assert (buttons.name, buttons.weight, buttons.marked_elastomeric) == ("buttons, horn", None, True)


def test_the_shirt_at_8_percent_originates_by_weight(store):
    found, way = shirt(store, "54024500", 16)
    nylon, buttons = way.checks
    assert nylon.passes is False and buttons.passes is True
    assert way.lines[-1] == (
        "De minimis by weight (Article 4.12.4 sends a textile or apparel good to Article 6.1.3): the materials that do "
        "not make the change weigh 0.016 kg, 8.00% of the 0.2 kg of the component that determines its classification, "
        "no more than 10%, so they are ignored. Article 6.1.3: “" + TEN + "”.")
    # Met but for the rule's condition (cut, or knit to shape, and sewn in the region), which no code can settle.
    assert way.status == "unchecked" and found.verdict == "unchecked" and nylon.saved


def test_the_shirt_at_12_percent_does_not(store):
    found, way = shirt(store, "54024500", 24)
    assert way.status == "fails" and found.verdict == "fails"
    assert way.lines[-1].startswith("De minimis by weight (Article 4.12.4 sends a textile or apparel good to Article "
                                    "6.1.3): the materials that do not make the change weigh 0.024 kg, 12.00% of the "
                                    "0.2 kg of the component that determines its classification, more than 10% (0.02 "
                                    "kg), so they cannot be ignored.")
    assert way.lines[-1].endswith("Article 6.1.3: “" + TEN + "”.")


def test_elastomeric_yarn_over_7_percent_is_refused_the_weight_test_in_the_rules_words(store):
    found, way = shirt(store, "54024400", 16)
    assert way.status == "fails"
    assert way.lines[-1] == (
        "De minimis by weight (Article 4.12.4 sends a textile or apparel good to Article 6.1.3) cannot save yarn "
        "(5402.44.00): the elastomeric content weighs 0.016 kg, 8.00% of the 0.2 kg of the component that determines "
        "its classification, and Article 6.1.3 says “" + SEVEN + "” (7% is 0.014 kg).")


def test_elastomeric_content_within_7_percent_is_counted_in_the_10(store):
    # 4 g of nylon and 12 g of spandex: 16 g = 8% in all, 12 g = 6% elastomeric, both within.
    materials = [Material("54024500", 0.10, "nylon", "", 0.004), Material("54024400", 0.30, "spandex", "", 0.012), BUTTONS]
    (rule,) = tariff_shift.assess(store.book, SHIRT, materials, SHIRT_COSTS, weight=0.2).rules
    (way,) = rule.results
    assert way.status == "unchecked"
    assert "weigh 0.016 kg, 8.00% of the 0.2 kg of the component that determines its classification (elastomeric " \
           "content 0.012 kg, 6.00%, within 7%), no more than 10%" in way.lines[-1]


def test_without_weights_de_minimis_cannot_be_applied(store):
    _, way = shirt(store, "54024500", 16, weight=None)
    assert way.status == "fails" and "give the weight of the component that determines its classification" in way.lines[-1]
    found = tariff_shift.assess(store.book, SHIRT, [Material("54024500", 0.40, "nylon"), BUTTONS], SHIRT_COSTS, weight=0.2)
    assert "no weight was given for nylon (5402.45.00)" in found.rules[0].results[0].lines[-1]


def test_the_page_works_the_shirt(browser):
    html = browser.text("/origin?" + urlencode(origin_pages.TEXTILE_EXAMPLE))
    assert "invented example" in html
    assert "The component that determines its classification weighs 0.2 kg: the materials that do not make the change " \
           "may weigh up to 10% of it, 0.02 kg, of which elastomeric content up to 7%, 0.014 kg." in html
    assert "weigh 0.016 kg, 8.00% of the 0.2 kg of the component" in html and "Article 6.1.3: “" + TEN in html
    heavier = dict(origin_pages.TEXTILE_EXAMPLE, materials=origin_pages.TEXTILE_EXAMPLE["materials"].replace("0.016", "0.024"))
    html = browser.text("/origin?" + urlencode(heavier))
    assert "<strong>The good does not meet the product-specific rule</strong>" in html and "12.00%" in html
    spandex = dict(origin_pages.TEXTILE_EXAMPLE, materials="5402.44.00, 0.40, spandex yarn, 16 g")
    assert "“" + SEVEN + "” (7% is 0.014 kg)" in browser.text("/origin?" + urlencode(spandex))
    rows = browser.rows("/export/origin.csv?" + urlencode(origin_pages.TEXTILE_EXAMPLE))
    (way,) = [r for r in rows if r["method"].startswith("rule 61.05-61.06")]
    assert way["passes"] == "unchecked" and TEN in way["findings"]


def test_a_bad_weight_is_refused(browser):
    html = browser.text("/origin?" + urlencode(dict(origin_pages.TEXTILE_EXAMPLE, weight="heavy")))
    assert 'role="alert"' in html and "weight of the good or component in kg as a number" in html


def workbook(store, **changes):
    result = origin_pages.assess(dict(origin_pages.TEXTILE_EXAMPLE, **changes), store)
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def test_the_workbook_works_the_shirt_by_formula(store):
    book = workbook(store)
    calc = Evaluator(book)
    assert (calc.name("Textile_good"), calc.name("Component_weight")) == (1, 0.2)
    assert calc.name("Way1_Failing_weight") == pytest.approx(0.016)
    assert (calc.name("Way1_Weight_de_minimis_saves"), calc.name("Way1_De_minimis_saves"), calc.name("Verdict")) == \
        (1, 1, "meets")
    sheet = book["Origin check"]
    nylon = next(r for r in range(16, 20) if sheet["A%d" % r].value == "nylon filament yarn")
    # 24 g is 12%: the weight test fails, and the value test (the nylon's $0.40 within $1.20) is not used.
    calc.set("Origin check", "J%d" % nylon, 0.024)
    assert (calc.name("Way1_Weight_de_minimis_saves"), calc.name("Verdict")) == (0, "does not meet")
    assert calc.name("Way1_Failing_value") == pytest.approx(0.40) and calc.name("De_minimis_limit") == pytest.approx(1.2)
    # Back to 16 g, marked elastomeric: 8% of elastomeric content is over the 7%.
    calc.set("Origin check", "J%d" % nylon, 0.016)
    calc.set("Origin check", "K%d" % nylon, 1)
    assert (calc.name("Way1_Failing_elastomeric_weight"), calc.name("Way1_Weight_de_minimis_saves")) == (0.016, 0)
    # A heavier component, 240 g: 16 g is 6.67%, within both limits.
    calc.set_name("Component_weight", 0.24)
    assert (calc.name("Way1_Weight_de_minimis_saves"), calc.name("Verdict")) == (1, "meets")
    # A good outside chapters 50 to 63 takes the value test again.
    calc.set_name("Good_code", "6401100000")
    assert (calc.name("Textile_good"), calc.name("Way1_De_minimis_saves")) == (0, 1)


def test_the_workbooks_weight_inputs_are_named_inputs_and_a_missing_weight_fails(store):
    book = workbook(store, materials="5402.45.00, 0.40, nylon filament yarn\n9606.21.40, 0.30, plastic buttons")
    for name in ("Component_weight", "Weight_de_minimis_percent", "Elastomeric_limit_percent"):
        sheet, ref = next(iter(book.defined_names[name].destinations))
        cell = book[sheet][ref.replace("$", "")]
        assert cell.data_type != "f" and cell.fill.fgColor.rgb.endswith("FFF2CC"), name
    calc = Evaluator(book)
    assert (calc.name("Way1_Failing_without_a_weight"), calc.name("Way1_Weight_de_minimis_saves")) == (1, 0)
    assert calc.name("Verdict") == "does not meet"


def test_the_sources_sheet_quotes_article_6_1(store):
    rows = {r[0].value: r[1].value for r in workbook(store)["Sources"].iter_rows(min_row=3) if r[0].value}
    text = CHAPTER6.read_text(encoding="utf-8")
    assert rows["Article 6.1.3 (De Minimis, Chapter 6): applies to this good"] == usmca.chapter6_paragraph(text, 3)
    assert rows["Article 6.1.2 (De Minimis, Chapter 6)"] == usmca.chapter6_paragraph(text, 2)
    assert rows["Article 4.12.4"].startswith("With respect to a textile or apparel good, Articles 6.1.2 and 6.1.3")

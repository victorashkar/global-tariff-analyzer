"""USMCA Article 4.11.3 applied to the change of classification, worked by hand on the invented boiler part of
docs/HOW_IT_WORKS.md (origin_pages.SUPPLIER_INPUTS_EXAMPLE).

The good: a boiler part of 8402.90 made in Mexico, transaction value $10,000, total cost $9,000 of which $1,000 is
excluded, so net cost $8,000; de minimis forgives 10% of the higher of $10,000 and $9,000, $1,000. Two non-originating
materials: a steel frame from China, 7308.90, $2,000, and a boiler shell, 8402.90, $4,500, machined by a supplier in
Mexico whose block lists its own non-originating materials, both from China: steel plate of 7208.51 ($2,400) and boiler
fittings of 8402.90 ($600), $3,000 together.

The rule of 8402.90: way 1 a change from any other heading; way 2 no change, with 60% by transaction value or 50% by
net cost.

    the shell taken whole       frame 73.08: another heading, passes; shell 84.02: the good's own heading, fails.
                                $4,500 fails, more than $1,000: way 1 not met.
    through its supplier        frame passes; plate 72.08 passes; fittings 84.02 fail, $600 = 6.00% of $10,000,
    (Article 4.11.3)            within $1,000: way 1 met.
    value content               VNM = 2,000 + 3,000 = 5,000: (10,000 - 5,000) / 10,000 = 50.00% < 60%,
                                (8,000 - 5,000) / 8,000 = 37.50% < 50%: way 2 not met.

So the good meets its rule only through its supplier's materials. From a supplier in China nothing changes: the shell
is tested whole, VNM = 6,500 (35.00% and 18.75%), and both ways fail.
"""
import io
import re
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator

from tariffatlas.customs import origin_deck, origin_workbook, tariff_shift
from tariffatlas.paths import DATA
from tariffatlas.sources import usmca
from tariffatlas.web import origin_pages
from tariffatlas.web.origin_pages import SUPPLIER_INPUTS_EXAMPLE, SUPPLIER_INPUTS_OUTSIDE_EXAMPLE

ARTICLE = usmca.article_paragraph((DATA / "usmca" / "articles_4_11_4_12.txt").read_text(encoding="utf-8"), "4.11", 3)


def contents(result):
    return {t.score.method: round(t.score.content, 2) for t in result["tests"]}


def test_lines_under_a_supplier_field_list_the_suppliers_own_materials():
    frame, shell = tariff_shift.read_materials(SUPPLIER_INPUTS_EXAMPLE["materials"])
    assert frame.inputs == () and (shell.supplier, shell.supplier_vnm) == ("MX", 3000)
    assert [(i.code, i.value, i.name, i.bought) for i in shell.inputs] == [
        ("720851", 2400, "steel plate from China", "machined boiler shell (8402.90)"),
        ("840290", 600, "boiler fittings from China", "machined boiler shell (8402.90)")]


@pytest.mark.parametrize("text, message", [
    ("8402.90, 4500, shell\n- 7208.51, 2400, plate", r"line 2: a line starting with - lists a supplier's own"),
    ("- 7208.51, 2400, plate", r"line 1: a line starting with - lists a supplier's own"),
    ("8402.90, 4500, shell, supplier Mexico 3000\n- 7208.51, 2400, plate",
     r"line 1: the supplier's materials listed under it add up to \$2,400, not the \$3,000"),
    ("8402.90, 4500, shell, supplier Mexico 3000\n- 7208.51, 3000, plate, MX",
     r"line 2: a supplier's material listed under a material is one of its non-originating materials"),
    ("8402.90, 4500, shell, supplier Mexico 3000\n- 72, 3000, plate", r"the code of material line 2"),
])
def test_a_suppliers_block_that_does_not_fit_is_refused_by_line(text, message):
    with pytest.raises(tariff_shift.ShiftError, match=message):
        tariff_shift.read_materials(text)


def test_only_a_supplier_in_the_region_under_usmca_has_its_materials_tested():
    frame, shell = tariff_shift.read_materials(SUPPLIER_INPUTS_EXAMPLE["materials"])
    tested, swapped = tariff_shift.through_suppliers("USMCA", [frame, shell])
    assert [m.code for m in tested] == ["730890", "720851", "840290"] and swapped == [shell]
    outside = tariff_shift.read_materials(SUPPLIER_INPUTS_OUTSIDE_EXAMPLE["materials"])
    assert tariff_shift.through_suppliers("USMCA", outside) == (outside, [])
    assert tariff_shift.through_suppliers("KORUS", [frame, shell]) == ([frame, shell], [])


def test_the_mexican_shell_fails_the_change_of_heading_whole_and_its_chinese_materials_make_it(store):
    result = origin_pages.assess(SUPPLIER_INPUTS_EXAMPLE, store)
    shift, before = result["shift"], result["shift_before_4_11_3"]
    assert result["costs"].non_originating == 5000
    assert contents(result) == {"transaction value": 50.0, "net cost": 37.5}
    # Taken whole: the shell fails way 1 at $4,500, way 2 is short of value content.
    way1, way2 = before.rules[0].results
    assert (way1.status, way1.failing_value, way2.status, before.verdict) == ("fails", 4500, "fails", "fails")
    # Through its supplier: only the $600 of fittings fails, within the $1,000 of de minimis.
    way1, way2 = shift.rules[0].results
    assert [(c.material.label, c.passes, c.saved) for c in way1.checks] == [
        ("steel frame from China (7308.90)", True, False), ("steel plate from China (7208.51)", True, False),
        ("boiler fittings from China (8402.90)", False, True)]
    assert (way1.status, way1.failing_value, way1.de_minimis_limit) == ("meets", 600, 1000)
    assert "De minimis: the materials that do not make the change are worth $600, 6.00% of the transaction value " \
           "$10,000, no more than 10%, so they are ignored (Article 4.12.1)." in way1.lines
    assert way1.lines[1].endswith("It is one of the non-originating materials the supplier used in machined boiler "
                                  "shell (8402.90), tested in its place (Article 4.11.3).")
    assert way2.status == "fails" and shift.verdict == "meets"
    assert [m.label for m in shift.swapped] == ["machined boiler shell (8402.90)"]
    assert result["ways_before_after"] == [("8402.90", 1, "fails", "meets"), ("8402.90", 2, "fails", "fails")]
    assert result["article_4_11_3"] == ARTICLE


def test_the_same_shell_from_china_changes_nothing(store):
    result = origin_pages.assess(SUPPLIER_INPUTS_OUTSIDE_EXAMPLE, store)
    shift = result["shift"]
    assert result["shift_before_4_11_3"] is None and shift.swapped == []
    assert [m.label for m in shift.materials] == ["steel frame from China (7308.90)", "machined boiler shell (8402.90)"]
    assert result["costs"].non_originating == 6500
    assert contents(result) == {"transaction value": 35.0, "net cost": 18.75}
    way1, way2 = shift.rules[0].results
    assert (way1.status, way1.failing_value, way2.status, shift.verdict) == ("fails", 4500, "fails", "fails")
    work, = result["supplier_work"]
    assert work.why.endswith("the supplier's materials listed under it are not used.")


def page_text(browser, example):
    html = browser.text("/origin?" + urlencode(example))
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_page_shows_the_materials_tested_before_and_after_and_quotes_the_article(browser):
    html, text = page_text(browser, SUPPLIER_INPUTS_EXAMPLE)
    assert "The good meets the product-specific rule of 8402.90" in text and "This is an invented example" in text
    row = re.search(r'<table class="supplier-inputs">.*?<tbody>\s*<tr>(.*?)</tr>', html, re.S).group(1)
    cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
    assert cells[:4] == ["machined boiler shell (8402.90)", "Mexico", "machined boiler shell (8402.90), $4,500.00",
                         "steel plate from China (7208.51), $2,400.00; boiler fittings from China (8402.90), $600.00"]
    assert "<q>%s</q>" % ARTICLE in row
    assert "Taken whole, the good does not meet its rule; through its suppliers' materials it meets it." in text
    assert "Way 1 of 8402.90: not met with each material taken whole, met through the suppliers' materials." in text
    html, text = page_text(browser, SUPPLIER_INPUTS_OUTSIDE_EXAMPLE)
    assert 'class="supplier-inputs"' not in html
    assert "The good does not meet the product-specific rule of 8402.90" in text


def workbook(store, example):
    result = origin_pages.assess(example, store)
    return result, load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def test_the_workbook_tests_the_suppliers_materials_by_formula_and_flips_with_the_suppliers_country(store):
    _, book = workbook(store, SUPPLIER_INPUTS_EXAMPLE)
    assert book.sheetnames[:4] == ["Origin check", "Supplier inputs", "Way 1", "Way 2"]
    inputs = book["Supplier inputs"]
    assert [[inputs.cell(r, c).value for c in (2, 4, 5, 6, 10)] for r in (5, 6)] == [
        [17, "steel plate from China", "720851", 2400, "='Origin check'!Q17"],
        [17, "boiler fittings from China", "840290", 600, "='Origin check'!Q17"]]
    check = book["Origin check"]
    assert check["A17"].value == "machined boiler shell" and check["Q17"].value == "=IF(AND(E17=0,N17=1),1,0)"
    calc = Evaluator(book)
    assert calc.name("Non_originating_total") == 5000
    assert calc.name("RVC_transaction_value") == pytest.approx(0.5)
    assert calc.name("RVC_net_cost") == pytest.approx(0.375)
    # Way 1: the shell's row is out (P = 0), the plate passes, the fittings fail at $600, within the $1,000.
    assert (calc.name("Way1_Failing_value"), calc.name("Way1_De_minimis_saves"), calc.name("Way1_Met")) == (600, 1, 1)
    assert calc.name("Way2_Met") == 0 and calc.name("Verdict") == "meets"
    way = book["Way 1"]
    shell = next(r for r in range(1, 40) if way["B%d" % r].value == "='Origin check'!B17")
    assert way["P%d" % shell].value == "=1-'Origin check'!Q17"
    assert way["I%d" % shell].value == "=IF(OR(H{0}=1,P{0}=0),0,C{0})".format(shell)
    # A reviewer who types China for the supplier sends the shift back to the shell as a whole: the good fails.
    sheet, _ = calc.names["Good_code"]
    calc.set(sheet, "L17", "CN")
    assert (calc.name("Way1_Failing_value"), calc.name("Way1_Met"), calc.name("Non_originating_total")) == (4500, 0, 6500)
    assert calc.name("Verdict") == "does not meet"


def test_the_workbook_of_the_shell_from_china_fails_and_meets_when_switched_to_mexico(store):
    _, book = workbook(store, SUPPLIER_INPUTS_OUTSIDE_EXAMPLE)
    calc = Evaluator(book)
    assert (calc.name("Way1_Failing_value"), calc.name("Non_originating_total")) == (4500, 6500)
    assert calc.name("Verdict") == "does not meet"
    sheet, _ = calc.names["Good_code"]
    calc.set(sheet, "L17", "MX")
    assert (calc.name("Way1_Failing_value"), calc.name("Non_originating_total")) == (600, 5000)
    assert calc.name("Verdict") == "meets"


def test_no_supplier_inputs_sheet_when_no_supplier_lists_its_materials(store):
    _, book = workbook(store, origin_pages.SUPPLIER_EXAMPLE)
    assert "Supplier inputs" not in book.sheetnames
    assert book["Origin check"]["Q17"].value is None


def deck_slides(store, example):
    result = origin_pages.assess(example, store)
    return [s for s in Presentation(io.BytesIO(origin_deck.origin_deck(store, result))).slides
            if s.shapes.title is not None]


def test_the_brief_has_a_slide_of_the_materials_tested_before_and_after(store):
    slide, = [s for s in deck_slides(store, SUPPLIER_INPUTS_EXAMPLE)
              if s.shapes.title.text_frame.text.startswith("Article 4.11.3 and the tariff shift")]
    assert slide.shapes.title.text_frame.text == ("Article 4.11.3 and the tariff shift: the good meets its rule, does "
                                                  "not meet taken whole")
    table, = [s.table for s in slide.shapes if s.has_table]
    assert [[c.text for c in row.cells] for row in table.rows] == [
        ["Material bought", "Supplier produced it in", "Tested before", "Tested after"],
        ["machined boiler shell (8402.90)", "Mexico", "machined boiler shell (8402.90), 4,500",
         "steel plate from China (7208.51), 2,400; boiler fittings from China (8402.90), 600"]]
    texts = [s.text_frame.text for s in slide.shapes if s.has_text_frame and s != slide.shapes.title]
    assert texts[-1].splitlines() == [
        "Way 1 of 8402.90: not met taken whole, met through the suppliers' materials",
        "Way 2 of 8402.90: not met taken whole, not met through the suppliers' materials"]
    notes = slide.notes_slide.notes_text_frame.text
    assert "Article 4.11.3: “%s”" % ARTICLE in notes
    assert "the materials that do not make the change are worth $600, 6.00% of the transaction value $10,000" in notes


def test_no_such_slide_for_the_shell_from_china(store):
    titles = [s.shapes.title.text_frame.text for s in deck_slides(store, SUPPLIER_INPUTS_OUTSIDE_EXAMPLE)]
    assert "Production in the region, Article 4.11.3: VNM 6,500 to 6,500" in titles
    assert not any(t.startswith("Article 4.11.3 and the tariff shift") for t in titles)

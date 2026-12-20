"""USMCA Article 4.11.3, worked by hand on the invented boiler part of docs/HOW_IT_WORKS.md (origin_pages.SUPPLIER_EXAMPLE).

The good: a boiler part of 8402.90 made in Mexico, transaction value $10,000, total cost $9,000 of which $1,000 is
excluded, so net cost $8,000. Two non-originating materials: a steel frame from China ($2,000) and a boiler shell
machined by a Mexican supplier ($4,500), whose own non-originating materials (imported steel) were worth $1,500.

    without the supplier's figures  VNM = 2,000 + 4,500 = 6,500
                                    TV: (10,000 - 6,500) / 10,000 = 35.00%   NC: (8,000 - 6,500) / 8,000 = 18.75%
    with them (Article 4.11.3)      the shell counts 1,500 in VNM; 4,500 - 1,500 = 3,000 moves out
                                    VNM = 2,000 + 1,500 = 3,500
                                    TV: (10,000 - 3,500) / 10,000 = 65.00%   NC: (8,000 - 3,500) / 8,000 = 56.25%

The rule of 8402.90 asks a change of heading (way 1: the shell stays in 84.02 and is worth more than the $1,000 de
minimis forgives, so way 1 fails) or 60% by transaction value or 50% by net cost (way 2): the good fails without the
supplier's figures and meets way 2 with them. The same shell from a supplier in China changes nothing.
"""
import io
import re
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator
from tariffatlas.customs import origin_deck, origin_workbook, supplier_costs, tariff_shift
from tariffatlas.paths import DATA
from tariffatlas.sources import usmca
from tariffatlas.web import origin_pages
from tariffatlas.web.origin_pages import SUPPLIER_EXAMPLE, SUPPLIER_OUTSIDE_EXAMPLE

ARTICLE = usmca.article_paragraph((DATA / "usmca" / "articles_4_11_4_12.txt").read_text(encoding="utf-8"), "4.11", 3)
WITHOUT_FIGURES = dict(SUPPLIER_EXAMPLE, materials=SUPPLIER_EXAMPLE["materials"].replace(", supplier Mexico 1500", ""))


def contents(result):
    return {t.score.method: round(t.score.content, 2) for t in result["tests"]}


def test_the_article_is_quoted_from_the_stored_text():
    assert ARTICLE == ("Each Party shall provide that production undertaken on a non-originating material in the "
                       "territory of one or more of the Parties may contribute toward the originating status of a good, "
                       "regardless of whether that production was sufficient to confer originating status to the "
                       "material itself.")


@pytest.mark.parametrize("line, supplier, figure, name", [
    ("8402.90, 4500, machined boiler shell, supplier Mexico 1500", "MX", 1500.0, "machined boiler shell"),
    ("8402.90, 4500, shell, supplier CA $1200.50", "CA", 1200.5, "shell"),
    ("8402.90, 4500, shell, supplier United States 0", "US", 0.0, "shell"),
    ("8402.90, 4500, shell, supplier China 1500", "China", 1500.0, "shell"),
    ("8402.90, 4500, shell", "", None, "shell"),
])
def test_a_last_field_gives_the_suppliers_country_and_its_non_originating_materials(line, supplier, figure, name):
    m, = tariff_shift.read_materials(line)
    assert (m.supplier, m.supplier_vnm, m.name, m.value, m.party) == (supplier, figure, name, 4500.0, "")


def test_the_supplier_cannot_have_used_more_than_the_material_is_worth():
    with pytest.raises(tariff_shift.ShiftError, match=r"line 1: the supplier's non-originating materials \(\$5,000\) "
                                                      r"cannot be worth more than the material \(\$4,500\)"):
        tariff_shift.read_materials("8402.90, 4500, shell, supplier Mexico 5000")


def test_the_page_moves_the_work_done_in_mexico_out_of_vnm(store):
    without, result = origin_pages.assess(WITHOUT_FIGURES, store), origin_pages.assess(SUPPLIER_EXAMPLE, store)
    assert without["costs"].non_originating == result["costs_before_4_11_3"].non_originating == 6500
    assert contents(without) == {"transaction value": 35.0, "net cost": 18.75}
    assert without["shift"].verdict == "fails"
    work, = result["supplier_work"]
    assert (work.in_region, work.before, work.after, work.moved) == (True, 4500, 1500, 3000)
    assert result["costs"].non_originating == 3500 and result["costs"].originating == 0
    assert contents(result) == {"transaction value": 65.0, "net cost": 56.25}
    assert {t.score.method: round(t.score.content, 2) for t in result["tests_before_4_11_3"]} == contents(without)
    way1, way2 = result["shift"].rules[0].results
    # The shell is still non-originating: it still fails the change of heading at its full $4,500.
    assert (way1.status, way1.failing_value) == ("fails", 4500)
    assert way2.status == "meets" and result["shift"].verdict == "meets"


def test_a_supplier_outside_the_region_changes_nothing(store):
    without, outside = origin_pages.assess(WITHOUT_FIGURES, store), origin_pages.assess(SUPPLIER_OUTSIDE_EXAMPLE, store)
    work, = outside["supplier_work"]
    assert (work.in_region, work.supplier_words, work.after, work.moved) == (False, "China", 4500, 0)
    assert outside["costs"] == without["costs"]
    assert contents(outside) == contents(without) == {"transaction value": 35.0, "net cost": 18.75}
    assert outside["shift"].verdict == without["shift"].verdict == "fails"


def page_text(browser, example):
    html = browser.text("/origin?" + urlencode(example))
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_page_shows_each_material_before_and_after_and_quotes_the_article_on_the_row_it_changes(browser):
    html, text = page_text(browser, SUPPLIER_EXAMPLE)
    assert "Production in the region on non-originating materials (USMCA Article 4.11.3)" in text
    row = re.search(r'<table class="supplier-work">.*?<tbody>\s*<tr>(.*?)</tr>', html, re.S).group(1)
    cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
    assert cells[:6] == ["machined boiler shell (8402.90)", "Mexico", "$4,500.00", "$1,500.00", "$4,500.00", "$1,500.00"]
    assert "<q>%s</q>" % ARTICLE in row
    assert "VNM of the good $6,500.00 $3,500.00" in text
    assert "(10,000 - 6,500) / 10,000 = 35.00%" in text and "(8,000 - 6,500) / 8,000 = 18.75%" in text
    assert "(10,000 - 3,500) / 10,000 = 65.00%" in text and "(8,000 - 3,500) / 8,000 = 56.25%" in text
    assert "The good meets the product-specific rule" in text and "This is an invented example" in text
    assert "4.11.3) is not traced" not in text and "(4.11.3) is not traced" not in text
    html, text = page_text(browser, SUPPLIER_OUTSIDE_EXAMPLE)
    assert "<q>%s</q>" % ARTICLE not in html            # the row it does not change carries no quote
    assert "outside Canada, Mexico and the United States" in text and "VNM of the good $6,500.00 $6,500.00" in text
    assert "The good does not meet the product-specific rule" in text


def test_the_figures_are_not_used_outside_usmca(store):
    result = origin_pages.assess(dict(SUPPLIER_EXAMPLE, agreement="KORUS", hts="", originating="0"), store)
    assert result["supplier_work"] == [] and result["costs"].non_originating == 6500
    assert result["work_note"].startswith("Article 4.11.3 (production in the region on a non-originating material) is "
                                          "USMCA's; under KORUS the supplier's figures on machined boiler shell")


def test_accumulation_takes_precedence_over_the_suppliers_figures(store):
    # The shell marked as originating in Mexico and accumulated (Article 4.11.2): it leaves VNM whole, and the
    # supplier's figures are not counted again. VNM = 2,000: (10,000 - 2,000) / 10,000 = 80.00%.
    marked = dict(SUPPLIER_EXAMPLE, accumulate="1",
                  materials=SUPPLIER_EXAMPLE["materials"].replace("supplier Mexico 1500", "supplier Mexico 1500, MX"))
    result = origin_pages.assess(marked, store)
    assert result["supplier_work"] == [] and result["costs"].non_originating == 2000
    assert contents(result)["transaction value"] == 80.0


def workbook(store, example):
    result = origin_pages.assess(example, store)
    return result, load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def test_the_workbook_reaches_the_same_content_by_its_formulas(store):
    result, book = workbook(store, SUPPLIER_EXAMPLE)
    calc = Evaluator(book)
    assert (calc.name("Non_originating_before_4_11_3"), calc.name("Supplier_production_moved"),
            calc.name("Non_originating_total")) == (6500, 3000, 3500)
    assert calc.name("RVC_transaction_value") == pytest.approx(0.65)
    assert calc.name("RVC_net_cost") == pytest.approx(0.5625)
    assert calc.name("Verdict") == "meets"
    assert 100 * calc.name("RVC_transaction_value") == pytest.approx(contents(result)["transaction value"])
    assert 100 * calc.name("RVC_net_cost") == pytest.approx(contents(result)["net cost"])
    check = book["Origin check"]
    shell = next(r for r in range(16, 20) if check["A%d" % r].value == "machined boiler shell")
    assert (check["L%d" % shell].value, check["M%d" % shell].value) == ("MX", 1500)
    assert check["O%d" % shell].value == "=IF(AND(E{0}=0,N{0}=1,ISNUMBER(M{0})),MAX(C{0}-M{0},0),0)".format(shell)
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    assert sources["Article 4.11.3 (production in the region on a non-originating material)"] == ARTICLE
    # A reviewer who types another country for the supplier sees the value go back into VNM and the good fail.
    sheet, _ = calc.names["Good_code"]
    calc.set(sheet, "L%d" % shell, "CN")
    assert (calc.name("Supplier_production_moved"), calc.name("Non_originating_total")) == (0, 6500)
    assert calc.name("RVC_transaction_value") == pytest.approx(0.35)
    assert calc.name("RVC_net_cost") == pytest.approx(0.1875)
    assert calc.name("Verdict") == "does not meet"


def test_the_workbook_of_a_supplier_outside_the_region_moves_nothing(store):
    _, book = workbook(store, SUPPLIER_OUTSIDE_EXAMPLE)
    calc = Evaluator(book)
    assert (calc.name("Supplier_production_moved"), calc.name("Non_originating_total")) == (0, 6500)
    assert calc.name("RVC_transaction_value") == pytest.approx(0.35) and calc.name("Verdict") == "does not meet"


def supplier_slide(store, example):
    result = origin_pages.assess(example, store)
    deck = Presentation(io.BytesIO(origin_deck.origin_deck(store, result)))
    slide, = [s for s in deck.slides if s.shapes.title is not None and "4.11.3" in s.shapes.title.text_frame.text]
    table, = [s.table for s in slide.shapes if s.has_table]
    texts = [s.text_frame.text for s in slide.shapes if s.has_text_frame and s != slide.shapes.title]
    return (slide.shapes.title.text_frame.text, [[c.text for c in row.cells] for row in table.rows], texts,
            slide.notes_slide.notes_text_frame.text)


def test_the_brief_shows_vnm_and_the_content_before_and_after(store):
    title, table, texts, notes = supplier_slide(store, SUPPLIER_EXAMPLE)
    assert title == "Production in the region, Article 4.11.3: VNM 6,500 to 3,500"
    assert table[1] == ["machined boiler shell (8402.90)", "Mexico", "4,500", "1,500", "4,500", "1,500"]
    assert table[2] == ["VNM of the good", "", "", "", "6,500", "3,500"]
    assert texts[-1].splitlines() == ["Transaction value: 35.00% before, 65.00% after (threshold 60%)",
                                      "Net cost: 18.75% before, 56.25% after (threshold 50%)",
                                      "$3,000 of production in the region moved out of VNM."]
    assert "Article 4.11.3: “%s”" % ARTICLE in notes
    title, table, texts, _ = supplier_slide(store, SUPPLIER_OUTSIDE_EXAMPLE)
    assert title == "Production in the region, Article 4.11.3: VNM 6,500 to 6,500"
    assert texts[-1].splitlines()[0] == "Transaction value: 35.00% before, 35.00% after (threshold 60%)"


def test_no_slide_without_supplier_figures(store):
    result = origin_pages.assess(WITHOUT_FIGURES, store)
    deck = Presentation(io.BytesIO(origin_deck.origin_deck(store, result)))
    assert not any("4.11.3" in (s.shapes.title.text_frame.text if s.shapes.title is not None else "")
                   for s in deck.slides)
    assert supplier_costs.works("USMCA", result["materials"]) == []

"""The USMCA origin check as an Excel workbook: its tests are formulas over named inputs, worked out by
tests/formula_evaluator.py and checked against the page on the fork-lift truck of docs/HOW_IT_WORKS.md (US line
8427.10.40, Party-specific tariff item 8427.10.aa). Excel and LibreOffice were not available, so the files were
never opened in either."""
import io
import re
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import origin_workbook
from tariffatlas.paths import DATA
from tariffatlas.web import origin_pages

ARTICLES = DATA / "usmca" / "articles_4_11_4_12.txt"


def workbook_for(store, **extra):
    result = origin_pages.assess(dict(origin_pages.ITEM_EXAMPLE, **extra), store)
    return result, load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def test_the_workbook_reaches_the_pages_verdict_and_percentages_by_its_formulas(store):
    for extra, verdict, tv, nc in (({}, "does not meet", 0.56, 12300 / 25500), ({"accumulate": "1"}, "meets", 0.66, 0.6)):
        result, book = workbook_for(store, **extra)
        assert book.sheetnames == ["Origin check", "Way 1", "Way 2", "Items", "Concordance", "Sources"]
        calc = Evaluator(book)
        assert calc.name("Verdict") == verdict
        assert {"fails": "does not meet", "meets": "meets"}[result["shift"].verdict] == verdict
        assert calc.name("RVC_transaction_value") == pytest.approx(tv)
        assert calc.name("RVC_net_cost") == pytest.approx(nc)
        tests = {t.score.method: t.score.content for t in result["shift"].rules[0].results[1].tests}
        assert 100 * calc.name("RVC_transaction_value") == pytest.approx(tests["transaction value"])
        assert 100 * calc.name("RVC_net_cost") == pytest.approx(tests["net cost"])
        assert calc.name("Way1_Failing_value") == result["shift"].rules[0].results[0].failing_value
        assert calc.name("De_minimis_limit") == 3000


def test_the_accumulation_switch_in_the_workbook_moves_the_verdict(store):
    _, book = workbook_for(store)
    calc = Evaluator(book)
    assert (calc.name("Non_originating_total"), calc.name("Way1_Met"), calc.name("Way2_Met")) == (13200, 0, 0)
    calc.set_name("Accumulation", 1)
    assert (calc.name("Non_originating_total"), calc.name("Originating_total")) == (10200, 3000)
    assert (calc.name("Way1_Failing_value"), calc.name("Way1_De_minimis_saves"), calc.name("Way1_Met")) == (2400, 1, 1)
    assert calc.name("Verdict") == "meets"
    # A dearer motor, $3,100, is more than the $3,000 de minimis forgives; way 2 still holds:
    # (30,000 - 10,900) / 30,000 = 63.67%.
    sheet, ref = calc.names["Good_code"]
    motor_row = next(r for r in range(16, 22) if book[sheet]["A%d" % r].value == "traction motor")
    calc.set(sheet, "C%d" % motor_row, 3100)
    assert (calc.name("Way1_Met"), calc.name("Way2_Met"), calc.name("Verdict")) == (0, 1, "meets")
    assert round(100 * calc.name("RVC_transaction_value"), 2) == 63.67


def test_the_workbooks_tests_are_formulas_over_named_inputs(store):
    _, book = workbook_for(store)
    for name in ("Good_code", "Transaction_value", "Total_cost", "Excluded_costs", "Accumulation", "De_minimis_percent",
                 "Way2_Threshold_transaction_value", "Way2_Threshold_net_cost"):
        sheet, ref = next(iter(book.defined_names[name].destinations))
        cell = book[sheet][ref.replace("$", "")]
        assert cell.data_type != "f" and cell.fill.fgColor.rgb.endswith("FFF2CC"), name
    way1 = book["Way 1"]
    motor = next(r for r in range(6, 12) if way1["L%d" % r].value == "the rule excepts 85.01")
    assert way1["E%d" % motor].value == '=IF(OR(LEFT(B{0},6)="843120",LEFT(B{0},6)="848340",LEFT(B{0},4)="8501"),1,0)'.format(motor)
    assert way1["G%d" % motor].value == "=IF(LEFT(B%d,4)<>LEFT(Good_code,4),1,0)" % motor
    assert way1["H%d" % motor].value == "=IF(D{0}=1,1,IF(E{0}=1,0,IF(F{0}=1,1,G{0})))".format(motor)


def test_the_sources_sheet_quotes_the_rule_the_item_and_the_articles(store):
    _, book = workbook_for(store)
    rows = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    annex = re.sub(r"\s+", " ", (DATA / "usmca" / "chapter4_annexes.txt").read_text(encoding="utf-8"))
    rule = rows["Rule 8427.10.aa (Annex 4-B, Section B)"]
    assert rule.startswith("A change to tariff item 8427.10.aa from any other heading, except from subheading 8431.20")
    assert rule in annex
    assert rows["Section C, 8427.10.aa, United States lines"] == "8427.10.40"
    assert rows["Section C, 8427.10.aa, Mexico lines"] == "8427.10.01, 8427.10.02"
    articles = re.sub(r"\s+", " ", ARTICLES.read_text(encoding="utf-8"))
    assert rows["Article 4.11.2 (Accumulation)"] in articles
    # The stored annex keeps the PDF's line-end hyphens as "eight- digit" and "Party- specific".
    for key in ("Annex 4-B, Section A(a)", "Annex 4-B, Section A(c)"):
        assert rows[key] in annex.replace("- ", "-")


def test_an_item_the_rule_excepts_is_looked_up_on_the_items_sheet(store):
    args = {"agreement": "USMCA", "hts": "7321.11.30", "value": "1000",
            "materials": "7321.90.10, 150, cooking chamber\n7321.90.60, 100, other part"}
    result = origin_pages.assess(args, store)
    book = load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))
    assert {"Item_732111aa", "Item_732190aa", "Item_732190bb", "Item_732190cc"} <= set(book.defined_names.keys())
    calc = Evaluator(book)
    assert calc.value("Way 1", "E6") == 1 and calc.value("Way 1", "E7") == 0
    assert calc.name("Verdict") == {"meets": "meets", "fails": "does not meet"}[result["shift"].verdict] == "does not meet"
    # The chamber, $150 of $1,000 = 15%, is more than de minimis forgives. Retyped as a part no item lists, it passes.
    calc.set("Origin check", "B16", "73219060")
    assert calc.name("Verdict") == "meets"


def test_the_workbook_needs_a_usmca_good_with_its_code(browser, client):
    response = client.get("/export/origin.xlsx?" + urlencode(origin_pages.ITEM_EXAMPLE))
    assert response.status_code == 200 and response.mimetype.endswith("spreadsheetml.sheet")
    assert 'filename="usmca_origin_84271040.xlsx"' in response.headers["Content-Disposition"]
    assert client.get("/export/origin.xlsx?" + urlencode(dict(origin_pages.EXAMPLE))).status_code == 400
    page = browser.text("/origin?" + urlencode(origin_pages.ITEM_EXAMPLE))
    assert "/export/origin.xlsx?" in page

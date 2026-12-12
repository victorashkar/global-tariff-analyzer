"""The Deposit rates sheet of the shipment workbook: the dropdown of the case's companies, the INDEX/MATCH lookup
that feeds the deposit line, and the same deposits as the app for a shipment worked by hand."""
import io

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import batch, workbook

QUERY = {"origin": "CAN", "hts": "4407.11.00.42", "price": "100000", "terms": "FOB", "transport": "land"}


def lumber_book(store, **changes):
    result = batch.assess_text(store, dict(QUERY, antidumping_case="A-122-857", **changes))
    return result, load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))


def named(book, name):
    sheet, ref = next(iter(book.defined_names[name].destinations))
    return book[sheet][ref.replace("$", "")]


def test_the_workbook_offers_the_case_companies_in_a_dropdown_and_looks_the_rate_up(store):
    result, book = lumber_book(store, antidumping_company="Canfor Corporation")
    rates = book["Deposit rates"]
    labels = [rates.cell(r, 4).value for r in range(2, rates.max_row + 1) if rates.cell(r, 2).value == "A-122-857"]
    expected = [r.label for r in store.book.deposit_rates("A-122-857") if r.unit == "percent"] + ["All others"]
    assert labels == expected
    first = next(r for r in range(2, rates.max_row + 1) if rates.cell(r, 2).value == "A-122-857")
    company = named(book, "Antidumping_company")
    rules = [v for v in book["Worksheet"].data_validations.dataValidation if company.coordinate in str(v.sqref)]
    assert len(rules) == 1 and rules[0].type == "list"
    assert rules[0].formula1 == "'Deposit rates'!$D$%d:$D$%d" % (first, first + len(expected) - 1)
    assert named(book, "Antidumping_rate").value == (
        '=IF(ISNUMBER(Antidumping_typed_rate),Antidumping_typed_rate,IF(Antidumping_company="",0,'
        'INDEX(\'Deposit rates\'!$G:$G,MATCH(Antidumping_case&"|"&Antidumping_company,\'Deposit rates\'!$A:$A,0))))')
    assert named(book, "Antidumping_deposit").value == "=ROUND(Customs_value*Antidumping_rate,2)"


def test_the_workbook_deposit_matches_the_app_and_the_hand_sum(store):
    """$100,000 of lumber exported by West Fraser Mills, FOB, by land. Its antidumping rate is 4.71% (final results
    of the 2024 review, 2026-21296) and its countervailing rate 15.31% (amended final results of the 2024 review,
    2026-23520): deposits of 4.71% x 100,000 = $4,710.00 and 15.31% x 100,000 = $15,310.00, $20,020.00 in all.
    Choosing All others for the antidumping order in the dropdown gives 6.04%, $6,040.00."""
    result = batch.assess_text(store, dict(QUERY, antidumping_case="A-122-857", countervailing_case="C-122-858",
                                           antidumping_company="West Fraser Mills Ltd.",
                                           countervailing_company="West Fraser Mills Ltd."))
    book = load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    assert [s.amount for s in result.steps if s.part == "deposit"] == [4710.00, 15310.00]
    sheet = Evaluator(book)
    assert sheet.name("Antidumping_rate") == pytest.approx(0.0471)
    assert sheet.name("Antidumping_deposit") == 4710.00
    assert sheet.name("Countervailing_deposit") == 15310.00
    assert sheet.name("Owed") == pytest.approx(result.owed, abs=1e-9)
    sheet.set_name("Antidumping_company", "All others")
    assert sheet.name("Antidumping_deposit") == 6040.00
    sheet.set_name("Antidumping_typed_rate", 0.05)
    assert sheet.name("Antidumping_deposit") == 5000.00


def test_a_typed_rate_stays_a_typed_rate_in_the_workbook(store):
    result, book = lumber_book(store, antidumping="12.5")
    sheet = Evaluator(book)
    assert named(book, "Antidumping_company").value in (None, "")
    assert sheet.name("Antidumping_deposit") == result.part("deposit") == 12500.00


ABSOLUTE = "Absolute Lumber Products Ltd."


def test_a_company_named_only_in_an_appendix_gets_its_review_rate_in_the_workbook(store):
    """$100,000 of lumber exported by Absolute Lumber Products, FOB, by land. Neither 2024 review examined it; item 4
    of the antidumping appendix (2026-21296, rate for non-selected companies 10.64%) and item 5 of the countervailing
    appendix (2026-23520, 14.08%) name it. Deposits: 10.64% x 100,000 = $10,640.00 and 14.08% x 100,000 =
    $14,080.00. Before the appendix was read a broker had to choose All others, 6.04%: $6,040.00, $4,600.00 short."""
    result = batch.assess_text(store, dict(QUERY, antidumping_case="A-122-857", countervailing_case="C-122-858",
                                           antidumping_company=ABSOLUTE, countervailing_company=ABSOLUTE))
    assert [s.amount for s in result.steps if s.part == "deposit"] == [10640.00, 14080.00]
    book = load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    rates = book["Deposit rates"]
    rows = {(rates.cell(r, 2).value, rates.cell(r, 4).value): r for r in range(2, rates.max_row + 1)}
    row = rows[("A-122-857", ABSOLUTE)]
    assert rates.cell(row, 7).value == pytest.approx(0.1064)
    assert rates.cell(row, 8).value == "not examined one by one, named in the appendix of review results 2026-21296"
    assert named(book, "Antidumping_company").value == ABSOLUTE
    sheet = Evaluator(book)
    assert sheet.name("Antidumping_rate") == pytest.approx(0.1064)
    assert sheet.name("Antidumping_deposit") == 10640.00
    assert sheet.name("Countervailing_deposit") == 14080.00
    assert sheet.name("Owed") == pytest.approx(result.owed, abs=1e-9)
    sheet.set_name("Antidumping_company", "All others")
    assert sheet.name("Antidumping_deposit") == 6040.00

"""The Excel export: its formulas and named inputs as written, then worked out by tests/formula_evaluator.py
and checked against the app and against hand sums."""
import io
import re

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator, FormulaError, excel_round
from tariffatlas.customs import batch, drawback, workbook
from tariffatlas.paths import SYNTHETIC_SHIPMENTS

README = {"origin": "CHN", "price": "50000", "terms": "FOB", "freight": "2000", "insurance": "200", "rate": "3%",
          "transport": "ocean"}


def book_for(store, fields=None, wanted=None, **changes):
    result = batch.assess_text(store, dict(fields or README, **changes))
    return result, load_workbook(io.BytesIO(workbook.shipment_workbook(store, result, wanted)))


def formula(book, name):
    sheet, ref = next(iter(book.defined_names[name].destinations))
    cell = book[sheet][ref.replace("$", "")]
    assert cell.data_type == "f", name
    return cell.value


def test_each_line_is_a_formula_over_named_inputs(store):
    _, book = book_for(store)
    assert book.sheetnames == ["Worksheet", "Fees", "Deposit rates", "Sources"]
    inputs = ("Price_paid", "Terms", "Freight", "Insurance", "First_sale", "Ad_valorem_rate", "Specific_rate",
              "Quantity", "Heading_9903_05_31", "Heading_9903_05_31_counted", "Antidumping_case", "Antidumping_company",
              "Antidumping_typed_rate", "MPF_rate",
              "MPF_floor", "MPF_cap", "HMF_rate", "Manual_surcharge", "AQI_vessel_fee", "CBP_vessel_limit", "Conveyance",
              "Carrier_fees", "Share_exported")
    for name in inputs:
        sheet, ref = next(iter(book.defined_names[name].destinations))
        cell = book[sheet][ref.replace("$", "")]
        assert cell.data_type != "f" and cell.fill.fgColor.rgb.endswith("FFF2CC"), name
    assert book["Worksheet"]["B" + next(iter(book.defined_names["MPF_floor"].destinations))[1].split("$")[-1]].value \
        == 34.58
    assert formula(book, "Customs_value").startswith("=INT(SUM(B")
    assert formula(book, "Ordinary_duty") == "=ROUND(Ordinary_before_rounding,2)"
    assert formula(book, "Ordinary_before_rounding") == "=Ad_valorem_rate*Customs_value+Specific_rate*Quantity"
    assert formula(book, "Processing_fee") == (
        '=IF(Fee_exempt=1,0,IF(Entry_type="formal",ROUND(MIN(MAX(Customs_value*MPF_rate,MPF_floor),MPF_cap),2),'
        'IF(Entry_type="informal automated",Informal_automated_fee,IF(Entry_type="informal manual",'
        'Informal_manual_fee,Informal_by_CBP_fee))))')
    assert formula(book, "Harbor_fee") == '=IF(Transport="ocean",ROUND(Customs_value*HMF_rate,2),0)'
    assert formula(book, "Landed_cost") == "=Goods_cost+Owed"
    sheet = book["Worksheet"]
    layer = [row[1].value for row in sheet.iter_rows() if row[0].value == "Heading 9903.05.31"]
    assert layer[0] == "=IF(Heading_9903_05_31_counted=1,ROUND(Customs_value*Heading_9903_05_31/100,2),0)"
    assert layer[1].startswith('=IF(IF(Drawback_kind="manufacturing",')  # its drawback line


def test_the_sources_sheet_cites_each_rule_and_document(store):
    _, book = book_for(store)
    text = " ".join(str(c.value) for row in book["Sources"].iter_rows() for c in row if c.value)
    for cited in ("19 CFR 152.103", "Heading 9903.05.31", "2026-15274", "shall impose a tariff rate of 12.5 percent",
                  "FR Doc. 2026-15530", "19 CFR 24.24", "7 CFR 354.3", "19 U.S.C. 1313",
                  "https://www.ecfr.gov/current/title-19/section-24.23"):
        assert cited in text, cited


@pytest.mark.parametrize("origin,owed,landed", [("CHN", 7985.70, 60185.70), ("DEU", 5235.70, 57435.70)])
def test_the_workbook_works_out_the_readme_figures(store, origin, owed, landed):
    """README: 1,500 + 6,250 (China, +12.5) or 3,500 (Germany, tops 3% up to 10%) + 173.20 + 62.50."""
    _, book = book_for(store, origin=origin)
    sheet = Evaluator(book)
    assert sheet.name("Customs_value") == 50000
    assert sheet.name("Owed") == pytest.approx(owed, abs=1e-9)
    assert sheet.name("Landed_cost") == pytest.approx(landed, abs=1e-9)


@pytest.mark.parametrize("price,fee", [(5000, 34.58), (100000, 346.40), (1000000, 670.86)])
def test_changing_the_value_moves_the_processing_fee_within_its_limits(store, price, fee):
    """0.3464% of 5,000 is 17.32, under the 34.58 minimum; of 100,000 it is 346.40; of 1,000,000 it is
    3,464, over the 670.86 maximum."""
    _, book = book_for(store)
    sheet = Evaluator(book)
    sheet.set_name("Price_paid", price)
    assert sheet.name("Customs_value") == price
    assert sheet.name("Processing_fee") == pytest.approx(fee, abs=1e-9)


def test_changing_a_rate_moves_the_total(store):
    """China at 5%: 2,500 + 6,250 + 173.20 + 62.50 = 8,985.70. Germany at 12%: 6,000 is above the 10%
    total heading, which adds nothing: 6,000 + 173.20 + 62.50 = 6,235.70."""
    _, book = book_for(store)
    sheet = Evaluator(book)
    sheet.set_name("Ad_valorem_rate", 0.05)
    assert sheet.name("Owed") == pytest.approx(8985.70, abs=1e-9)
    _, book = book_for(store, origin="DEU")
    sheet = Evaluator(book)
    sheet.set_name("Ad_valorem_rate", 0.12)
    assert sheet.name("Owed") == pytest.approx(6235.70, abs=1e-9)


@pytest.mark.parametrize("changes", [
    {},
    {"origin": "JPN", "rate": "10¢/kg", "quantity": "10000"},
    {"terms": "CIF", "price": "52200"},
    {"terms": "EXW", "price": "47000", "inland_freight": "900", "assists": "1500", "packing": "120"},
    {"first_sale": "40000"},
    {"price": "2000", "entry_type": "informal automated", "transport": "air"},
    {"filing": "manual", "conveyance": "vessel", "food": "yes"},
    {"origin": "CAN", "transport": "land", "conveyance": "truck", "prepaid": "yes", "crossing": "61"},
    {"transport": "air", "conveyance": "aircraft"},
    {"conveyance": "lakes vessel", "carrier_fees": "both"},
    {"conveyance": "vessel", "carrier_fees": "cbp", "crossing": "14"},
    {"origin": "CAN", "transport": "land", "conveyance": "truck", "carrier_fees": "both", "prepaid": "yes",
     "crossing": "19"},
    {"origin": "MEX", "transport": "land", "conveyance": "rail", "carrier_fees": "both", "prepaid": "yes",
     "crossing": "13"},
    {"product_lists": "9903.82.02"},
    {"antidumping": "25.5", "countervailing": "10", "fee_exempt": "yes"},
    {"origin": "BRA", "price": "13388"},
    {"origin": "TWN", "price": "26564", "rate": "16.5%"}])
def test_the_workbook_agrees_with_the_app(store, changes):
    result, book = book_for(store, **changes)
    sheet = Evaluator(book)
    assert sheet.name("Customs_value") == result.entered_value
    for name, part in (("Duty", result.duty), ("Fees", result.part("fee")), ("Owed", result.owed),
                       ("Landed_cost", result.landed_cost)):
        assert sheet.name(name) == pytest.approx(part, abs=1e-6), name


@pytest.mark.parametrize("kind", ["unused", "manufacturing"])
def test_drawback_in_the_workbook_matches_the_app(store, kind):
    """Steel articles of China under 9903.82.02, 40% exported: 99% x 40% x 1,500 = 594.00 of ordinary duty, and
    99% x 40% x 25,000 = 9,900.00 of the 50% heading, refunded only for manufacturing drawback and only when
    conditions (13)(a) to (13)(d) are all met. A typed rate gives no HTS code to look orders up by, so (13)(a), (13)(b)
    and (13)(d) start at 0, and (13)(c) is 0 because China is not a Trade Agreement Partner: setting the other three
    to 1 leaves the refund at 594.00; only setting (13)(c) too, as for goods of a partner, lets the heading's
    refund through."""
    result, book = book_for(store, wanted=(0.4, kind), product_lists="9903.82.02")
    sheet = Evaluator(book)
    refunds = drawback.refunds(result, store.programs, 0.4, kind)
    assert sheet.name("Refunded") == pytest.approx(sum(r.refunded for r in refunds), abs=1e-6)
    assert sheet.name("Refunded") == pytest.approx(594.00, abs=1e-6)
    letters = ("13a", "13b", "13c", "13d")
    assert [sheet.name("Drawback_2026_06960_" + x) for x in letters] == [0, 0, 0, 0]
    for x in ("13a", "13b", "13d"):
        sheet.set_name("Drawback_2026_06960_" + x, 1)
    assert sheet.name("Refunded") == pytest.approx(594.00, abs=1e-6)
    sheet.set_name("Drawback_2026_06960_13c", 1)
    assert sheet.name("Refunded") == pytest.approx(594.00 + (9900.00 if kind == "manufacturing" else 0), abs=1e-6)
    sheet.set_name("Drawback_kind", "unused" if kind == "manufacturing" else "manufacturing")
    assert sheet.name("Refunded") == pytest.approx(594.00 + (9900.00 if kind == "unused" else 0), abs=1e-6)


DRONES = {"origin": "GBR", "hts": "8806.22.00.00", "price": "23456", "terms": "FOB", "transport": "air",
          "product_lists": "9903.08.23"}


@pytest.mark.parametrize("declared,refunded,after", [({"2026-16979 (8)(c)"}, 2786.58, 1985.87),
                                                     (set(), 1393.29, 3379.16)])
def test_the_drone_conditions_in_the_workbook_by_hand(store, declared, refunded, after):
    """The drones of tests/test_customs_drawback.py, 60% used to make exports: each 10% line of 2,345.60 gives back
    99% x 60% x 2,345.60 = 1,393.29. Heading 9903.08.23's line is a formula over the three named 1/0 inputs of
    paragraph (8) of 2026-16979; (8)(a) and (8)(b) are 1 (no order names 8806.22, the UK is a partner) and (8)(c)
    is what the user declared. Flipping (8)(c) moves the refund by exactly 1,393.29."""
    claim = drawback.Claim(0.6, "manufacturing", frozenset(declared))
    result, book = book_for(store, DRONES, wanted=claim)
    sheet = Evaluator(book)
    assert (sheet.name("Drawback_2026_16979_8a"), sheet.name("Drawback_2026_16979_8b")) == (1, 1)
    assert sheet.name("Drawback_2026_16979_8c") == (1 if declared else 0)
    assert sheet.name("Refunded") == pytest.approx(refunded, abs=1e-9)
    assert sheet.name("Owed_after_drawback") == pytest.approx(after, abs=1e-9)
    sheet.set_name("Drawback_2026_16979_8c", 0 if declared else 1)
    assert sheet.name("Refunded") == pytest.approx(refunded + (-1393.29 if declared else 1393.29), abs=1e-9)
    line = [row[1].value for row in book["Worksheet"].iter_rows() if row[0].value == "Heading 9903.08.23"][1]
    assert line.startswith('=IF(IF(Drawback_kind="manufacturing",D') and line.count("*Drawback_2026_16979_8") == 3
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=2)}
    assert sources["Drawback condition (8)(c)"].endswith(
        "paragraph (8)(c): \u201cAt least 85 percent of the content of the article is a product of Trade Agreement "
        "Partners\u201d (input Drawback_2026_16979_8c)")


def batch_book(store, raw, synthetic=False):
    assessed, rejected = batch.assess_file(store, raw)
    return assessed, rejected, load_workbook(io.BytesIO(workbook.batch_workbook(store, assessed, rejected, synthetic)))


def test_the_synthetic_batch_totals_to_the_page(store, browser):
    """The page prints the sum owed of the 60 synthetic shipments; the workbook's SUM must give it too."""
    assessed, rejected, book = batch_book(store, SYNTHETIC_SHIPMENTS.read_bytes(), synthetic=True)
    assert book.sheetnames == ["Fees", "Shipments", "Chapter 99", "Not read", "Sources"]
    assert "AQI_aircraft_fee" in book.defined_names and "CBP_truck_limit" in book.defined_names
    assert len(assessed) == 60 and not rejected
    total = formula(book, "Total_Duty_and_fees_owed")
    assert re.fullmatch(r"=SUM\(([A-Z]+)3:\1(62)\)", total), total     # rows 3 to 62, one per shipment
    owed = Evaluator(book).name("Total_Duty_and_fees_owed")
    assert owed == pytest.approx(sum(a.result.owed for a in assessed), abs=1e-6)
    page = browser.text("/shipments?sample=1")
    assert "Owed: <strong>$%s</strong>" % format(excel_round(owed, 2), ",.2f") in page
    assert Evaluator(book).name("Total_Customs_value") == sum(a.result.entered_value for a in assessed)


def test_each_chapter_99_layer_is_a_row_and_the_shipment_sums_them(store):
    """Brazil, 13,388: 9903.05.01 adds 25 points = 3,347.00; 9903.05.27 (12.5) is not counted, since only the
    largest of two country-wide headings is used. Counted, it would add 12.5% x 13,388 = 1,673.50."""
    _, _, book = batch_book(store, "reference,origin,price,rate,transport\nB1,BRA,13388,3%,ocean\n")
    layers = [[c.value for c in row] for row in book["Chapter 99"].iter_rows(min_row=2)]
    assert [(r[2], r[5], r[6]) for r in layers] == [("9903.05.01", 25.0, 1), ("9903.05.27", 12.5, 0)]
    sheet = Evaluator(book)
    assert sheet.value("Chapter 99", "I2") == 3347.00 and sheet.value("Chapter 99", "I3") == 0
    sheet.set("Chapter 99", "G3", 1)
    assert sheet.value("Chapter 99", "I3") == pytest.approx(1673.50, abs=1e-9)


def test_rows_not_read_are_listed_with_their_reasons(store):
    raw = "reference,origin,price,rate,transport\nA,CHN,50000,3%,ocean\nD,XXX,100,5%,air\nE,CHN,abc,5%,air\n"
    _, rejected, book = batch_book(store, raw)
    rows = [[c.value for c in row] for row in book["Not read"].iter_rows(min_row=2)]
    assert [r[:2] for r in rows] == [[3, "D"], [4, "E"]]
    assert "Unknown country" in rows[0][2] and "must be a number" in rows[1][2]
    assert Evaluator(book).name("Total_Duty_and_fees_owed") == pytest.approx(7985.70, abs=1e-9)


def test_one_vessel_arrival_is_charged_once_in_the_batch(store):
    """Three entries on vessel V-118: 3,059.61 once. Line A is the README worksheet, 7,985.70."""
    raw = ("reference,origin,price,rate,transport,conveyance,arrival\nA,CHN,50000,3%,ocean,vessel,V-118\n"
           "B,CHN,20000,Free,ocean,vessel,V-118\nC,VNM,30000,Free,ocean,vessel,V-118\n")
    assessed, _, book = batch_book(store, raw)
    sheet = Evaluator(book)
    assert sheet.name("Total_APHIS_fee") == pytest.approx(3059.61, abs=1e-9)
    assert sheet.name("Total_Duty_and_fees_owed") == pytest.approx(sum(a.result.owed for a in assessed), abs=1e-6)


def test_text_from_the_file_is_never_run_as_a_formula(store):
    _, _, book = batch_book(store, 'reference,origin,price,rate\n"=HYPERLINK(""http://x"")",CHN,1000,Free\n')
    cell = book["Shipments"]["B3"]
    assert cell.value.startswith("=HYPERLINK") and cell.data_type == "s"


def test_the_pages_offer_the_workbooks(browser, client):
    page = browser.text("/shipment")
    assert '<a href="/export/shipment.xlsx?' in page
    response = client.get("/export/shipment.xlsx?origin=DEU&price=50000&rate=3%25&transport=ocean&exported=40")
    assert response.status_code == 200 and response.mimetype == workbook.MIMETYPE
    sheet = Evaluator(load_workbook(io.BytesIO(response.data)))
    assert sheet.name("Owed") == pytest.approx(5235.70, abs=1e-9) and sheet.name("Share_exported") == 0.4
    assert client.get("/export/shipment.xlsx?origin=DEU&price=x&rate=3%25").status_code == 400
    assert client.get("/export/shipment.xlsx?origin=DEU&price=1000&rate=3%25&exported=300").status_code == 400
    assert 'action="/export/shipments.xlsx"' in browser.text("/shipments?sample=1")
    response = client.post("/export/shipments.xlsx", data={"table": "origin,price,rate\nCHN,50000,3%\n"})
    assert response.status_code == 200 and "attachment" in response.headers["Content-Disposition"]
    assert client.post("/export/shipments.xlsx", data={"table": ""}).status_code == 400


def test_the_evaluator_refuses_what_it_does_not_know(store):
    _, book = book_for(store)
    sheet = Evaluator(book)
    sheet.set("Worksheet", "Z1", "=VLOOKUP(1,A:A,1)")
    with pytest.raises(FormulaError):
        sheet.value("Worksheet", "Z1")
    assert (excel_round(33.205, 2), excel_round(-0.125, 2), excel_round(2.675, 2)) == (33.21, -0.13, 2.68)


@pytest.mark.parametrize("changes,aphis,cbp", [
    ({"transport": "air", "conveyance": "aircraft"}, 320.61, 0),
    ({"conveyance": "lakes vessel", "carrier_fees": "both"}, 862.54, 604.47),
    ({"conveyance": "vessel", "carrier_fees": "cbp", "crossing": "14"}, 0, 378.95),
    ({"origin": "CAN", "transport": "land", "conveyance": "truck", "carrier_fees": "both", "prepaid": "yes",
      "crossing": "19"}, 14.50, 1.52),
    ({"origin": "MEX", "transport": "land", "conveyance": "rail", "carrier_fees": "both", "prepaid": "yes",
      "crossing": "13"}, 7.97, 1.40)])
def test_each_arrival_fee_line_is_the_hand_figure(store, changes, aphis, cbp):
    """7 CFR 354.3 and CBP Dec. 26-14 table 1: an aircraft 320.61 (no CBP fee); a Great Lakes vessel 862.54 and
    CBP's vessel fee 604.47; the 14th vessel arrival of the year 8,237.06 - 13 x 604.47 = 378.95; a transponder
    truck's 19th crossing 138.32 - 18 x 7.60 = 1.52; a prepaid car's 13th arrival 138.32 - 12 x 11.41 = 1.40."""
    result, book = book_for(store, **changes)
    sheet = Evaluator(book)
    assert sheet.name("Inspection_fee") == pytest.approx(aphis, abs=1e-9)
    assert sheet.name("Carrier_fee") == pytest.approx(cbp, abs=1e-9)
    assert sum(s.amount for s in result.steps if s.per == "arrival") == pytest.approx(aphis + cbp, abs=1e-9)


def test_the_vessel_fee_formula_takes_the_min_of_what_is_left_of_the_year(store):
    _, book = book_for(store, conveyance="vessel", carrier_fees="both")
    assert formula(book, "Carrier_fee") == (
        '=IF(OR(Conveyance="carrier",Carrier_fees="aphis",CBP_exempt=1),0,IF(OR(Prepaid=1,Conveyance="vessel",'
        'Conveyance="lakes vessel",Conveyance="barge",Conveyance="lakes barge",Conveyance="private vessel",'
        'Conveyance="private aircraft"),ROUND(MIN(CBP_fee,MAX(CBP_limit-(Crossing-1)*CBP_fee,0)),2),CBP_fee))')
    sheet = Evaluator(book)
    for arrival, fee in ((1, 604.47), (13, 604.47), (14, 378.95), (15, 0)):
        sheet.set_name("Crossing", arrival)
        assert sheet.name("Carrier_fee") == pytest.approx(fee, abs=1e-9), arrival
    sheet.set_name("CBP_vessel_limit", 10000)           # a new limit typed on the Fees sheet moves the line
    sheet.set_name("Crossing", 17)
    assert sheet.name("Carrier_fee") == pytest.approx(10000 - 16 * 604.47, abs=1e-9)
    sheet.set_name("Conveyance", "aircraft")
    sheet.set_name("Carrier_fees", "aphis")
    assert sheet.name("Inspection_fee") == 320.61 and sheet.name("Carrier_fee") == 0


def test_the_fees_sheet_lists_each_amount_with_its_source(store):
    from tariffatlas.customs import fees
    _, book = book_for(store)
    rows = {row[0].value: row for row in book["Fees"].iter_rows(min_row=3) if row[0].value}
    expected = {"APHIS inspection fee, vessel": (3059.61, "7 CFR 354.3(b)(1), table 1", fees.AQI_RULE),
                "APHIS inspection fee, Great Lakes or Cascadia vessel": (862.54, "7 CFR 354.3(b)(3), table 2",
                                                                         fees.AQI_RULE),
                "APHIS inspection fee, commercial aircraft": (320.61, "7 CFR 354.3(e)(1), table 5", fees.AQI_RULE),
                "APHIS inspection fee, truck": (14.50, "7 CFR 354.3(c)(1), table 3", fees.AQI_RULE),
                "APHIS inspection fee, truck, prepaid for the calendar year": (870.60, "table 3", fees.AQI_RULE),
                "APHIS inspection fee, railroad car": (7.97, "7 CFR 354.3(d)(1), table 4", fees.AQI_RULE),
                "APHIS inspection fee, railroad car, prepaid for the calendar year": (382.56, "table 4",
                                                                                      fees.AQI_RULE),
                "APHIS inspection fee, international air passenger": (3.98, "table 6", fees.AQI_RULE),
                "APHIS inspection fee, international cruise passenger": (1.34, "table 7", fees.AQI_RULE),
                "CBP user fee, vessel": (604.47, "19 CFR 24.22(b)(1)(i)", fees.CBP_SOURCE_URL),
                "CBP user fee, vessel, most charged in a calendar year": (8237.06, "(ii)", fees.CBP_SOURCE_URL),
                "CBP user fee, truck": (7.60, "19 CFR 24.22(c)(1)", fees.CBP_SOURCE_URL),
                "CBP user fee, truck, most charged in a calendar year once prepaid": (138.32, "24.22(c)",
                                                                                      fees.CBP_SOURCE_URL),
                "CBP user fee, railroad car": (11.41, "19 CFR 24.22(d)(1)", fees.CBP_SOURCE_URL),
                "CBP user fee, railroad car, most charged in a calendar year once prepaid": (138.32, "24.22(d)",
                                                                                             fees.CBP_SOURCE_URL),
                "CBP user fee, barge or bulk carrier from Canada or Mexico": (152.15, "19 CFR 24.22(b)(2)(i)",
                                                                              fees.CBP_SOURCE_URL),
                "CBP user fee, barge or bulk carrier from Canada or Mexico, most charged in a calendar year": (
                    2074.83, "(b)(2)(i) and (ii)", fees.CBP_SOURCE_URL),
                "CBP user fee, private vessel or private aircraft, first arrival of the calendar year (decal)": (
                    38.04, "19 CFR 24.22(e)(1) and (2)", fees.CBP_SOURCE_URL)}
    for label, (amount, cited, link) in expected.items():
        row = rows[label]
        assert row[1].value == amount and row[1].fill.fgColor.rgb.endswith("FFF2CC"), label
        assert cited in row[2].value and row[3].value == link, label
    assert len([r for r in rows if r.startswith(("APHIS", "CBP"))]) == len(expected)
    assert "91 FR 48398" in rows["CBP user fee, truck"][2].value


def test_the_batch_charges_one_aircraft_and_one_vessels_cbp_fee_once(store):
    """Three rows on aircraft AF-62: 320.61 once (test_customs_batch works the rows out by hand: 14,667.01).
    Three on vessel V-118 with both fees: 3,059.61 and 604.47 once."""
    from test_customs_batch import THREE_ON_ONE_AIRCRAFT
    assessed, _, book = batch_book(store, THREE_ON_ONE_AIRCRAFT)
    sheet = Evaluator(book)
    assert sheet.name("Total_APHIS_fee") == pytest.approx(320.61, abs=1e-9)
    assert sheet.name("Total_CBP_fee") == 0
    assert sheet.name("Total_Duty_and_fees_owed") == pytest.approx(14667.01, abs=1e-9)
    raw = ("reference,origin,price,rate,transport,conveyance,carrier_fees,arrival\n"
           "A,CHN,50000,3%,ocean,vessel,both,V-118\nB,CHN,20000,Free,ocean,vessel,both,V-118\n"
           "C,VNM,30000,Free,ocean,vessel,both,V-118\n")
    assessed, _, book = batch_book(store, raw)
    sheet = Evaluator(book)
    assert sheet.name("Total_APHIS_fee") == pytest.approx(3059.61, abs=1e-9)
    assert sheet.name("Total_CBP_fee") == pytest.approx(604.47, abs=1e-9)
    assert sheet.name("Total_Duty_and_fees_owed") == pytest.approx(sum(a.result.owed for a in assessed), abs=1e-6)
    sheet.set_name("CBP_vessel_fee", 700)               # the Fees sheet's input feeds every row
    assert sheet.name("Total_CBP_fee") == pytest.approx(700, abs=1e-9)


# -- barges, private craft and exemptions (19 CFR 24.22(b)(2), (e); the exemptions of 24.22 and 7 CFR 354.3) ------

@pytest.mark.parametrize("changes,aphis,cbp", [
    ({"origin": "CAN", "conveyance": "lakes barge", "carrier_fees": "both"}, 862.54, 152.15),
    ({"origin": "MEX", "conveyance": "barge", "carrier_fees": "cbp", "crossing": "14"}, 0, 96.88),
    ({"origin": "MEX", "conveyance": "barge", "carrier_fees": "cbp", "crossing": "15"}, 0, 0),
    ({"origin": "CAN", "conveyance": "private vessel"}, 0, 38.04),
    ({"origin": "CAN", "conveyance": "private vessel", "crossing": "2"}, 0, 0),
    ({"origin": "CAN", "transport": "air", "conveyance": "private aircraft"}, 0, 38.04),
    ({"origin": "CAN", "conveyance": "vessel", "carrier_fees": "both", "exempt": "ferry"}, 0, 0),
    ({"origin": "CAN", "transport": "air", "conveyance": "aircraft", "exempt": "small passenger aircraft"}, 0, 0),
    ({"origin": "CAN", "transport": "land", "conveyance": "rail", "carrier_fees": "both",
      "exempt": "empty railroad car"}, 7.97, 0),
    ({"origin": "CAN", "conveyance": "vessel", "carrier_fees": "both", "exempt": "distress or fuel"}, 0, 604.47)])
def test_the_new_arrival_fee_lines_recompute_to_the_app(store, changes, aphis, cbp):
    """CBP Dec. 26-14 table 1: a barge 152.15 an arrival up to 2,074.83 a year (the 14th arrival takes
    2,074.83 - 13 x 152.15 = 96.88, the 15th nothing); a private vessel or aircraft 38.04 on its first arrival of the
    year. A ferry owes neither fee, a small passenger aircraft no APHIS fee, an empty railroad car no CBP fee (APHIS
    still charges 7.97), a vessel in for fuel no APHIS fee (CBP still charges 604.47)."""
    result, book = book_for(store, **changes)
    sheet = Evaluator(book)
    assert sheet.name("Inspection_fee") == pytest.approx(aphis, abs=1e-9)
    assert sheet.name("Carrier_fee") == pytest.approx(cbp, abs=1e-9)
    assert sum(s.amount for s in result.steps if s.per == "arrival") == pytest.approx(aphis + cbp, abs=1e-9)
    assert sheet.name("Owed") == pytest.approx(result.owed, abs=1e-9)


def test_the_barge_line_is_the_min_of_the_limit_left_and_moves_with_the_fees_sheet(store):
    _, book = book_for(store, origin="MEX", conveyance="barge", carrier_fees="cbp")
    sheet = Evaluator(book)
    assert book["Worksheet"][_ref(book, "CBP_fee")].value == _pick_formula("CBP_fee")
    for arrival, fee in ((1, 152.15), (13, 152.15), (14, 96.88), (15, 0)):
        sheet.set_name("Crossing", arrival)
        assert sheet.name("Carrier_fee") == pytest.approx(fee, abs=1e-9), arrival
    sheet.set_name("CBP_barge_limit", 2200)               # 2,200 - 13 x 152.15 = 222.05 left: a whole fee
    sheet.set_name("Crossing", 14)
    assert sheet.name("Carrier_fee") == pytest.approx(152.15, abs=1e-9)


def test_an_exemption_flag_zeroes_its_fee_and_the_rule_is_quoted(store):
    from tariffatlas.customs import fees
    result, book = book_for(store, origin="CAN", conveyance="vessel", carrier_fees="both", exempt="ferry")
    sheet = Evaluator(book)
    rows = {row[0].value: row for row in book["Worksheet"].iter_rows() if row[0].value}
    assert rows["Exempt because"][1].value == "ferry"
    assert "19 CFR 24.22(b)(4)(iv)" in rows["CBP fee waived for this arrival (1 yes, 0 no)"][2].value
    assert (sheet.name("AQI_exempt"), sheet.name("CBP_exempt")) == (1, 1)
    sheet.set_name("AQI_exempt", 0)                       # a broker who finds the boat is no ferry
    sheet.set_name("CBP_exempt", 0)
    assert sheet.name("Inspection_fee") == pytest.approx(3059.61, abs=1e-9)
    assert sheet.name("Carrier_fee") == pytest.approx(604.47, abs=1e-9)
    quoted = {(r[0].value, r[1].value): r[2].value for r in book["Fees"].iter_rows() if r[1].value in ("APHIS", "CBP")}
    assert quoted[("ferry (vessel, lakes vessel)", "CBP")] == fees.EXEMPTIONS["ferry"].waives["cbp"][1]
    assert quoted[("small passenger aircraft (aircraft)", "APHIS")].startswith("Any passenger aircraft with 64 or fewer")
    sources = {r[0].value: r[1].value for r in book["Sources"].iter_rows(min_row=2)}
    assert "A ferry except for a ferry that began operations" in sources["CBP fee not owed"]


THREE_BARGE_ARRIVALS = ("reference,origin,price,rate,transport,conveyance,carrier_fees,crossing,arrival\n"
                        "G-13,CAN,40000,Free,ocean,lakes barge,cbp,13,B-13\n"
                        "G-14,CAN,40000,Free,ocean,lakes barge,cbp,14,B-14\n"
                        "G-15,CAN,40000,Free,ocean,lakes barge,cbp,15,B-15\n")


def test_the_batch_workbook_stops_the_barge_at_its_limit_on_the_same_row_as_the_app(store):
    """test_customs_batch works the three barge arrivals out by hand: 152.15, 96.88, 0."""
    assessed, rejected, book = batch_book(store, THREE_BARGE_ARRIVALS)
    sheet = Evaluator(book)
    assert not rejected
    header = [c.value for c in book["Shipments"][2]]
    column = header.index("CBP fee") + 1
    assert [sheet.value("Shipments", "%s%d" % (_letter(column), r)) for r in (3, 4, 5)] == pytest.approx(
        [152.15, 96.88, 0], abs=1e-9)
    assert sheet.name("Total_CBP_fee") == pytest.approx(249.03, abs=1e-9)
    assert sheet.name("Total_Duty_and_fees_owed") == pytest.approx(sum(a.result.owed for a in assessed), abs=1e-6)


def test_the_batch_workbook_carries_each_rows_exemption_flags(store):
    raw = ("reference,origin,price,rate,transport,conveyance,carrier_fees,exempt\n"
           "A,CAN,1000,Free,land,rail,both,empty railroad car\nB,CAN,1000,Free,ocean,vessel,both,ferry\n")
    assessed, rejected, book = batch_book(store, raw)
    sheet = Evaluator(book)
    assert not rejected
    assert sheet.name("Total_APHIS_fee") == pytest.approx(7.97, abs=1e-9)
    assert sheet.name("Total_CBP_fee") == 0
    header = [c.value for c in book["Shipments"][2]]
    flags = [(book["Shipments"].cell(r, header.index("APHIS exempt") + 1).value,
              book["Shipments"].cell(r, header.index("CBP exempt") + 1).value) for r in (3, 4)]
    assert flags == [(0, 1), (1, 1)]
    sheet.set("Shipments", "%s3" % _letter(header.index("CBP exempt") + 1), 0)   # the car was loaded after all
    assert sheet.name("Total_CBP_fee") == pytest.approx(11.41, abs=1e-9)


def _letter(column):
    from openpyxl.utils import get_column_letter
    return get_column_letter(column)


def _ref(book, name):
    _, ref = next(iter(book.defined_names[name].destinations))
    return ref.replace("$", "")


def _pick_formula(name):
    return {"CBP_fee": workbook._pick("Conveyance", workbook.CBP_PICK)}[name]

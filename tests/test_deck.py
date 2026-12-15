"""The PowerPoint brief, opened with python-pptx: its chart and table against docs/WORKED_EXAMPLE_SHIPMENT.md to the
cent, its sources against the documents the page cites, and the pages when the input cannot be assessed."""
import io
import re

import pytest
from pptx import Presentation

from test_worked_example import case, section
from tariffatlas.customs import batch, deck, fees
from tariffatlas.customs.entry import assess
from tariffatlas.paths import SYNTHETIC_SHIPMENTS

LUMBER = ("origin=CAN&hts=4407.11.00.42&price=100000&terms=FOB&transport=land&antidumping_case=A-122-857"
          "&countervailing_case=C-122-858&antidumping_company=West+Fraser+Mills+Ltd."
          "&countervailing_company=West+Fraser+Mills+Ltd.")
STEEL = ("origin=CHN&price=48000&terms=CIF&freight=2400&insurance=180&assists=1500&rate=2.4%C2%A2%2Fkg+%2B+5%25"
         "&quantity=8000&transport=ocean&product_lists=9903.82.02")
TOTALS = ("Entered value", "Duty and fees owed", "Landed cost")
NO_FEE = ("FDA prior notice",)          # a filing with no fee: a line of the table, not a bar


def opened(data):
    return Presentation(io.BytesIO(data))


def titled(slides, start):
    return [s for s in slides if s.shapes.title is not None and s.shapes.title.text.startswith(start)]


def chart_of(slide):
    charts = [shape.chart for shape in slide.shapes if shape.has_chart]
    assert len(charts) == 1
    return charts[0]


def tables_of(slide):
    return [[[cell.text for cell in row.cells] for row in shape.table.rows] for shape in slide.shapes
            if shape.has_table]


def amount(text):
    assert re.fullmatch(r"-?\$[\d,]+\.\d\d", text), text
    return float(text.replace("$", "").replace(",", ""))


def stack(presentation):
    """({bar: amount} of the chart, {line: amount} of the table) on the duty slide."""
    slide = titled(presentation.slides, "Duty and fees")[0]
    plot = chart_of(slide).plots[0]
    bars = dict(zip(plot.categories, plot.series[0].values))
    (table,) = tables_of(slide)
    assert table[0] == ["Line", "US dollars"]
    return bars, {label: amount(text) for label, text in table[1:]}


def slide_links(slides):
    return {run.hyperlink.address for slide in slides for shape in slide.shapes if shape.has_table
            for row in shape.table.rows for cell in row.cells for p in cell.text_frame.paragraphs for run in p.runs
            if run.hyperlink.address}


def slide_text(slides):
    return " ".join(cell.text for slide in slides for shape in slide.shapes if shape.has_table
                    for row in shape.table.rows for cell in row.cells)


@pytest.mark.parametrize("letter", ["A", "B", "C", "D", "F", "G"])
def test_the_chart_and_table_are_the_worked_example_to_the_cent(store, letter):
    """Case A: bars of 2,538.00, 5,865.00, 162.53 and 58.65, which add up to the 8,624.18 owed. Case G adds the
    4.15 surcharge and the 3,059.61 APHIS fee: 11,687.94."""
    result = assess(store, case(letter))
    bars, table = stack(opened(deck.shipment_deck(store, result)))
    printed = section(letter)
    for label, figure in printed.items():
        assert table[label] == pytest.approx(figure, abs=0.005), label
        if label not in TOTALS + NO_FEE:
            assert bars[label] == pytest.approx(figure, abs=0.005), label
    for label, value in bars.items():
        assert table[label] == pytest.approx(value, abs=0.005), label
    assert sum(bars.values()) == pytest.approx(table["Duty and fees owed"], abs=0.005)
    if "Landed cost" in printed:
        assert table["Landed cost"] == pytest.approx(printed["Landed cost"], abs=0.005)


def test_case_a_draws_exactly_its_four_lines(store):
    bars, _ = stack(opened(deck.shipment_deck(store, assess(store, case("A")))))
    assert list(bars) == ["Ordinary duty", "Heading 9903.05.31", "Merchandise processing fee",
                          "Harbor maintenance fee"]
    assert list(bars.values()) == [2538.00, 5865.00, 162.53, 58.65]


def test_the_chart_is_native_and_editable(store):
    presentation = opened(deck.shipment_deck(store, assess(store, case("C"))))
    chart = chart_of(titled(presentation.slides, "Duty and fees")[0])
    assert chart.chart_type is not None and chart.part.chart_workbook.xlsx_part is not None
    assert [s.name for s in chart.plots[0].series] == ["US dollars"]
    assert "Heading 9903.82.02" in chart.plots[0].categories


def test_the_title_slide_names_the_shipment_and_the_schedule_dates(store):
    presentation = opened(deck.shipment_deck(store, assess(store, case("A"))))
    first = presentation.slides[0]
    text = " ".join(shape.text_frame.text for shape in first.shapes if shape.has_text_frame)
    assert "Duty brief: goods of China" in text and "CIF price $48,000.00" in text and "8,000 kg" in text
    assert "Duty and fees owed $8,624.18" in text and "Landed cost $58,124.18" in text
    assert "retrieved %s" % store.manifest["hts"]["retrieved"] in text
    assert "retrieved %s" % store.manifest["chapters"]["retrieved"] in text and "fiscal 2027" in text


def test_speaker_notes_say_what_the_figures_assume(store):
    result = assess(store, case("D"))
    presentation = opened(deck.shipment_deck(store, result))
    notes = [s.notes_slide.notes_text_frame.text for s in presentation.slides]
    assert all(notes)
    assert "19 CFR 152.103" in notes[0] and "cash deposits" in notes[0] and "not a customs ruling" in notes[0]
    duty = notes[1]
    for step in result.steps:
        if step.part != "value":
            assert step.rule in duty, step.label
    assert "first sale saves $974.04" in duty     # the note of case D


def test_each_document_cited_on_the_page_is_on_the_sources_slides(browser, client):
    for query in (LUMBER, STEEL):
        page = browser.text("/shipment?" + query)
        cited = set(re.findall(r'href="(https?://[^"]+)"', page))
        response = client.get("/export/shipment.pptx?" + query)
        assert response.status_code == 200 and response.mimetype == deck.MIMETYPE
        sources = titled(opened(response.data).slides, "The rule and document")
        assert cited and cited <= slide_links(sources), cited - slide_links(sources)
        numbers = set(re.findall(r"\b20\d\d-\d{5}\b", page))
        assert numbers <= set(re.findall(r"\b20\d\d-\d{5}\b", slide_text(sources) + " ".join(slide_links(sources))))


def test_the_sources_quote_the_document_that_keeps_a_heading_running(store):
    sources = titled(opened(deck.shipment_deck(store, assess(store, case("A")))).slides, "The rule and document")
    text = slide_text(sources)
    assert "status of 9903.05.31" in text and "2026-15274" in text
    assert "shall impose a tariff rate of 12.5 percent" in text


def test_the_orders_slide_shows_the_orders_and_the_deposits_chosen(client):
    """West Fraser's lumber: antidumping 4.71% (2026-21296) and countervailing 15.31% (2026-23520)."""
    presentation = opened(client.get("/export/shipment.pptx?" + LUMBER).data)
    (slide,) = titled(presentation.slides, "Antidumping and countervailing orders")
    orders, chosen = tables_of(slide)
    assert [row[:2] for row in orders[1:]] == [["A-122-857", "antidumping"], ["C-122-858", "countervailing"]]
    assert [row[:3] for row in chosen[1:]] == [["Antidumping", "A-122-857", "4.71%"],
                                              ["Countervailing", "C-122-858", "15.31%"]]
    assert "2026-21296" in chosen[1][3] and "2026-23520" in chosen[2][3]
    bars, table = stack(presentation)
    assert bars["Antidumping deposit"] == 4710.00 and bars["Countervailing deposit"] == 15310.00
    assert table["Entered value"] == 100000.00


def test_unreadable_or_empty_input_gives_the_page_with_a_message(browser):
    page = browser.text("/export/shipment.pptx?origin=CHN&price=abc&rate=5%25", status=400)
    assert "The PowerPoint brief was not made" in page and "must be a number" in page and "<form" in page
    page = browser.text("/export/shipment.pptx", status=400)
    assert "The PowerPoint brief was not made" in page and 'role="alert"' in page
    page = browser.text("/export/shipments.pptx", status=400, data={"table": ""})
    assert "The PowerPoint brief was not made" in page and "The file is empty." in page
    page = browser.text("/export/shipments.pptx", status=400, data={"table": "origin,price,rate\nXXX,100,5%\n"})
    assert "No row of the table could be assessed" in page and "Unknown country" in page


def test_the_pages_offer_the_brief(browser):
    assert '<a href="/export/shipment.pptx?' in browser.text("/shipment")
    assert 'action="/export/shipments.pptx"' in browser.text("/shipments?sample=1")


def test_the_file_brief_sums_the_page_and_lists_the_rows_not_read(client):
    """Line A is the README shipment, 7,985.70 (1,500 + 6,250 + 173.20 + 62.50); line B cannot be read."""
    table = "reference,origin,price,rate,transport\nA,CHN,50000,3%,ocean\nB,XXX,100,5%,air\n"
    response = client.post("/export/shipments.pptx", data={"table": table})
    assert response.status_code == 200 and response.mimetype == deck.MIMETYPE
    presentation = opened(response.data)
    bars, totals = stack(presentation)
    assert bars == {"Ordinary duty": 1500.00, "Heading 9903.05.31": 6250.00, "Merchandise processing fee": 173.20,
                    "Harbor maintenance fee": 62.50}
    assert totals["Duty and fees owed"] == 7985.70
    (rows,) = tables_of(titled(presentation.slides, "Rows not read")[0])
    assert rows[1][:2] == ["3", "B"] and "Unknown country" in rows[1][2]


def test_the_synthetic_file_brief_agrees_with_the_page(store, browser):
    assessed, rejected = batch.assess_file(store, SYNTHETIC_SHIPMENTS.read_bytes())
    presentation = opened(deck.batch_deck(store, assessed, rejected, synthetic=True))
    bars, totals = stack(presentation)
    owed = sum(a.result.owed for a in assessed)
    assert sum(bars.values()) == pytest.approx(owed, abs=0.01)
    page = browser.text("/shipments?sample=1")
    assert "Owed: <strong>$%s</strong>" % format(totals["Duty and fees owed"], ",.2f") in page
    first = " ".join(shape.text_frame.text for shape in presentation.slides[0].shapes if shape.has_text_frame)
    assert "60 shipments" in first and "SYNTHETIC" in first
    (not_read,) = titled(presentation.slides, "Rows not read")
    assert not tables_of(not_read) and "Every row of the file was read." in not_read.shapes[-1].text_frame.text


def test_the_file_brief_cites_each_heading_and_its_documents_once(store):
    assessed, rejected = batch.assess_file(store, SYNTHETIC_SHIPMENTS.read_bytes())
    presentation = opened(deck.batch_deck(store, assessed, rejected, synthetic=True))
    sources = titled(presentation.slides, "The rules and documents")
    rows = [row for slide in sources for table in tables_of(slide) for row in table[1:]]
    labels = [row[0] for row in rows]
    assert len(rows) == len({tuple(row) for row in rows})
    assert len([label for label in labels if not label.startswith("  status")]) == len(
        {label for label in labels if not label.startswith("  status")})
    bars, _ = stack(presentation)
    for heading in (label for label in bars if label.startswith("Heading ")):
        assert heading in labels
        documents = {e["document"] for s in (step for a in assessed for step in a.result.steps
                                              if step.part == "chapter 99") if "Heading " + s.layer.heading["htsno"]
                     == heading for e in s.layer.heading["program"].get("evidence", [])}
        for document in documents:
            assert any(document in row[1] and heading[len("Heading "):] in row[0] for row in rows), (heading, document)


def links_by_label(slides):
    """{first cell: (text of the row, link of its last cell)} of the sources tables."""
    out = {}
    for slide in slides:
        for shape in slide.shapes:
            if shape.has_table:
                for row in list(shape.table.rows)[1:]:
                    cells = list(row.cells)
                    runs = [run for p in cells[-1].text_frame.paragraphs for run in p.runs]
                    out[cells[0].text] = (" ".join(c.text for c in cells), runs[0].hyperlink.address if runs else "")
    return out


def test_the_brief_charts_both_arrival_fees_with_their_sources_and_who_pays(client):
    """A Great Lakes vessel's arrival passed on in full: APHIS 862.54 (7 CFR 354.3(b)(3), table 2) and CBP 604.47
    (19 CFR 24.22(b)(1)(i), CBP Dec. 26-14) on top of the README shipment's 7,985.70: 9,452.71."""
    query = ("origin=CHN&price=50000&freight=2000&insurance=200&rate=3%25&transport=ocean&conveyance=lakes+vessel"
             "&carrier_fees=both")
    presentation = opened(client.get("/export/shipment.pptx?" + query).data)
    bars, table = stack(presentation)
    assert bars["APHIS agricultural inspection fee"] == table["APHIS agricultural inspection fee"] == 862.54
    assert bars["CBP user fee"] == table["CBP user fee"] == 604.47
    assert table["Duty and fees owed"] == 9452.71
    sources = links_by_label(titled(presentation.slides, "The rule and document"))
    aphis, cbp = sources["APHIS inspection fee"], sources["CBP user fee on carriers"]
    assert "Great Lakes or Cascadia vessel $862.54" in aphis[0] and aphis[1] == fees.AQI_RULE
    assert "vessel $604.47 up to $8,237.06" in cbp[0] and "91 FR 48398" in cbp[0] and cbp[1] == fees.CBP_SOURCE_URL
    notes = titled(presentation.slides, "Duty and fees")[0].notes_slide.notes_text_frame.text
    assert "the carrier normally pays these, not the importer" in notes
    assert "APHIS agricultural inspection fee: paid by the vessel's master, owner, operator or agent " \
           "(7 CFR 354.3(b)(3), table 2" in notes
    assert "CBP user fee: paid by the vessel's master, a licensed deck officer or the purser (19 CFR 24.22(b)(1)(i)" \
           in notes


def test_a_capped_cbp_fee_is_the_bar_of_the_brief(store):
    """The 14th vessel arrival of the calendar year pays CBP the rest of its 8,237.06 limit: 378.95."""
    result = batch.assess_text(store, {"origin": "CHN", "price": "50000", "rate": "3%", "transport": "ocean",
                                       "conveyance": "vessel", "carrier_fees": "cbp", "crossing": "14"})
    bars, table = stack(opened(deck.shipment_deck(store, result)))
    assert bars["CBP user fee"] == table["CBP user fee"] == 378.95
    assert "APHIS agricultural inspection fee" not in bars


def test_a_brief_without_arrival_fees_says_the_carrier_owes_them(store):
    presentation = opened(deck.shipment_deck(store, assess(store, case("A"))))
    notes = titled(presentation.slides, "Duty and fees")[0].notes_slide.notes_text_frame.text
    assert "Arrival fees: none is charged on this shipment" in notes and "owed by the carrier" in notes
    assert "CBP charges its own user fee too ($604.47 a vessel, up to a yearly limit)" in notes


def test_the_file_brief_charges_one_aircraft_arrival_once(store):
    """Three rows on aircraft AF-62 (test_customs_batch): 320.61 once, 14,667.01 owed."""
    from test_customs_batch import THREE_ON_ONE_AIRCRAFT
    assessed, rejected = batch.assess_file(store, THREE_ON_ONE_AIRCRAFT)
    presentation = opened(deck.batch_deck(store, assessed, rejected))
    bars, totals = stack(presentation)
    assert bars["APHIS agricultural inspection fee"] == 320.61 and totals["Duty and fees owed"] == 14667.01
    notes = titled(presentation.slides, "Duty and fees")[0].notes_slide.notes_text_frame.text
    assert "APHIS agricultural inspection fee on aircraft arrivals: paid by the airline or its agent" in notes
    sources = links_by_label(titled(presentation.slides, "The rules and documents"))
    assert sources["APHIS inspection fee"][1] == fees.AQI_RULE
    assert sources["CBP user fee on carriers"][1] == fees.CBP_SOURCE_URL


# -- barges, private craft and exempt arrivals ---------------------------------------------------------------------

def test_the_brief_charts_a_barges_fee_and_a_private_vessels_decal_to_the_cent_of_the_worksheet(store):
    """CBP Dec. 26-14 table 1: a barge from Canada pays CBP 152.15 an arrival; its 14th arrival of the year the
    rest of the 2,074.83 limit, 2,074.83 - 13 x 152.15 = 96.88. A private vessel pays 38.04 on its first arrival."""
    for fields, label, amount in (
            ({"conveyance": "lakes barge", "carrier_fees": "both", "crossing": "14"}, "CBP barge and bulk carrier fee",
             96.88),
            ({"conveyance": "private vessel"}, "CBP private vessel or aircraft fee", 38.04)):
        result = batch.assess_text(store, dict({"origin": "CAN", "price": "40000", "rate": "Free",
                                                "transport": "ocean"}, **fields))
        bars, table = stack(opened(deck.shipment_deck(store, result)))
        worksheet = {deck.line_label(s): s.amount for s in result.steps if s.part == "fee"}
        assert bars[label] == table[label] == worksheet[label] == amount
        assert table["Duty and fees owed"] == round(result.owed, 2)
    notes = titled(opened(deck.shipment_deck(store, result)).slides, "Duty and fees")[0] \
        .notes_slide.notes_text_frame.text
    assert "CBP private vessel or aircraft fee: paid by the master or other person in charge of the vessel, usually " \
           "its owner (19 CFR 24.22(e)(1) and (2)" in notes
    assert "APHIS charges private craft no fee" in notes


def test_an_exempt_ferry_is_a_bar_of_zero_and_the_notes_quote_the_rule(store):
    result = batch.assess_text(store, {"origin": "CAN", "price": "40000", "rate": "Free", "transport": "ocean",
                                       "conveyance": "vessel", "carrier_fees": "both", "exempt": "ferry"})
    bars, table = stack(opened(deck.shipment_deck(store, result)))
    assert bars["APHIS agricultural inspection fee"] == table["APHIS agricultural inspection fee"] == 0
    assert bars["CBP user fee"] == table["CBP user fee"] == 0
    notes = titled(opened(deck.shipment_deck(store, result)).slides, "Duty and fees")[0] \
        .notes_slide.notes_text_frame.text
    assert "CBP user fee: paid by nobody: it is zero because the arrival is a ferry" in notes
    assert "19 CFR 24.22(b)(4)(iv) says \u201cA ferry except for a ferry that began operations on or after August 1, " \
           "1999" in notes
    assert "7 CFR 354.3(a), definition of commercial vessel says \u201cCommercial vessel." in notes


def test_the_file_brief_of_three_barge_arrivals_charts_the_limit(store):
    """Arrivals 13, 14 and 15 of one barge: 152.15 + 96.88 + 0 = 249.03 (test_customs_batch, by hand)."""
    from test_workbook import THREE_BARGE_ARRIVALS
    assessed, rejected = batch.assess_file(store, THREE_BARGE_ARRIVALS)
    presentation = opened(deck.batch_deck(store, assessed, rejected))
    bars, totals = stack(presentation)
    assert bars["CBP barge and bulk carrier fee"] == 249.03
    assert totals["Duty and fees owed"] == round(sum(a.result.owed for a in assessed), 2)
    notes = titled(presentation.slides, "Duty and fees")[0].notes_slide.notes_text_frame.text
    assert "CBP barge and bulk carrier fee on lakes barge arrivals: paid by the barge's or bulk carrier's operator" in notes


def test_a_company_named_only_in_an_appendix_gives_the_same_deposits_in_the_brief(client):
    """Absolute Lumber Products, named in the appendices of companies not examined of both 2024 lumber reviews:
    10.64% and 14.08% of $100,000, $10,640.00 and $14,080.00 (see test_deposit_workbook)."""
    query = LUMBER.replace("West+Fraser+Mills+Ltd.", "Absolute+Lumber+Products+Ltd.")
    presentation = opened(client.get("/export/shipment.pptx?" + query).data)
    (slide,) = titled(presentation.slides, "Antidumping and countervailing orders")
    _, chosen = tables_of(slide)
    assert [row[:3] for row in chosen[1:]] == [["Antidumping", "A-122-857", "10.64%"],
                                              ["Countervailing", "C-122-858", "14.08%"]]
    assert chosen[1][3] == ("the rate Federal Register notice 2026-21296 sets for the companies not examined one by "
                            "one, whose list names Absolute Lumber Products Ltd. Notice 2026-21296, under "
                            "\u201cNon-Selected Exporters/Producers\u201d: \u201cAbsolute Lumber Products Ltd.\u201d")
    assert "2026-23520" in chosen[2][3]
    bars, table = stack(presentation)
    assert bars["Antidumping deposit"] == 10640.00 and bars["Countervailing deposit"] == 14080.00


DRONES = {"origin": "GBR", "hts": "8806.22.00.00", "price": "23456", "terms": "FOB", "transport": "air",
          "product_lists": "9903.08.23"}


@pytest.mark.parametrize("declared,heading,refunded,after", [({"2026-16979 (8)(c)"}, "$1,393.29", "$2,786.58",
                                                              "$1,985.87"),
                                                             (set(), "$0.00", "$1,393.29", "$3,379.16")])
def test_the_drawback_slide_says_which_condition_applied(store, declared, heading, refunded, after):
    """The drones of tests/test_customs_drawback.py, 60% used to make exports, worked by hand there: 1,393.29 a
    10% line when allowed; heading 9903.08.23's only with (8)(c) declared. The table holds the amounts to the cent;
    the conditions table and the notes say which of (8)(a)-(c) were met and quote each."""
    from tariffatlas.customs import drawback
    result = batch.assess_text(store, DRONES)
    claim = drawback.Claim(0.6, "manufacturing", frozenset(declared))
    slide, = titled(opened(deck.shipment_deck(store, result, [], claim=claim)).slides, "Drawback on the share")
    lines, conditions = tables_of(slide)
    found = {row[0]: row[1:] for row in lines[1:]}
    assert found["9903.08.23"][:2] == ["$2,345.60", heading] and found["9903.05.81"][:2] == ["$2,345.60", "$1,393.29"]
    assert found["Refunded"][1] == refunded
    assert found["9903.08.23"][2] == ("conditions (8)(a), (8)(b), (8)(c) met" if declared else
                                      "refused: condition (8)(c) not met")
    assert [row[:3] for row in conditions[1:]] == [["9903.08.23", "(8)(a) of 2026-16979", "met"],
                                                   ["9903.08.23", "(8)(b) of 2026-16979", "met"],
                                                   ["9903.08.23", "(8)(c) of 2026-16979",
                                                    "met" if declared else "not met"]]
    text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert "60% of the goods used to make goods that were exported" in text and after in text
    notes = slide.notes_slide.notes_text_frame.text
    assert ("Heading 9903.08.23, condition (8)(c) of Federal Register 2026-16979 (%s): “At least 85 percent of the "
            "content of the article is a product of Trade Agreement Partners”" % ("met" if declared else "not met")
            ) in notes


def test_no_drawback_slide_without_a_share_exported(store):
    result = batch.assess_text(store, DRONES)
    assert titled(opened(deck.shipment_deck(store, result, [])).slides, "Drawback") == []


def test_the_brief_link_carries_the_drawback_claim(client):
    query = "&".join("%s=%s" % kv for kv in DRONES.items()) + "&exported=60&drawback=manufacturing"
    response = client.get("/export/shipment.pptx?" + query)
    assert response.status_code == 200
    slide, = titled(opened(response.data).slides, "Drawback on the share")
    assert "not met" in slide.notes_slide.notes_text_frame.text

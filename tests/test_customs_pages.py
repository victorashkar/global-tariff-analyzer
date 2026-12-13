import io
import re

import pytest

from tariffatlas.web.app import MAX_UPLOAD_BYTES


BASE = "origin=CHN&price=50000&freight=2000&insurance=200&rate=3%25&transport=ocean"


def test_the_form_opens_with_a_labelled_example_that_matches_the_hand_calculation(browser):
    html = browser.text("/shipment")
    assert "invented example" in html and "$7,985.70" in html and "$60,185.70" in html


def test_changing_an_input_changes_the_worksheet(browser):
    html = browser.text("/shipment?" + BASE + "&product_lists=9903.82.02")
    assert "keeps goods under 9903.82.02 out of this action" in html
    assert "$25,000.00" in html and "invented example" not in html


def test_several_product_lists_can_be_chosen(browser):
    html = browser.text("/shipment?" + BASE + "&product_lists=9903.88.03&product_lists=9903.82.02")
    assert "$12,500.00" in html and "$25,000.00" in html


@pytest.mark.parametrize("query,message", [
    ("origin=CHN&price=&rate=3%25", "Price is missing"), ("origin=CHN&price=abc&rate=3%25", "must be a number"),
    ("origin=CHN&price=10&rate=lots", "Cannot read the rate"), ("origin=XXX&price=10&rate=3%25", "Unknown country"),
    ("origin=CHN&price=10&rate=3%25&product_lists=9903.01.01", "not a live product-list heading"),
    ("origin=CHN&price=10&rate=5%C2%A2/kg", "needs the quantity in kg")])
def test_wrong_input_gives_a_message_and_no_result(browser, query, message):
    html = browser.text("/shipment?" + query)
    assert 'role="alert"' in html and message in html and "<h2>Worksheet" not in html
    assert message in browser.text("/export/shipment.csv?" + query, 400)


def test_typed_text_is_escaped(browser):
    assert "<script>x" not in browser.text("/shipment?origin=CHN&price=<script>x&rate=<script>x")


def test_the_export_link_of_the_page_gives_the_same_worksheet(browser):
    for url in ("/shipment", "/shipment?" + BASE):
        link = re.search(r'href="(/export/shipment\.csv[^"]*)"', browser.text(url)).group(1)
        rows = browser.rows(link.replace("&amp;", "&"))
        owed = next(r for r in rows if r["item"] == "Duty and fees owed")
        assert float(owed["usd"]) == 7985.70
        assert sum(float(r["usd"]) for r in rows if r["part"] in ("duty", "chapter 99", "fee")) == pytest.approx(7985.70)


def test_brazil_offers_the_choice_between_two_readings(browser):
    query = "/shipment?origin=BRA&price=10000&rate=Free&transport=air"
    assert "$2,500.00" in browser.text(query)
    assert "$1,250.00" in browser.text(query + "&two_headings=add")


def test_the_sample_says_it_is_synthetic_and_is_fully_assessed(browser):
    html = browser.text("/shipments?sample=1")
    assert "SYNTHETIC data" in html and "60 assessed, 0 not" in html
    assert "SYNTHETIC" not in browser.text("/shipments")


def upload(browser, raw, url="/shipments", status=200):
    return browser.text(url, status, data={"file": (io.BytesIO(raw), "a.csv")}, content_type="multipart/form-data")


def test_an_uploaded_file_shows_results_and_rejected_rows(browser):
    html = upload(browser, b"reference,origin,price,rate\nA1,CHN,1000,Free\nB2,CHN,x,Free\n")
    assert "1 assessed, 1 not" in html and "B2" in html and "must be a number" in html


def test_a_pasted_table_works_like_a_file(browser):
    html = browser.text("/shipments", data={"table": "origin,price,rate\nJPN,1000,Free\n"})
    assert "1 assessed, 0 not" in html and "Japan" in html


@pytest.mark.parametrize("raw,message", [(b"", "empty"), (b"a,b\n1,2\n", "Missing: origin, price, rate"),
                                         (b"\xff\xfe", "UTF-8"),
                                         (b"orig\x00in,price,rate\nCHN,1,Free\n", "not a readable CSV")])
def test_unusable_uploads_give_a_message(browser, raw, message):
    assert message in upload(browser, raw)
    assert message in upload(browser, raw, "/export/shipments.csv", status=400)


def test_too_large_an_upload_is_explained(browser):
    assert "limited to 1 MB" in upload(browser, b"x" * (MAX_UPLOAD_BYTES + 10), status=413)


def test_the_batch_export_lists_every_row_in_file_order(browser):
    rows = browser.rows("/export/shipments.csv", data={
        "table": "reference,origin,price,rate\n=A1,CHN,1000,Free\nB2,CHN,x,Free\nC3,JPN,1000,Free\n"})
    assert [r["reference"] for r in rows] == ["'=A1", "B2", "C3"]
    assert rows[0]["chapter_99_usd"] == "125.00" and "must be a number" in rows[1]["result"]


def test_the_template_has_the_documented_columns(browser):
    assert browser.text("/export/shipments-template.csv").startswith("reference,origin,price,terms")


def test_each_other_origin_has_a_break_even_price(browser):
    html = browser.text("/shipment?origin=CHN&price=10000&rate=4%25&transport=air")
    assert "$10,354." in html and "$10,000.00" in html


def test_deposits_appear_as_their_own_lines_and_leave_the_other_origins(browser):
    html = browser.text("/shipment?" + BASE + "&antidumping=25.5&countervailing=10")
    assert "Antidumping duty cash deposit" in html and "$12,750.00" in html and "$25,735.70" in html
    assert "shown without them" in html


def test_an_informal_entry_can_be_chosen_on_the_form(browser):
    html = browser.text("/shipment?origin=CHN&price=2000&rate=3%25&entry_type=informal+by+CBP")
    assert "flat fee of an informal by CBP entry" in html and "$12.45" in html
    assert "informal entry is only for goods worth" in browser.text(
        "/shipment?origin=CHN&price=3000&rate=3%25&entry_type=informal+manual")


def test_a_first_sale_price_can_be_entered_on_the_form(browser):
    html = browser.text("/shipment?" + BASE + "&first_sale=40000")
    assert "First sale: price the middleman paid the producer" in html and "saves $1,597.14" in html


def test_drawback_is_shown_line_by_line_and_exported(browser):
    """Half exported unused: 99% x 50% of 1,500 and 6,250 = 742.50 + 3,093.75 = 3,836.25."""
    query = BASE + "&exported=50&drawback=unused"
    html = browser.text("/shipment?" + query)
    assert "Drawback on the share exported" in html and "$3,836.25" in html and "$4,149.45" in html
    rows = [r for r in browser.rows("/export/shipment.csv?" + query) if r["part"] == "drawback"]
    assert sum(float(r["usd"]) for r in rows) == pytest.approx(3836.25)


def test_a_wrong_share_exported_keeps_the_worksheet_and_explains(browser):
    html = browser.text("/shipment?" + BASE + "&exported=150")
    assert "Drawback not computed" in html and "<h2>Worksheet" in html
    assert "between 0 and 100" in browser.text("/export/shipment.csv?" + BASE + "&exported=150", 400)


def kept_link(browser, url):
    link = re.search(r'href="(/shipment\?[^"]*kept=[^"]*)"', browser.text(url)).group(1)
    return link.replace("&amp;", "&")


def test_a_kept_version_shows_what_a_later_change_did(browser):
    link = kept_link(browser, "/shipment?" + BASE)
    assert "No line has changed" in browser.text(link)
    html = browser.text(link.replace("rate=3%25", "rate=5%25", 1))
    assert "rate: 3% to 5%" in html
    assert "<td>Ordinary duty (ad valorem)</td><td class=\"num\">$1,500.00</td><td class=\"num\">$2,500.00</td>" in html
    assert "<td>Duty and fees owed</td><td class=\"num\">$7,985.70</td><td class=\"num\">$8,985.70</td>" in html


def test_the_example_can_be_kept_too(browser):
    assert "kept=origin%3DCHN" in kept_link(browser, "/shipment")


def test_a_kept_version_that_no_longer_reads_is_reported(browser):
    html = browser.text("/shipment?" + BASE + "&kept=origin%3DCHN%26price%3Dabc%26rate%3D3%2525")
    assert "kept version cannot be assessed" in html and "<h2>Worksheet" in html


def test_the_form_looks_up_a_code_and_lists_the_lines_beside_it(browser):
    html = browser.text("/shipment?origin=MEX&price=5000&hts=0805.10.00.20&quantity=1000&transport=land")
    assert "Ordinary rate used: <strong>looked up by HTS code</strong>: 1.9¢/kg for HTS 0805.10.00.20" in html
    assert "Temple oranges" in html and "Other lines under 0805.10" in html and "$19.00" in html


def test_a_code_that_does_not_exist_is_a_message_on_the_page(browser):
    html = browser.text("/shipment?origin=CHN&price=5000&hts=0101.99.99.99")
    assert "HTS code: 0101.99.99.99 is not in chapters 1 to 97" in html and "Worksheet" not in html


TIRES = "origin=CHN&price=50000&transport=ocean&hts=4011.20.1015"
SAWBLADES = "origin=CHN&price=50000&transport=ocean&hts=8202.39.00.40"


def test_the_worksheet_lists_the_orders_on_the_code_with_links(browser):
    html = browser.text("/shipment?" + TIRES)
    assert "4 orders on goods of China" in html
    for case in ("A-570-040", "A-570-082", "C-570-041", "C-570-083"):
        assert "<td>%s</td>" % case in html
    assert "https://www.federalregister.gov/" in html and "the written description of the goods decides" in html
    assert "No deposit is counted yet" in html
    # two orders of each kind: the broker must choose, so no case is filled in
    assert 'name="antidumping_case" value=""' in html and 'name="countervailing_case" value=""' in html


def test_the_only_order_of_its_kind_is_filled_in(browser):
    html = browser.text("/shipment?" + SAWBLADES)
    assert "1 order on goods of China names an HTS number" in html and "2009-11-04" in html
    assert 'name="antidumping_case" value="A-570-900"' in html and 'name="countervailing_case" value=""' in html


def test_a_typed_case_and_rate_name_the_case_on_the_deposit_line(browser):
    html = browser.text("/shipment?" + SAWBLADES + "&antidumping_case=A-570-900&antidumping=10")
    assert "Antidumping duty cash deposit, case A-570-900" in html and "No deposit is counted yet" not in html
    rows = browser.rows("/export/shipment.csv?" + TIRES + "&antidumping_case=A-570-040&antidumping=10")
    assert any(r["part"] == "order" and r["item"].startswith("C-570-083 countervailing") for r in rows)


def test_the_same_code_from_another_origin_finds_neither_order(browser):
    html = browser.text("/shipment?" + TIRES.replace("CHN", "JPN"))
    assert "A-570-040" not in html and "C-570-041" not in html


def test_a_case_number_of_the_wrong_kind_is_refused(browser):
    html = browser.text("/shipment?" + TIRES + "&antidumping_case=C-570-041")
    assert 'role="alert"' in html and "antidumping case number must look like A-570-900" in html


def test_drawback_names_the_orders_and_refunds_no_deposit(browser):
    html = browser.text("/shipment?" + TIRES + "&antidumping_case=A-570-040&antidumping=10&exported=100")
    assert "The goods may be under 4 antidumping or countervailing orders (A-570-040, A-570-082, C-570-041, C-570-083)" in html
    assert "not refunded (19 CFR 191.3(c))" in html


def test_the_form_asks_for_the_conveyance_and_filing_and_charges_them(browser):
    """7,985.70 + 4.15 surcharge + 3,059.61 vessel fee = 11,049.46."""
    html = browser.text("/shipment?" + BASE + "&filing=manual&conveyance=vessel&food=yes")
    assert 'name="conveyance"' in html and 'name="filing"' in html
    assert "Surcharge for manual entry" in html and "$3,059.61" in html and "$11,049.46" in html
    assert "FDA prior notice" in html and "8 hours" in html


def test_a_vessel_by_land_is_a_message_on_the_page(browser):
    html = browser.text("/shipment?origin=CAN&price=1000&rate=Free&transport=land&conveyance=vessel")
    assert "A vessel arrives by ocean transport, not land." in html


def test_a_batch_shows_one_arrival_fee_for_three_lines(browser):
    table = ("reference,origin,price,rate,transport,conveyance,arrival\n"
             "A,CHN,50000,3%,ocean,vessel,V-1\nB,CHN,20000,Free,ocean,vessel,V-1\nC,VNM,30000,Free,ocean,vessel,V-1\n")
    html = browser.text("/shipments", data={"table": table})
    assert "3 assessed" in html and html.count("= $3,059.61") == 1 and html.count("= $0.00") >= 2 and "charged once for arrival V-1" in html


def test_the_form_offers_the_fees_the_carrier_passes_on(browser):
    """A truck's crossing with both fees: 14.50 to APHIS and 7.60 to CBP, the 22.10 of CBP Dec. 26-14 footnote 2."""
    html = browser.text("/shipment?origin=CAN&price=1000&rate=Free&transport=land&conveyance=truck&carrier_fees=both")
    assert 'name="carrier_fees"' in html and '<option value="both" selected>' in html
    assert "$14.50" in html and "$7.60" in html and "CBP user fee" in html
    html = browser.text("/shipment?origin=CHN&price=1000&rate=Free&transport=air&conveyance=aircraft&carrier_fees=cbp")
    assert "CBP charges no fee on the arrival of a commercial aircraft" in html


def test_the_form_offers_barges_private_craft_and_exemptions(browser):
    """A ferry from Canada owes neither arrival fee: each line is $0.00 and quotes the rule that waives it. A barge
    from Canada pays CBP 152.15 (CBP Dec. 26-14 table 1), not the 604.47 of a ship."""
    html = browser.text("/shipment?origin=CAN&price=1000&rate=Free&transport=ocean&conveyance=vessel"
                        "&carrier_fees=both&exempt=ferry")
    assert 'name="exempt"' in html and '<option value="ferry" selected>' in html
    assert "19 CFR 24.22(b)(4)(iv)" in html and "with the exception of any aircraft or ferry" in html
    assert html.count("not owed: a ferry") == 2
    html = browser.text("/shipment?origin=CAN&price=1000&rate=Free&transport=ocean&conveyance=barge&carrier_fees=cbp")
    assert '<option value="barge" selected>' in html and "CBP barge and bulk carrier fee" in html
    assert "$152.15" in html and "$2,074.83" in html
    html = browser.text("/shipment?origin=CAN&price=1000&rate=Free&transport=ocean&conveyance=private+vessel"
                        "&carrier_fees=aphis")
    assert "APHIS charges no fee on a private vessel or aircraft" in html


DRONES = ("origin=GBR&hts=8806.22.00.00&price=23456&terms=FOB&transport=air&product_lists=9903.08.23"
          "&exported=60&drawback=manufacturing")
CONTENT = "&drawback_met=2026-16979+%288%29%28c%29"


@pytest.mark.parametrize("ticked,heading,refunded,after", [(CONTENT, "$1,393.29", "$2,786.58", "$1,985.87"),
                                                           ("", "$0.00", "$1,393.29", "$3,379.16")])
def test_the_worksheet_shows_each_drawback_condition_and_whether_it_is_met(browser, ticked, heading, refunded, after):
    """The drones of tests/test_customs_drawback.py, worked by hand there: each 10% line is 2,345.60 and gives back
    99% x 60% x 2,345.60 = 1,393.29 when allowed. Heading 9903.08.23's comes back only with (8)(c) ticked."""
    html = browser.text("/shipment?" + DRONES + ticked)
    assert "Drawback conditions the proclamations set" in html
    assert "(8)(a) of" in html and "(8)(b) of" in html and "(8)(c) of" in html
    assert "no stored order&#39;s scope names the goods&#39; HTS code, from any country" in html
    assert "GBR is a partner the paragraph names" in html
    assert ("the user says it is met" in html) == bool(ticked) and ("not confirmed by the user" in html) != bool(ticked)
    row = re.search(r"<tr><td>9903\.08\.23, Unmanned aircraft and components</td>.*?</tr>", html).group(0)
    assert row.endswith('<td class="num">%s</td></tr>' % heading)
    assert '<td class="num">%s</td></tr>' % refunded in html and '<td class="num">%s</td></tr>' % after in html
    assert ('value="2026-16979 (8)(c)" checked' in html) == bool(ticked)
    rows = [r for r in browser.rows("/export/shipment.csv?" + DRONES + ticked) if r["part"] == "drawback condition"]
    assert [r["rule"].split(":")[0] for r in rows] == ["met", "met", "met" if ticked else "not met"]
    assert rows[2]["item"] == ("9903.08.23, document 2026-16979 (8)(c): At least 85 percent of the content of the "
                               "article is a product of Trade Agreement Partners")


def test_the_metals_shipment_checks_all_four_conditions_of_the_whole_proclamation(browser):
    """2026-06960 is stored whole, so paragraph (13) has its four conditions: (a), (b) (no code: asked) and (d) are
    ticked by the user, (c) is decided by the origin, and China is not a Trade Agreement Partner."""
    html = browser.text("/shipment?" + BASE + "&product_lists=9903.82.02&exported=40&drawback=manufacturing")
    assert "cut off" not in html
    for paragraph in ("(13)(a)", "(13)(b)", "(13)(d)"):
        assert 'value="2026-06960 %s"' % paragraph in html
    assert 'value="2026-06960 (13)(c)"' not in html and "CHN is not a partner the paragraph names" in html

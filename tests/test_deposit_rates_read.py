"""The deposit rates of the orders whose notices print no rate table of their own, print one table for several
countries, or send the reader to the final determination; and the lists of companies not examined printed without
numbers, as exporter and producer pairs, or inside the text. Every rate and every company read is checked against
the line it quotes; three shipments are worked by hand through the page, the workbook and the brief."""
import io
import json
import re
from urllib.parse import urlencode

import pptx
import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import batch, deck, deposits, workbook
from tariffatlas.paths import DATA
from tariffatlas.sources import deposit_rates

NOTICES = [json.loads(line) for line in (DATA / "adcvd" / "rate_notices.jsonl").read_text(encoding="utf-8")
           .splitlines() if line]
BY_NUMBER = {n["document_number"]: n for n in NOTICES}


@pytest.fixture(scope="module")
def parsed(store):
    """(notices, rates, gaps, appendix companies) as the store reads them from the committed notices."""
    countries = dict(store.book.connection.execute("SELECT case_number, country FROM adcvd_order"))
    found, rates, gaps = deposit_rates.parse(NOTICES, countries)
    return found, rates, gaps, deposit_rates.appendix_companies(NOTICES, found)


def flat(text):
    """Text as a row is quoted: dot leaders and runs of spaces closed up, character codes as letters."""
    return deposit_rates.quoted([text])


def words(text):
    return set(re.findall(r"[a-z0-9]+", flat(text).lower()))


def figures(text):
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)}


MEMBERS = re.compile(r"part of the [\w' -]+-wide entity")


# -- every row against the line it quotes ----------------------------------------------------------------------

def test_every_rate_is_quoted_from_its_notice_and_the_quote_prints_the_rate(parsed):
    """A table row's quote is a run of the notice's table, a sentence's quote a clause of its cash deposit text;
    the rate is a figure of the quote. A company the text says is "part of the China-wide entity" prints no figure
    of its own: it pays the entity's rate, which the notice's all-others quote prints."""
    found, rates, _, _ = parsed
    others = {(n["case_number"], n["document_number"]): n for n in found}
    assert len(rates) == 7018
    for row in rates:
        notice = BY_NUMBER[row["document_number"]]
        if row["source"] == "table":
            place = flat(" ".join(t["table"] for t in notice["tables"]))
        else:
            place = flat(" ".join(s["text"] for s in notice.get("statements", [])))
        assert row["quote"] and row["quote"] in place, row
        if row["source"] == "text" and MEMBERS.search(row["quote"]):
            stated = others[(row["case_number"], row["document_number"])]
            assert row["rate"] == stated["all_others_rate"] and row["rate"] in figures(stated["all_others_quote"])
        else:
            assert row["rate"] in figures(row["quote"]), row
        assert row["paragraph"] or row["source"] == "table" and not notice["tables"][0].get("heading"), row


def test_every_company_a_row_names_is_printed_in_its_quote(parsed):
    """The exporter and producer of every company row are made of the words of its quoted line, so that no name
    is cut at the wrong column or carries a word of the next one. Labels the reader writes itself (the country-wide
    entity of a class of goods) are left out."""
    _, rates, _, _ = parsed
    named = [r for r in rates if r["kind"] == "company" and "-wide entity: " not in r["exporter"]]
    assert len(named) > 6000
    for row in named:
        assert words(row["exporter"] + " " + row["producer"]) <= words(row["quote"]), row


def test_every_rate_read_from_text_names_the_paragraph_it_is_printed_under(parsed):
    _, rates, _, _ = parsed
    stated = [r for r in rates if r["source"] == "text"]
    assert len(stated) == 18
    assert all(r["paragraph"] for r in stated)
    # pencils and cement (no rate before), and one company each in reviews of polyethylene bags from Thailand,
    # polyester staple fiber from Taiwan and hand trucks from China that print no table
    assert {r["case_number"] for r in stated} == {"A-570-827", "A-588-815", "A-549-821", "A-583-833", "A-570-891"}
    assert {(r["exporter"], r["rate"]) for r in stated if r["case_number"] != "A-570-827"} == {
        ("Onoda", 24.27), ("Onoda", 70.52), ("Nihon", 69.89), ("Beyond Packaging", 122.88),
        ("K. International Packaging", 122.88), ("FENC", 0.00), ("New-Tec", 0.00)}


def test_every_company_of_a_list_not_examined_is_printed_in_that_list(parsed):
    """4,133 names from 90 notices (3,372 from 83 before lists without numbers, pairs and lists in the text were
    read): each name's words are in the list it was read from."""
    _, _, _, appendix = parsed
    assert len(appendix) == 4133
    assert len({a["document_number"] for a in appendix}) == 90
    for entry in appendix:
        listed = " ".join(a["text"] for a in BY_NUMBER[entry["document_number"]]["appendix"])
        assert words(entry["company"] + " " + entry["producer"]) <= words(listed), entry


def test_every_exporter_and_producer_pair_starts_on_one_printed_line(parsed):
    """In a list of pairs the exporter is printed in the left column and its producer on the same line to the
    right; a name too long for its column goes on below. So each pair's exporter starts a line of the list and its
    producer starts further along that line."""
    _, _, _, appendix = parsed
    pairs = [a for a in appendix if a["producer"]]
    assert len(pairs) == 726
    for entry in pairs:
        text = " ".join(a["text"] for a in BY_NUMBER[entry["document_number"]]["appendix"])
        lines = [deposit_rates.quoted([line]) for line in text.splitlines()]
        exporter, producer = flat(entry["company"])[:14], flat(entry["producer"])[:14]
        assert any(re.sub(r"^\d+\.?\s*", "", line).startswith(exporter)
                   and producer in line[len(exporter):] for line in lines), entry


# -- the orders read now ---------------------------------------------------------------------------------------

def test_the_gaps_left_are_the_orders_no_stored_notice_gives_a_rate(parsed):
    """30 of the 50 orders without a rate are read. What is left: two suspension agreements, nine orders whose
    notices predate the Federal Register's online text, six whose only stored notices are yearly lists of old
    orders, two whose tables do not say which rows are the country's, and one whose order points to a final
    determination the Federal Register's search does not return."""
    _, _, gaps, _ = parsed
    assert len(gaps) == 20
    assert {g["case_number"] for g in gaps} == {
        "A-201-845", "A-821-802", "A-351-809", "A-357-818", "A-533-806", "A-570-826", "A-570-935", "A-583-605",
        "A-583-820", "C-351-504", "C-533-807", "A-351-503", "A-351-602", "A-570-002", "A-583-803", "A-588-602",
        "A-588-704", "C-560-831", "C-570-061", "C-570-931"}


def rates_of(store, case):
    return {r.label: (r.rate, r.document_number) for r in store.book.deposit_rates(case)}


def test_a_review_that_states_its_rates_in_words_is_read(store):
    """Gray portland cement from Japan (A-588-815). Its 1995 review (95-20929) prints no table; its cash deposit
    paragraph reads "(1) The cash deposit rate for Onoda will be 24.27; ... and (4) the ``all others'' rate, as
    established in the original investigation, will be 70.23 percent." An amendment of the same year (95-18859)
    reads "The new rates are: 70.52 for Onoda; 69.89 for Nihon; and 70.23 for ``All Others''": Nihon keeps 69.89,
    Onoda takes 24.27 from the later review."""
    assert rates_of(store, "A-588-815") == {"Onoda": (24.27, "95-20929"), "Nihon": (69.89, "95-18859")}
    others = store.book.all_others("A-588-815")
    assert (others.rate, others.document_number) == (70.23, "95-20929")
    assert others.quote.endswith("(4) the ``all others'' rate, as established in the original investigation, will be "
                                 "70.23 percent.")


def test_companies_the_text_puts_in_the_country_wide_entity_pay_its_rate(store):
    """Cased pencils from China (A-570-827), review of 2021-2022 (2023-25290): "Accordingly, Wah Yuen, Tianjin
    Tonghe, and Ningbo Homey are part of the China-wide entity" and "the rate previously established for the
    China-wide entity, 114.90 percent, is not changed"."""
    assert rates_of(store, "A-570-827") == {name: (114.90, "2023-25290")
                                            for name in ("Wah Yuen", "Tianjin Tonghe", "Ningbo Homey")}
    assert store.book.all_others("A-570-827").rate == 114.90


@pytest.mark.parametrize("case, basis, rate, document", [
    ("A-552-803", "Vietnam-wide entity", 116.31, "2020-29110"),     # "The Vietnam-wide rate is 116.31 percent."
    ("A-570-814", "China-wide entity", 182.90, "2020-25950"),
])
def test_a_country_wide_rate_stated_in_words_is_read(store, case, basis, rate, document):
    others = store.book.all_others(case)
    assert (others.basis, others.rate, others.document_number) == (basis, rate, document)
    assert "%.2f" % rate in others.quote


def test_one_table_of_several_countries_is_split_by_the_country_printed_over_the_rows(store):
    """Brass rod (2024-13041) prints the rows of India and Korea in one table, under a line naming each country.
    Korea (A-580-916): Booyoung Industry 7.45 and Daechang 6.78, all others 6.94, the cash deposit column (adjusted
    for subsidy offsets); India (A-533-915): Rajhans Metals 0.00, Shree Extrusions 3.22, all others 0.00."""
    korea = {r.exporter: (r.rate, r.paragraph, r.quote) for r in store.book.deposit_rates("A-580-916")}
    assert korea == {
        "Booyoung Industry": (7.45, "Estimated Weighted-Average Dumping Margins / Korea", "Booyoung Industry 9.18 7.45"),
        "Daechang Co., Ltd./Seowon Co. Ltd./IMI Co. Ltd.": (6.78, "Estimated Weighted-Average Dumping Margins / Korea",
                                                           "Daechang Co., Ltd./Seowon Co. Ltd./IMI Co. Ltd 8.26 6.78")}
    assert store.book.all_others("A-580-916").rate == 6.94
    assert {r.exporter: r.rate for r in store.book.deposit_rates("A-533-915")} == {
        "Rajhans Metals Pvt Ltd.": 0.00, "Shree Extrusions Limited": 3.22}
    assert store.book.all_others("A-533-915").rate == 0.00


def test_two_tables_take_the_country_named_just_above_the_second(store):
    """Lemon juice (2023-03282): the table of Brazil, then "South Africa" over the second table. Granor Passi 73.69,
    Cape Fruit Processors 47.89 under A-791-827, printed under 'South Africa', not 'Brazil'."""
    rows = {r.exporter: (r.rate, r.paragraph) for r in store.book.deposit_rates("A-791-827")}
    assert rows == {"Cape Fruit Processors Pty. Ltd.": (47.89, "South Africa"),
                    "Granor Passi (Pty.) Ltd.": (73.69, "South Africa")}


def test_an_order_that_sends_the_reader_to_the_final_determination_takes_its_rates_from_it(store):
    """The order on thermoformed molded fiber products (2026-01604) prints no rates: it gives "the rates noted
    below" as a picture. Its final determination for Vietnam (2025-18890, fetched and stored) prints them:
    the Vietnam-wide entity 212.27 (the cash deposit column)."""
    order = BY_NUMBER["2026-01604"]
    assert not order["tables"] and order["points_to"]
    final = BY_NUMBER["2025-18890"]
    assert [p["document_number"] for p in final["pointed_from"]] == ["2026-01604"]
    others = store.book.all_others("A-552-845")
    assert (others.rate, others.document_number, others.quote) == (212.27, "2025-18890",
                                                                   "Vietnam-Wide Entity * 260.56 212.27")


def test_the_country_wide_rate_of_each_class_of_goods_is_a_choice_of_its_own(store):
    """Heavy forged hand tools from China (A-570-803, E7-17857) print one PRC-wide rate for each class."""
    rows = {r.exporter: r.rate for r in store.book.deposit_rates("A-570-803")}
    assert rows == {"PRC-wide entity: Axes/Adzes": 189.37, "PRC-wide entity: Bars/Wedges": 139.31,
                    "PRC-wide entity: Hammers/Sledges": 45.42, "PRC-wide entity: Picks/Mattocks": 98.77}


# -- three shipments worked by hand: the page, the workbook through its formulas, the brief -------------------

ONODA = {"origin": "JPN", "hts": "2523.29.00.00", "price": "100000", "terms": "FOB", "transport": "ocean",
         "antidumping_case": "A-588-815", "antidumping_company": "Onoda"}
BOOYOUNG = {"origin": "KOR", "hts": "7407.21.50.00", "price": "100000", "terms": "FOB", "transport": "ocean",
            "antidumping_case": "A-580-916", "antidumping_company": "Booyoung Industry"}
PAIR = "Chongqing Chen Hui Electric Machinery Co., Ltd. | Chongqing Kohler Motors Co., Ltd."
ENGINES = {"origin": "CHN", "hts": "8407.90.10.10", "price": "100000", "terms": "FOB", "transport": "ocean",
           "antidumping_case": "A-570-124", "antidumping_company": PAIR}

HAND = [
    # $100,000 of cement from Onoda: 24.27% x 100,000 = $24,270.00, from a review that states it in words
    (ONODA, 0.2427, 24270.00, "Notice 95-20929, under “Final Results of Review”: “(1) The cash "
                              "deposit rate for Onoda will be 24.27”"),
    # $100,000 of brass rod from Booyoung: 7.45% x 100,000 = $7,450.00, from the Korea rows of a five-country table
    (BOOYOUNG, 0.0745, 7450.00, "Notice 2024-13041, under “Estimated Weighted-Average Dumping Margins / Korea"
                                "”: “Booyoung Industry 9.18 7.45”"),
    # $100,000 of engines exported by Chen Hui and made by Kohler Motors: a pair of the order's list of separate-rate
    # companies, which pay 336.61% (342.88 less export subsidies): 3.3661 x 100,000 = $336,610.00
    (ENGINES, 3.3661, 336610.00, "Notice 2021-09318, under “Separate Rate Companies”: “%s”" % PAIR),
]


@pytest.mark.parametrize("query, rate, deposit, printed", HAND, ids=["text", "multi-country", "pair"])
def test_the_page_charges_the_rate_and_shows_where_it_is_printed(browser, query, rate, deposit, printed):
    html = browser.text("/shipment?" + urlencode(query))
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&#39;", "'").replace("&amp;", "&")
    case = query["antidumping_case"]
    assert "Antidumping duty cash deposit, case %s %g%% of $100,000" % (case, round(rate * 100, 4)) in text
    assert "${:,.2f}".format(deposit) in text
    company = query["antidumping_company"].replace("&", "&amp;")
    assert '<option value="%s" selected>' % company in html
    quote = printed.split(": “", 1)[1].rstrip("”")
    assert "“%s”" % quote in text.replace("&ldquo;", "“").replace("&rdquo;", "”")


@pytest.mark.parametrize("query, rate, deposit, printed", HAND, ids=["text", "multi-country", "pair"])
def test_the_workbook_looks_the_rate_up_and_the_brief_quotes_the_notice(store, query, rate, deposit, printed):
    result = batch.assess_text(store, query)
    assert [s.amount for s in result.steps if s.part == "deposit"] == [deposit]
    book = load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    sheet = Evaluator(book)
    assert sheet.name("Antidumping_company") == query["antidumping_company"]
    assert sheet.name("Antidumping_rate") == pytest.approx(rate)
    assert sheet.name("Antidumping_deposit") == deposit
    assert sheet.name("Owed") == pytest.approx(result.owed, abs=1e-9)
    rates = book["Deposit rates"]
    row = next(r for r in range(2, rates.max_row + 1) if rates.cell(r, 4).value == query["antidumping_company"])
    assert rates.cell(row, 13).value == printed.split(": “", 1)[1].rstrip("”")
    assert rates.cell(row, 12).value == printed.split("under “", 1)[1].split("”", 1)[0]
    sheet.set_name("Antidumping_company", "All others")       # the dropdown's last choice
    others = store.book.all_others(query["antidumping_case"])
    assert sheet.name("Antidumping_deposit") == round(100000 * others.rate / 100, 2)
    presentation = pptx.Presentation(io.BytesIO(deck.shipment_deck(store, result, store.orders_for(
        query["hts"], query["origin"]))))
    slide = next(s for s in presentation.slides if s.shapes.title.text.startswith("Antidumping and countervailing"))
    cells = [cell.text for shape in slide.shapes if shape.has_table for r in shape.table.rows for cell in r.cells]
    at = cells.index("Antidumping")                           # the row of the deposit chosen
    assert cells[at + 1:at + 3] == [query["antidumping_case"], "%g%%" % round(rate * 100, 4)]
    assert cells[at + 3].endswith(printed)


def test_an_exporter_with_a_producer_it_is_not_listed_with_pays_the_country_wide_rate(store):
    """Under A-570-124 a separate rate belongs to the pair: Chen Hui selling engines made by a producer it is not
    listed with pays the China-wide entity's 535.48%."""
    pick = deposits.find(store.book, "A-570-124", "Chongqing Chen Hui Electric Machinery Co., Ltd. | Loncin Motor "
                                                  "Co., Ltd.")
    assert (pick.rate, pick.fallback, pick.found_as) == (535.48, True, "China-wide entity")
    assert pick.quote == "China-Wide Entity 541.75 535.48"

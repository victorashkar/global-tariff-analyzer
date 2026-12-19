"""Countervailing rate tables placed by the order of the notice's head: biodiesel from Indonesia (C-560-831) and fine
denier polyester staple fiber from China (C-570-061), read by hand from the two stored notices, a notice whose
printed case number and table order disagree, the shipment page, workbook and brief, and the SharePoint review.

The two notices, as the Federal Register prints them (data/adcvd/rate_notices.jsonl, .cache/adcvd when refreshed):

2017-28480, 4 January 2018, "[C-357-821 and C-560-831] Biodiesel From the Republic of Argentina and the Republic of
Indonesia: Countervailing Duty Orders". One table, headed "Exporters/Producers from Argentina", whose rows run on
from Argentina's to Indonesia's with no heading between:
    LDC Argentina S.A 72.28 / Vicentin S.A.I.C 71.45 / All Others 71.87 /
    Wilmar Trading Co., Ltd 34.45 / PT Musim Mas 64.73 / All Others 38.95
The head lists Argentina's case first and Indonesia's second, and so does the title: the second block is Indonesia's.

2018-05371, 16 March 2018, "[C-570-061, C-533-876] Fine Denier Polyester Staple Fiber From the People's Republic of
China and India: ... Countervailing Duty Orders for the People's Republic of China and India". Two tables, both
headed "Exporter/producer from China" (the second is India's: its companies are Bombay Dyeing and Reliance):
    Jiangyin Hailun Chemical Fiber Co. Ltd 37.75 / Jiangyin Huahong Chemical Fiber Co. Ltd 47.57 / All-Others 42.66
    Bombay Dyeing & Mfg. Co. Ltd 13.38 / Reliance Industries Limited 27.36 / All-Others 24.80
The head lists China first, India second, and so does the title: the first table is China's.
"""
import csv
import datetime
import io
import json

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import batch, deposits, sharepoint, workbook
from tariffatlas.paths import DATA
from tariffatlas.sources import deposit_rates

BIODIESEL = "2017-28480"
FIBER = "2018-05371"


def stored(number):
    with (DATA / "adcvd" / "rate_notices.jsonl").open(encoding="utf-8") as handle:
        return next(d for d in map(json.loads, handle) if d["document_number"] == number)


COUNTRIES = {"C-357-821": "Argentina", "C-560-831": "Indonesia", "C-570-061": "People's Republic of China",
             "C-533-876": "India"}


def read(*documents):
    notices, rates, gaps = deposit_rates.parse(list(documents), COUNTRIES)
    return ({n["case_number"]: (n["all_others_rate"], n["all_others_quote"]) for n in notices},
            {(r["case_number"], r["exporter"]): r["rate"] for r in rates},
            {g["case_number"]: g["reason"] for g in gaps if any(g["case_number"] in d["cases"] for d in documents)})


# -- the two notices, read by hand ------------------------------------------------------------------------------------
def test_the_head_keeps_its_case_numbers_in_print_order():
    assert stored(BIODIESEL)["docket"] == ["C-357-821", "C-560-831"]
    assert stored(FIBER)["docket"] == ["C-570-061", "C-533-876"]          # cases is sorted; docket is as printed


def test_biodiesel_from_indonesia_takes_the_second_block_of_the_table():
    others, rates, gaps = read(stored(BIODIESEL))
    assert {k: v for k, v in rates.items() if k[0] == "C-560-831"} == {
        ("C-560-831", "Wilmar Trading Co., Ltd."): 34.45, ("C-560-831", "PT Musim Mas"): 64.73}
    assert others["C-560-831"] == (38.95, "All Others 38.95")
    # Argentina keeps only the first block; before, Wilmar and Musim Mas were read as Argentine companies.
    assert {k: v for k, v in rates.items() if k[0] == "C-357-821"} == {
        ("C-357-821", "LDC Argentina S.A."): 72.28, ("C-357-821", "Vicentin S.A.I.C"): 71.45}
    assert others["C-357-821"] == (71.87, "All Others 71.87")
    assert not gaps


def test_fiber_from_china_takes_the_first_table_and_india_the_second():
    others, rates, gaps = read(stored(FIBER))
    assert {k: v for k, v in rates.items() if k[0] == "C-570-061"} == {
        ("C-570-061", "Jiangyin Hailun Chemical Fiber Co. Ltd."): 37.75,
        ("C-570-061", "Jiangyin Huahong Chemical Fiber Co. Ltd."): 47.57}
    assert others["C-570-061"] == (42.66, "All-Others 42.66")
    # India's all-others rate is 24.80; before, China's 42.66 was read for India from the first table.
    assert others["C-533-876"] == (24.80, "All-Others 24.80")
    assert {k for k in rates if k[0] == "C-533-876"} == {("C-533-876", "Bombay Dyeing & Mfg. Co. Ltd."),
                                                        ("C-533-876", "Reliance Industries Limited")}
    assert not gaps


def test_each_row_says_where_it_stands_in_the_heads_order(store):
    (musim,) = [r for r in store.book.deposit_rates("C-560-831") if r.exporter == "PT Musim Mas"]
    assert (musim.rate, musim.document_number, musim.quote) == (64.73, BIODIESEL, "PT Musim Mas 64.73")
    assert musim.paragraph == "Subsidy Rates / rows 2 of 2 in the order the head lists C-357-821, C-560-831"
    assert sorted((r.exporter, r.rate) for r in store.book.deposit_rates("C-570-061")) == [
        ("Jiangyin Hailun Chemical Fiber Co. Ltd.", 37.75), ("Jiangyin Huahong Chemical Fiber Co. Ltd.", 47.57)]
    assert store.book.all_others("C-560-831").rate == 38.95
    assert store.book.all_others("C-570-061").rate == 42.66


def test_rate_gaps_no_longer_lists_the_two_orders():
    with (DATA / "adcvd" / "rate_gaps.csv").open(encoding="utf-8") as handle:
        cases = [g["case_number"] for g in csv.DictReader(handle)]
    assert len(cases) == 18 and "C-560-831" not in cases and "C-570-061" not in cases


# -- a printed case number against the order of the tables -----------------------------------------------------------
def with_case_over_first_table(number):
    document = json.loads(json.dumps(stored(FIBER)))
    document["tables"][0]["above"] += " Fine denier PSF (%s)" % number
    return document


def test_a_case_number_that_disagrees_with_the_heads_order_stops_the_reader():
    """The first table of 2018-05371 is China's by the head's order. Were "(C-533-876)", India's case, printed over
    it, the two would disagree: neither order gets a row from the notice, and the gap says why."""
    others, rates, gaps = read(with_case_over_first_table("C-533-876"))
    assert others == {} and rates == {}
    assert gaps["C-570-061"] == gaps["C-533-876"] == (
        "the tables of 2018-05371 are not placed by country: case number C-533-876 is printed beside the first block "
        "of rows, the place of C-570-061 in the order the head lists C-570-061, C-533-876")


def test_a_case_number_that_agrees_with_the_heads_order_is_read():
    others, _, gaps = read(with_case_over_first_table("C-570-061"))
    assert others["C-570-061"][0] == 42.66 and others["C-533-876"][0] == 24.80 and not gaps


def test_a_title_that_lists_the_countries_in_another_order_stops_the_reader():
    """With nothing printed over the rows, the head's order is trusted only when the title names the countries in
    the same order: in the 75 stored notices whose tables each carry a country, it was right every time they agree."""
    document = dict(stored(FIBER), title="Fine Denier Polyester Staple Fiber From India and the People's Republic "
                                         "of China: Countervailing Duty Orders")
    others, rates, gaps = read(document)
    assert others == {} and rates == {}
    assert "the title does not name People's Republic of China, India in the order the head lists" in gaps["C-570-061"]


# -- the shipment page, its workbook and its brief -------------------------------------------------------------------
BIODIESEL_ENTRY = {"origin": "IDN", "hts": "3826.00.10.00", "price": "250000", "terms": "FOB", "transport": "ocean",
                   "countervailing_case": "C-560-831", "countervailing_company": "PT Musim Mas"}
FIBER_ENTRY = {"origin": "CHN", "hts": "5503.20.00.25", "price": "48600", "terms": "FOB", "transport": "ocean",
               "countervailing_case": "C-570-061", "countervailing_company": "Some Other Fiber Co."}


def test_the_countervailing_deposits_worked_by_hand(store):
    """Biodiesel from PT Musim Mas, $250,000 FOB: its own rate 64.73% x 250,000 = $161,825.00. Fiber from an exporter
    the order does not name, $48,600 FOB: the all-others rate 42.66% x 48,600 = $20,732.76. Before, no
    countervailing deposit was counted for either."""
    musim = batch.assess_text(store, dict(BIODIESEL_ENTRY))
    assert [s.amount for s in musim.steps if s.part == "deposit"] == [161825.00]
    assert musim.entry.countervailing_pick.why.startswith("PT Musim Mas: the company's own rate")
    other = batch.assess_text(store, dict(FIBER_ENTRY))
    assert [s.amount for s in other.steps if s.part == "deposit"] == [20732.76]
    assert other.entry.countervailing_pick.why.startswith(
        "No company-specific rate is stored for Some Other Fiber Co. under C-570-061, so the all-others rate "
        "applies: 42.66%")


def test_the_page_charges_the_deposit(browser):
    from urllib.parse import urlencode
    page = " ".join(browser.text("/shipment?" + urlencode(BIODIESEL_ENTRY)).split())
    assert "Countervailing duty cash deposit, case C-560-831" in page and "$161,825.00" in page


@pytest.mark.parametrize("entry,company,rate,deposit", [(BIODIESEL_ENTRY, "PT Musim Mas", 0.6473, 161825.00),
                                                        (FIBER_ENTRY, "All others", 0.4266, 20732.76)])
def test_the_workbook_looks_up_the_same_rate(store, entry, company, rate, deposit):
    result = batch.assess_text(store, dict(entry))
    sheet = Evaluator(load_workbook(io.BytesIO(workbook.shipment_workbook(store, result))))
    assert sheet.name("Countervailing_company") == company
    assert sheet.name("Countervailing_rate") == pytest.approx(rate)
    assert sheet.name("Countervailing_deposit") == deposit
    assert sheet.name("Owed") == pytest.approx(result.owed, abs=1e-9)


def test_the_brief_shows_the_deposit(client):
    from urllib.parse import urlencode
    from test_deck import opened, stack, tables_of, titled
    presentation = opened(client.get("/export/shipment.pptx?" + urlencode(FIBER_ENTRY)).data)
    (slide,) = titled(presentation.slides, "Antidumping and countervailing orders")
    _, chosen = tables_of(slide)
    assert chosen[1][:3] == ["Countervailing", "C-570-061", "42.66%"]
    assert "2018-05371" in chosen[1][3]
    bars, _ = stack(presentation)
    assert bars["Countervailing deposit"] == 20732.76


# -- the SharePoint review --------------------------------------------------------------------------------------------
DEC9 = datetime.date(2026, 12, 9)
BIODIESEL_LINK = ("origin=IDN&hts=3826.00.10.00&price=250000&terms=FOB&transport=ocean&antidumping_case=A-560-830"
                  "&antidumping_company=PT+Musim+Mas&countervailing_case=C-560-831&countervailing_company=PT+Musim+Mas")
FIBER_LINK = ("origin=CHN&hts=5503.20.00.25&price=48600&terms=FOB&transport=ocean&countervailing_case=C-570-061"
              "&countervailing_company=Some+Other+Fiber+Co.")
CEMENT_LINK = ("origin=JPN&hts=2523.29.00.00&price=100000&terms=FOB&transport=ocean&antidumping_case=A-588-815"
               "&antidumping_company=Onoda")


def kept_item(item_id, version, link, deposit, total):
    fields = {"FileLeafRef": item_id + ".xlsx", "KeptVersionId": version, "Origin": link[7:10], "HTSCode": "",
              "TotalDuty": total, "ScheduleDate": "2026-12-09T00:00:00Z", "KeptLink": link,
              "ChangedSinceKept": "Not changed", "ChangeNote": "", "DepositRate": deposit}
    return {"id": item_id, "webUrl": "https://contoso.sharepoint.com/x/" + item_id, "fields": fields}


def test_the_column_now_says_which_rate_the_countervailing_deposits_used(store):
    assert sharepoint.deposit_rates_used(sharepoint.KeptVersion(BIODIESEL_LINK, DEC9).assess(store)) == (
        "Antidumping A-560-830: company rate 276.65% for PT Musim Mas\n"
        "Countervailing C-560-831: company rate 64.73% for PT Musim Mas")
    assert sharepoint.deposit_rates_used(sharepoint.KeptVersion(FIBER_LINK, DEC9).assess(store)) == (
        "Countervailing C-570-061: all-others rate 42.66% for Some Other Fiber Co.")


def test_an_order_with_no_stored_rate_gets_a_line_saying_so():
    """A gap order (C-570-931 has no stored rate): the column says so, so that a later review can tell."""
    from types import SimpleNamespace
    pick = deposits.Pick("C-570-931", "All others", None, "", "", True, "type the rate")
    entry = SimpleNamespace(antidumping_pick=None, countervailing_pick=pick, antidumping_typed=False,
                            countervailing_typed=False)
    assert sharepoint.deposit_rates_used(SimpleNamespace(entry=entry)) == (
        "Countervailing C-570-931: no stored rate for All others")


def test_the_review_flags_kept_versions_of_both_orders_worked_out_with_no_rate(store):
    """Three versions kept on 9 December 2026, as the library would hold them before these rates were read.

    'biodiesel': PT Musim Mas, both orders chosen. Its column has the antidumping line only (no countervailing rate
    was stored, so none was written) and its total lacks the countervailing deposit, $161,825.00.
    'fiber': an exporter C-570-061 does not name; its column says no stored rate was found, and its total lacks
    42.66% x 48,600 = $20,732.76.
    'cement': Onoda's company rate, kept with it: left alone."""
    biodiesel = round(sharepoint.KeptVersion(BIODIESEL_LINK, DEC9).assess(store).owed, 2)
    fiber = round(sharepoint.KeptVersion(FIBER_LINK, DEC9).assess(store).owed, 2)
    cement = round(sharepoint.KeptVersion(CEMENT_LINK, DEC9).assess(store).owed, 2)
    from test_sharepoint import FakeGraph, library
    graph = FakeGraph([{"value": [
        kept_item("item-1", "biodiesel", BIODIESEL_LINK, "Antidumping A-560-830: company rate 276.65% for PT Musim Mas",
                  round(biodiesel - 161825.00, 2)),
        kept_item("item-2", "fiber", FIBER_LINK, "Countervailing C-570-061: no stored rate for Some Other Fiber Co.",
                  round(fiber - 20732.76, 2)),
        kept_item("item-3", "cement", CEMENT_LINK, "Antidumping A-588-815: company rate 24.27% for Onoda", cement)]}])
    found = {r.version_id: r for r in library(graph).review(store)}
    assert found["biodiesel"].deposit == (
        "Antidumping A-560-830: company rate 276.65% for PT Musim Mas\n"
        "Countervailing C-560-831: worked out with no stored rate for PT Musim Mas (the column has no line for this "
        "order); the order now gives PT Musim Mas its own rate, 64.73%, in notice 2017-28480 of 2018-01-04, printed "
        "under “Subsidy Rates / rows 2 of 2 in the order the head lists C-357-821, C-560-831” as "
        "“PT Musim Mas 64.73”")
    assert found["fiber"].deposit == (
        "Countervailing C-570-061: worked out with no stored rate for Some Other Fiber Co.; the order now gives Some "
        "Other Fiber Co. a rate, 42.66% (the all-others rate), in notice 2018-05371 of 2018-03-16, printed under "
        "“Suspension of Liquidation / rows 1 of 2 in the order the head lists C-570-061, C-533-876” as "
        "“All-Others 42.66”")
    assert found["fiber"].note == ("Total %.2f when kept, %.2f on today's stored data (+20732.76). A stored rate now "
                                   "exists for a deposit worked out with none (see Deposit rate)." % (fiber - 20732.76,
                                                                                                    fiber))
    assert found["cement"].deposit is None and not found["cement"].changed
    patched = {r.url.split("/items/")[1].split("/")[0]: r.json() for r in graph.sent("PATCH")}
    assert sorted(patched) == ["item-1", "item-2"]
    assert patched["item-1"]["DepositRate"] == found["biodiesel"].deposit
    assert patched["item-2"]["ChangedSinceKept"] == "Changed"
    # Read again after the flag is written, the column says the same: nothing more to write.
    again = sharepoint.deposit_flag(found["fiber"].deposit, sharepoint.KeptVersion(FIBER_LINK, DEC9).assess(store))
    assert again == found["fiber"].deposit

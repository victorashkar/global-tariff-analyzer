"""Deposit rates of each producer and exporter: reading review results and orders, the newest rate per company,
the fall-back to the rate for all others, and the worksheet and workbook that use them."""
import json
import re
from pathlib import Path

import pytest

from tariffatlas.customs import deposits
from tariffatlas.paths import DATA
from tariffatlas.sources import deposit_rates
from tariffatlas.tariff_book import TariffBook, company_key

HERE = Path(__file__).resolve().parent / "data"
PLATE = HERE / "fr_2026-25015_ctl_plate_korea_review.txt"
MDI = HERE / "fr_2026-12771_mdi_china_order.txt"
POSCO = "POSCO, POSCO International Corporation; POSCO Mobility Solution; Taechang Steel Co., Ltd.; and Winsteel Co., Ltd."


def rows(path):
    return [row for entry in deposit_rates.excerpt(path.read_text(encoding="utf-8"))["tables"]
            for row in deposit_rates.rows_of(entry["table"])]


# -- two notices read by hand -----------------------------------------------
def test_the_ctl_plate_review_from_korea_read_by_hand():
    """Document 2026-25015 (10 December 2026), final results of the 2024-2025 review of AD order A-580-887 on
    cut-to-length plate from Korea. Its table has one row: the POSCO single entity, 0.60 percent. Its cash deposit
    section says all other producers or exporters "will continue to be 7.10 percent ad valorem, the all-others rate
    established in the LTFV investigation". The period of review is 1 May 2024 to 30 April 2025."""
    found = deposit_rates.excerpt(PLATE.read_text(encoding="utf-8"))
    assert rows(PLATE) == [{"exporter": POSCO, "producer": "", "rate": 0.60, "unit": "percent", "kind": "company",
                            "section": ""}]
    assert deposit_rates.all_others(found["deposits"]) == (7.10, "percent", "all-others rate")
    assert deposit_rates.period(found["period"]) == ("review", "2024-05-01", "2025-04-30")
    title = ("Carbon and Alloy Steel Cut-to-Length Plate From the Republic of Korea: Final Results of Antidumping "
             "Duty Administrative Review; 2024-2025")
    assert deposit_rates.segment_of(title) == "review"


def test_the_mdi_order_from_china_read_by_hand():
    """Document 2026-12771 (25 June 2026), the AD order A-570-200 on MDI from China. Its table prints the producer
    first and the exporter second, a rate per pair: Covestro Polymers (China) made and exported, 87.25 percent;
    Wanhua Chemical Group made and Shandong Mingko exported, 87.25 percent; the China-wide entity, 161.61 percent,
    "applies to all producer/exporter combinations not specifically listed"."""
    assert rows(MDI) == [
        {"exporter": "Covestro Polymers (China) Co., Ltd.", "producer": "Covestro Polymers (China) Co., Ltd.",
         "rate": 87.25, "unit": "percent", "kind": "company", "section": ""},
        {"exporter": "Shandong Mingko Co., Ltd.", "producer": "Wanhua Chemical Group Co., Ltd.", "rate": 87.25,
         "unit": "percent", "kind": "company", "section": ""},
        {"exporter": "China-wide entity", "producer": "", "rate": 161.61, "unit": "percent", "kind": "country-wide",
         "section": ""}]
    title = ("Methylene Diphenyl Diisocyanate From the People's Republic of China: Amended Final Determination of "
             "Sales at Less Than Fair Value and Antidumping Duty Order")
    assert deposit_rates.segment_of(title) == "investigation"


def test_both_notices_are_stored_as_read():
    stored = {json.loads(line)["document_number"]: json.loads(line)
              for line in (DATA / "adcvd" / "rate_notices.jsonl").read_text(encoding="utf-8").splitlines()}
    for number, path in (("2026-25015", PLATE), ("2026-12771", MDI)):
        assert stored[number]["tables"] == deposit_rates.excerpt(path.read_text(encoding="utf-8"))["tables"]


# -- table layouts ------------------------------------------------------------
LUMBER = """\
                                                       Weighted-average
                  Exporter/producer                     dumping margin
                                                           (percent)
--------------------
Canfor Corporation/Canadian Forest Products Ltd./                  17.00
 Canfor Wood Products Marketing Ltd./Canfor Fox
 Creek Ltd./Canfor Whitecourt Ltd...................
Non-Selected Companies\\14\\..........................               10.64"""

COUNTRIES = """\
                                             Weighted-
                                              average      Cash deposit
          Exporter or producer            dumping margin  rate (percent)
                                             (percent)
--------------------
Canada:
    Selenis Canada......................           13.60           13.60
    All-Others..........................           13.60           13.60
India:
    Dhunseri Petrochem, Ltd.............           19.41           14.31
    All-Others..........................           11.13            6.03"""

FISH = """\
                                                     Weighted-average
                    Exporter                     dumping margin (dollars
                                                      per kilogram)
--------------------
Can Tho Import Export Seafood Joint Stock                          $0.20
 Company......................................."""


def test_a_wrapped_name_is_one_company_and_its_dot_leader_is_dropped():
    """From the 2024 softwood lumber review (2026-21296): a name over three lines, ending in a dot leader after
    'Ltd.'; and the rate of the companies not selected, whose names are in an appendix."""
    found = deposit_rates.rows_of(LUMBER)
    assert found[0]["exporter"] == ("Canfor Corporation/Canadian Forest Products Ltd./Canfor Wood Products Marketing "
                                    "Ltd./Canfor Fox Creek Ltd./Canfor Whitecourt Ltd.")
    assert found[0]["rate"] == 17.00
    assert found[1]["kind"] == "non-selected" and found[1]["rate"] == 10.64


def test_a_cash_deposit_column_wins_over_the_margin_and_each_country_keeps_its_rows():
    """From the PET resin orders (2016-10762): the deposit nets export subsidies off the margin, so India's
    Dhunseri pays 14.31, not 19.41; the rows sit under a country line."""
    found = deposit_rates.rows_of(COUNTRIES)
    assert [(r["section"], r["exporter"], r["rate"], r["kind"]) for r in found] == [
        ("Canada", "Selenis Canada", 13.60, "company"), ("Canada", "All others", 13.60, "all others"),
        ("India", "Dhunseri Petrochem, Ltd.", 14.31, "company"), ("India", "All others", 6.03, "all others")]


def test_a_rate_in_dollars_per_kilogram_keeps_its_unit():
    """From the frozen fish fillets from Vietnam (2026-19373): a margin in dollars per kilogram."""
    assert deposit_rates.rows_of(FISH) == [{"exporter": "Can Tho Import Export Seafood Joint Stock Company",
                                            "producer": "", "rate": 0.20, "unit": "USD/kg", "kind": "company",
                                            "section": ""}]


@pytest.mark.parametrize("title,segment", [
    ("Certain Softwood Lumber Products From Canada: Final Results of Antidumping Duty Administrative Review, "
     "Partial Rescission of Administrative Review, and Final Determination of No Shipments; 2024", "review"),
    ("Certain Frozen Fish Fillets From the Socialist Republic of Vietnam: Notice of Court Decision Not in Harmony "
     "With the Final Results of Antidumping Administrative Review; and Notice of Amended Final Results", "review"),
    ("Heavy Walled Rectangular Pipes and Tubes From Mexico: Preliminary Results and Rescission, in Part, of "
     "Antidumping Duty Administrative Review; 2024-2025", ""),
    ("Diamond Sawblades and Parts Thereof From the People's Republic of China: Final Results of the Expedited Third "
     "Sunset Review of the Antidumping Duty Order", ""),
    ("Certain Softwood Lumber Products From Canada: Antidumping Duty Order and Partial Amended Final Determination",
     "investigation"),
    ("Diamond Sawblades and Parts Thereof From the People's Republic of China: Continuation of Antidumping Duty Order",
     "")])
def test_which_notices_set_deposit_rates(title, segment):
    assert deposit_rates.segment_of(title) == segment


# -- the newest rate per company ----------------------------------------------
def notice(number, date, end, others=None):
    return {"case_number": "A-999-001", "document_number": number, "document_title": "notice " + number,
            "document_date": date, "url": "https://example.invalid/" + number,
            "segment": "investigation" if number == "order" else "review", "period_start": "", "period_end": end,
            "all_others_rate": others, "all_others_unit": "percent" if others else "", "all_others_basis":
            "all-others rate" if others else ""}


def rate(number, exporter, value):
    return {"case_number": "A-999-001", "document_number": number, "exporter": exporter, "producer": "",
            "rate": value, "unit": "percent", "kind": "company"}


def test_the_most_recent_review_wins_over_an_older_one_for_the_same_company():
    """Three segments name Alpha: the order (12.5), the 2023 review (8.1) and the 2024 review (3.2). A court
    amendment of the 2023 review published after the 2024 review (9.9) covers an older period, so it does not
    displace 3.2. Beta was only in the order and keeps its rate; the all-others rate is the order's."""
    book = TariffBook([], {})
    book.add_deposit_rates(
        [notice("order", "2019-03-01", "2018-06-30", others=6.0), notice("r2023", "2025-02-01", "2023-12-31"),
         notice("r2024", "2026-02-01", "2024-12-31"), notice("court", "2026-06-01", "2023-12-31")],
        [rate("order", "Alpha Steel Co., Ltd.", 12.5), rate("order", "Beta Mills", 7.0),
         rate("r2023", "Alpha Steel Co. Ltd.", 8.1), rate("r2024", "Alpha Steel Co., Ltd...", 3.2),
         rate("court", "Alpha Steel Co., Ltd.", 9.9)])
    found = {r.company_key: r for r in book.deposit_rates("A-999-001")}
    assert (found["alphasteelcoltd"].rate, found["alphasteelcoltd"].document_number) == (3.2, "r2024")
    assert found["alphasteelcoltd"].notices == 4
    assert (found["betamills"].rate, found["betamills"].document_number) == (7.0, "order")
    assert book.all_others("A-999-001").rate == 6.0


def test_the_stored_softwood_lumber_rates_take_the_2024_review():
    """Canfor's rate under A-122-857 was 7.28 percent in the order of January 2018 and 17.00 in the final results
    of the 2024 review (2026-21296); the newest wins."""
    from tariffatlas.store import default_store
    book = default_store().book
    canfor = [r for r in book.deposit_rates("A-122-857") if r.company_key == company_key("Canfor Corporation")]
    assert [(r.rate, r.document_number, r.period_end) for r in canfor] == [(17.00, "2026-21296", "2024-12-31")]
    assert canfor[0].notices >= 2


# -- the fall-back to the rate for all others -----------------------------------
def test_a_company_with_no_rate_of_its_own_pays_the_all_others_rate(store):
    pick = deposits.find(store.book, "A-122-857", "Some Other Sawmill Ltd.")
    assert pick.fallback and pick.found_as == "all-others rate" and pick.rate == 6.04
    assert pick.why.startswith("No company-specific rate is stored for Some Other Sawmill Ltd. under A-122-857, so "
                               "the all-others rate applies: 6.04%")


def test_an_exporter_with_a_producer_it_is_not_listed_with_pays_the_china_wide_rate(store):
    """Under A-570-200 Shandong Mingko's rate belongs to goods Wanhua made. Sold from another producer, the goods
    pay the China-wide entity's 161.61 percent."""
    listed = deposits.find(store.book, "A-570-200", "Shandong Mingko Co., Ltd. | Wanhua Chemical Group Co., Ltd.")
    assert (listed.rate, listed.fallback) == (87.25, False)
    other = deposits.find(store.book, "A-570-200", "Shandong Mingko Co., Ltd. | Another Chemical Co., Ltd.")
    assert (other.rate, other.fallback, other.found_as) == (161.61, True, "China-wide entity")
    assert "with producer Another Chemical Co., Ltd." in other.why


def test_a_single_column_rate_follows_the_producer_when_the_exporter_has_none(store):
    """Rule (3) of the cash deposit section: an exporter with no rate of its own selling goods of a producer that has
    one pays the producer's."""
    pick = deposits.find(store.book, "A-580-887", "Some Trading House | " + POSCO)
    assert (pick.rate, pick.fallback) == (0.60, False)
    assert "the producer's rate" in pick.why


def test_a_company_left_out_of_a_later_review_is_warned_about_the_non_selected_rate(store):
    """Canfor's own countervailing rate is 12.12% from the 2023 review. The 2024 review examined Resolute and West
    Fraser only and set 14.08% for the companies not selected, whose names are in an appendix the reader does not
    read; so the worksheet gives 12.12% and says that 14.08% applies if Canfor is on that list."""
    pick = deposits.find(store.book, "C-122-858", "Canfor Corporation")
    assert (pick.rate, pick.document_number) == (12.12, "2025-15306")
    assert "A later review (published 2026-11-19) set 14.08% for the companies it did not examine" in pick.why


QUERY = {"origin": "CAN", "hts": "4407.11.00.42", "price": "100000", "terms": "FOB", "transport": "land"}


def page_text(browser, **fields):
    from urllib.parse import urlencode
    html = browser.text("/shipment?" + urlencode(dict(QUERY, **fields)))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&#39;", "'")


def test_the_worksheet_lists_the_rates_of_the_case_it_finds(browser):
    text = page_text(browser)
    assert "Cash deposit rates under A-122-857" in text and "Cash deposit rates under C-122-858" in text
    assert "pays the all-others rate: 6.04%" in text
    assert "No deposit is counted yet" in text


def test_the_worksheet_uses_the_chosen_company_and_says_so_when_it_falls_back(browser):
    chosen = page_text(browser, antidumping_company="Canfor Corporation")
    assert "Antidumping duty cash deposit, case A-122-857 17% of $100,000" in chosen
    assert "$17,000.00" in chosen
    fallback = page_text(browser, antidumping_company="Some Other Sawmill Ltd.")
    assert "No company-specific rate is stored for Some Other Sawmill Ltd. under A-122-857, so the all-others rate " \
           "applies: 6.04%" in fallback
    assert "$6,040.00" in fallback
    typed = page_text(browser, antidumping_company="Canfor Corporation", antidumping="5")
    assert "The rate typed in is used instead." in typed and "$5,000.00" in typed

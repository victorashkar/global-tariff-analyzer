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
ROD = HERE / "fr_2026-23272_threaded_rod_india_review.txt"
POSCO = "POSCO, POSCO International Corporation; POSCO Mobility Solution; Taechang Steel Co., Ltd.; and Winsteel Co., Ltd."


def rows(path):
    return [row for entry in deposit_rates.excerpt(path.read_text(encoding="utf-8"))["tables"]
            for row in [{k: v for k, v in r.items() if k not in ("quote", "heading")}
                        for r in deposit_rates.rows_of(entry["table"])]]


# -- two notices read by hand -----------------------------------------------
def test_the_ctl_plate_review_from_korea_read_by_hand():
    """Document 2026-25015 (10 December 2026), final results of the 2024-2025 review of AD order A-580-887 on
    cut-to-length plate from Korea. Its table has one row: the POSCO single entity, 0.60 percent. Its cash deposit
    section says all other producers or exporters "will continue to be 7.10 percent ad valorem, the all-others rate
    established in the LTFV investigation". The period of review is 1 May 2024 to 30 April 2025."""
    found = deposit_rates.excerpt(PLATE.read_text(encoding="utf-8"))
    assert rows(PLATE) == [{"exporter": POSCO, "producer": "", "rate": 0.60, "unit": "percent", "kind": "company",
                            "section": ""}]
    assert deposit_rates.all_others(found["deposits"]) == (7.10, "percent", "all-others rate",
                                                           "7.10 percent ad valorem, the all-others rate")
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


def test_the_stored_notices_are_stored_as_read():
    for number, path in (("2026-25015", PLATE), ("2026-12771", MDI), ("2026-23272", ROD)):
        found = deposit_rates.excerpt(path.read_text(encoding="utf-8"))
        assert STORED[number]["tables"] == found["tables"]
        assert STORED[number]["appendix"] == found["appendix"]


STORED = {json.loads(line)["document_number"]: json.loads(line)
          for line in (DATA / "adcvd" / "rate_notices.jsonl").read_text(encoding="utf-8").splitlines()}


# -- the appendix of companies not selected for individual examination, counted by hand ------------------------
def test_the_threaded_rod_review_appendix_read_by_hand():
    """Document 2026-23272 (16 November 2026), final results of the 2024-2025 review of A-533-887, threaded rod from
    India. The table gives Nishant 0.00, Shree Luxmi Fasteners and The Emerging Impex 1.69, and a "Review-Specific
    Rate for Non-Examined Companies" of 1.69 (footnote: "See Appendix"). The appendix, "Non-Examined Companies
    Receiving a Review-Specific Rate", numbers 14 companies, from Aadi Shree Fastener Industries to Xcel Exports."""
    found = deposit_rates.excerpt(ROD.read_text(encoding="utf-8"))
    assert [a["heading"] for a in found["appendix"]] == ["Non-Examined Companies Receiving a Review-Specific Rate"]
    names = deposit_rates.appendix_names(found["appendix"][0]["text"])
    assert len(names) == 14
    assert names[0] == "Aadi Shree Fastener Industries" and names[-1] == "Xcel Exports"
    assert names[12] == "United Overseas Bolts & Nuts PVT LT"
    assert rows(ROD)[-1] == {"exporter": deposit_rates.NON_SELECTED_LABEL, "producer": "", "rate": 1.69,
                             "unit": "percent", "kind": "non-selected", "section": ""}


@pytest.mark.parametrize("number,count,first,last", [
    # 2026-18087, rectangular pipe from Mexico, 2024-2025 review: five companies, each "S.A. de C.V."
    ("2026-18087", 5, "Buffalo Tube S.A. de C.V.", "Regiomontana de Perfiles y Tubos S.A. de C.V."),
    # 2026-22630, circular welded pipe from Korea: six companies
    ("2026-22630", 6, "Aju Besteel", "SeAH Steel Corporation"),
    # 2026-23520, softwood lumber from Canada, CVD, amended 2024 results: 215 items, the first wrapped over two lines
    ("2026-23520", 215, "0752615 B.C Ltd; Fraserview Remanufacturing Inc, dba Fraserview Cedar Products",
     "Woodtone Specialties Inc.")])
def test_stored_appendices_counted_by_hand(number, count, first, last):
    names = deposit_rates.appendix_names(STORED[number]["appendix"][0]["text"])
    assert (len(names), names[0], names[-1]) == (count, first, last)


def test_an_item_with_several_names_gives_a_row_for_each_and_one_position():
    notices = [{"case_number": "C-122-858", "document_number": "2026-23520"}]
    found = [a for a in deposit_rates.appendix_companies([STORED["2026-23520"]], notices) if a["position"] == 36]
    assert [a["company"] for a in found] == ["Canadian Forest Products, Ltd.", "Canfor Corporation",
                                             "Canfor Wood Products Marketing, Ltd."]
    assert {a["listed_as"] for a in found} == {"Canadian Forest Products, Ltd.; Canfor Corporation; Canfor Wood "
                                               "Products Marketing, Ltd."}


def test_appendices_that_are_not_lists_of_companies_not_selected_are_left_out():
    lines = ["", "Appendix I", "", "List of Topics Discussed in the Issues and Decision Memorandum", "", "I. Summary",
             "", "Appendix II", "", "Companies Determined To Be Part of the China-Wide Entity", "", "1. Alpha Co.",
             "", "Appendix III", "", "Non-Selected Companies Under Review", "", "1. Beta Co., Ltd.", "2. Gamma",
             "Trading Co.", "", "[FR Doc. 2026-00001 Filed 1-1-26; 8:45 am]"]
    found = deposit_rates.appendices(lines)
    assert [a["heading"] for a in found] == ["Non-Selected Companies Under Review"]
    assert deposit_rates.appendix_names(found[0]["text"]) == ["Beta Co., Ltd.", "Gamma Trading Co."]


def test_the_query_gives_an_appendix_company_the_rate_of_its_notice(store):
    """deposit_rates_for_case.sql joins each name to the notice's row for the companies not selected."""
    found = {r.exporter: r for r in store.book.deposit_rates("A-533-887")}
    assert (found["Babu Exports"].rate, found["Babu Exports"].kind, found["Babu Exports"].document_number) == (
        1.69, "appendix", "2026-23272")
    assert sum(1 for r in store.book.deposit_rates("A-533-887") if r.document_number == "2026-23272"
               and r.kind == "appendix") == 14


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
                                            "section": "", "heading": "",
                                            "quote": "Can Tho Import Export Seafood Joint Stock $0.20 Company"}]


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


def test_a_company_in_the_appendix_of_a_later_review_pays_that_reviews_rate_for_companies_not_selected(store):
    """Canfor's own countervailing rate is 12.12% from the 2023 review (2025-15306). The 2024 review examined
    Resolute and West Fraser only; its amended final results (2026-23520, 19 November 2026) set 14.08% for the
    companies not selected and list them in an appendix, where item 36 reads "Canadian Forest Products, Ltd.;
    Canfor Corporation; Canfor Wood Products Marketing, Ltd.". So Canfor pays 14.08%, under either name."""
    for name in ("Canfor Corporation", "Canadian Forest Products, Ltd."):
        pick = deposits.find(store.book, "C-122-858", name)
        assert (pick.rate, pick.document_number, pick.fallback) == (14.08, "2026-23520", False)
        assert "did not examine one by one (its appendix lists this company among them)" in pick.why
        assert "A later review" not in pick.why


def test_a_company_not_on_a_read_appendix_keeps_its_own_rate_without_a_warning(store):
    """Resolute was examined in the 2024 countervailing review and has its own rate there; it is not warned about
    the rate for the companies not selected, since that notice's list was read and does not name it."""
    pick = deposits.find(store.book, "C-122-858", "Resolute FP Canada Inc.")
    assert not pick.fallback and pick.document_number in ("2026-21286", "2026-23520")
    assert "A later review" not in pick.why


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


# -- orders whose rates were not read before --------------------------------------------------------------------
LINE_PIPE = """\
                                                              Dumping
                                     Exporter/ Producer       margins
                                                             (percent)
--------------------
Korea.............................  Hyundai HYSCO.......            6.23
                                    SeAH Steel                      2.53
                                     Corporation.
                                    All Others..........            4.38"""


def test_a_country_printed_before_the_first_company_starts_its_section():
    """From the welded line pipe orders on Korea and Turkey (2015-30506): the country sits in the first row with
    a dot leader. Read without the notice's countries, "Korea" was taken for a company paying 6.23%."""
    places = deposit_rates.places_of(["South Korea", "Turkey"])
    assert [(r["section"], r["exporter"], r["rate"]) for r in deposit_rates.rows_of(LINE_PIPE, places)] == [
        ("Korea", "Hyundai HYSCO", 6.23), ("Korea", "SeAH Steel Corporation.", 2.53), ("Korea", "All others", 4.38)]


def test_an_antidumping_table_adjusted_for_subsidy_offsets_is_not_read_for_the_countervailing_order(store):
    """The steel cylinder orders on India (2024-13040) print an antidumping table whose deposit column is "adjusted
    for subsidy offsets", then the countervailing table. All others pay 4.13% under A-533-912 and 2.38% under
    C-533-913; both orders were gaps, because the word "subsidy" sent the first table to the wrong order."""
    assert store.book.all_others("A-533-912").rate == 4.13
    assert store.book.all_others("C-533-913").rate == 2.38


def test_a_table_cut_by_a_page_break_keeps_its_rows(store):
    """The PC strand orders (2021-11760) print seven countries in one table; a page break falls inside the rows
    of Indonesia: P.T. Kingdom Indah 5.76%, PT. Bumi Steel Indonesia 72.28%, all others 5.76%."""
    found = {r.exporter: r.rate for r in store.book.deposit_rates("A-560-837")}
    assert found["P.T. Kingdom Indah"] == 5.76
    assert found["PT. Bumi Steel Indonesia aka PT. Bumi Nindyyacipta"] == 72.28
    assert store.book.all_others("A-560-837").rate == 5.76


def test_the_remaining_gaps_each_keep_a_reason():
    import csv
    with (DATA / "adcvd" / "rate_gaps.csv").open(encoding="utf-8") as handle:
        gaps = list(csv.DictReader(handle))
    # 105 before the appendix and multi-country reading, 50 before the text, the country headings and the final
    # determinations the orders point to were read. Each that is left says why, by kind.
    assert len(gaps) == 20
    kinds = {}
    for g in gaps:
        reason = g["reason"]
        kind = ("suspended" if "suspended by an agreement" in reason else
                "not online" if "no order notice in the Federal Register's online text" in reason else
                "revocation lists" if "yearly lists of old orders it did not revoke" in reason else
                "no country heading" if "none says which rows are" in reason else
                "determination not found" if "sends the reader to the final determination" in reason else
                "no rate stated" if "none states a rate in its text" in reason else "other")
        kinds.setdefault(kind, []).append(g["case_number"])
    assert kinds == {
        "suspended": ["A-201-845", "A-821-802"],    # sugar from Mexico; uranium from Russia
        "not online": ["A-351-809", "A-357-818", "A-533-806", "A-570-826", "A-570-935", "A-583-605", "A-583-820",
                       "C-351-504", "C-533-807"],
        "revocation lists": ["A-351-503", "A-351-602", "A-570-002", "A-583-803", "A-588-602", "A-588-704"],
        "no country heading": ["C-560-831", "C-570-061"],
        "determination not found": ["C-570-931"]}
    # The rows of 2017-28480 that belong to Indonesia are printed under a head naming Argentina, so they are
    # left unread rather than put under the wrong order.
    assert "2017-28480" in next(g["reason"] for g in gaps if g["case_number"] == "C-560-831")


def test_the_worksheet_offers_a_company_named_in_an_appendix_and_charges_its_rate(browser):
    """Absolute Lumber Products is in the antidumping appendix of 2026-21296 (10.64%): $10,640.00 on $100,000."""
    html = browser.text("/shipment?" + __import__("urllib.parse").parse.urlencode(QUERY))
    assert ('<option value="Absolute Lumber Products Ltd.">Absolute Lumber Products Ltd.: 10.64% (not examined, named '
            'in the appendix of the review of 2026-10-19)</option>') in html
    text = page_text(browser, antidumping_company="Absolute Lumber Products Ltd.")
    assert "Antidumping duty cash deposit, case A-122-857 10.64% of $100,000" in text
    assert "$10,640.00" in text
    assert "its appendix lists this company among them" in text

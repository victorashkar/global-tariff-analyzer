"""The goods lists of US notes 50 and 52 to chapter 99, read from the stored excerpt.

data/hts/notes_50_52.txt is the text of the two notes cut out of the chapter 99 PDF of the 2026 HTS,
Revision 24. Each expected entry below was found in that file by hand; the line numbers quoted are
the file's.
"""
import json
from pathlib import Path

import pytest

from tariffatlas.customs import stacking
from tariffatlas.paths import DATA
from tariffatlas.sources import notes
from tariffatlas.tariff_book import TariffBook

EXCERPT = DATA / "hts" / "notes_50_52.txt"
EXTRACT = Path(__file__).resolve().parent / "data" / "hts_extract.jsonl"
RELEASE = {"description": "2026 HTS Revision 24", "start": "2026-12-07", "retrieved": "2026-12-09"}


@pytest.fixture(scope="module")
def rows():
    chapter = json.loads((DATA / "hts" / "chapter99.json").read_text(encoding="utf-8"))
    return notes.parse(EXCERPT.read_text(encoding="utf-8"), {h["htsno"]: h["description"] for h in chapter["headings"]})


@pytest.fixture(scope="module")
def book(rows):
    """Headings 0101, 0709, 0805 and 1701 of the schedule with the whole of notes 50 and 52."""
    book = TariffBook.load(EXTRACT, RELEASE)
    book.add_exemptions(rows)
    return book


def entries(rows, heading):
    return [r["entry"] for r in rows if r["heading"] == heading]


# -- reading the PDF's text ----------------------------------------------------

def test_codes_printed_without_spaces_are_split():
    """Line 538 of the excerpt, in the list of note 52(b), holds five codes; 0409.00.0005 is 10 digits."""
    assert notes.codes_in("0711.90.300710.80.150709.99.100709.99.050702.00.60") == [
        "07119030", "07108015", "07099910", "07099905", "07020060"]
    assert notes.codes_in("0702.00.600702.00.400702.00.200508.00.000409.00.0005") == [
        "07020060", "07020040", "07020020", "05080000", "0409000005"]


def test_ranges_of_headings_are_written_out(rows):
    """Note 52(b): "the duties imposed by headings 9903.05.20–9903.05.84" is every country's heading."""
    lifted = next(r["lifts"] for r in rows if r["heading"] == "9903.05.86")
    assert len(lifted) == 65 and lifted[0] == "9903.05.20" and lifted[-1] == "9903.05.84"
    assert next(r["lifts"] for r in rows if r["heading"] == "9903.05.93") == ["9903.05.29"]


def test_each_list_is_read_whole(rows):
    """List sizes counted in the excerpt: note 52(b) has 172 full lines of five and a last line of three;
    52(j)(1), the United Kingdom's, has 9 full lines and a last line of four."""
    assert len(entries(rows, "9903.05.86")) == 863
    assert len(entries(rows, "9903.05.96")) == 49
    assert set(len(r["hts_prefix"]) for r in rows) == {0, 8, 10}       # no 6-digit entry is printed


def test_every_listed_code_is_a_line_of_the_schedule(store, rows):
    """Apart from chapter 98 (not loaded), each entry starts at least one line of chapters 1 to 97."""
    codes = [row[0] for row in store.book.connection.execute("SELECT code FROM tariff_line")]
    starts = {code[:n] for code in codes for n in (8, 10)}
    missing = {r["entry"] for r in rows if r["hts_prefix"] and r["hts_prefix"] not in starts}
    assert missing == {"9802.00.40", "9802.00.50", "9802.00.60", "9802.00.80", "9818.00.05", "9818.00.07"}


def test_conditions_are_kept_with_their_entries(rows):
    by_heading = {r["heading"]: r for r in rows}
    assert by_heading["9903.05.86"]["condition_text"] == ""                       # the code decides
    assert by_heading["9903.05.89"]["condition_text"] == "for use in pharmaceutical applications"
    assert by_heading["9903.05.93"]["hts_prefix"] == ""                           # every code of Canada
    assert by_heading["9903.05.93"]["condition_text"].startswith(
        "any products of Canada entered free of duty under the United States-Mexico-Canada Agreement")
    etrogs = next(r for r in rows if r["heading"] == "9903.05.87" and r["entry"] == "0805.90.01")
    assert etrogs["condition_text"] == "Etrogs"
    assert etrogs["source_quote"].endswith("(1) Etrogs (classifiable in subheading 0805.90.01)")


def test_headings_that_point_to_other_headings_are_not_read_as_lists(rows):
    """Note 52(f) (heading 9903.05.90) lists section 232 headings, not codes; stacking.SECTION_232_EXCEPTION
    handles those goods."""
    assert not entries(rows, "9903.05.90")


# -- the prefix match in SQL ----------------------------------------------------

def test_a_listed_code_is_excepted_and_its_unlisted_neighbour_is_not(book):
    """0709.99.05 and 0709.99.10 are on line 538 (note 52(b)); 0709.99.14, the next subheading, is on no list."""
    found = book.exemptions("0709.99.05", "9903.05.31")
    assert [(e.heading, e.entry, e.condition_text, e.subdivision) for e in found] == [
        ("9903.05.86", "0709.99.05", "", "(b)")]
    assert book.exemptions("0709.99.14", "9903.05.31") == []


def test_an_entry_covers_the_lines_under_it(book):
    """0805.10.00 (oranges) is listed with 8 digits; its 10-digit lines are freed with it."""
    for code in ("0805.10.00.20", "0805.10.00.50", "0805.10.00.60"):
        assert [e.entry for e in book.exemptions(code, "9903.05.31")] == ["0805.10.00"]


def test_a_6_digit_entry_covers_its_10_digit_children():
    """The notes print no 6-digit entry, so this one is written for the test: 0101.21 would free the
    10-digit lines of both 0101.21.00 subheadings, and nothing of 0101.29."""
    book = TariffBook.load(EXTRACT, RELEASE)
    book.add_exemptions([dict(note="52", subdivision="(b)", heading="9903.05.86", lifts=["9903.05.31"],
                              hts_prefix="010121", entry="0101.21", condition_text="", source_quote="test")])
    assert [e.entry for e in book.exemptions("0101.21.00.10", "9903.05.31")] == ["0101.21"]
    assert [e.entry for e in book.exemptions("0101.21.00.20", "9903.05.31")] == ["0101.21"]
    assert book.exemptions("0101.29.00.10", "9903.05.31") == []


def test_a_list_only_lifts_the_headings_it_names(book):
    """1701.12.10 (cane sugar) is on line 577, in note 52(b), which lifts 9903.05.20 to .84. Note 50, for
    heading 9903.05.01 of Brazil, does not list it."""
    assert [e.entry for e in book.exemptions("1701.12.10.00", "9903.05.31")] == ["1701.12.10"]
    assert book.exemptions("1701.12.10.00", "9903.05.01") == []


def test_a_10_digit_entry_covers_only_its_own_line(store):
    """Note 50(a)(ii) lists 0409.00.0005 (certified organic honey) for Brazil; other honey is not listed."""
    heading = {"htsno": "9903.05.01"}
    unconditional, _ = stacking.listed(store, "BRA", "0409.00.00.05", heading)
    assert [(e.entry, e.where) for e in unconditional] == [("0409.00.0005", "U.S. note 50(a)(ii) to chapter 99")]
    assert stacking.listed(store, "BRA", "0409.00.00.10", heading) == ([], [])


# -- the covered share of one product group, by hand ---------------------------------

def test_covered_share_of_a_group_from_three_codes(rows):
    """China, heading 9903.05.31, the group Vegetable (HS chapters 06 to 15), with trade typed for the test:

    0805.10  oranges       $600  its one subheading 0805.10.00 is on list 52(b)              listed 600
    0709.99  vegetables    $300  2 of its 6 subheadings (0709.99.05, .10) are on 52(b)       listed 300 x 2/6 = 100
    0805.90  other citrus  $100  its one subheading 0805.90.01 is on 52(c) for Etrogs only   conditional 100

    Covered if no condition is met: 1 - 700/1000 = 0.30. If every one is: 0.30 - 100/1000 = 0.20.
    """
    book = TariffBook.load(EXTRACT, RELEASE)
    book.add_exemptions(rows)
    book.add_trade([{"partner": "CHN", "year": 2024, "hs6": hs6, "value_usd": value}
                    for hs6, value in (("080510", 600.0), ("070999", 300.0), ("080590", 100.0))])
    assert book.exempt_trade("CHN", 2024, "9903.05.31") == [("Vegetable", 1000.0, pytest.approx(700.0), 100.0)]


# -- the worksheet ---------------------------------------------------------------------

def points(store, iso3, **options):
    return {layer.heading["htsno"]: layer.points for layer in stacking.layers(store, iso3, 3.0, **options)}


def test_a_listed_code_loses_the_layer_and_the_worksheet_quotes_the_entry(store):
    layer = stacking.layers(store, "CHN", 3.0, code="0709.99.05.00")[0]
    assert layer.points == 0.0
    assert "entry 0709.99.05 in the list of U.S. note 52(b) to chapter 99, heading 9903.05.86" in layer.why
    assert "the duties imposed by headings 9903.05.20–9903.05.84 shall not apply" in layer.why
    assert points(store, "CHN", code="0709.99.14.00") == {"9903.05.31": 12.5}


def test_the_canada_exception_applies_only_to_canadian_goods(store):
    """9903.05.93 (note 52(g)) frees goods of Canada entered free under USMCA. No code shows that, so it
    is claimed; then 9903.05.29 adds nothing, with the note quoted. Goods of Mexico cannot claim it."""
    code = "0709.99.14.00"
    assert points(store, "CAN", code=code) == {"9903.05.29": 10.0}
    layer = stacking.layers(store, "CAN", 3.0, exception="9903.05.93", code=code)[0]
    assert (layer.heading["htsno"], layer.points) == ("9903.05.29", 0.0)
    assert "U.S. note 52(g) to chapter 99, heading 9903.05.93" in layer.why
    assert "shall not apply to any products of Canada entered free of duty" in layer.why
    for origin in ("MEX", "CHN"):
        with pytest.raises(stacking.StackingError):
            stacking.layers(store, origin, 3.0, exception="9903.05.93", code=code)
    assert points(store, "MEX", code=code) == {"9903.05.55": 10.0}


def test_conditional_lists_become_notes_and_not_zeros(store):
    """Canadian goods: the worksheet points to 9903.05.93 but keeps the duty until it is claimed."""
    canada = stacking.conditional_notes(store, "CAN", "0709.99.14.00")
    assert len(canada) == 1 and canada[0].startswith("Heading 9903.05.93 removes 9903.05.29")
    assert stacking.conditional_notes(store, "CAN", "0709.99.14.00", exception="9903.05.93") == []
    etrogs = stacking.conditional_notes(store, "CHN", "0805.90.01.00")
    assert len(etrogs) == 1 and "Etrogs" in etrogs[0] and "9903.05.87" in etrogs[0]
    assert stacking.conditional_notes(store, "CHN", "0709.99.05.00") == []      # already freed by its code


def test_the_worksheet_of_a_listed_code_by_hand(store):
    """$50,000 of Chinese jicamas, 0709.99.05.00 at 11.3%, by sea: duty 5,650, heading 9903.05.31 nothing
    (note 52(b)), fees 173.20 and 62.50, owed 5,885.70. Okra next door, 0709.99.14.00 at 20%, is not listed:
    10,000 + 6,250 + 173.20 + 62.50 = 16,485.70."""
    from tariffatlas.customs import rates
    from tariffatlas.customs.entry import Entry, assess
    from tariffatlas.customs.valuation import Sale

    def owed(code):
        rate, schedule = rates.lookup(store.book, code, "CHN")
        result = assess(store, Entry("CHN", Sale(price=50000, freight=2000, insurance=200), rate,
                                     schedule=schedule, rate_from="schedule"))
        return result, next(s for s in result.steps if s.part == "chapter 99")
    jicamas, layer = owed("0709.99.05.00")
    assert jicamas.owed == pytest.approx(5885.70)
    assert layer.amount == 0 and "entry 0709.99.05 in the list of U.S. note 52(b)" in layer.rule
    okra, layer = owed("0709.99.14.00")
    assert okra.owed == pytest.approx(16485.70) and layer.amount == 6250


def test_the_canada_figures_in_the_readme(store):
    """Crude oil (2709.00.10 and .20, the two lines of 270900) is wholly on list 52(b), so its trade counts as
    listed in full. The README's Canada figures, from scripts/results.py, are pinned here."""
    from tariffatlas import analysis
    heading = analysis.default_heading(store, "CAN")
    assert heading["htsno"] == "9903.05.29"
    fuels = next(row for row in store.book.exempt_trade("CAN", 2023, "9903.05.29") if row[0] == "Fuels")
    crude = next(float(r["value_usd"]) for r in store_rows("CAN") if r["hs6"] == "270900")
    assert fuels[2] >= crude
    result = analysis.analyse(store, "CAN")
    groups = result["imports"]["groups"]
    trade = sum(g["imports"] for g in groups)
    # 0.590 while the codes outside the 13 claim chapters were split evenly over their subheadings
    assert sum(g["imports"] * g["cover_high"] for g in groups) / trade == pytest.approx(0.584, abs=5e-4)
    assert sum(g["imports"] * g["cover_low"] for g in groups) == pytest.approx(0.0, abs=1.0)
    # With each group's share entered free under USMCA off note 52's lists, November 2025 to October 2026
    # and off the car and wood lists, read by 10-digit line in the 13 chapters of census.CLAIM_CHAPTERS
    # (tests/test_usmca_scenario.py; $6.56 billion while chapters 44, 87 and 94 alone were read by line, $6.58 billion
    # while the covered share of the 13 chapters still split each code evenly, $6.60 billion while the other 84 chapters
    # did, before every chapter's covered share was read by 10-digit line) ...
    assert result["imports"]["central"]["lost_sales"] / 1e9 == pytest.approx(6.55, abs=0.005)
    # ... and, as before it, with half the trade on the USMCA condition taken to meet it.
    claims, store.usmca_windows = store.usmca_windows, {}
    try:
        midpoint = analysis.analyse(store, "CAN")
    finally:
        store.usmca_windows = claims
    assert midpoint["imports"]["central"]["lost_sales"] / 1e9 == pytest.approx(20.99, abs=0.005)   # 21.26 with the even split


def store_rows(partner):
    import csv
    with (DATA / "comtrade" / "us_imports_hs6.csv").open(encoding="utf-8") as handle:
        return [r for r in csv.DictReader(handle) if r["partner"] == partner]


# -- note 52 for the dbt project -------------------------------------------------

def test_the_stored_csv_of_note_52_is_the_notes_parse_of_the_stored_excerpt(rows):
    import csv
    with (DATA / "hts" / "note52_lists.csv").open(newline="", encoding="utf-8") as handle:
        stored = list(csv.DictReader(handle))
    assert stored == [{k: str(v) for k, v in r.items()} for r in notes.note52_rows(rows)]
    assert all(r["heading"] >= "9903.05.86" for r in stored)


def test_the_unconditional_lists_that_reach_canada_and_mexico_are_those_of_52b(rows):
    """Only subdivision (b), heading 9903.05.86, lifts 9903.05.29 and 9903.05.55 by code alone: 863 entries, 856 of
    8 digits and 7 of 10 (the 10-digit ones free part of a subheading and are left out of the share by code)."""
    unconditional = [r for r in notes.note52_rows(rows) if not r["condition_text"] and r["hts_prefix"]]
    for heading in ("9903.05.29", "9903.05.55"):
        reaching = [r for r in unconditional if heading in r["lifts"].split()]
        assert {r["subdivision"] for r in reaching} == {"(b)"} and len(reaching) == 863
        assert sorted({len(r["hts_prefix"]) for r in reaching}) == [8, 10]
        assert sum(len(r["hts_prefix"]) == 10 for r in reaching) == 7

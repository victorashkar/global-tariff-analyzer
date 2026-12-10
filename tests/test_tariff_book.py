"""The tariff schedule in SQLite, on a small extract of the stored file.

tests/data/hts_extract.jsonl holds every stored row of headings 0101 (horses, asses), 0709 (other
vegetables), 0805 (citrus fruit) and 1701 (sugar), 2026 HTS Revision 24, copied unchanged. Each
expected rate below was read off those rows by hand.
"""
import json
from pathlib import Path

import pytest

from tariffatlas.customs import rates
from tariffatlas.paths import DATA
from tariffatlas.tariff_book import TariffBook, digits, special_rates

EXTRACT = Path(__file__).resolve().parent / "data" / "hts_extract.jsonl"
RELEASE = {"description": "2026 HTS Revision 24", "start": "2026-12-07", "retrieved": "2026-12-09"}


@pytest.fixture(scope="module")
def book():
    return TariffBook.load(EXTRACT, RELEASE)


def look(book, code, origin="CHN"):
    return rates.lookup(book, code, origin)


def test_the_extract_is_copied_unchanged_from_the_stored_file():
    stored = set((DATA / "hts" / "chapters.jsonl").read_text(encoding="utf-8").splitlines())
    lines = EXTRACT.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 216 and all(line in stored for line in lines)


def test_a_free_line(book):
    """0101.90.30.00, asses and the like imported for immediate slaughter: Free, counted by number."""
    rate, line = look(book, "0101.90.30.00")
    assert rate.kind == "free" and rate.duty(10000) == 0
    assert (line.text, line.line.unit, line.inherited) == ("Free", "No.", False)


def test_an_ad_valorem_line(book):
    """0101.30.00.00, asses: 6.8%. On $10,000 the duty is $680."""
    rate, line = look(book, "0101300000")
    assert rate.kind == "ad valorem" and rate.duty(10000) == pytest.approx(680)
    assert line.code == "0101.30.00.00" and line.line.full_description == "Live horses, asses, mules and hinnies > Asses"


def test_a_specific_line_in_cents_per_kg(book):
    """0805.22.00.00, clementines: 1.9¢/kg. 1,000 kg owe $19.00 whatever they are worth."""
    rate, line = look(book, "0805.22.00.00")
    assert (rate.kind, rate.unit) == ("specific", "kg")
    assert rate.duty(5000, 1000) == pytest.approx(19.00) and rate.duty(500, 1000) == pytest.approx(19.00)


def test_a_compound_line(book):
    """0709.53.00.00, chanterelles: 8.8¢/kg + 20%. 500 kg worth $2,000: 44 + 400 = $444, 22.2% of value."""
    rate, _ = look(book, "0709.53.00.00")
    assert rate.kind == "compound"
    assert rate.duty(2000, 500) == pytest.approx(444) and rate.equivalent(2000, 500) == pytest.approx(0.222)


def test_a_ten_digit_line_takes_the_rate_of_its_eight_digit_parent(book):
    """0805.10.00.20, temple oranges, prints no rate; 0805.10.00, oranges, prints 1.9¢/kg."""
    assert book.line("0805.10.00.20").general == ""
    rate, line = look(book, "0805.10.00.20")
    assert line.inherited and line.rate_line.htsno == "0805.10.00" and line.text == "1.9¢/kg"
    assert rate.specific == pytest.approx(0.019) and line.line.unit == "kg"
    assert line.line.full_description == "Citrus fruit, fresh or dried > Oranges > Temple oranges"
    assert "rate printed on its 8-digit line 0805.10.00" in line.rule()


def test_unnumbered_headings_are_part_of_the_description(book):
    line = book.line("0101.21.00.10")
    assert line.full_description == "Live horses, asses, mules and hinnies > Horses > Purebred breeding animals > Males"
    assert look(book, "0101.21.00.10")[1].text == "Free"


def test_a_code_that_does_not_exist_gets_a_message_naming_the_field(book):
    with pytest.raises(rates.RateError) as caught:
        look(book, "0101.99.99.99")
    message = str(caught.value)
    assert message.startswith("HTS code: 0101.99.99.99 is not in chapters 1 to 97 of 2026 HTS Revision 24.")
    assert "0101.21.00 Purebred breeding animals (Free)" in message


@pytest.mark.parametrize("code,message", [
    ("0805", "is a heading; rates are set on its 8-digit lines: 0805.10.00 Oranges (1.9¢/kg)"),
    ("oranges", "is not a code"), ("0805.10.0", "is not a code"),
    ("9903.88.03", "only chapters 1 to 97 are stored"),
    ("1701.14.10.20", "which this program cannot compute")])
def test_other_codes_are_refused_with_a_message(book, code, message):
    with pytest.raises(rates.RateError, match="^HTS code: ") as caught:
        look(book, code)
    assert message in str(caught.value)


def test_mexico_gets_free_under_usmca(book):
    """0101.30.00.00 prints Free for S (USMCA) among others; Mexico is a USMCA partner, China is in no agreement."""
    assert book.special_for("0101.30.00.00", "MEX") == [("S", "Free", "United States-Mexico-Canada Agreement (USMCA)")]
    assert book.special_for("0101.30.00.00", "KOR") == [("KR", "Free", "United States-Korea Free Trade Agreement")]
    assert book.special_for("0101.30.00.00", "CHN") == []
    assert look(book, "0101.30.00.00", "MEX")[1].agreements[0][:2] == ("S", "Free")
    assert len(book.special("0101.30.00.00")) == 17


def test_a_usmca_line_with_its_rate_in_chapter_98(book):
    """Sugar 1701.14.50.00 sends USMCA goods to a quota in chapter 98 (S+), not to Free."""
    assert book.special_for("1701.14.50.00", "MEX") == [("S+", "See 9823.09.01-9823.09.09",
                                                         "USMCA, with a rate set in chapter 98")]


def test_column_2_origins_pay_the_column_2_rate(book):
    """Asses from Russia: column 2, 15%, instead of 6.8%."""
    rate, line = look(book, "0101.30.00.00", "RUS")
    assert rate.ad_valorem == pytest.approx(0.15) and line.column == "column 2"


def test_prefix_search_lists_lines_in_schedule_order(book):
    found = book.starting_with("0805.40")
    assert [htsno for htsno, *_ in found] == ["0805.40.40", "0805.40.40.10", "0805.40.40.90", "0805.40.60",
                                              "0805.40.60.10", "0805.40.60.90", "0805.40.80", "0805.40.80.10",
                                              "0805.40.80.90"]
    assert len(book.starting_with("0805", limit=3)) == 3


@pytest.mark.parametrize("text,expected", [
    ("Free (A+,AU,KR) 3% (JP)", [("A+", "Free"), ("AU", "Free"), ("KR", "Free"), ("JP", "3%")]),
    ("Free (BH, CL) See 9822.05.20 (P+) See 9822.03.01(MA)",
     [("BH", "Free"), ("CL", "Free"), ("P+", "See 9822.05.20"), ("MA", "See 9822.03.01")]),
    ("Free (A,IL)9.3¢/pf.liter(JO)", [("A", "Free"), ("IL", "Free"), ("JO", "9.3¢/pf.liter")]),
    ("5¢/kg (and fractions) (KR)", [("KR", "5¢/kg (and fractions)")]),
    ("", [])])
def test_special_column_text_is_split_by_program(text, expected):
    assert special_rates(text) == expected


def test_codes_are_compared_as_digits():
    assert digits(" 0101.21.00.10 ") == "0101210010"


def test_the_stored_book_matches_its_manifest(store):
    counts = store.book.counts()
    assert counts["lines"] == store.manifest["chapters"]["records"] == 26246
    assert counts["rate_lines"] == 11414
    unread = [line for line in json.loads("[%s]" % ",".join(
        (DATA / "hts" / "chapters.jsonl").read_text(encoding="utf-8").splitlines()))
        if line["general"] and not rates.readable(line["general"])]
    assert len(unread) == store.manifest["chapters"]["gaps"] == 229

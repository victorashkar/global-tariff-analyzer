"""Reading the code lists of US notes 16, 20 and 33 (tariffatlas/sources/list_notes.py), on rows as the chapter 99
PDF prints them and on the stored excerpt."""
import csv

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import list_notes


@pytest.mark.parametrize("row, codes", [
    # Note 16(c)(i): four 4-digit headings run together.
    ("7606760576047601", ["7606", "7605", "7604", "7601"]),
    # Note 16(c)(iii): two subheadings and two headings.
    ("7216.21.007216.10.0072157214", ["7216.21.00", "7216.10.00", "7215", "7214"]),
    # A 6-digit code before an 8-digit one.
    ("7302.907302.40.007302.107301.10.00", ["7302.90", "7302.40.00", "7302.10", "7301.10.00"]),
    # 10-digit statistical lines next to 8-digit subheadings.
    ("7325.10.00207325.10.00107320.90.507320.90.10",
     ["7325.10.0020", "7325.10.0010", "7320.90.50", "7320.90.10"]),
    # Note 33(g): a heading, a 10-digit line and a subheading.
    ("84718431.10.00908426.91.00", ["8471", "8431.10.0090", "8426.91.00"]),
])
def test_rows_of_codes_run_together_are_cut_into_whole_codes(row, codes):
    assert list_notes.split_codes(row) == codes


def test_a_row_that_does_not_cut_into_whole_codes_is_refused():
    with pytest.raises(list_notes.ListError, match="0 ways"):
        list_notes.split_codes("7216.2")


EXCERPT = """== 16c 9903.82.02 note 16(c)(i)-(v) ==
(c) Headings 9903.82.02–9903.82.26 apply to the full customs value of articles classifiable in the provisions of the HTSUS
enumerated in the following lists. [Compiler's note: List continues on subsequent pages. read numbers from left to right.]
(i) Articles of aluminum:
7606760576047601
(ii) Derivative aluminum articles:
7612.10.007610.90.00
== 20s 9903.88.15 note 20(s)(i) ==
(i) all products of China that are classified in the following 8-digit subheadings: [Compiler's note: numbers in this
table read from left to right]
0101.90.300101.30.00
"""


def test_the_excerpt_gives_one_row_per_code_with_its_heading_title_and_quote():
    rows = list_notes.parse(EXCERPT)
    assert [(r["heading"], r["title"], r["entry"], r["hts_prefix"]) for r in rows] == [
        ("9903.82.02", "(i) Articles of aluminum", "7606", "7606"),
        ("9903.82.02", "(i) Articles of aluminum", "7605", "7605"),
        ("9903.82.02", "(i) Articles of aluminum", "7604", "7604"),
        ("9903.82.02", "(i) Articles of aluminum", "7601", "7601"),
        ("9903.82.02", "(ii) Derivative aluminum articles", "7612.10.00", "76121000"),
        ("9903.82.02", "(ii) Derivative aluminum articles", "7610.90.00", "76109000"),
        ("9903.88.15", "Products of China, list 4A", "0101.90.30", "01019030"),
        ("9903.88.15", "Products of China, list 4A", "0101.30.00", "01013000")]
    assert rows[0]["quote"] == ("(c) Headings 9903.82.02–9903.82.26 apply to the full customs value of articles "
                                "classifiable in the provisions of the HTSUS enumerated in the following lists.")
    assert rows[-1]["quote"] == "(i) all products of China that are classified in the following 8-digit subheadings:"


def test_the_stored_csv_is_the_stored_excerpt_read_again():
    rows = list_notes.parse((DATA / "hts" / "notes_lists.txt").read_text(encoding="utf-8"))
    with (DATA / "hts" / "list_codes.csv").open(newline="", encoding="utf-8") as handle:
        stored = list(csv.DictReader(handle))
    assert [(r["list_key"], r["heading"], r["title"], r["entry"], r["hts_prefix"]) for r in rows] == \
        [(r["list_key"], r["heading"], r["title"], r["entry"], r["hts_prefix"]) for r in stored]
    with (DATA / "hts" / "lists.csv").open(newline="", encoding="utf-8") as handle:
        lists = {r["heading"]: r for r in csv.DictReader(handle)}
    assert sorted(lists) == sorted(heading for _, heading, *_ in list_notes.LISTS)
    # The passenger vehicles list of note 33(b): 17 codes, all of chapter 87.
    vehicles = [r["entry"] for r in rows if r["heading"] == "9903.94.01"]
    assert len(vehicles) == 17 and all(code.startswith(("8703", "8704")) for code in vehicles)

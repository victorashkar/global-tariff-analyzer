"""Reading the code lists of US notes 16, 20, 31, 33 and 37 to 40 (tariffatlas/sources/list_notes.py), on rows as the chapter 99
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


STORED = (DATA / "hts" / "notes_lists.txt").read_text(encoding="utf-8")

# Codes per list as the chapter 99 PDF (2026 HTS Revision 24) prints them, counted on the page: rows of four
# codes run together unless said otherwise. Each count is what parse must find in the stored excerpt.
PRINTED = {
    "37b": 15,    # 5 rows of 3: 4403.11.00 to 4407.19.00, timber and lumber
    "37d": 4,     # one 10-digit line per row: 9401.61.4011, .4031, 9401.61.6011, .6031
    "37f": 3,     # 9403.40.9060, 9403.60.8093, 9403.91.0080
    "38b": 25,    # 6 rows of 4 and 8709.19.00 alone
    "38c": 10,    # 2 rows of 4 and one of 2, all of heading 8702
    "38i": 182,   # 45 rows of 4 and 9401.20.00, 9029.20.4080 alone
    "39b": 3,     # 8471.50, 8471.80, 8473.30, one per row
    "40c": 149,   # 37 rows of 4 and 3004.90.9276 alone
    "31b": 348,   # "numbered in the implementing notice as numbers (5) through (352)": 352 - 4
    "31c": 2,     # (1) 8541.42.00, (2) 8541.43.00
    "31d": 10,    # (1) to (10)
    "31e": 1,     # 6307.90.9870, in the sentence
    "31f": 18,    # (1) to (19), (3) "Deleted. See 89 Fed. Reg. 101682"
    "31g": 5,     # (1) to (5)
    "31h": 5,     # 6307.90.9842 or .9844, .9850, .9870 or .9875, in three sentences
    "31i": 1,     # 4015.12.10, in the sentence
    "31j": 3,     # (1) to (3), tungsten of heading 8101
}


@pytest.mark.parametrize("key, count", sorted(PRINTED.items()))
def test_each_new_list_has_the_codes_its_note_prints(key, count):
    assert sum(r["list_key"] == key for r in list_notes.parse(STORED)) == count


def test_the_older_lists_keep_their_counts():
    counts = {key: sum(r["list_key"] == key for r in list_notes.parse(STORED))
              for key in ("16c", "33b", "33g", "20b", "20d", "20f", "20s")}
    assert counts == {"16c": 280, "33b": 17, "33g": 130, "20b": 856, "20d": 283, "20f": 5906, "20s": 2958}


def test_numbered_rows_and_codes_named_in_a_sentence_are_read_as_written():
    rows = list_notes.parse(STORED)
    codes = {key: [r["entry"] for r in rows if r["list_key"] == key] for key in ("31c", "31f", "31h", "31i")}
    assert codes["31c"] == ["8541.42.00", "8541.43.00"]
    assert codes["31f"][:3] == ["2804.61.00", "3818.00.00", "8541.10.00"]     # (3) was deleted
    assert codes["31h"] == ["6307.90.9842", "6307.90.9844", "6307.90.9850", "6307.90.9870", "6307.90.9875"]
    assert codes["31i"] == ["4015.12.10"]                                      # not the heading 9903.91.08
    first = next(r for r in rows if r["list_key"] == "31b")
    assert first["entry"] == "2608.00.00" and first["quote"].endswith("on September 27, 2024:")


def test_the_conditions_are_the_notes_own_sentences():
    found = list_notes.conditions(STORED)
    assert sorted(found) == ["33b", "37f", "38b", "38i", "39b", "40c"]
    assert found["39b"].startswith("To be included within the definition of semiconductor articles, the imported "
                                   "products must be a logic integrated circuit")
    assert "total processing performance greater than 14,000 and less than 17,500" in found["39b"]
    assert found["40c"].startswith("(d) Heading 9903.04.60 applies to patented pharmaceutical articles")
    assert found["37f"].endswith("other than completed wooden kitchen cabinets or vanities or parts of wooden "
                                 "kitchen cabinets or vanities.")


def test_the_headings_a_lists_goods_are_not_subject_to_come_from_its_note():
    apart = list_notes.not_subject_to(STORED)
    assert sorted(apart) == ["33b", "33g", "38b", "38c", "38i", "39b"]
    # Note 38(h): truck parts pay neither the metals duty nor the wood duties.
    assert {"9903.82.02", "9903.76.01", "9903.76.02", "9903.76.03"} <= set(apart["38i"])
    # "9903.82.04–9903.82.26" is written out: 23 headings, and 9903.82.03 is not among them.
    assert "9903.82.26" in apart["38i"] and "9903.82.03" not in apart["38i"]
    # Note 39(a)(1)-(4): chips pay none of the vehicle and vehicle-parts duties.
    assert {"9903.94.01", "9903.94.05", "9903.74.01", "9903.74.02", "9903.74.08"} <= set(apart["39b"])
    # Note 33(a): cars pay no metals duty, but nothing says so about wood (only note 33(f), for parts).
    assert "9903.82.02" in apart["33b"] and "9903.76.01" not in apart["33b"]
    with (DATA / "hts" / "lists.csv").open(newline="", encoding="utf-8") as handle:
        stored = {r["list_key"]: r["not_subject_to"].split() for r in csv.DictReader(handle)}
    assert all(stored[key] == apart.get(key, []) for key in stored)


def test_the_unread_headings_are_not_among_the_lists():
    read = {heading for _, heading, *_ in list_notes.LISTS}
    assert [heading for heading, *_ in list_notes.UNREAD] == ["9903.74.09", "9903.91.12", "9903.91.14"]
    assert not read & {heading for heading, *_ in list_notes.UNREAD}

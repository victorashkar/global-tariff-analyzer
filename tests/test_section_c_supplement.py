"""The three Party-specific tariff items the rules of USMCA Annex 4-B name but the table of Section C leaves out
(8483.50.aa, 8529.90.cc, 8702.90.bb), held to the stored texts: the seed warehouse/seeds/section_c_supplement.csv
quotes the Chapter 4 text that names each item, the passage of HTSUS General Note 11 that gives its US lines, and the
USITC change records that renumbered three of those lines, and every quote is checked word for word here.

Read by hand from data/usmca/general_note_11_items.txt (General Note 11 of the 2026 schedule, Revision 24):

    8483.50.aa  subdivision 178 of chapter 84 writes the rule of 8462.10 ("except from tariff item 8466.94.aa or
                8483.50.aa" in the annex) as "except from tariff items 8466.94.20, 8466.94.65, 8483.50.40, 8483.50.60 or
                8483.50.90". 8466.94.20 and 8466.94.65 are the US lines Section C prints for 8466.94.aa, so the other
                three are 8483.50.aa's: every line of subheading 8483.50.
    8529.90.cc  Chapter Rule 3 of chapter 85 repeats the annex's Note 3 with "Tariff items 8529.90.83, 8529.90.93 and
                8529.90.99" for "Tariff item 8529.90.cc". 8529.90.99 left the schedule in 2022 for 8529.90.98.
    8702.90.bb  subdivision 6(A) of chapter 40 writes "tariff item 8702.10.bb or 8702.90.bb" as "tariff items
                8702.10.60, 8702.90.30 or 8702.90.60". 8702.10.60 is Section C's line for 8702.10.bb, so 8702.90.30 and
                8702.90.60 are 8702.90.bb's; both were renumbered in 2017, to 8702.90.31 and 8702.90.61.
"""
import csv
import io
import json
import re
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook

from formula_evaluator import Evaluator
from tariffatlas.customs import origin_workbook, tariff_shift
from tariffatlas.customs.regional_value import Costs
from tariffatlas.customs.tariff_shift import Material
from tariffatlas.paths import DATA, SECTION_C_SUPPLEMENT
from tariffatlas.sources import usmca
from tariffatlas.web import origin_pages

GENERAL_NOTE = DATA / "usmca" / "general_note_11_items.txt"
ANNEXES = DATA / "usmca" / "chapter4_annexes.txt"
SECTION_C = DATA / "usmca" / "annex_4b_section_c.txt"


@pytest.fixture(scope="module")
def seed():
    with open(SECTION_C_SUPPLEMENT, newline="", encoding="utf-8") as handle:
        return {row["item"]: row for row in csv.DictReader(handle)}


@pytest.fixture(scope="module")
def schedule():
    with open(DATA / "hts" / "chapters.jsonl", encoding="utf-8") as handle:
        return {row["htsno"]: row["description"] for row in map(json.loads, handle) if row["htsno"]}


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_the_seed_holds_the_three_items_the_rules_name_and_the_table_leaves_out(seed):
    rules = usmca.annex_4b(ANNEXES.read_text(encoding="utf-8"))
    named = {c for c in re.findall(r"\d{4}\.\d{2}\.[a-z]{2}", rules)}
    table = {i["printed"] for i in usmca.parse_section_c(SECTION_C.read_text(encoding="utf-8"))}
    assert len(named) == 118 and len(table) == 140
    assert sorted(named - table) == sorted(seed) == ["8483.50.aa", "8529.90.cc", "8702.90.bb"]


def test_each_quote_is_word_for_word_in_the_stored_text(seed, schedule):
    annex = flat(ANNEXES.read_text(encoding="utf-8"))
    note = GENERAL_NOTE.read_text(encoding="utf-8")
    passages = {"8483.50.aa": "Chapter 84", "8529.90.cc": "Chapter 85", "8702.90.bb": "Chapter 40"}
    for item, row in seed.items():
        assert row["mentioned_in"] in annex and item in row["mentioned_in"], item
        assert row["lines_quote"] in usmca.general_note_11_passage(note, passages[item]), item
        assert row["lines_source"].startswith("HTSUS General Note 11, " + passages[item].lower()), item
        # Every US line of the row is in the quoted passage, as General Note 11 prints it.
        assert all(line in row["lines_quote"] for line in row["us_lines"].split()), item
    # 8529.90.cc is described by Note 3 to Chapter 85 itself; the other two only by the schedule's own words.
    assert "Tariff item 8529.90.cc covers " + seed["8529.90.cc"]["description"] in annex
    assert seed["8483.50.aa"]["description"] == schedule["8483.50"].rstrip(":")
    assert seed["8702.90.bb"]["description"] == "%s %s" % (schedule["8702"], schedule["8702.90"].rstrip(":"))
    assert "8483.50.aa" not in annex.replace("tariff item 8466.94.aa or 8483.50.aa", "").replace(
        "- tariff item 8483.50.aa,", "")


def test_the_passages_are_stored_as_general_note_11_prints_them():
    note = GENERAL_NOTE.read_text(encoding="utf-8")
    assert note.splitlines()[0].endswith("Harmonized Tariff Schedule of the United States Revision 24 (2026)")
    assert usmca.general_note_11_passage(note, "Chapter 84") == (
        "178. A change to subheading 8462.10 from any other heading, except from tariff items 8466.94.20, 8466.94.65, "
        "8483.50.40, 8483.50.60 or 8483.50.90.")
    assert usmca.general_note_11_passage(note, "Chapter 85").startswith(
        "Chapter Rule 3: Tariff items 8529.90.83, 8529.90.93 and 8529.90.99 cover the following parts")


def test_general_note_11_gives_the_items_of_the_table_the_lines_the_table_gives_them(store):
    # The check on the reading: where the same passage writes an item Section C does list, it prints Section C's
    # US lines for it. 8466.94.aa (subdivision 178) and 8702.10.bb (subdivision 6(A)).
    note = GENERAL_NOTE.read_text(encoding="utf-8")
    (bed,) = store.book.origin_items(item="846694aa")
    (bus,) = store.book.origin_items(item="870210bb")
    assert [l.printed for l in bed.us_lines] == ["8466.94.20", "8466.94.65"]
    assert "tariff items 8466.94.20, 8466.94.65, 8483.50" in usmca.general_note_11_passage(note, "Chapter 84")
    assert [l.printed for l in bus.us_lines] == ["8702.10.60"]
    assert "tariff items 8702.10.60, 8702.90.30 or 8702.90.60" in usmca.general_note_11_passage(note, "Chapter 40")


def test_the_renumbered_lines_quote_their_change_record(seed):
    for item, row in seed.items():
        if not row["renumbered"]:
            continue
        stored = {line.strip() for line in (DATA / "hts" / "change_records" / (row["record"] + ".txt"))
                  .read_text(encoding="utf-8").splitlines()}
        entries = row["record_entries"].split(" | ")
        assert all(entry in stored for entry in entries), item
        for pair in row["renumbered"].split(" | "):
            old, new = [p.strip() for p in pair.split(">")]
            assert any(e.startswith(old + " ") and "Deleted" in e for e in entries), pair
            assert any(e.startswith(new + " ") and "Added" in e for e in entries), pair


def test_the_store_loads_the_three_items_with_their_lines_of_today(store):
    counts = store.book.origin_item_counts()
    # Section C's own counts are unchanged; the supplement adds 3 items and 8 US lines (3 + 3 + 2).
    assert (counts["items"], counts["us_lines"], counts["us_lines_renumbered"]) == (140, 236, 33)
    assert (counts["supplement_items"], counts["supplement_us_lines"]) == (3, 8)
    found = {i.printed: i for i in store.book.supplement_items()}
    assert sorted(found["8483.50.aa"].lines) == ["84835040", "84835060", "84835090"]
    assert sorted(found["8529.90.cc"].lines) == ["85299083", "85299093", "85299098", "85299099"]
    assert sorted(found["8702.90.bb"].lines) == ["87029030", "87029031", "87029060", "87029061"]
    (old,) = [l for l in found["8529.90.cc"].us_lines if not l.in_schedule]
    assert old.printed == "8529.90.99" and [s.printed for s in old.today] == ["8529.90.98"]
    assert found["8702.90.bb"].lines_from == ("HTSUS General Note 11, chapter 40, subdivision 6(A) "
                                              "(Section C leaves the item out)")


# -- matched like the other items ---------------------------------------------------------------------------------

# An invented mechanical press of 8462.10 made in Mexico, $20,000, total cost $18,000; non-originating: a flywheel of
# 8483.50.90 ($800) and a cast bed of 8466.94.65 ($500). The rule of 8462.10 excepts both items, so both fail; $1,300
# is 6.5% of $20,000, within the $2,000 de minimis (10% of the higher of $20,000 and $18,000), so the press meets it.
PRESS = [Material("84835090", 800, "flywheel"), Material("84669465", 500, "cast bed")]
PRESS_COSTS = Costs(20000, 1300, 0, 18000, 0)


def test_a_material_on_a_general_note_11_line_is_matched_as_the_item(store):
    found = tariff_shift.assess(store.book, "8462.10.00", PRESS, PRESS_COSTS)
    (way,) = found.rules[0].results
    flywheel, bed = way.checks
    assert flywheel.passes is False and bed.passes is False
    assert flywheel.reason == ("the rule excepts 8483.50.aa (a Party-specific tariff item Section C leaves out: "
                               "8483.50.90 is one of its US lines in HTSUS General Note 11, chapter 84, subdivision 178)")
    assert bed.reason.endswith("8466.94.65 is one of its US lines in Section C)")
    assert way.failing_value == 1300 and way.de_minimis_limit == 2000 and way.status == "meets"
    assert [i.printed for i in found.named] == ["8466.94.aa", "8483.50.aa"]


def test_a_line_general_note_11_prints_and_the_schedule_renumbered_is_followed(store):
    lines = tariff_shift.item_lookup(store.book)
    assert tariff_shift.matches("8702906100", "870290bb", None, lines)
    assert tariff_shift.matches("8529909800", "852990cc", None, lines)
    assert not tariff_shift.matches("8529909500", "852990cc", None, lines)
    note = tariff_shift._item_note("8702906100", "870290bb", lines)
    assert note == (" (a Party-specific tariff item: 8702.90.61 is one of its US lines, General Note 11's 8702.90.60 as "
                    "renumbered: 8702.90.60 > 8702.90.61 (PP 9549, 2017-01-01, renumbered))")


def test_the_page_says_where_the_items_lines_come_from(browser):
    query = {"agreement": "USMCA", "hts": "8462.10.00", "value": "20000", "total_cost": "18000",
             "excluded_costs": "0", "materials": "8483.50.90, 800, flywheel\n8466.94.65, 500, cast bed"}
    html = browser.text("/origin?" + urlencode(query))
    table = html[html.index('class="named-items"'):]
    table = table[:table.index("</table>")]
    assert "<td>8483.50.aa</td>" in table and "8483.50.40, 8483.50.60, 8483.50.90" in table
    assert ("The table of Section C leaves 8483.50.aa out; the lines are those of HTSUS General Note 11, chapter 84, "
            "subdivision 178: <q>178. A change to subheading 8462.10") in table
    assert "<td>8466.94.aa</td>" in table and "The table of Annex 4-B Section C." in table


def test_the_page_names_the_bus_item_of_a_hose_rule_with_its_lines_of_today(browser):
    query = {"agreement": "USMCA", "hts": "4009.12.00", "value": "100", "total_cost": "90", "excluded_costs": "0",
             "materials": "4002.11.00, 20, latex"}
    html = browser.text("/origin?" + urlencode(query))
    assert ("8702.90.30 (no longer in the schedule; now 8702.90.31), 8702.90.60 (no longer in the schedule; now "
            "8702.90.61)") in html
    assert "HTSUS General Note 11, chapter 40, subdivision 6(A)" in html


def test_the_workbook_matches_the_flywheel_on_the_items_sheet_and_quotes_general_note_11(store):
    query = {"agreement": "USMCA", "hts": "8462.10.00", "value": "20000", "total_cost": "18000",
             "excluded_costs": "0", "materials": "8483.50.90, 800, flywheel\n8466.94.65, 500, cast bed"}
    result = origin_pages.assess(query, store)
    book = load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))
    calc = Evaluator(book)
    way = book["Way 1"]
    row = next(r for r in range(5, 12) if way["A%d" % r].value == "='Origin check'!A16")
    assert "COUNTIF(Item_848350aa" in way["E%d" % row].value and calc.value("Way 1", "E%d" % row) == 1
    assert (calc.name("Way1_Failing_value"), calc.name("Way1_De_minimis_saves"), calc.name("Verdict")) == (1300, 1, "meets")
    items = book["Items"]
    sources = [items["F%d" % r].value for r in range(2, 12) if items["A%d" % r].value == "8483.50.aa"]
    assert sources[0] == "HTSUS General Note 11, chapter 84, subdivision 178 (Section C leaves the item out)"
    rows = {r[0].value: r[1].value for r in book["Sources"].iter_rows(min_row=3) if r[0].value}
    assert rows["8483.50.aa, US lines (HTSUS General Note 11, chapter 84, subdivision 178)"].startswith("178. A change")

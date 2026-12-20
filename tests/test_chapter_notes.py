"""The chapter notes of USMCA Annex 4-B for chapters 61 to 63, checked by hand on the invented garments of
docs/HOW_IT_WORKS.md (origin_pages.NOTES_EXAMPLES).

    shirt of 6205.20.20, buttons from China, thread of 55.08 formed in Mexico
        rule of 6205.20-6205.30: buttons 96 -> 62, a change of chapter: met; Chapter 62 Note 4: thread formed in Mexico: met
        -> meets
    the same shirt sewn with thread of 55.08 formed in China (0.003 kg)
        rule: the thread fails the shift (the rule excepts 55.08 to 55.16), but 0.003 / 0.25 = 1.20% of the shell, no more
        than the 10% of Article 6.1.3, so de minimis by weight forgives it and the rule alone is met
        Chapter 62 Note 4: "formed and finished in the territory of one or more of the Parties": China is not -> fails
    trousers of 6203.42.45, pocket bags woven in Mexico from yarn spun in China
        Chapter 62 Note 5, second paragraph: "from yarn wholly formed in one or more of the Parties": fails;
        the same pocket bags from US yarn: met, and the trousers meet the rule of 62.01-62.04
    tarpaulin of 6306.12 from PVC-coated fabric (59.03) whose base fabric was woven in China
        Chapter 63 Note 2: "This note shall not apply to ... goods of subheading 6306.12": not reached, so only the rule
        of the code decides
"""
import io
import re
from datetime import date
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator
from tariffatlas.customs import chapter_notes, origin_deck, origin_workbook, tariff_shift
from tariffatlas.paths import DATA, USMCA_CHAPTER_NOTES
from tariffatlas.sources import usmca
from tariffatlas.store import _csv
from tariffatlas.web import origin_pages
from tariffatlas.web.origin_pages import (SHIRT_NOTES_EXAMPLE, SHIRT_THREAD_EXAMPLE, TARPAULIN_EXAMPLE, TROUSERS_EXAMPLE,
                                          TROUSERS_US_YARN_EXAMPLE)

STORED = re.sub(r"\s+", " ", (DATA / "usmca" / "chapter4_annexes.txt").read_text(encoding="utf-8"))
SEED = _csv(USMCA_CHAPTER_NOTES)
NOTE_4 = ("Note 4: Effective 12 months from the date of entry into force of the agreement, and notwithstanding Chapter "
          "Note 2, a good of this chapter containing sewing thread of heading 52.04, 54.01 or 55.08, or yarn of heading "
          "54.02 used as sewing thread shall be considered originating only if such sewing thread is both formed and "
          "finished in the territory of one or more of the Parties.")


def by_key(key):
    return next(r for r in SEED if r["key"] == key)


# The seed.

def test_every_note_is_quoted_word_for_word_from_the_stored_annex():
    for row in SEED:
        assert row["quote"] in STORED, row["key"]
    assert by_key("ch62_note4")["quote"] == NOTE_4


def test_every_note_names_its_chapter_source_and_date():
    assert {r["chapter"] for r in SEED} == {"61", "62", "63"}
    for row in SEED:
        assert row["passage"] == "Annex 4-B, Section B, Chapter %s" % row["chapter"]
        assert row["source_url"] == usmca.PDF_URL
        months = int(row["months_after"])
        assert date.fromisoformat(row["effective_from"]) == date(2020 + (6 + months) // 12, (6 + months) % 12 + 1, 1)
        # The month count is the note's own: "Effective 12 months", "18 months", "30 months".
        if months:
            assert "ffective %d months from the date of entry into force" % months in row["quote"]
    # Entry into force, as the stored Proclamation 10053 says.
    amendments = (DATA / "fta_origin" / "amendments.jsonl").read_text(encoding="utf-8")
    assert "notified the Congress that the USMCA will enter into force on July 1, 2020" in amendments
    assert chapter_notes.ENTRY_INTO_FORCE == date(2020, 7, 1)


def test_the_seed_holds_the_three_rules_the_issue_names_and_no_visible_lining_rule():
    kinds = {}
    for row in SEED:
        kinds.setdefault(row["kind"], []).append(row["key"])
    assert kinds["sewing_thread"] == ["ch61_note3", "ch62_note4"]
    assert kinds["pocket_bag"] == ["ch61_note4", "ch62_note5_denim", "ch62_note5_other"]
    assert kinds["fabric"] == ["ch61_note2", "ch62_note3", "ch63_note2"]
    assert by_key("ch62_note4")["codes"].split() == ["5204", "5401", "5508", "5402"]
    assert (by_key("ch62_note5_denim")["effective_from"], by_key("ch62_note5_other")["effective_from"]) == (
        "2023-01-01", "2022-01-01")
    # USMCA's Annex 4-B prints no visible-lining rule (NAFTA's had one): the word is not in the stored text.
    assert "lining" not in STORED.lower().replace(" ", "")


def test_the_sql_reads_the_notes_of_a_code(store):
    book = store.book
    assert [n.key for n in book.chapter_notes("6205.20.20")] == [
        "ch62_note1", "ch62_note2", "ch62_note3", "ch62_note4", "ch62_note5_denim", "ch62_note5_other", "ch62_6205_note"]
    # The note printed under 6207.11 is not 6205's, and a chapter outside 61 to 63 has none.
    assert "ch62_6207_note" in [n.key for n in book.chapter_notes("6207.11.00")]
    assert book.chapter_notes("8402.90") == [] and book.chapter_notes("6006.22") == []
    note, = [n for n in book.chapter_notes("6306.12.00") if n.key == "ch63_note2"]
    assert (note.not_for, note.not_for_unless, note.material_codes) == (1, 0, "5903")
    note, = [n for n in book.chapter_notes("6307.90.98") if n.key == "ch63_note2"]
    assert (note.not_for, note.not_for_unless, note.unless_words) == (0, 1, "surgical drapes or national flags")
    note, = [n for n in book.chapter_notes("6302.31") if n.key == "ch63_note2"]
    assert (note.not_for, note.not_for_unless) == (0, 0)


# Reading the lines.

def test_a_line_gives_what_the_material_is_its_code_and_where_it_was_formed():
    thread, bag, coated = chapter_notes.read_note_materials(
        "sewing thread, 5508.10, Mexico\npocket bag, 5513.11, Mexico, yarn China\n"
        "fabric, 5903.10, US, base fabric China")
    assert (thread.kind, thread.code, thread.formed_in) == ("sewing_thread", "550810", "MX")
    assert (bag.kind, bag.formed_in, bag.yarn_in, bag.label) == ("pocket_bag", "MX", "China", "pocket bag fabric (5513.11)")
    assert (coated.kind, coated.formed_in, coated.base_in) == ("fabric", "US", "China")


@pytest.mark.parametrize("text, message", [
    ("sewing thread, 5508.10", "line 1: write what it is"),
    ("zipper, 9607.11, China", "'zipper' is not one the notes name"),
    ("pocket bag, 5513.11, Mexico", "add yarn and the country"),
    ("fabric, 5903.10, Mexico", "add base fabric and the country"),
    ("sewing thread, 55.0x, Mexico", "is not an HS code"),
])
def test_a_line_that_cannot_be_read_is_refused_with_its_reason(text, message):
    with pytest.raises(chapter_notes.NoteError, match=re.escape(message)):
        chapter_notes.read_note_materials(text)


# The garments.

def checks(result):
    return {(c.note.key, c.material.code if c.material else ""): c.status for c in result["shift"].notes.checks}


def test_the_cotton_shirt_sewn_with_mexican_thread_meets_the_rule_and_the_notes(store):
    result = origin_pages.assess(SHIRT_NOTES_EXAMPLE, store)
    shift = result["shift"]
    assert (shift.rule_verdict, shift.notes.verdict, shift.verdict) == ("meets", "met", "meets")
    found = checks(result)
    assert found[("ch62_note4", "550810")] == "met"
    assert found[("ch62_note5_other", "")] == "not given"         # asked for, not given: not checked
    assert found[("ch62_note5_denim", "")] == "not reached"
    assert found[("ch62_note2", "")] == "applies"


def test_the_same_shirt_sewn_with_chinese_thread_fails_note_4_though_the_rule_alone_is_met(store):
    result = origin_pages.assess(SHIRT_THREAD_EXAMPLE, store)
    shift = result["shift"]
    way, = shift.rules[0].results
    # The thread is excepted by the rule, but 0.003 / 0.25 = 1.20% of the shell: de minimis by weight forgives it.
    assert way.status == "meets"
    assert any("weigh 0.003 kg, 1.20% of the 0.25 kg" in line for line in way.lines)
    assert shift.rule_verdict == "meets"
    failing, = shift.notes.failing
    assert failing.note.key == "ch62_note4" and failing.note.quote == NOTE_4
    assert failing.why == ("sewing thread (5508.10): formed and finished in China, outside Canada, Mexico and the United "
                           "States, so the good is not originating, whatever the rule of its code.")
    assert shift.verdict == "fails"


def test_trousers_with_pocket_bags_of_chinese_yarn_fail_note_5_and_with_us_yarn_meet(store):
    result = origin_pages.assess(TROUSERS_EXAMPLE, store)
    shift = result["shift"]
    assert shift.rules[0].rule.printed == "62.01-62.04"
    found = checks(result)
    assert found[("ch62_note4", "520411")] == "met"
    assert found[("ch62_note5_other", "551311")] == "fails"
    assert found[("ch62_note5_denim", "551311")] == "not reached"
    assert (shift.rule_verdict, shift.verdict) == ("meets", "fails")
    us = origin_pages.assess(TROUSERS_US_YARN_EXAMPLE, store)["shift"]
    assert (us.notes.verdict, us.verdict) == ("met", "meets")


def test_the_box_settles_cut_and_sewn_although_the_pdf_breaks_assembled(store):
    # The rule of 62.01-62.04 prints "otherwise ass embled"; the box must still settle the condition.
    way, = origin_pages.assess(TROUSERS_EXAMPLE, store)["shift"].rules[0].results
    assert "ass embled" in way.alternative.condition
    assert way.status == "meets" and way.stated == [way.alternative.condition] and way.caveats == []


def test_a_tarpaulin_of_6306_12_is_not_reached_by_chapter_63_note_2(store):
    result = origin_pages.assess(TARPAULIN_EXAMPLE, store)
    shift = result["shift"]
    found = checks(result)
    assert found == {("ch63_note1", ""): "applies", ("ch63_note2", "590310"): "not reached"}
    assert shift.notes.verdict == "met" and shift.verdict == shift.rule_verdict
    # The same coated fabric in other goods of chapter 63: bed linen of 6302 is reached and fails; a cover of 6307.90 is
    # reached only if it is a surgical drape or a national flag.
    linen = origin_pages.assess(dict(TARPAULIN_EXAMPLE, hts="6302.31.00"), store)["shift"]
    assert linen.notes.verdict == "fails" and linen.verdict == "fails"
    cover = origin_pages.assess(dict(TARPAULIN_EXAMPLE, hts="6307.90.98"), store)["shift"]
    assert cover.notes.verdict == "depends"
    assert "surgical drapes or national flags" in cover.notes.depending[0].why


def test_a_note_applies_from_its_date(store):
    before = origin_pages.assess(dict(SHIRT_THREAD_EXAMPLE, entry_date="2021-06-30"), store)["shift"]
    assert checks({"shift": before})[("ch62_note4", "550810")] == "not in force" and before.verdict == "meets"
    on = origin_pages.assess(dict(SHIRT_THREAD_EXAMPLE, entry_date="2021-07-01"), store)["shift"]
    assert on.verdict == "fails"
    # Blue denim pocket bags: from January 1, 2023 (30 months), other apparel from January 1, 2022 (18 months).
    denim = origin_pages.assess(dict(TROUSERS_EXAMPLE, denim="1", entry_date="2022-06-01"), store)["shift"]
    assert checks({"shift": denim})[("ch62_note5_denim", "551311")] == "not in force" and denim.verdict == "meets"
    other = origin_pages.assess(dict(TROUSERS_EXAMPLE, entry_date="2022-06-01"), store)["shift"]
    assert other.verdict == "fails"


def test_a_shell_of_a_listed_fabric_lifts_notes_3_to_5(store):
    lifted = origin_pages.assess(dict(SHIRT_THREAD_EXAMPLE, listed_shell="1"), store)["shift"]
    assert checks({"shift": lifted})[("ch62_note4", "550810")] == "lifted"
    assert checks({"shift": lifted})[("ch62_6205_note", "")] == "lifted"
    assert lifted.verdict == "meets"


def test_the_notes_are_usmcas_only(store):
    result = origin_pages.assess(dict(SHIRT_THREAD_EXAMPLE, agreement="KORUS"), store)
    assert result["shift"].notes is None
    assert result["notes_note"].startswith("The chapter notes stored are those of USMCA Annex 4-B; under KORUS")
    result = origin_pages.assess(dict(SHIRT_NOTES_EXAMPLE, hts="6109.10.00"), store)
    assert result["shift"].notes.chapter == "61"
    result = origin_pages.assess(dict(SHIRT_NOTES_EXAMPLE, hts="5208.21"), store)
    assert result["shift"].notes is None and "Only the chapter notes of chapters 61 to 63" in result["notes_note"]


# The page, the workbook and the brief read the same rows.

def page_text(browser, example):
    html = browser.text("/origin?" + urlencode(example))
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_page_fails_the_shirt_quoting_the_note_and_says_what_the_rule_alone_found(browser):
    html, text = page_text(browser, SHIRT_THREAD_EXAMPLE)
    assert ("The good does not originate under USMCA: Chapter 62 Note 4 fails it, before the rule of its code is "
            "applied. On the rule of 6205.20.20 alone the good meets the product-specific rule.") in text
    assert "<li>Chapter 62 Note 4: <q>%s</q></li>" % NOTE_4 in html
    assert "This is an invented example" in text
    _, text = page_text(browser, SHIRT_NOTES_EXAMPLE)
    assert "The good meets the product-specific rule of 6205.20.20" in text and "fails it, before" not in text


def test_the_warning_no_longer_says_the_notes_are_not_checked(browser):
    _, text = page_text(browser, SHIRT_NOTES_EXAMPLE)
    assert "are not checked" not in text and "Chapter 61's on sewing thread" not in text
    assert "and the chapter notes of chapters 61 to 63 from the materials given for them" in text
    assert 'name="note_materials"' in browser.text("/origin")


VERDICT_WORDS = {"meets": "meets", "fails": "does not meet", "depends": "may or may not meet"}


@pytest.mark.parametrize("example", [SHIRT_NOTES_EXAMPLE, SHIRT_THREAD_EXAMPLE, TROUSERS_EXAMPLE,
                                     TROUSERS_US_YARN_EXAMPLE, dict(TARPAULIN_EXAMPLE, hts="6302.31.00")])
def test_the_workbook_formulas_reach_the_pages_verdict(store, example):
    result = origin_pages.assess(example, store)
    book = load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))
    calc = Evaluator(book)
    assert calc.name("Verdict") == VERDICT_WORDS[result["shift"].verdict]
    assert calc.name("Chapter_notes_met") == {"met": 1, "fails": 0}[result["shift"].notes.verdict]


def test_the_workbook_marks_a_note_that_reaches_only_some_goods_of_the_code(store):
    # 6307.90: Chapter 63 Note 2 reaches surgical drapes and national flags only, so its row counts 0.5. (The rule of
    # 63.04-63.10 is among the ways kept as text, so the verdict is left to a reader.)
    result = origin_pages.assess(dict(TARPAULIN_EXAMPLE, hts="6307.90.98"), store)
    calc = Evaluator(load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result))))
    assert result["shift"].notes.verdict == "depends" and calc.name("Chapter_notes_met") == 0.5
    assert calc.name("Verdict") == "cannot be decided here: read way 1 by hand"


def test_the_chapter_notes_sheet_has_a_row_per_note_with_an_if_formula_and_a_reviewer_can_change_the_country(store):
    result = origin_pages.assess(SHIRT_THREAD_EXAMPLE, store)
    book = load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))
    sheet = book["Chapter notes"]
    rows = {sheet.cell(r, 1).value: r for r in range(6, 10)}
    assert list(rows) == ["Chapter 62 Note 3", "Chapter 62 Note 4", "Chapter 62 Note 5, first paragraph",
                          "Chapter 62 Note 5, second paragraph"]
    r = rows["Chapter 62 Note 4"]
    assert [sheet.cell(r, c).value for c in (4, 5, 6)] == ["550810", 1, "China"]
    assert sheet.cell(r, 12).value == '=IF(E{0}=0,1,IF(D{0}="",1,IF(K{0}=1,1,IF(J{0}=1,0.5,0))))'.format(r)
    assert sheet.cell(r, 14).value == NOTE_4
    calc = Evaluator(book)
    assert calc.name("Verdict") == "does not meet"
    calc.set("Chapter notes", "F%d" % r, "MX")
    assert calc.name("Chapter_notes_met") == 1 and calc.name("Verdict") == "meets"


def notes_slide(store, example):
    result = origin_pages.assess(example, store)
    deck = Presentation(io.BytesIO(origin_deck.origin_deck(store, result)))
    slide, = [s for s in deck.slides if s.shapes.title is not None and
              s.shapes.title.text_frame.text.startswith("Chapter notes")]
    table, = [s.table for s in slide.shapes if s.has_table]
    return (slide.shapes.title.text_frame.text, [[c.text for c in row.cells] for row in table.rows],
            slide.notes_slide.notes_text_frame.text)


def test_the_brief_has_a_chapter_notes_slide(store):
    title, table, notes = notes_slide(store, TROUSERS_EXAMPLE)
    assert title == "Chapter notes: Chapter 62 Note 5, second paragraph fails the good"
    assert table[-1] == ["Chapter 62 Note 5, second paragraph", "pocket bag fabric", "pocket bag fabric (5513.11)",
                         "Mexico; its yarn formed in China", "fails the good"]
    assert "from yarn wholly formed in one or more of the Parties.”" in notes
    assert "On the rule of 6203.42.45 alone the good meets it." in notes
    title, table, _ = notes_slide(store, SHIRT_NOTES_EXAMPLE)
    assert title == "Chapter notes of chapter 62: none fails the good"
    assert table[2] == ["Chapter 62 Note 4", by_key("ch62_note4")["asks_for"], "sewing thread (5508.10)", "Mexico", "met"]


def test_no_slide_for_a_good_outside_chapters_61_to_63(store):
    result = origin_pages.assess(origin_pages.SHIFT_EXAMPLE, store)
    deck = Presentation(io.BytesIO(origin_deck.origin_deck(store, result)))
    assert not any((s.shapes.title.text_frame.text if s.shapes.title is not None else "").startswith("Chapter notes")
                   for s in deck.slides)
    assert tariff_shift.is_textile("620520")

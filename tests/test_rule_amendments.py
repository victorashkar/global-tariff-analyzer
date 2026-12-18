"""KORUS rule changes USTR's annex does not print yet (customs/rule_amendments.py, sources/fta_amendments.py): the rule
in force on the date of entry decides.

The hand calculation, as docs/HOW_IT_WORKS.md works it. A roll of dyed woven fabric of cuprammonium rayon
(5408.22.10, 10 kg, adjusted value $1,200), woven and dyed in Korea from cuprammonium rayon filament yarn bought in
Japan (5403.39.90, 10 kg, $520).

    Entered 31 July 2024, the rule USTR's Annex 4-A prints: "A change to heading 54.08 from subheading 5403.10, 5403.31
        through 5403.32, 5403.41, or any other chapter, except from ...". 5403.39 is not one of the four subheadings
        named, and it is in chapter 54, the fabric's own chapter, so the yarn does not make the change. De minimis by
        weight (Article 4.2.7): 10 kg of the 10 kg fabric is 100.00%, over 7% (0.7 kg). The fabric does not meet the
        rule, so it does not originate.
    Entered 1 August 2024, the rule as Annex VI of USITC Publication 5060 prints it (Proclamation 10053, in effect
        from August 1, 2024 by USTR's notice, 89 FR 54950): "... from subheadings 5403.10, 5403.31 through 5403.32,
        cuprammonium rayon yarn of subheading 5403.39, subheading 5403.41 or any other chapter, except from ... any
        other good of subheading 5403.39 ...". The yarn is cuprammonium rayon yarn of 5403.39, so it makes the change;
        nothing fails, and the fabric meets the rule.
    Entered 1 August 2024, the same fabric woven from a lyocell filament yarn of 5403.39.90: "any other good of
        subheading 5403.39" is excepted, 100.00% again, over 7%: it does not meet the rule.
    Viscose rayon yarn of 5403.31 is named in both versions: the fabric meets the rule on either date.
"""
import csv
import io
import json
import shutil
from datetime import date
from urllib.parse import urlencode

import pytest

from tariffatlas.paths import DATA, FTA_ORIGIN_RULES, FTA_RULE_AMENDMENT_QUOTES, FTA_RULE_AMENDMENTS

VISCOSE = "5403.31.00, 520, viscose rayon filament yarn from Japan, 10 kg"
LYOCELL = "5403.39.90, 520, lyocell filament yarn from Austria, 10 kg"


def page(store, example, **changes):
    from tariffatlas.web import origin_pages
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result


def stored_pages():
    return [json.loads(line) for line in (DATA / "fta_origin" / "amendments.jsonl").read_text().splitlines()]


def rows(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# -- The two dates -------------------------------------------------------------------------------------------------

def test_the_fabric_entered_on_31_july_2024_fails_the_printed_rule_and_on_1_august_passes_the_amended_one(store):
    from tariffatlas.web.origin_pages import KOREA_CUPRO_AMENDED_EXAMPLE, KOREA_CUPRO_EXAMPLE
    before = page(store, KOREA_CUPRO_EXAMPLE)["shift"]
    (rule,) = before.rules
    (choice,) = rule.amendments
    assert (before.verdict, choice.applied, choice.entered, choice.dated) == ("fails", False, date(2024, 7, 31), True)
    assert rule.results[0].alternative.text.startswith("A change to heading 54.08 from subheading 5403.10, 5403.31 "
                                                       "through 5403.32, 5403.41, or any other chapter")
    assert rule.results[0].lines[1:] == [
        "cuprammonium rayon filament yarn from Japan (5403.39.90), $520: does not make the change; chapter 54 is the "
        "good's own chapter.",
        "De minimis by weight (Article 6.6.2 sends a textile or apparel good to Article 4.2.7): the materials that do "
        "not make the change weigh 10 kg, 100.00% of the 10 kg of the component that determines its classification, "
        "more than 7% (0.7 kg), so they cannot be ignored. Article 4.2.7: “shall nonetheless be considered to be an "
        "originating good if the total weight of all such fibers or yarns in that component is not more than seven "
        "percent of the total weight of that component”."]
    assert choice.words == (
        "The printed rule applies (entered on 2024-07-31, before August 1, 2024, when the amendment took effect): way "
        "1 of the rule of 54.08 is read as USTR's Annex 4-A, Section XI prints it. A good entered on or after August "
        "1, 2024 takes the amended way.")

    after = page(store, KOREA_CUPRO_AMENDED_EXAMPLE)["shift"]
    (rule,) = after.rules
    (choice,) = rule.amendments
    assert (after.verdict, choice.applied, choice.entered) == ("meets", True, date(2024, 8, 1))
    assert rule.results[0].alternative.text == choice.amendment.amended_way_text
    assert rule.results[0].lines[1:] == [
        "cuprammonium rayon filament yarn from Japan (5403.39.90), $520: makes the change; the amended rule lets a "
        "material come from 5403.39, and its name says cuprammonium."]
    assert choice.words.startswith("The amended rule applies (entered on 2024-08-01, on or after August 1, 2024")


def test_any_other_yarn_of_5403_39_is_still_excepted_and_viscose_passes_on_both_dates(store):
    from tariffatlas.web.origin_pages import KOREA_CUPRO_AMENDED_EXAMPLE, KOREA_CUPRO_EXAMPLE
    lyocell = page(store, KOREA_CUPRO_AMENDED_EXAMPLE, materials=LYOCELL)["shift"]
    assert lyocell.verdict == "fails"
    assert lyocell.rules[0].results[0].lines[1] == (
        "lyocell filament yarn from Austria (5403.39.90), $520: does not make the change; the rule excepts 5403.39 "
        "(any good of it but one whose name says cuprammonium).")
    for example in (KOREA_CUPRO_EXAMPLE, KOREA_CUPRO_AMENDED_EXAMPLE):
        viscose = page(store, example, materials=VISCOSE)["shift"]
        assert viscose.verdict == "meets"
        assert "the rule lets a material come from 5403.31 to 5403.32" in viscose.rules[0].results[0].lines[1]


def test_the_date_decides_at_its_edge_and_no_date_means_today(store):
    from tariffatlas.customs import rule_amendments
    amendments = store.book.rule_amendments
    rules = store.book.origin_rules("540822", "KORUS")
    for day, applied in ((date(2024, 7, 31), False), (date(2024, 8, 1), True), (date(2026, 12, 1), True)):
        _, chosen = rule_amendments.in_force(amendments, rules, "KORUS", day)
        assert [c.applied for cs in chosen.values() for c in cs] == [applied]
    _, chosen = rule_amendments.in_force(amendments, rules, "KORUS", None, today=date(2024, 7, 1))
    (choice,) = [c for cs in chosen.values() for c in cs]
    assert (choice.applied, choice.dated) == (False, False)
    assert choice.words.startswith("The printed rule applies (no date of entry given, so today, 2024-07-01, is taken")
    # CAFTA-DR's rule of 54.08 was not amended, and neither was KORUS's rule of 54.07.
    assert rule_amendments.in_force(amendments, store.book.origin_rules("540822", "CAFTA-DR"), "CAFTA-DR")[1] == {}
    assert rule_amendments.in_force(amendments, store.book.origin_rules("540761", "KORUS"), "KORUS")[1] == {}


def test_an_amendment_whose_printed_words_the_annex_no_longer_prints_is_left_alone(store):
    from dataclasses import replace
    from tariffatlas.customs import rule_amendments
    (amendment,) = store.book.rule_amendments
    stale = replace(amendment, printed_way_text="A change to heading 54.08 from any other heading.")
    rules = store.book.origin_rules("540822", "KORUS")
    kept, chosen = rule_amendments.in_force([stale], rules, "KORUS", date(2025, 1, 1))
    assert kept == rules and chosen == {}


# -- What is stored, and the seeds ---------------------------------------------------------------------------------

def test_the_documents_are_stored_page_by_page_from_the_federal_register_and_usitc():
    pages = stored_pages()
    by_source = {}
    for p in pages:
        by_source.setdefault(p["source"], []).append(p["page"])
    assert by_source == {
        "proclamation_10053": ["header", "39819", "39821", "39822", "39823", "39824", "39825", "39826", "39827",
                               "39828"],
        "ustr_notice_2024_14094": ["54950"], "usitc_publication_5060": ["PDF page 417 of 421"],
        "hts_general_note_33": ["GN p.676"], "korus_article_4_2": ["4-3"]}
    proclamation = [p for p in pages if p["source"] == "proclamation_10053"]
    assert {(p["document_number"], p["citation"]) for p in proclamation} == {("2020-14448", "85 FR 39821")}
    assert proclamation[2]["text"].startswith("Proclamation 10053 of June 29, 2020\nTo Take Certain Actions Under")
    assert all("  " not in p["text"] and "\n\n" not in p["text"] for p in pages)


def test_a_federal_register_text_is_cut_at_its_page_marks():
    from tariffatlas.sources import fta_amendments
    raw = ("<pre>[Federal Register Volume 85]\n[Pages 39821-39822]\n\n[[Page 39821]]\n\n    1. The first page "
           "ends in the\n\n[[Page 39822]]\n\nmiddle of a sentence.\n</pre>")
    assert fta_amendments.page_texts(raw, 39821) == [
        ("header", "[Federal Register Volume 85] [Pages 39821-39822]"), (39821, "1. The first page ends in the"),
        (39822, "middle of a sentence.")]
    single = "<pre>[Federal Register Volume 89]\n[Page 54950]\n\nOne page only.\n</pre>"
    assert fta_amendments.page_texts(single, 1) == [(54950, "[Federal Register Volume 89] [Page 54950]\nOne page only.")]


def test_every_quote_is_on_its_stored_page_and_the_seeds_are_what_the_reader_writes():
    from tariffatlas.sources import fta_amendments
    pages = {(p["source"], p["page"]): p for p in stored_pages()}
    quotes = rows(FTA_RULE_AMENDMENT_QUOTES)
    assert quotes == fta_amendments.quote_rows()
    assert rows(FTA_RULE_AMENDMENTS) == fta_amendments.amendment_rows()
    for q in quotes:
        stored = pages[(q["source"], q["page"])]
        assert q["quote"] in fta_amendments.flat(stored["text"]), q["role"]
        assert (stored["document_number"], stored["citation"]) == (q["document_number"], q["citation"])
    (amendment,) = rows(FTA_RULE_AMENDMENTS)
    printed = [r for r in rows(FTA_ORIGIN_RULES) if (r["agreement"], r["rule"], r["way"]) == ("KORUS", "681", "1")]
    assert [(r["first"], r["last"], r["way_text"], r["shift"], r["except_from"], r["also_from"]) for r in printed] == [
        ("5408", "5408", amendment["printed_way_text"], "chapter", "5106-5110 5205-5206 5509-5510",
         "540310 540331-540332 540341")]
    assert "cuprammonium" not in json.dumps(
        [json.loads(line) for line in (DATA / "fta_origin" / "texts.jsonl").read_text().splitlines()
         if '"Annex 4-A, Section XI"' in line])     # USTR's annex still prints the old rule
    assert amendment["effective_on"] == "2024-08-01"
    assert "takes effect August 1, 2024." in next(q["quote"] for q in quotes if q["role"] == "effective_date")


def test_the_dbt_test_finds_every_quote_and_fails_on_a_changed_page(tmp_path):
    pytest.importorskip("dbt.cli.main")
    import warehouse
    folder = tmp_path / "fta_origin"
    folder.mkdir()
    shutil.copy(DATA / "fta_origin" / "texts.jsonl", folder / "texts.jsonl")
    pages = stored_pages()
    (folder / "amendments.jsonl").write_text("".join(json.dumps(p) + "\n" for p in pages))
    selector = "fta_origin_rules fta_rule_amendments fta_rule_amendment_quotes stg_fta_amendment_texts stg_fta_origin_texts"
    assert warehouse.build_models(selector, data_dir=tmp_path) == 32
    for p in pages:
        if p["source"] == "ustr_notice_2024_14094":
            p["text"] = p["text"].replace("takes effect August 1, 2024", "takes effect September 1, 2024")
    (folder / "amendments.jsonl").write_text("".join(json.dumps(p) + "\n" for p in pages))
    with pytest.raises(warehouse.WarehouseError, match="fta_rule_amendments_quote_their_sources"):
        warehouse.build_models(selector, data_dir=tmp_path)


# -- The page, the workbook and the brief --------------------------------------------------------------------------

def test_the_page_explains_which_rule_applied_and_quotes_its_sources(browser):
    from tariffatlas.web.origin_pages import CUPRO_EXAMPLES
    before, after = (browser.text("/origin?" + urlencode(e)) for e in CUPRO_EXAMPLES)
    for html in (before, after):
        assert "Rule in force on the date of entry." in html
        assert "Proclamation 10053 (85 FR 39821, document 2020-14448), p. 39824" in html
        assert "(19) In order to implement agreed amendments to a textile rule of origin under the KORUS" in html
        assert "Pursuant to Presidential Proclamation 10053 this change takes effect August 1, 2024." in html
        assert "If the Parties agree in the consultations to revise a rule of origin" in html
        assert "Harmonized Tariff Schedule of the United States Revision 24 (2026), General Notes, GN p.676" in html
    assert "The printed rule applies (entered on 2024-07-31" in before
    assert "Way 1 as USTR's Annex 4-A, Section XI prints it (applied)" in before
    assert "does not meet the product-specific rule</strong> of 5408.22.10" in before
    assert "The amended rule applies (entered on 2024-08-01" in after
    assert "Way 1 as amended, from August 1, 2024 (applied)" in after
    assert "counts as that yarn only when its name says cuprammonium" in after
    assert "meets the product-specific rule</strong> of 5408.22.10" in after


def workbook(store, example, **changes):
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, page(store, example, **changes))))


def test_the_workbook_gives_both_verdicts_by_formula_and_names_the_rule_s_source_and_date(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_CUPRO_AMENDED_EXAMPLE, KOREA_CUPRO_EXAMPLE
    before, after = workbook(store, KOREA_CUPRO_EXAMPLE), workbook(store, KOREA_CUPRO_AMENDED_EXAMPLE)
    assert Evaluator(before).name("Verdict") == "does not meet"
    calc = Evaluator(after)
    assert calc.name("Verdict") == "meets"
    assert [calc.value("Way 1", "%s6" % c) for c in "EFGH"] == [0, 1, 0, 1]
    # A reviewer who renames the yarn takes away what makes it the yarn the amended way names.
    calc.set("Origin check", "A16", "lyocell filament yarn")
    assert ([calc.value("Way 1", "%s6" % c) for c in "EFH"], calc.name("Verdict")) == ([1, 0, 0], "does not meet")
    for book, day, applied in ((before, "2024-07-31", "as printed"), (after, "2024-08-01", "amended")):
        check = {r[0].value: (r[1].value, r[2].value) for r in book["Origin check"].iter_rows() if r[0].value}
        status, words = check["Rule in force on %s" % day]
        assert status == applied
        assert words.endswith("Source of the amended way: Proclamation 10053 (85 FR 39821, p. 39827) and Annex VI of "
                              "USITC Publication 5060; in effect from August 1, 2024 (USTR, 89 FR 54950, p. 54950).")
        sources = {r[0].value: r[1].value for r in book["Sources"].iter_rows(min_row=3) if r[0].value}
        assert sources["  USTR's notice of the date"] == ("“Pursuant to Presidential Proclamation 10053 this change "
                                                          "takes effect August 1, 2024.” (89 FR 54950, p. 54950)")
        assert sources["  Proclamation 10053, paragraph (19)"].endswith("(85 FR 39821, p. 39827)")
        assert sources["  HTSUS General Note 33(o) today"].endswith(
            "(Harmonized Tariff Schedule of the United States Revision 24 (2026), General Notes, GN p.676)")


def deck_slides(browser, example):
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    return list(Presentation(io.BytesIO(response.data)).slides)


def test_the_brief_names_the_rule_in_force_its_source_and_date(browser):
    from tariffatlas.web.origin_pages import KOREA_CUPRO_EXAMPLE, KOREA_EXAMPLE, CUPRO_EXAMPLES
    expected = (("Rule of 54.08 in force on 2024-07-31: as USTR's annex prints it", ["applied", ""],
                 "Way 1 of the rule of 54.08 as printed on 2024-07-31: USTR's Annex 4-A, Section XI; the amended way "
                 "applies from August 1, 2024."),
                ("Rule of 54.08 in force on 2024-08-01: as amended by Proclamation 10053", ["", "applied"],
                 "Way 1 of the rule of 54.08 as amended on 2024-08-01: Proclamation 10053 (85 FR 39821), in effect "
                 "from August 1, 2024."))
    for example, (title, applied, line) in zip(CUPRO_EXAMPLES, expected):
        slides = deck_slides(browser, example)
        assert line in slides[0].shapes[1].text_frame.text or any(
            line in s.text_frame.text for s in slides[0].shapes if s.has_text_frame)
        (slide,) = [s for s in slides if s.shapes.title.text.startswith("Rule of 54.08 in force")]
        assert slide.shapes.title.text == title
        (table,) = [[[c.text for c in row.cells] for row in s.table.rows] for s in slide.shapes if s.has_table]
        assert [row[4] for row in table[1:]] == applied
        assert table[2][2] == "Proclamation 10053 (85 FR 39821, p. 39827), Annex VI of USITC Pub. 5060"
        assert table[2][3] == "from August 1, 2024 (USTR, 89 FR 54950)"
        notes = slide.notes_slide.notes_text_frame.text
        assert "USTR's notice: “Pursuant to Presidential Proclamation 10053 this change takes effect August 1, 2024.” " \
               "(89 FR 54950, p. 54950)" in notes
        assert "KORUS Article 4.2.3: “3. On the request of either Party" in notes
    assert not [s for s in deck_slides(browser, KOREA_EXAMPLE) if s.shapes.title.text.startswith("Rule of")
                and "in force" in s.shapes.title.text]
    assert KOREA_CUPRO_EXAMPLE["entry_date"] == "2024-07-31"

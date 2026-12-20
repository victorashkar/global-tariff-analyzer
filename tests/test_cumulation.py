"""Accumulation and cumulation under KORUS (Article 6.5.1) and CAFTA-DR (Article 4.5.1, and Appendix 4.1-B for Canadian
and Mexican materials in a good of chapter 62), on the origin page. The figures were worked by hand in
docs/HOW_IT_WORKS.md:

* cotton trousers of 6203.42.40 sewn in Guatemala, $14, from denim woven in Honduras (5209.42, $6, 0.55 kg of the
  0.6 kg shell). Without accumulation the denim is excepted by the rule of 6203.41 through 6203.49 and weighs
  0.55 / 0.6 = 91.67% of the shell, over Article 3.25.7's 10%: the trousers fail. Counted as Honduran, it leaves the
  test; the buttons and zipper (chapter 96) make the change: they meet. VNM 6.70 -> 0.70, build-down
  (14 - 6.70) / 14 = 52.14% -> (14 - 0.70) / 14 = 95.00%.
* a cable of 8544.42.90 assembled in Korea, $100, with $5 of other originating materials: wire of 8544.49 ($30, China),
  connectors ($25, another Korean producer), cable ties ($5, China). Way 2 asks 45% by build-down: (100 - 60) / 100 =
  40.00% without accumulation, (100 - 35) / 100 = 65.00% with the connectors counted as Korean.
"""
from urllib.parse import urlencode

import pytest

from tariffatlas.customs import tariff_shift
from tariffatlas.web import origin_pages
from tariffatlas.web.origin_pages import (GUATEMALA_EXAMPLE, HONDURAN_DENIM_CUMULATED_EXAMPLE, HONDURAN_DENIM_EXAMPLE,
                                          KOREAN_CABLE_CUMULATED_EXAMPLE, KOREAN_CABLE_EXAMPLE, MEXICAN_DENIM_EXAMPLE)

ARTICLE_4_5_1 = ("Each Party shall provide that originating goods or materials of one or more of the Parties, "
                 "incorporated into a good in the territory of another Party, shall be considered to originate in the "
                 "territory of that other Party.")
ARTICLE_6_5_1 = ("Each Party shall provide that originating goods or materials of one Party, incorporated into a good in "
                 "the territory of the other Party, shall be considered to originate in the territory of the other Party.")
APPENDIX_4_1_B_1 = ("For purposes of determining whether a good of chapter 62 of the Harmonized System is originating, "
                    "materials used in the production of such a good that are produced in Canada or Mexico and that "
                    "would be originating under this Agreement if produced in the territory of a Party shall be "
                    "considered as having been produced in the territory of a Party.")


def contents(result):
    return {t.score.method: round(t.score.content, 2) for t in result["tests"]}


def test_the_articles_are_quoted_from_the_stored_text(store):
    quote = lambda c: tariff_shift.cumulation_quote(store.book, c)
    assert quote(tariff_shift.CUMULATION["CAFTA-DR"]) == ARTICLE_4_5_1
    assert quote(tariff_shift.CUMULATION["KORUS"]) == ARTICLE_6_5_1
    assert quote(tariff_shift.APPENDIX_4_1_B) == APPENDIX_4_1_B_1
    assert tariff_shift.appendix_4_1_b_dates(store.book, ("MX",)) == {"Mexico": (
        "This Rule shall enter into force for materials described in paragraph 1 produced in Mexico on the date on "
        "which:")}


@pytest.mark.parametrize("line, party", [
    ("5209.42.00, 6, denim, 0.55 kg, Honduras", "HN"), ("5209.42.00, 6, denim, HN, 0.55 kg", "HN"),
    ("8536.69.40, 25, connectors, Korea", "KR"), ("8536.69.40, 25, connectors, KR", "KR"),
    ("8536.69.40, 25, connectors, dominican republic", "DO"), ("8536.69.40, 25, connectors, originating in China", "China"),
    ("8536.69.40, 25, connectors, originating in Guatemala", "GT"), ("8536.69.40, 25, connectors from China", "")])
def test_a_last_field_marks_the_country_a_material_originates_in(line, party):
    material, = tariff_shift.read_materials(line)
    assert material.party == party
    assert material.name in ("denim", "connectors", "connectors from China")


def test_a_cafta_garment_of_chapter_62_fails_without_cumulation_and_meets_with_the_honduran_denim(store):
    without = origin_pages.assess(HONDURAN_DENIM_EXAMPLE, store)
    assert without["problem"] is None and without["shift"].verdict == "fails"
    assert without["accumulated"] == [] and [m.label for m in without["marked"]] == [
        "cotton denim woven in Honduras (5209.42.00)"]
    lines = without["shift"].rules[0].results[0].lines
    assert "cotton denim woven in Honduras (5209.42.00), $6: does not make the change; the rule excepts 52.04 to 52.12." \
        in lines
    assert any("weigh 0.55 kg, 91.67% of the 0.6 kg of the component" in line for line in lines)
    assert (without["costs"].non_originating, contents(without)["build-down"]) == (6.7, 52.14)

    cumulated = origin_pages.assess(HONDURAN_DENIM_CUMULATED_EXAMPLE, store)
    assert cumulated["shift"].verdict == "meets"
    assert (cumulated["costs"].non_originating, cumulated["costs"].originating) == (0.7, 7.5)
    assert contents(cumulated) == {"build-down": 95.0, "build-up": 53.57}
    row, = cumulated["cumulated"]
    assert (row["material"].label, row["country"], row["cumulation"].article, row["quote"]) == (
        "cotton denim woven in Honduras (5209.42.00)", "Honduras", "Article 4.5.1", ARTICLE_4_5_1)
    assert cumulated["shift"].counted_by(row["material"]) is tariff_shift.CUMULATION["CAFTA-DR"]


def test_mexican_denim_counts_for_chapter_62_only_once_the_appendix_is_in_force(store):
    result = origin_pages.assess(MEXICAN_DENIM_EXAMPLE, store)
    row, = result["cumulated"]
    assert (row["country"], row["cumulation"].article, row["quote"]) == ("Mexico", "Appendix 4.1-B, paragraph 1",
                                                                         APPENDIX_4_1_B_1)
    way = result["shift"].rules[0].results[0]
    assert (way.status, result["shift"].verdict) == ("unchecked", "unchecked")
    assert way.caveats == [
        "Counted under Appendix 4.1-B (Cumulation in Chapter 62): cotton denim woven in Mexico (5209.42.00), "
        "originating in Mexico. That holds only from the date its footnote 1 sets for materials of Mexico: “This Rule "
        "shall enter into force for materials described in paragraph 1 produced in Mexico on the date on which:” The "
        "program holds no record that those dates have come, nor of the limits in square meter equivalents of its "
        "paragraphs 2 and 3, so check both before claiming."]


def test_a_korus_good_of_chapter_85_crosses_the_build_down_threshold_when_the_korean_connectors_are_marked(store):
    without = origin_pages.assess(KOREAN_CABLE_EXAMPLE, store)
    assert without["shift"].verdict == "fails"
    assert contents(without) == {"build-down": 40.0, "build-up": 5.0}
    way2 = without["shift"].rules[0].results[1]
    assert "Regional value content by build-down: (AV - VNM) / AV = (100 - 60) / 100 = 40.00%, the rule asks 45%: not " \
           "met." in way2.lines
    cumulated = origin_pages.assess(KOREAN_CABLE_CUMULATED_EXAMPLE, store)
    way1, way2 = cumulated["shift"].rules[0].results
    assert (way1.status, way2.status, cumulated["shift"].verdict) == ("fails", "meets", "meets")
    assert "Regional value content by build-down: (AV - VNM) / AV = (100 - 35) / 100 = 65.00%, the rule asks 45%: met." \
        in way2.lines
    assert contents(cumulated) == {"build-down": 65.0, "build-up": 30.0}
    row, = cumulated["cumulated"]
    assert (row["country"], row["cumulation"].article, row["quote"]) == ("Korea", "Article 6.5.1", ARTICLE_6_5_1)


@pytest.mark.parametrize("example, old, new, message", [
    (KOREAN_CABLE_EXAMPLE, ", Korea", ", Mexico",
     "connectors made by another producer in Korea (8536.69.40) is marked as originating in Mexico, which is not a "
     "Party to KORUS; the Parties are Korea and the United States (Article 6.5.1). List it without the mark, as a "
     "non-originating material."),
    (KOREAN_CABLE_EXAMPLE, ", Korea", ", originating in China",
     "connectors made by another producer in Korea (8536.69.40) is marked as originating in China, which is not a "
     "Party to KORUS; the Parties are Korea and the United States (Article 6.5.1)."),
    (GUATEMALA_EXAMPLE, "fabric, 0.19 kg", "fabric, 0.19 kg, Mexico",
     "cotton jersey knit fabric (6006.22.90) is marked as originating in Mexico, which is not a Party to CAFTA-DR; the "
     "Parties are the United States, Costa Rica, the Dominican Republic, El Salvador, Guatemala, Honduras and "
     "Nicaragua (Article 4.5.1). List it without the mark, as a non-originating material. Appendix 4.1-B counts "
     "materials produced in Canada or Mexico only for a good of chapter 62, and 6109.10.00 is of chapter 61."),
    (origin_pages.ITEM_EXAMPLE, "mast assembly, US", "mast assembly, Korea",
     "mast assembly (8431.20.00) is marked as originating in Korea, which is not a Party to USMCA; the Parties are "
     "Canada, Mexico and the United States (Article 4.11.2)."),
])
def test_a_material_marked_with_a_country_that_is_not_a_party_is_refused(store, example, old, new, message):
    args = dict(example, materials=example["materials"].replace(old, new))
    assert args != example
    for ticked in ("", "1"):
        problem = origin_pages.assess(dict(args, accumulate=ticked), store)["problem"]
        assert problem.startswith(message)


def test_the_page_lists_each_counted_material_with_the_article_quoted_on_its_row(browser):
    page = browser.text("/origin?" + urlencode(HONDURAN_DENIM_CUMULATED_EXAMPLE))
    assert "This is an invented example." in page
    assert "Accumulation (CAFTA-DR Article 4.5.1): cotton denim woven in Honduras (5209.42.00), $6.00, originating in " \
           "Honduras" in page
    assert ("<tr><td>cotton denim woven in Honduras (5209.42.00)</td><td>$6.00</td><td>Honduras</td><td>CAFTA-DR "
            "Article 4.5.1</td><td><q>%s</q></td></tr>" % ARTICLE_4_5_1) in page
    assert "The good meets the product-specific rule</strong> of 6203.42.40" in page
    page = browser.text("/origin?" + urlencode(HONDURAN_DENIM_EXAMPLE))
    assert "1 material is marked as originating in a Party to CAFTA-DR but counted as non-originating" in page
    page = browser.text("/origin?" + urlencode(MEXICAN_DENIM_EXAMPLE))
    assert "Accumulation (CAFTA-DR Appendix 4.1-B, paragraph 1): cotton denim woven in Mexico" in page
    assert "<q>%s</q> Only for a good of chapter 62" % APPENDIX_4_1_B_1 in page


# The origin workbook ----------------------------------------------------------------------------------------------

def workbook_for(store, example):
    import io
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    result = origin_pages.assess(example, store)
    return result, load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def evaluated(book, switch):
    from formula_evaluator import Evaluator
    calc = Evaluator(book)
    calc.set_name("Accumulation", switch)
    return calc


@pytest.mark.parametrize("unticked, ticked", [(HONDURAN_DENIM_EXAMPLE, HONDURAN_DENIM_CUMULATED_EXAMPLE),
                                              (KOREAN_CABLE_EXAMPLE, KOREAN_CABLE_CUMULATED_EXAMPLE)])
def test_the_workbook_reaches_the_pages_result_with_the_switch_at_0_and_at_1(store, unticked, ticked):
    """Whichever page the workbook was exported from, setting its Accumulation switch to 0 gives the page without the
    box ticked, and 1 the page with it: the verdict, VNM and both percentages."""
    pages = {0: origin_pages.assess(unticked, store), 1: origin_pages.assess(ticked, store)}
    for example in (unticked, ticked):
        result, book = workbook_for(store, example)
        sheet, ref = next(iter(book.defined_names["Accumulation"].destinations))
        assert book[sheet][ref.replace("$", "")].value == (1 if example is ticked else 0)
        for switch, page in pages.items():
            calc = evaluated(book, switch)
            assert calc.name("Verdict") == {"fails": "does not meet", "meets": "meets"}[page["shift"].verdict]
            assert calc.name("Non_originating_total") == pytest.approx(page["costs"].non_originating)
            scores = contents(page)
            assert round(100 * calc.name("RVC_build_down"), 2) == scores["build-down"]
            assert round(100 * calc.name("RVC_build_up"), 2) == scores["build-up"]


def test_the_party_column_is_held_to_the_agreements_parties_and_names_the_article(store):
    _, book = workbook_for(store, HONDURAN_DENIM_CUMULATED_EXAMPLE)
    check = book["Origin check"]
    assert [check["N%d" % r].value for r in range(4, 13)] == ["US", "CR", "DO", "SV", "GT", "HN", "NI", "CA", "MX"]
    assert check["O12"].value == "Mexico (Appendix 4.1-B, paragraph 1, a good of chapter 62 only)"
    rule, = check.data_validations.dataValidation
    assert (rule.type, rule.formula1, rule.showErrorMessage) == ("list", "$N$4:$N$12", True)
    denim = next(r for r in range(16, 20) if check["A%d" % r].value == "cotton denim woven in Honduras")
    assert check["D%d" % denim].value == "HN" and "D%d" % denim in str(rule.sqref)
    calc = evaluated(book, 1)
    assert (calc.value("Origin check", "E%d" % denim), calc.value("Origin check", "M%d" % denim)) == (1, "Article 4.5.1")
    # Mexican denim counts only for chapter 62: as a knitted shirt of 6109.10 the same row counts for nothing.
    calc.set("Origin check", "D%d" % denim, "MX")
    assert (calc.value("Origin check", "M%d" % denim), calc.name("Verdict")) == ("Appendix 4.1-B, paragraph 1", "meets")
    calc.set_name("Good_code", "6109100000")
    assert (calc.value("Origin check", "E%d" % denim), calc.value("Origin check", "M%d" % denim)) == (
        0, "not counted: not a Party for this good")
    calc.set("Origin check", "D%d" % denim, "CN")
    assert calc.value("Origin check", "E%d" % denim) == 0
    _, book = workbook_for(store, KOREAN_CABLE_EXAMPLE)
    assert [book["Origin check"]["N%d" % r].value for r in range(4, 7)] == ["KR", "US", None]
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    assert sources["Article 6.5.1 (Accumulation)"] == ARTICLE_6_5_1


def test_the_sources_sheet_quotes_appendix_4_1_b_for_a_good_of_chapter_62(store):
    _, book = workbook_for(store, MEXICAN_DENIM_EXAMPLE)
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    assert sources["Article 4.5.1 (Accumulation)"] == ARTICLE_4_5_1
    assert sources["Appendix 4.1-B, paragraph 1 (Cumulation in Chapter 62)"] == APPENDIX_4_1_B_1
    assert sources["  footnote 1, Mexico"].startswith("This Rule shall enter into force for materials described in "
                                                      "paragraph 1 produced in Mexico on the date on which:")
    # The page's "met, if the condition holds" is the way sheet's condition input, with the footnote in its note.
    way = book["Way 1"]
    row = next(r for r in range(4, 12) if way["A%d" % r].value == "Condition holds (1 or 0)")
    assert way["B%d" % row].value == 1 and "Appendix 4.1-B" in way["C%d" % row].value


# The PowerPoint brief ---------------------------------------------------------------------------------------------

def cumulation_slides(store, example):
    import io
    from pptx import Presentation
    from tariffatlas.customs import origin_deck
    deck = Presentation(io.BytesIO(origin_deck.origin_deck(store, origin_pages.assess(example, store))))
    out = []
    for slide in deck.slides:
        if slide.shapes.title is None or "cumulation" not in slide.shapes.title.text_frame.text:
            continue
        table, = [s.table for s in slide.shapes if s.has_table]
        texts = [s.text_frame.text for s in slide.shapes if s.has_text_frame and s != slide.shapes.title]
        out.append((slide.shapes.title.text_frame.text, [[c.text for c in row.cells] for row in table.rows], texts,
                    slide.notes_slide.notes_text_frame.text))
    return out


def test_the_brief_shows_which_materials_were_counted_by_cumulation(store):
    (title, table, texts, notes), = cumulation_slides(store, HONDURAN_DENIM_CUMULATED_EXAMPLE)
    assert title == "Counted by cumulation: 1 material, VNM 6.70 to 0.70"
    assert table == [["Material", "Value", "Originating in", "Counted by"],
                     ["cotton denim woven in Honduras (5209.42.00)", "6", "Honduras", "CAFTA-DR Article 4.5.1"]]
    assert texts[-1].splitlines() == ["Build-down: 52.14% without, 95.00% with (threshold 35%)",
                                      "Build-up: 10.71% without, 53.57% with (threshold 30%)",
                                      "With them counted, the good meets the rule of 6203.42.40."]
    assert "CAFTA-DR Article 4.5.1: “%s”" % ARTICLE_4_5_1 in notes
    (title, table, texts, notes), = cumulation_slides(store, KOREAN_CABLE_CUMULATED_EXAMPLE)
    assert title == "Counted by cumulation: 1 material, VNM 60 to 35"
    assert table[1] == ["connectors made by another producer in Korea (8536.69.40)", "25", "Korea", "KORUS Article 6.5.1"]
    assert texts[-1].splitlines()[0] == "Build-down: 40.00% without, 65.00% with (threshold 45%)"
    (title, table, texts, notes), = cumulation_slides(store, MEXICAN_DENIM_EXAMPLE)
    assert table[1][3] == "CAFTA-DR Appendix 4.1-B, paragraph 1"
    assert texts[-1].splitlines()[-1] == "With them counted, the good meets, if its conditions hold, the rule of 6203.42.40."
    assert "Appendix 4.1-B, footnote 1, for materials of Mexico: “This Rule shall enter into force" in notes
    assert cumulation_slides(store, HONDURAN_DENIM_EXAMPLE) == []

"""KORUS's textile rules of origin (Annex 4-A, Section XI) and textile de minimis (Article 4.2.7), read from the stored
text of USTR's PDFs and applied on the origin page, in the Excel workbook and in the PowerPoint brief.

Each rule expected below was read off the printed annex by hand; the three T-shirts are those of docs/HOW_IT_WORKS.md,
worked out there line by line with a calculator.
"""
import csv
import json
import re

import pytest

from tariffatlas.paths import DATA, FTA_ORIGIN_RULES
from tariffatlas.sources import fta_rules, usmca

TEXTS = DATA / "fta_origin" / "texts.jsonl"


@pytest.fixture(scope="module")
def texts():
    return {r["passage"]: r for r in map(json.loads, TEXTS.read_text(encoding="utf-8").splitlines())}


@pytest.fixture(scope="module")
def annex_4a(texts):
    return texts[fta_rules.TEXTILE_PASSAGE]


@pytest.fixture(scope="module")
def textile_rows():
    with open(FTA_ORIGIN_RULES, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["passage"] == fta_rules.TEXTILE_PASSAGE]


def rule(rows, first):
    found = [r for r in rows if r["first"] == first]
    assert found, first
    return found


def test_section_xi_is_stored_from_annex_4a_with_article_4_2_7(texts, annex_4a):
    assert annex_4a["agreement"] == "KORUS" and annex_4a["url"] == fta_rules.TEXTILE_ANNEX.url
    text = annex_4a["text"]
    assert text.startswith("Section XI – Textiles and Textile Articles (Chapter 50 through 63)")
    assert "Chapter 70" not in text and "4-13" not in text      # ends before chapter 70's rule; no page numbers
    article = texts["Article 4.2.7"]
    assert article["url"] == fta_rules.CHAPTER_URLS["KORUS Chapter 4"]
    assert "is not more than seven percent of the total weight of that component" in fta_rules.flat(article["text"])


def test_one_rule_per_code_line_of_section_xi(annex_4a, textile_rows):
    # Every line of Section XI that starts with a code or a range followed by "A change" heads one rule: 97.
    printed = [l for l in annex_4a["text"].splitlines()
               if re.match(r"^\d{4}(?:\.\d{2})?(?:-\d{4}(?:\.\d{2})?)? A change", l)]
    rules = {r["rule"] for r in textile_rows}
    assert len(printed) == len(rules) == 97
    assert min(map(int, rules)) == 666 and max(map(int, rules)) == 762       # after Annex 6-A's 665
    assert len(textile_rows) == 109 and sum(r["parsed"] == "0" for r in textile_rows) == 8


def test_four_annex_4a_rules_checked_by_hand(textile_rows):
    # 6109-6111  A change to heading 61.09 through 61.11 from any other chapter, except from heading 51.06 through
    # 51.13, 52.04 through 52.12, 53.07 through 53.08, or 53.10 through 53.11, 54.01 through 54.02, subheading 5403.33
    # through 5403.39, 5403.42 through heading 54.08, or heading 55.08 through 55.16, or 60.01 through 60.06, provided
    # that the good is both cut (or knit to shape) and sewn or otherwise assembled in the territory of one or both of
    # the Parties.  The yarns and fabrics are excepted, the fibers (52.01-52.03, 55.01-55.07) are not: yarn forward.
    (shirts,) = rule(textile_rows, "6109")
    assert (shirts["last"], shirts["chapter"], shirts["shift"], shirts["forward"]) == ("6111", "61", "chapter", "yarn")
    assert shirts["except_from"] == ("5106-5113 5204-5212 5307-5308 5310-5311 5401-5402 540333-540339 540342-540899 "
                                     "5508-5516 6001-6006")
    assert shirts["condition_text"] == ("provided that the good is both cut (or knit to shape) and sewn or otherwise "
                                        "assembled in the territory of one or both of the Parties")
    # 5201-5207  A change to heading 52.01 through 52.07 from any other chapter, except from ... 55.01 through 55.07.
    # Cotton fiber of 52.01 does not change chapter: the yarn must start from originating fiber, fiber forward.
    (cotton,) = rule(textile_rows, "5201")
    assert (cotton["shift"], cotton["forward"]) == ("chapter", "fiber")
    # 5208-5212  ... from any heading outside that group, except from heading ... 52.05 through 52.06 ...: yarn forward.
    (woven,) = rule(textile_rows, "5208")
    assert (woven["shift"], woven["forward"]) == ("group", "yarn")
    assert "5205-5206" in woven["except_from"].split()
    # 5007  A change to heading 50.07 from any other heading: silk yarn may come from anywhere, fabric forward.
    (silk,) = rule(textile_rows, "5007")
    assert (silk["level"], silk["shift"], silk["except_from"], silk["forward"]) == ("heading", "heading", "", "fabric")


def test_a_range_printed_at_two_levels_is_one_range():
    assert usmca.code_ranges("subheading 5403.33 through 5403.39, 5403.42 through heading 54.08, or heading 55.01 "
                             "through subheading 5503.20") == [("540333", "540339"), ("540342", "540899"),
                                                               ("550100", "550320")]


def test_the_chapter_rules_that_weigh_the_component_are_quoted_from_the_stored_text(annex_4a):
    words = fta_rules.flat(annex_4a["text"])
    for chapter, number in (("61", 2), ("62", 3), ("63", 1)):
        found, quote = fta_rules.component_rule(annex_4a["text"], chapter)
        assert found == number and quote in words
        assert quote.startswith("For purposes of determining whether a good covered by this Chapter is an originating")
    assert fta_rules.component_rule(annex_4a["text"], "52") == (0, "")


# -- The origin page: three cotton T-shirts of 6109.10.00 from a Korean mill (web/origin_pages.py) ----------------

def shirt(store, example, **changes):
    from tariffatlas.web import origin_pages
    return origin_pages.assess(dict(example, **changes), store)


def only_way(result):
    shift = result["shift"]
    assert shift.terms.annex == "Annex 4-A" and [r.rule.printed for r in shift.rules] == ["61.09-61.11"]
    (way,) = shift.rules[0].results
    return shift, way


def test_the_shirt_of_indian_raw_cotton_meets_the_yarn_forward_rule(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_EXAMPLE
    shift, way = only_way(shirt(store, KOREA_SHIRT_EXAMPLE))
    # Raw cotton of 5201.00.18: chapter 52 to chapter 61 is a change of chapter, and 52.01 is not among the codes the
    # rule excepts (52.04 to 52.12 are), so it makes the change; the cut-and-sewn condition is stated on the form.
    (cotton,) = way.checks
    assert cotton.passes is True and cotton.reason == "chapter 52 is another chapter than chapter 61"
    assert (way.forward, way.status, shift.verdict, way.shares) == ("yarn", "meets", "meets", [])
    assert way.stated and not way.caveats
    # Without the box the condition is left to the reader, and the verdict says so.
    unstated = shirt(store, KOREA_SHIRT_EXAMPLE, assembled="")
    assert only_way(unstated)[1].status == "unchecked"


def test_the_shirt_knit_from_chinese_yarn_fails(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_FAILS_EXAMPLE
    shift, way = only_way(shirt(store, KOREA_SHIRT_FAILS_EXAMPLE))
    # Cotton yarn of 5205.12.10 is excepted (52.04 to 52.12). By weight: 0.19 kg / 0.2 kg = 95.00%, over the 7% of
    # Article 4.2.7, whose limit is 0.07 x 0.2 = 0.014 kg.
    (yarn,) = way.checks
    assert yarn.passes is False and yarn.reason == "the rule excepts 52.04 to 52.12"
    (line,) = way.shares
    assert (line[1], round(line[2], 2), round(way.weight_limit, 3)) == (0.19, 95.0, 0.014)
    assert (way.status, shift.verdict) == ("fails", "fails")
    assert any("95.00% of the 0.2 kg" in l and "more than 7% (0.014 kg)" in l for l in way.lines)


def test_the_shirt_with_chinese_stripes_is_saved_by_7_percent_de_minimis(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_DE_MINIMIS_EXAMPLE
    shift, way = only_way(shirt(store, KOREA_SHIRT_DE_MINIMIS_EXAMPLE))
    # Nylon filament yarn 5402.45.90 (excepted, 54.01-54.02): 0.008 / 0.2 = 4.00%.
    # Viscose yarn 5510.11.00 (excepted, 55.08-55.16):        0.005 / 0.2 = 2.50%.
    # Together 0.013 kg, 6.50%, no more than 7% (0.014 kg): de minimis forgives both.
    assert [(m.code, kg, round(share, 2)) for m, kg, share in way.shares] == [("54024590", 0.008, 4.0),
                                                                             ("55101100", 0.005, 2.5)]
    assert round(sum(share for _, _, share in way.shares), 2) == 6.5
    assert [c.saved for c in way.checks] == [False, True, True]
    assert (way.status, shift.verdict) == ("meets", "meets")
    assert any("line by line" in l and "0.008 kg / 0.2 kg = 4.00%" in l and "together 0.013 kg, 6.50%" in l
               for l in way.lines)


def test_two_grams_more_viscose_or_any_spandex_is_not_forgiven(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_DE_MINIMIS_EXAMPLE as example
    # 0.007 kg of viscose: 0.008 + 0.007 = 0.015 kg, 4.00% + 3.50% = 7.50%, over 7%.
    heavier = shirt(store, example, materials=example["materials"].replace("0.005 kg", "0.007 kg"))
    _, way = only_way(heavier)
    assert round(sum(share for _, _, share in way.shares), 2) == 7.5 and way.status == "fails"
    # Elastomeric yarn of 5402.44 at 0.004 kg is 2.00%, within 7% by weight, but Article 4.2.7 lets no non-originating
    # elastomeric yarn into the component.
    spandex = shirt(store, example, materials=example["materials"].replace(
        "5510.11.00, 0.06, viscose yarn from China, 0.005 kg", "5402.44.00, 0.05, spandex yarn from China, 0.004 kg"))
    _, way = only_way(spandex)
    assert way.status == "fails" and any("it is elastomeric yarn" in l for l in way.lines)


def test_each_clause_the_page_quotes_is_in_the_stored_text(store, texts, browser):
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import KOREA_SHIRT_DE_MINIMIS_EXAMPLE
    terms = shirt(store, KOREA_SHIRT_DE_MINIMIS_EXAMPLE)["textile_terms"]
    article = fta_rules.flat(texts["Article 4.2.7"]["text"])
    annex = fta_rules.flat(texts[fta_rules.TEXTILE_PASSAGE]["text"])
    assert terms["seven"] and terms["seven"] in article
    assert terms["elastomeric"] and terms["elastomeric"] in article
    assert terms["chapter_rule"] == "Chapter Rule 2 of Chapter 61" and terms["component"] in annex
    page = browser.text("/origin?" + urlencode(KOREA_SHIRT_DE_MINIMIS_EXAMPLE))
    assert "Rule of origin of 6109.10.00 (KORUS Annex 4-A)" in page
    for quote in re.findall(r"<q>(.*?)</q>", page):
        quote = quote.replace("&#39;", "'").replace("&amp;", "&")
        assert quote in annex or quote in article, quote
    assert "<q>%s</q>" % terms["seven"] in page and "<q>%s</q>" % terms["component"] in page
    assert "4.00%" in page and "2.50%" in page and "6.50% (limit 7%, 0.014 kg)" in page


# -- The origin workbook: the De minimis sheet's shares and test are formulas (customs/origin_workbook.py) ---------

def workbook(store, example, **changes):
    import io
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, shirt(store, example, **changes))))


def test_the_workbook_formulas_give_the_page_s_shares_and_verdicts(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web import origin_pages
    for example in origin_pages.KOREA_SHIRT_EXAMPLES:
        book = workbook(store, example)
        assert book.sheetnames == ["Origin check", "Way 1", "De minimis", "Short supply", "Sources"]
        calc = Evaluator(book)
        shift, way = only_way(shirt(store, example))
        assert calc.name("Verdict") == {"meets": "meets", "fails": "does not meet"}[shift.verdict]
        assert calc.name("Weight_de_minimis_percent") == pytest.approx(0.07)
        assert calc.name("Elastomeric_limit_percent") == 0
        assert calc.name("DM_Way1_Share") == pytest.approx(sum(share for _, _, share in way.shares) / 100)
        assert calc.name("DM_Way1_Agrees") == 1
    # The third shirt, line by line on the sheet: raw cotton passes, so it weighs nothing that fails; 4.00% and 2.50%.
    book = workbook(store, origin_pages.KOREA_SHIRT_DE_MINIMIS_EXAMPLE)
    calc = Evaluator(book)
    sheet = book["De minimis"]
    rows = [r for r in range(1, sheet.max_row + 1) if str(sheet.cell(r, 1).value).startswith("='Origin check'!A")]
    assert [round(calc.value("De minimis", "F%d" % r), 4) for r in rows] == [0, 0.04, 0.025]
    assert [calc.value("De minimis", "C%d" % r) for r in rows] == [0, 1, 1]
    assert (calc.name("DM_Way1_Failing_weight"), calc.name("DM_Way1_Saves")) == (pytest.approx(0.013), 1)
    # A reviewer who types 0.007 kg for the viscose sees 7.50% and the verdict turn.
    calc.set("Origin check", "J18", 0.007)
    assert calc.name("DM_Way1_Share") == pytest.approx(0.075)
    assert (calc.name("DM_Way1_Saves"), calc.name("Verdict")) == (0, "does not meet")


def test_the_workbook_quotes_article_4_2_7_and_annex_4a(store, texts):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_DE_MINIMIS_EXAMPLE
    book = workbook(store, KOREA_SHIRT_DE_MINIMIS_EXAMPLE)
    quote = book["De minimis"]["A2"].value.strip("“”")
    assert quote in fta_rules.flat(texts["Article 4.2.7"]["text"])
    sources = " ".join(str(c.value) for row in book["Sources"].iter_rows() for c in row if c.value)
    for words in ("Rule 61.09-61.11 (KORUS Annex 4-A)", "Article 4.2.7 (De Minimis)", "Chapter Rule 2 of Chapter 61",
                  fta_rules.TEXTILE_ANNEX.url):
        assert words in sources


# -- The PowerPoint brief: the rule and the de minimis result (customs/origin_deck.py) -----------------------------

def brief(browser, example):
    import io
    from urllib.parse import urlencode
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    deck = Presentation(io.BytesIO(response.data))
    return [(slide.shapes.title.text if slide.shapes.title else "",
             " ".join(shape.text_frame.text if shape.has_text_frame else
                      " ".join(c.text for row in shape.table.rows for c in row.cells) if shape.has_table else ""
                      for shape in slide.shapes),
             slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else "")
            for slide in deck.slides]


def test_the_brief_gives_the_rule_and_the_de_minimis_result(browser, store, texts):
    from tariffatlas.web import origin_pages
    saved = brief(browser, origin_pages.KOREA_SHIRT_DE_MINIMIS_EXAMPLE)
    text = " ".join(body for _, body, _ in saved)
    assert "The good meets the product-specific rule of KORUS Annex 4-A." in text
    assert "Rules from KORUS Annex 4-A (Specific Rules of Origin for Textile or Apparel Goods), USTR" in text
    assert "Way 1 (met, yarn forward)" in text
    (weight,) = [s for s in saved if "De minimis by weight, Article 4.2.7" in s[1]]
    _, body, notes = weight
    assert "De minimis by weight, Article 4.2.7: saves the good" in body
    for cells in ("nylon filament yarn from China (5402.45.90) 0.008 4.00%",
                  "viscose yarn from China (5510.11.00) 0.005 2.50%", "Together 0.013 6.50%"):
        assert cells in body
    assert "6.50% of the 0.2 kg component against a limit of 7% (0.014 kg): within the limit" in body
    terms = shirt(store, origin_pages.KOREA_SHIRT_DE_MINIMIS_EXAMPLE)["textile_terms"]
    assert "Article 4.2.7: “%s”" % terms["seven"] in notes and terms["component"] in notes
    failed = " ".join(body for _, body, _ in brief(browser, origin_pages.KOREA_SHIRT_FAILS_EXAMPLE))
    assert "De minimis by weight, Article 4.2.7: does not save the good" in failed
    assert "cotton yarn from China (5205.12.10) 0.19 95.00%" in failed
    assert "The good does not meet the product-specific rule of KORUS Annex 4-A." in failed

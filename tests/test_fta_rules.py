"""The product-specific rules of origin of KORUS (Annex 6-A) and CAFTA-DR (Annex 4.1), read from the stored text of
USTR's PDFs, and applied on the origin page, in the Excel workbook and in the PowerPoint brief.

Each rule expected below was read off the printed annex by hand; the two worked examples are those of
docs/HOW_IT_WORKS.md, worked out there with a calculator.
"""
import csv
import io
import json
import re
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator
from tariffatlas.customs import origin_deck, origin_workbook
from tariffatlas.paths import DATA, FTA_ORIGIN_RULES, ROOT
from tariffatlas.sources import fta_rules
from tariffatlas.web import origin_pages

TEXTS = DATA / "fta_origin" / "texts.jsonl"
PART_II = {"KORUS": "Annex 6-A, Part II", "CAFTA-DR": "Annex 4.1, Part II"}
CODE = r"(?:\d{2}\.\d{2}|\d{4}\.\d{2})"


@pytest.fixture(scope="module")
def texts():
    return {r["passage"]: r for r in map(json.loads, TEXTS.read_text(encoding="utf-8").splitlines())}


@pytest.fixture(scope="module")
def seed():
    with open(FTA_ORIGIN_RULES, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rule(seed, agreement, first, scope=""):
    rows = [r for r in seed if r["agreement"] == agreement and r["first"] == first and r["scope"] == scope]
    assert rows, (agreement, first)
    return rows


def test_the_seed_is_what_the_parser_reads_from_the_stored_annexes(texts, seed):
    for agreement, passage in PART_II.items():
        rows = fta_rules.seed_rows(agreement, fta_rules.parse(texts[passage]["text"]))
        stored = [r for r in seed if r["agreement"] == agreement and r["passage"] == passage]
        assert [{k: str(v) for k, v in r.items()} for r in rows] == stored
    # KORUS Annex 4-A's Section XI, numbered after Annex 6-A's 665 rules.
    rows = fta_rules.seed_rows("KORUS", fta_rules.parse_textile(texts[fta_rules.TEXTILE_PASSAGE]["text"]),
                               fta_rules.TEXTILE_PASSAGE, 666)
    stored = [r for r in seed if r["passage"] == fta_rules.TEXTILE_PASSAGE]
    assert [{k: str(v) for k, v in r.items()} for r in rows] == stored


def test_one_rule_per_code_or_range_printed_in_each_annex(texts, seed):
    # Every line of Part II that is only a code or a range ("7607.11", "51.11 – 51.13") heads one rule; CAFTA-DR
    # prints 22.07 once with two rules under it, "Within quota:" and "Outside quota:".
    for agreement, extra, count in (("KORUS", 0, 665), ("CAFTA-DR", 1, 1017)):
        lines = texts[PART_II[agreement]]["text"].splitlines()
        printed = [l for l in lines if re.fullmatch(r"%s(?:\s*[-–]\s*%s)?" % (CODE, CODE), l.strip())]
        rules = {r["rule"] for r in seed if r["agreement"] == agreement and r["passage"] == PART_II[agreement]}
        assert len(rules) == len(printed) + extra == count
    assert [r["scope"] for r in seed if r["agreement"] == "CAFTA-DR" and r["first"] == "2207"] == [
        "Within quota", "Outside quota"]


def test_every_rule_and_way_is_quoted_from_the_stored_text(texts, seed):
    for row in seed:
        words = fta_rules.flat(texts[row["passage"]]["text"])
        assert row["rule_text"] in words and row["way_text"] in words


def test_three_korus_rules_checked_by_hand(seed):
    # 0901.22  A change to subheading 0901.22 from any other subheading, except from subheading 0901.21.
    (coffee,) = rule(seed, "KORUS", "090122")
    assert (coffee["level"], coffee["shift"], coffee["except_from"], coffee["parsed"]) == (
        "subheading", "subheading", "090121", "1")
    # 04.01-04.10  A change to heading 04.01 through 04.10 from any other chapter, except from subheadings 1901.90
    # and 2106.90.
    (dairy,) = rule(seed, "KORUS", "0401")
    assert (dairy["last"], dairy["shift"], dairy["except_from"]) == ("0410", "chapter", "190190 210690")
    # 8402.90  A change from any other heading, or no change with 35% by build-up or 45% by build-down.
    shift, value = rule(seed, "KORUS", "840290")
    assert (shift["shift"], shift["rvc_role"]) == ("heading", "alternative")
    assert (value["shift"], value["rvc_build_up"], value["rvc_build_down"], value["parsed"]) == ("", "35", "45", "1")


def test_three_cafta_dr_rules_checked_by_hand(seed):
    # 02.07  A change to heading 02.07 from any other chapter, except from heading 01.05.
    (poultry,) = rule(seed, "CAFTA-DR", "0207")
    assert (poultry["shift"], poultry["except_from"]) == ("chapter", "0105")
    # 52.08-52.12  ... from any heading outside that group, except from heading 51.06 through 51.10, 52.05 through
    # 52.06, 54.01 through 54.04, or 55.09 through 55.10.
    (woven,) = rule(seed, "CAFTA-DR", "5208")
    assert (woven["last"], woven["shift"], woven["except_from"]) == (
        "5212", "group", "5106-5110 5205-5206 5401-5404 5509-5510")
    # 61.09-61.11  The yarn-forward rule: from any other chapter, except from the yarns and fabrics listed, provided
    # the good is cut or knit to shape and sewn in the territory of the Parties.
    (knits,) = rule(seed, "CAFTA-DR", "6109")
    assert (knits["shift"], knits["except_from"]) == ("chapter", "5111-5113 5204-5212 5310-5311 54 5508-5516 6001-6006")
    assert knits["condition_text"].startswith("provided that the good is cut or knit to shape")


def test_a_way_for_some_subheadings_of_a_rule_only(store, seed):
    # KORUS 8413.91-8413.92: "For subheading 8413.92, no change in tariff classification is required, provided ...".
    _, value = rule(seed, "KORUS", "841391")
    assert (value["applies_to"], value["rvc_build_up"], value["rvc_build_down"]) == ("subheading 8413.92", "35", "45")
    parts = store.book.origin_rules("841391", "KORUS")[0]
    (way,) = [a for a in parts.alternatives if a.applies_to]
    assert way.thresholds == {"build-up": 35, "build-down": 45}


def test_the_annex_6b_and_annex_4_6_exclusions_quote_the_stored_text(store, texts):
    excluded = {"KORUS": "Annex 6-B", "CAFTA-DR": "Annex 4.6"}
    for agreement, passage in excluded.items():
        words = fta_rules.flat(texts[passage]["text"])
        quotes = store.book.connection.execute(
            "SELECT DISTINCT quote FROM de_minimis_exception WHERE agreement = ?", (agreement,)).fetchall()
        assert len(quotes) == {"KORUS": 11, "CAFTA-DR": 9}[agreement]       # (a) to (k); (a) to (i)
        for (quote,) in quotes:
            assert quote in words
    # Milk of 0401.20 in cheese of 0406.90: KORUS Annex 6-B (b) and CAFTA-DR Annex 4.6 (a) keep de minimis out.
    assert [letter for letter, _ in store.book.de_minimis_exceptions("040120", "040690", "KORUS")] == ["(b)"]
    assert [letter for letter, _ in store.book.de_minimis_exceptions("040120", "040690", "CAFTA-DR")] == ["(a)"]


def assess(store, example, **changes):
    return origin_pages.assess(dict(example, **changes), store)


def test_the_korean_good_fails_the_shift_and_de_minimis_saves_it(store):
    # Electric oven of 8516.60.40, adjusted value $10,000; the heating elements of 8516.80 stay in heading 85.16 and
    # do not make the change of heading, but $450 is 4.5% of the adjusted value, within Article 6.6.1's 10%.
    result = assess(store, origin_pages.KOREA_EXAMPLE)
    shift = result["shift"]
    assert shift.verdict == "meets"
    first, second = shift.rules[0].results
    assert (first.status, first.failing_value, first.de_minimis_limit) == ("meets", 450, 1000)
    assert any("Article 6.6.1" in line for line in first.lines)
    tests = {t.score.method: round(t.score.content, 2) for t in second.tests}
    assert tests == {"build-up": 25.0, "build-down": 65.5}
    # Dearer heating elements, $1,200, are 12% of the adjusted value: de minimis no longer forgives them. The second
    # way allows a material from 8516.90 (parts) only, not from 8516.80, so it fails too, and so does the good.
    dearer = assess(store, origin_pages.KOREA_EXAMPLE, materials=origin_pages.KOREA_EXAMPLE["materials"].replace(
        "450, heating", "1200, heating"))
    assert [r.status for r in dearer["shift"].rules[0].results] == ["fails", "fails"]
    assert dearer["shift"].verdict == "fails"


def test_cheese_from_non_originating_milk_is_not_saved_by_de_minimis_under_korus(store):
    # Annex 6-B (b): Article 6.6 does not apply to a non-originating material of chapter 4 used in a good of chapter 4.
    result = assess(store, {"agreement": "KORUS", "hts": "0406.90.12", "value": "1000", "originating": "900",
                            "materials": "0401.20.20, 50, milk"})
    first = result["shift"].rules[0].results[0]
    assert first.status == "fails" and any("Annex 6-B" in line for line in first.lines)


def test_the_guatemalan_t_shirt_fails_the_yarn_forward_shift(store):
    # Cotton T-shirt of 6109.10.00 knit from jersey fabric of 6006.22, which the rule excepts; the fabric weighs
    # 0.19 kg of the 0.2 kg shirt, far above the 10% of Article 3.25.7.
    result = assess(store, origin_pages.GUATEMALA_EXAMPLE)
    shift = result["shift"]
    assert shift.verdict == "fails"
    (only,) = shift.rules[0].results
    assert only.status == "fails"
    assert any("Article 3.25.7" in line for line in only.lines)


def test_the_page_shows_both_examples(browser):
    korea = browser.text("/origin?" + urlencode(origin_pages.KOREA_EXAMPLE))
    assert "Rule of origin of 8516.60.40 (KORUS Annex 6-A)" in korea
    assert "Article 6.6.1" in korea and "originates under KORUS" in korea
    guatemala = browser.text("/origin?" + urlencode(origin_pages.GUATEMALA_EXAMPLE))
    assert "Rule of origin of 6109.10.00 (CAFTA-DR Annex 4.1)" in guatemala and "Article 3.25.7" in guatemala
    assert "<q>A change to heading 61.09 through 61.11 from any other chapter" in guatemala


def workbook(store, example):
    result = assess(store, example)
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


def test_the_workbook_formulas_reach_the_same_verdicts(store):
    calc = Evaluator(workbook(store, origin_pages.KOREA_EXAMPLE))
    assert calc.name("Verdict") == "meets"
    assert (calc.name("De_minimis_limit"), calc.name("Way1_Failing_value"), calc.name("Way1_De_minimis_saves")) == (
        1000, 450, 1)
    assert (calc.name("Way2_Build_down_met"), calc.name("Way2_Build_up_met")) == (1, 0)
    calc = Evaluator(workbook(store, origin_pages.GUATEMALA_EXAMPLE))
    assert calc.name("Verdict") == "does not meet"
    assert calc.name("Way1_Failing_weight") == pytest.approx(0.19)


def test_the_workbook_cites_the_rule_and_the_de_minimis_articles(store):
    for example, words in ((origin_pages.KOREA_EXAMPLE, ("Annex 6-A", "Article 6.6")),
                           (origin_pages.GUATEMALA_EXAMPLE, ("Annex 4.1", "Article 4.6", "Article 3.25"))):
        sources = workbook(store, example)["Sources"]
        text = " ".join(str(c.value) for row in sources.iter_rows() for c in row if c.value)
        for word in words:
            assert word in text


def brief(browser, example):
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200 and response.mimetype == origin_deck.MIMETYPE
    deck = Presentation(io.BytesIO(response.data))
    return " ".join(shape.text_frame.text if shape.has_text_frame else
                    " ".join(c.text for row in shape.table.rows for c in row.cells) if shape.has_table else ""
                    for slide in deck.slides for shape in slide.shapes)


def test_the_brief_quotes_the_rule_and_gives_the_verdict(browser):
    korea = brief(browser, origin_pages.KOREA_EXAMPLE)
    assert "KORUS Annex 6-A" in korea and "saved by de minimis" in korea and "meets" in korea
    guatemala = brief(browser, origin_pages.GUATEMALA_EXAMPLE)
    assert "CAFTA-DR Annex 4.1" in guatemala and "does not meet" in guatemala


def test_the_seed_is_declared_to_dbt():
    seeds = (ROOT / "warehouse" / "seeds" / "seeds.yml").read_text(encoding="utf-8")
    assert "fta_origin_rules" in seeds
    assert (ROOT / "warehouse" / "tests" / "fta_origin_rules_quote_the_annex.sql").exists()

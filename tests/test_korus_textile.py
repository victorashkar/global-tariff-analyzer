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

"""KORUS short supply (Section XI's Rules 1 to 3 of Annex 4-A, Annex 4-B and its Appendix 4-B-1) and sets (Article
4.2.8), read from USTR's PDFs and ITA's page, stored, and applied on the origin page, in the workbook and in the brief.

What the stored text says, read off the PDFs by hand: Appendix 4-B-1 prints "List of Korea: No items." and "List of the
United States: No items."; Annex 4-B paragraph 13 ends the annex on January 1 of the sixth calendar year the Agreement is
in force, and ITA's Office of Textiles and Apparel says that was January 1, 2017. So no fiber, yarn or fabric counts as
originating by short supply today, and none ever did off the printed lists. The four cases are those of
docs/HOW_IT_WORKS.md, worked there by hand.
"""
import csv
import json

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import fta_rules

TEXTS = DATA / "fta_origin" / "texts.jsonl"
SEEDS = DATA.parent / "warehouse" / "seeds"


@pytest.fixture(scope="module")
def texts():
    return {r["passage"]: r for r in map(json.loads, TEXTS.read_text(encoding="utf-8").splitlines())}


def seed(name):
    with open(SEEDS / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_annex_4b_appendix_4b1_and_article_4_2_8_are_stored_from_ustr(texts):
    appendix = texts["Appendix 4-B-1"]
    assert appendix["url"] == fta_rules.CHAPTER_URLS["KORUS Appendix 4-B-1"]
    assert appendix["text"].startswith("Appendix 4-B-1\nFIBERS, YARNS, AND FABRICS NOT AVAILABLE IN COMMERCIAL QUANTITIES")
    assert "For greater certainty" not in appendix["text"]          # the footnote is left out
    annex = texts["Annex 4-B"]
    assert annex["url"] == fta_rules.CHAPTER_URLS["KORUS Annex 4-B"]
    assert annex["text"].rstrip().endswith("January 1 of the sixth calendar year in which this Agreement is in force.")
    sets = texts["Article 4.2.8"]
    assert sets["url"] == fta_rules.CHAPTER_URLS["KORUS Chapter 4"]
    assert sets["text"].startswith("Treatment of Sets\n\n8. Notwithstanding") and "ARTICLE 4.3" not in sets["text"]
    ita = texts["ITA, Korea Commercial Availability"]
    assert ita["url"] == "https://www.trade.gov/fta-commercial-availability-korea"
    assert ita["text"].startswith("Annex 4-B, the commercial availability provision of the U.S.-Korea FTA, ceased to "
                                  "apply beginning on January 1, 2017.")


def test_the_appendix_entries_are_counted_against_the_stored_pdf_text(texts):
    # Each Party's list, as printed: the lines between its heading and the next heading or the Note.
    lines = [l.strip() for l in texts["Appendix 4-B-1"]["text"].splitlines()]
    korea = lines[lines.index("List of Korea:") + 1:lines.index("List of the United States:")]
    us = lines[lines.index("List of the United States:") + 1:next(i for i, l in enumerate(lines) if l.startswith("Note:"))]
    assert [l for l in korea if l] == ["No items."] and [l for l in us if l] == ["No items."]
    assert fta_rules.short_supply_lists(texts["Appendix 4-B-1"]["text"]) == {"Korea": [], "United States": []}
    rows = seed("korus_short_supply.csv")
    entries = {party: sum(1 for r in rows if r["party"] == party and int(r["entry"]) > 0) for party in ("Korea", "United States")}
    assert entries == {"Korea": 0, "United States": 0}
    assert [(r["party"], r["entry"], r["quote"]) for r in rows] == [
        ("Korea", "0", "List of Korea: No items."), ("United States", "0", "List of the United States: No items.")]


def test_a_list_with_lines_the_program_cannot_read_is_refused_not_guessed():
    text = "List of Korea:\nNo items.\nList of the United States:\nCuprammonium rayon yarn of 5403.31\nNote: x\n"
    with pytest.raises(ValueError, match="read the entries by hand"):
        fta_rules.short_supply_lists(text)


def test_every_quote_of_the_seeds_is_in_its_stored_passage(texts):
    provisions = seed("korus_textile_provisions.csv")
    assert [r["key"] for r in provisions] == [p[0] for p in fta_rules.TEXTILE_PROVISIONS]
    for row in provisions:
        assert row["quote"] in fta_rules.flat(texts[row["passage"]]["text"]), row["key"]
    for row in seed("korus_short_supply.csv"):
        assert row["quote"] in fta_rules.flat(texts[row["passage"]]["text"])
    by_key = {r["key"]: r for r in provisions}
    assert by_key["article_4_2_8"]["value"] == "10" and "ten percent of the customs value" in by_key["article_4_2_8"]["quote"]
    assert by_key["ita_ceased"]["value"] == "20170101"
    assert by_key["annex_4b_5"]["value"] == "100000000"

"""KORUS short supply (Section XI's Rules 1 to 3 of Annex 4-A, Annex 4-B and its Appendix 4-B-1) and sets (Article
4.2.8), read from USTR's PDFs and ITA's page, stored, and applied on the origin page, in the workbook and in the brief.

What the stored text says, read off the PDFs by hand: Appendix 4-B-1 prints "List of Korea: No items." and "List of the
United States: No items."; Annex 4-B paragraph 13 ends the annex on January 1 of the sixth calendar year the Agreement is
in force, and ITA's Office of Textiles and Apparel says that was January 1, 2017. So no fiber, yarn or fabric counts as
originating by short supply today, and none ever did off the printed lists. The four cases are those of
docs/HOW_IT_WORKS.md, worked there by hand.
"""
import csv
import re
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


# -- The origin page (web/origin_pages.py, customs/korus_textiles.py) ---------------------------------------------

def page(store, example, **changes):
    from tariffatlas.web import origin_pages
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result


def test_the_t_shirt_ticked_as_short_supply_still_fails(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE
    shift = page(store, KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE)["shift"]
    # Cotton yarn of 5205.12.10 in a T-shirt of 61.09: Rule 2 (chapter 61), a yarn (52.04-52.07 are yarns), so Rule
    # 2(b) is the Rule that would treat it as originating. The tick is given, but the list of the United States prints
    # "No items." and the shirt entered on 2026-12-01, after Annex 4-B ceased to apply on 2017-01-01.
    (found,) = shift.short_supply
    assert (found.rule, found.stage, found.ticked, found.entry, found.counts) == ("rule_2", "yarn", True, None, False)
    assert len(found.reasons) == 2
    assert "List of the United States: No items." in found.reasons[0]
    assert found.reasons[1] == "it entered on 2026-12-01, and Annex 4-B ceased to apply on 2017-01-01"
    assert [p for p, _ in found.quotes] == ["Section XI, Rule 2", "Appendix 4-B-1, Note", "Annex 4-B, paragraph 13",
                                            "ITA, Office of Textiles and Apparel"]
    # So the yarn is checked as usual: excepted by the rule of 61.09, 0.19 kg of 0.2 kg = 95.00%, over 7%.
    (way,) = shift.rules[0].results
    assert way.checks[0].passes is False and way.status == "fails" and shift.verdict == "fails"
    assert any(l.startswith("Short supply does not save cotton yarn from China (5205.12.10)") for l in way.lines)


def test_the_same_shirt_without_the_tick_fails_and_says_the_claim_was_not_confirmed(store):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_UNTICKED_EXAMPLE
    shift = page(store, KOREA_SHIRT_UNTICKED_EXAMPLE)["shift"]
    (found,) = shift.short_supply
    assert not found.ticked and not found.counts
    assert found.reasons[0].startswith("the box confirming that it matches an entry of Appendix 4-B-1")
    assert shift.verdict == "fails"


@pytest.fixture
def made_up_list(store, monkeypatch):
    """A list of the United States with one entry, as a replacement list under the Appendix's Note would print it. No
    such entry exists: it is here only to show that a matched entry saves a material, so the rule is applied."""
    rows = store.book.korus_short_supply + [{"party": "United States", "list_heading": "List of the United States:",
                                             "entry": "1", "description": "a test entry, not a real one",
                                             "hs_codes": "520512", "quote": "a test entry", "passage": "none"}]
    monkeypatch.setattr(store.book, "korus_short_supply", rows)


def test_a_matched_entry_before_2017_would_save_the_yarn(store, made_up_list):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE as example
    shift = page(store, example, entry_date="2016-06-01")["shift"]
    (found,) = shift.short_supply
    assert found.counts and found.entry["entry"] == "1" and found.reasons == []
    (way,) = shift.rules[0].results
    assert way.checks[0].passes is True and way.shares == []        # nothing left to weigh
    # Met, if what no figure here can show holds: the yearly cap of Annex 4-B and Rule 2(b)'s fabric formed in the Parties.
    assert way.status == "unchecked" and shift.verdict == "unchecked"
    assert any("100 million square meter equivalents" in c for c in way.caveats)
    assert any(c.startswith("Rule 2(b): the fabric must be formed") for c in way.caveats)
    # The same entry after Annex 4-B's end, or without the tick, saves nothing.
    assert page(store, example, entry_date="2017-01-01")["shift"].verdict == "fails"
    assert page(store, example, entry_date="2016-06-01", short_supply="")["shift"].verdict == "fails"


def test_rules_1_to_3_name_their_chapters_and_stages(store, made_up_list):
    from tariffatlas.customs import korus_textiles, tariff_shift
    early = __import__("datetime").date(2016, 6, 1)
    yarn = tariff_shift.Material("5205121000", 1.0, "cotton yarn", short_supply=True)
    fiber = tariff_shift.Material("5201001800", 1.0, "raw cotton", short_supply=True)
    # Rule 1: a woven cotton fabric of 52.08 formed from a listed yarn.
    assert korus_textiles.short_supply(store.book, "52081100", yarn, True, early).counts
    # Rule 2 names fabrics and yarns, not fibers; a fiber under it is refused.
    refused = korus_textiles.short_supply(store.book, "61091000", fiber, True, early)
    # (and the made-up entry is for 5205.12, so no entry has its code either)
    assert not refused.counts and refused.reasons[0] == ("Rule 2 names fabrics and yarns on the list, and raw cotton "
                                                         "(5201.00.18.00) is a fiber")
    # Chapter 63 (made-up articles, bed linen) is in neither Rule.
    linen = korus_textiles.short_supply(store.book, "63022100", yarn, True, early)
    assert linen.rule == "" and "not chapter 63" in linen.reasons[0]
    # Under CAFTA-DR the KORUS list does not apply.
    assert not korus_textiles.short_supply(store.book, "61091000", yarn, True, early, "CAFTA-DR").counts


def test_the_set_at_9_percent_originates_and_at_11_percent_does_not(store):
    from tariffatlas.web.origin_pages import KOREA_SET_EXAMPLE, KOREA_SET_OVER_EXAMPLE
    # $1.80 / $20 = 9.00%, no more than 10%; $2.20 / $20 = 11.00%, more than 10%.
    kit = page(store, KOREA_SET_EXAMPLE)["set"]
    assert (kit.non_originating, round(kit.share, 2), kit.limit, kit.all_originating, kit.originates) == (
        1.8, 9.0, 10.0, False, True)
    over = page(store, KOREA_SET_OVER_EXAMPLE)["set"]
    assert (over.non_originating, round(over.share, 2), over.originates) == (2.2, 11.0, False)
    assert over.lines[-1] == ("The non-originating goods are worth $2.20, 11.00% of the customs value of the set, $20: "
                              "more than 10%, so the set does not originate.")


def test_the_set_test_at_its_edges(store):
    from tariffatlas.customs import korus_textiles
    goods = korus_textiles.read_set("6117.10.60, 18, scarf, originating\n6116.92.64, 2, gloves, non-originating")
    # $2 of $20 is exactly 10%: "does not exceed" lets it originate.
    assert korus_textiles.assess_set(store.book, goods).originates
    # A customs value given lower than the goods' sum is the base: $2 of $19 = 10.53%.
    lower = korus_textiles.assess_set(store.book, goods, 19.0)
    assert round(lower.share, 2) == 10.53 and not lower.originates
    every = korus_textiles.read_set("6117.10.60, 18, scarf, originating\n6116.92.64, 9, gloves, originating")
    assert korus_textiles.assess_set(store.book, every).originates
    with pytest.raises(korus_textiles.SetError, match="originating or non-originating last"):
        korus_textiles.read_set("6117.10.60, 18, scarf")


def test_sets_under_another_agreement_are_not_tested(store):
    from tariffatlas.web.origin_pages import KOREA_SET_EXAMPLE
    result = page(store, KOREA_SET_EXAMPLE, agreement="USMCA")
    assert result["set"] is None and result["set_note"].startswith("Only KORUS's and CAFTA-DR's articles on sets")


def test_each_quote_on_the_four_pages_is_in_the_stored_text(browser, texts):
    from urllib.parse import urlencode
    from tariffatlas.web import origin_pages
    stored = [fta_rules.flat(r["text"]) for r in texts.values()]
    expected = {0: ("Counted as originating", "List of the United States: No items."),
                1: ("Counted as originating", "is not ticked"),
                2: ("The set originates", "9.00%"), 3: ("The set does not originate", "11.00%")}
    examples = (origin_pages.KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, origin_pages.KOREA_SHIRT_UNTICKED_EXAMPLE) + \
        origin_pages.KOREA_SET_EXAMPLES
    for number, example in enumerate(examples):
        html = browser.text("/origin?" + urlencode(example))
        for words in expected[number]:
            assert words in html, (number, words)
        quotes = re.findall(r"<q>(.*?)</q>", html, re.S)
        assert quotes
        for quote in quotes:
            quote = quote.replace("&#39;", "'").replace("&amp;", "&").replace("&#34;", '"')
            assert any(quote in text for text in stored), quote


# -- The origin workbook: the Short supply and Sets sheets are live formulas (customs/origin_workbook.py) -----------

def workbook(store, example, **changes):
    import io
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, page(store, example, **changes))))


def test_the_workbook_refuses_the_short_supply_yarn_with_or_without_the_tick(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, KOREA_SHIRT_UNTICKED_EXAMPLE
    for example, tick in ((KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, 1), (KOREA_SHIRT_UNTICKED_EXAMPLE, 0)):
        book = workbook(store, example)
        assert book.sheetnames == ["Origin check", "Way 1", "De minimis", "Short supply", "Sources"]
        calc = Evaluator(book)
        assert (calc.name("SS_Ticked"), calc.name("SS_US_entries"), calc.name("SS_Rule_chapter")) == (tick, 0, 2)
        assert (calc.name("SS_Entry_date"), calc.name("SS_Annex_end")) == (20261201, 20170101)
        # The yarn's row: marked, a yarn (Rule 2 names yarns), no entry, entered after the end: it does not count.
        assert [calc.value("Short supply", "%s14" % c) for c in "CDEFGHI"] == [1, "yarn", 1, 0, tick, 0, 0]
        assert calc.name("SS_Counted") == 0
        assert calc.name("DM_Way1_Share") == pytest.approx(0.95)
        assert calc.name("Verdict") == "does not meet"


def test_a_reviewer_who_records_an_entry_before_2017_sees_the_yarn_count(store):
    # Not a real entry: the cells a reviewer would change if a list ever printed one, to show the formulas are live.
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE
    calc = Evaluator(workbook(store, KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE))
    calc.set("Short supply", "B10", 1)          # SS_US_entries
    calc.set("Short supply", "F14", 1)          # the yarn matches it
    calc.set("Short supply", "B8", 20160601)    # SS_Entry_date
    assert calc.name("SS_Counted") == 1
    assert calc.value("Origin check", "E16") == 1           # counted as originating, so it fails nothing
    assert calc.name("DM_Way1_Share") == 0
    assert calc.name("Verdict") == "meets"


def test_the_workbook_sets_sheet_gives_the_page_s_verdicts(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_SET_EXAMPLE, KOREA_SET_OVER_EXAMPLE
    for example, share, verdict in ((KOREA_SET_EXAMPLE, 0.09, "originates"),
                                    (KOREA_SET_OVER_EXAMPLE, 0.11, "does not originate")):
        book = workbook(store, example)
        assert book.sheetnames == ["Sets", "Sources"]
        calc = Evaluator(book)
        assert calc.name("Set_customs_value") == 20 and calc.name("Set_limit_percent") == pytest.approx(0.10)
        assert calc.name("Set_share") == pytest.approx(share)
        assert (calc.name("Set_all_originating"), calc.name("Set_verdict")) == (0, verdict)
    # A reviewer who marks the gloves originating sees the set originate whatever their value.
    calc = Evaluator(workbook(store, KOREA_SET_OVER_EXAMPLE))
    calc.set("Sets", "F6", 1)                   # the typed origin of the gloves
    assert (calc.name("Set_all_originating"), calc.name("Set_verdict")) == (1, "originates")


def test_the_workbook_quotes_are_in_the_stored_text(store, texts):
    from tariffatlas.web.origin_pages import KOREA_SET_EXAMPLE, KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE
    stored = [fta_rules.flat(r["text"]) for r in texts.values()]
    sheet = workbook(store, KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE)["Short supply"]
    for row in (2, 3, 4, 5):
        quote = sheet.cell(row, 1).value.strip("“”")
        assert any(quote in text for text in stored), quote
    sets = workbook(store, KOREA_SET_EXAMPLE)
    assert sets["Sets"]["A2"].value.strip("“”") in fta_rules.flat(texts["Article 4.2.8"]["text"])
    assert fta_rules.CHAPTER_URLS["KORUS Chapter 4"] in " ".join(str(c.value) for r in sets["Sources"].iter_rows()
                                                                 for c in r if c.value)


# -- The PowerPoint brief: a slide each for short supply and sets (customs/origin_deck.py) -------------------------

def slides(browser, example):
    import io
    from urllib.parse import urlencode
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    deck = Presentation(io.BytesIO(response.data))
    out = []
    for slide in deck.slides:
        tables = [[[c.text for c in row.cells] for row in s.table.rows] for s in slide.shapes if s.has_table]
        text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
        out.append((slide.shapes.title.text if slide.shapes.title else "", tables, text,
                    slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""))
    return out


def test_the_brief_has_a_short_supply_slide_with_its_table_and_notes(browser, texts):
    from tariffatlas.web.origin_pages import KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, KOREA_SHIRT_UNTICKED_EXAMPLE
    for example, tick in ((KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, "yes"), (KOREA_SHIRT_UNTICKED_EXAMPLE, "no")):
        (found,) = [s for s in slides(browser, example) if s[0].startswith("Short supply")]
        title, (table,), text, notes = found
        assert title == "Short supply, KORUS Annex 4-A Section XI: no marked material counted as originating"
        assert table[1] == ["cotton yarn from China (5205.12.10)", "Rule 2 (or Rule 3 for a visible lining)", "yarn",
                            tick, "none", "no"]
        assert "Appendix 4-B-1 as stored: “List of the United States: No items.”" in text
        assert "The good does not meet the rule of 6109.10.00." in text
        assert "ITA, Office of Textiles and Apparel: “Annex 4-B, the commercial availability provision" in notes
        for line in notes.splitlines():
            if ": “" in line:
                quote = line.split(": “", 1)[1].rstrip("”")
                assert any(quote in fta_rules.flat(r["text"]) for r in texts.values()), quote


def test_the_brief_has_a_sets_slide_with_the_same_verdicts(browser, texts):
    from tariffatlas.web.origin_pages import KOREA_SET_EXAMPLE, KOREA_SET_OVER_EXAMPLE
    for example, value, share, verdict in ((KOREA_SET_EXAMPLE, "1.80", "9.00%", "originates"),
                                           (KOREA_SET_OVER_EXAMPLE, "2.20", "11.00%", "does not originate")):
        deck = slides(browser, example)
        (found,) = [s for s in deck if s[0].startswith("Goods put up in a set")]
        title, (table,), text, notes = found
        assert title == "Goods put up in a set, Article 4.2.8: the set %s" % verdict
        assert table[2][1:3] == [value, "non-originating"] and table[-1] == ["Non-originating goods", value, "", "", share]
        assert "Article 4.2.8: “%s”" % dict((p[0], p[3]) for p in fta_rules.TEXTILE_PROVISIONS)["article_4_2_8"] in notes
        assert "under Article 4.2.8: %s" % verdict in deck[0][2]

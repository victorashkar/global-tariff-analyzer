"""Goods put up in a set for retail sale (KORUS Article 4.2.8, CAFTA-DR Article 3.25.9), each good traced through the
rule of its own code from its materials instead of the origin typed for it: on the origin page, in the workbook's Sets
and Set materials sheets, on the brief's set slide and in the SharePoint columns.

The hand calculation, as docs/HOW_IT_WORKS.md works it. KORUS Annex 4-A's rule of 61.13 through 61.17 asks a change
from any other chapter, except from the yarns of 52.04 through 52.12 (yarn forward):

    scarf, 6117.10.60, 0.1 kg; raw cotton from India, 5201.00.18: chapter 52 is not 61 and 52.01 is not
        excepted, so it makes the change: the scarf originates.
    gloves, 6116.92.64, 0.05 kg; cotton yarn from China, 5205.12.10, 0.045 kg: excepted (52.04-52.12), so it fails;
        de minimis by weight (Article 4.2.7): 0.045 / 0.05 = 90.00% of the component, more than 7%: the gloves do
        not originate.
    9% set:  gloves $1.80 of $20 = 9.00%,  no more than 10%: the set originates.
    11% set: gloves $2.20 of $20 = 11.00%, more than 10%: the set does not originate.

CAFTA-DR Annex 4.1's rule of 61.13 through 61.17 excepts the same yarns (52.04 through 52.12); Article 3.25.7 forgives
up to 10% of the component's weight, still far below 90%. The gloves typed "originating" are found non-originating:
$1.40 of $10 (the goods' values added, $8.60 + $1.40) = 14.00%, more than 10% of the adjusted value of the set.
"""
import datetime
import io
import json

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import fta_rules

TEXTS = DATA / "fta_origin" / "texts.jsonl"


def page(store, example, **changes):
    from tariffatlas.web import origin_pages
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result


# -- CAFTA-DR Article 3.25.9 as stored --------------------------------------------------------------------------------

def test_cafta_dr_article_3_25_9_is_stored_and_quoted_word_for_word():
    texts = {(r["agreement"], r["passage"]): r for r in map(json.loads, TEXTS.read_text(encoding="utf-8").splitlines())}
    stored = texts[("CAFTA-DR", "Article 3.25.9")]
    assert stored["url"] == fta_rules.CHAPTER_URLS["CAFTA-DR Chapter 3"]
    assert stored["text"].startswith("Treatment of Sets\n\n9. Notwithstanding")
    assert "Nylon Filament" not in stored["text"]
    # The PDF breaks "non-originating" after its hyphen; the stored passage joins it back.
    assert "the non-originating goods in the set" in stored["text"]
    quote = dict((p[0], p[3]) for p in fta_rules.TEXTILE_PROVISIONS)["cafta_3_25_9"]
    assert quote in fta_rules.flat(stored["text"]) and quote.endswith("ten percent of the adjusted value of the set.")
    row = [r for r in fta_rules.textile_provision_rows() if r["key"] == "cafta_3_25_9"][0]
    assert (row["agreement"], row["passage"], row["value"]) == ("CAFTA-DR", "Article 3.25.9", "10")


# -- Reading a set with materials ---------------------------------------------------------------------------------

def test_a_set_line_reads_its_weight_typed_origin_and_materials():
    from tariffatlas.customs import korus_textiles
    goods = korus_textiles.read_set("6117.10.60, 18.20, knitted cotton scarf, 0.1 kg\n"
                                    "- 5201.00.18, 1.10, raw cotton from India\n"
                                    "6116.92.64, 1.80, knitted cotton gloves, 50 g, originating\n"
                                    "  - 5205.12.10, 0.60, cotton yarn from China, 0.045 kg\n"
                                    "6117.80.95, 0.50, cotton headband, non-originating")
    scarf, gloves, band = goods
    assert (scarf.name, scarf.weight, scarf.typed, [m.code for m in scarf.materials]) == (
        "knitted cotton scarf", 0.1, None, ["52010018"])
    assert (gloves.weight, gloves.typed, gloves.materials[0].weight) == (0.05, True, 0.045)
    assert (band.typed, band.materials, band.originating) == (False, (), False)


def test_a_good_with_neither_materials_nor_a_typed_origin_is_refused():
    from tariffatlas.customs import korus_textiles
    with pytest.raises(korus_textiles.SetError, match="Set line 1: .* or list the good's non-originating materials"):
        korus_textiles.read_set("6116.92.64, 2, gloves, 0.05 kg")
    with pytest.raises(korus_textiles.SetError, match="must follow the good it is of"):
        korus_textiles.read_set("- 5205.12.10, 0.60, cotton yarn")
    with pytest.raises(korus_textiles.SetError, match="Set line 2: the value 'abc' is not a number"):
        korus_textiles.read_set("6116.92.64, 2, gloves\n- 5205.12.10, abc")


# -- The 9% and 11% sets of HOW_IT_WORKS, traced --------------------------------------------------------------------

def test_the_traced_set_at_9_percent_originates_and_at_11_percent_does_not(store):
    from tariffatlas.web.origin_pages import KOREA_TRACED_SET_EXAMPLE, KOREA_TRACED_SET_OVER_EXAMPLE
    for example, gloves, share, originates in ((KOREA_TRACED_SET_EXAMPLE, 1.8, 9.0, True),
                                               (KOREA_TRACED_SET_OVER_EXAMPLE, 2.2, 11.0, False)):
        kit = page(store, example)["set"]
        scarf, glove = kit.goods
        # Nobody typed either origin: both come from the goods' own rules.
        assert (scarf.typed, glove.typed) == (None, None)
        assert (scarf.basis, scarf.originating, glove.basis, glove.originating) == ("traced", True, "traced", False)
        assert scarf.why == "originating: it meets the rule of 61.13-61.17 (Annex 4-A)"
        assert glove.why == "non-originating: it does not meet the rule of 61.13-61.17 (Annex 4-A)"
        # The gloves' yarn: excepted, and 0.045 / 0.05 = 90.00% of the component, over Article 4.2.7's 7%.
        assert glove.way.failing_value == 0.6 and glove.way.shares[0][2] == pytest.approx(90.0)
        assert any("90.00% of the 0.05 kg" in line and "more than 7%" in line for line in glove.way.lines)
        assert (kit.non_originating, round(kit.share, 2), kit.limit, kit.originates) == (gloves, share, 10.0, originates)
        assert (kit.article, kit.basis) == ("Article 4.2.8", "every good traced")
        assert kit.basis_words == ("Traced by its own rule: knitted cotton scarf (6117.10.60); knitted cotton gloves "
                                   "(6116.92.64).")
    over = page(store, KOREA_TRACED_SET_OVER_EXAMPLE)["set"]
    assert over.lines == [
        "knitted cotton scarf (6117.10.60), $17.80: originating (traced).",
        "knitted cotton gloves (6116.92.64), $2.20: non-originating (traced).",
        "The non-originating goods are worth $2.20, 11.00% of the customs value of the set, $20: more than 10%, so "
        "the set does not originate."]


def test_traced_and_typed_sets_agree_where_the_typed_origin_was_right(store):
    """The typed sets of the earlier examples give the same verdicts as the traced ones, but rest on the typing."""
    from tariffatlas.web import origin_pages
    for typed, traced in zip(origin_pages.KOREA_SET_EXAMPLES, origin_pages.TRACED_SET_EXAMPLES[:2]):
        a, b = page(store, typed)["set"], page(store, traced)["set"]
        assert (a.originates, round(a.share, 2)) == (b.originates, round(b.share, 2))
        assert (a.basis, b.basis) == ("every good typed", "every good traced")


def test_a_non_originating_good_typed_originating_is_found_by_its_rule(store):
    """The error a typed origin hides: the gloves typed originating would let the set pass as every good originating;
    traced, they are non-originating and the set does not originate at 14.00%. Typed with no materials, the same
    gloves keep the typed origin and the set passes."""
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE
    kit = page(store, HONDURAS_SET_EXAMPLE)["set"]
    scarf, gloves = kit.goods
    assert (gloves.typed, gloves.originating, gloves.basis) == (True, False, "traced")
    assert gloves.why == ("non-originating: it does not meet the rule of 61.13-61.17 (Annex 4.1); typed originating, "
                          "which its rule does not bear out")
    assert any("Article 3.25.7" in line and "90.00%" in line and "more than 10%" in line for line in gloves.way.lines)
    assert (kit.article, kit.terms.value, kit.given_value, kit.customs_value) == (
        "Article 3.25.9", "adjusted value", False, 10.0)
    assert (kit.non_originating, round(kit.share, 2), kit.originates) == (1.4, 14.0, False)
    assert kit.lines[-1] == ("The non-originating goods are worth $1.40, 14.00% of the adjusted value of the set, $10 "
                             "(the goods' values added): more than 10%, so the set does not originate.")
    typed_only = HONDURAS_SET_EXAMPLE["set_goods"].replace("\n- 5205.12.10, 0.45, cotton yarn from China, 0.045 kg", "")
    typed = page(store, HONDURAS_SET_EXAMPLE, set_goods=typed_only)["set"]
    assert (typed.goods[1].basis, typed.all_originating, typed.originates, typed.basis) == (
        "typed", True, True, "some goods typed")
    assert typed.basis_words == ("Traced by its own rule: knitted cotton scarf (6117.10.60). Origin as typed: knitted "
                                 "cotton gloves (6116.92.64).")


def test_de_minimis_by_weight_at_its_edge_differs_between_the_agreements(store):
    """0.0035 kg of 0.05 kg is 7.00%: KORUS's 7% forgives it ("not more than"); 0.0036 kg (7.20%) it does not, but
    CAFTA-DR's 10% does."""
    from tariffatlas.customs import korus_textiles

    def gloves(kilos, agreement):
        goods = korus_textiles.read_set("6116.92.64, 2, gloves, 0.05 kg\n- 5205.12.10, 0.6, yarn, %s kg" % kilos)
        return korus_textiles.assess_set(store.book, goods, None, agreement, assembled=True).goods[0].originating
    assert [gloves("0.0035", "KORUS"), gloves("0.0036", "KORUS"), gloves("0.0036", "CAFTA-DR"),
            gloves("0.0051", "CAFTA-DR")] == [True, False, True, False]


def test_a_rule_that_cannot_decide_keeps_the_typed_origin_or_asks_for_one(store):
    from tariffatlas.customs import korus_textiles
    goods = korus_textiles.read_set("9801.00.10, 2, returned goods, originating\n- 3923.21, 0.1, bag")
    (good,) = korus_textiles.assess_set(store.book, goods).goods
    assert (good.basis, good.originating) == ("typed", True)
    assert good.why == ("originating as typed: its rule cannot be decided here (no rule of Annex 6-A was found for "
                        "9801.00.10)")
    with pytest.raises(korus_textiles.SetError, match="Set line 1: Its rule cannot be decided here"):
        korus_textiles.assess_set(store.book, korus_textiles.read_set("9801.00.10, 2, returned goods\n- 3923.21, 0.1"))
    with pytest.raises(korus_textiles.SetError, match=r"add up to \$3, more than its value of \$2"):
        korus_textiles.assess_set(store.book, korus_textiles.read_set("6116.92.64, 2, gloves\n- 5205.12.10, 3"))


def test_without_the_assembly_box_a_traced_good_meets_its_rule_only_if_the_condition_holds(store):
    from tariffatlas.web.origin_pages import KOREA_TRACED_SET_EXAMPLE
    kit = page(store, KOREA_TRACED_SET_EXAMPLE, assembled="")["set"]
    scarf = kit.goods[0]
    assert scarf.originating and scarf.why.endswith("(Annex 4-A), if the conditions shown hold")
    assert scarf.conditions and "cut (or knit to shape) and sewn" in scarf.conditions[0]


def test_the_page_shows_how_each_good_was_found(browser):
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE, KOREA_TRACED_SET_OVER_EXAMPLE
    html = browser.text("/origin?" + urlencode(KOREA_TRACED_SET_OVER_EXAMPLE))
    assert "The set does not originate" in html and "11.00%" in html
    assert "Traced by its own rule: knitted cotton scarf (6117.10.60); knitted cotton gloves (6116.92.64)." in html
    assert "<td>its own rule</td>" in html and "the rule of 61.13-61.17 (Annex 4-A), way 1" in html
    html = browser.text("/origin?" + urlencode(HONDURAS_SET_EXAMPLE))
    assert "(CAFTA-DR Article 3.25.9)" in html and "14.00% of the adjusted value of the set" in html


# -- The workbook: one row per good, its traced origin a live formula ---------------------------------------------------

def workbook(store, example, **changes):
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, page(store, example, **changes))))


def test_the_workbook_traces_each_good_with_formulas_and_gives_the_page_s_verdicts(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE, KOREA_TRACED_SET_EXAMPLE, KOREA_TRACED_SET_OVER_EXAMPLE
    for example, share, verdict, weight_limit in ((KOREA_TRACED_SET_EXAMPLE, 0.09, "originates", 0.07),
                                                  (KOREA_TRACED_SET_OVER_EXAMPLE, 0.11, "does not originate", 0.07),
                                                  (HONDURAS_SET_EXAMPLE, 0.14, "does not originate", 0.10)):
        book = workbook(store, example)
        assert book.sheetnames == ["Sets", "Set materials", "Sources"]
        calc = Evaluator(book)
        assert calc.name("Set_weight_percent") == pytest.approx(weight_limit)
        assert (calc.name("Set_traced_goods"), calc.name("Set_typed_goods")) == (2, 0)
        # Row 5 the scarf, row 6 the gloves: found by, materials that fail, weight that fails, textile, traced, counted.
        assert [calc.value("Sets", "%s5" % c) for c in "EIKOPQ"] == ["traced", 0, 0, 1, 1, 1]
        assert [calc.value("Sets", "%s6" % c) for c in "EIKOPQ"] == ["traced", 1, pytest.approx(0.045), 1, 0, 0]
        assert calc.name("Set_share") == pytest.approx(share)
        assert calc.name("Set_verdict") == verdict
    # A reviewer who finds the Chinese yarn was in fact spun in Korea marks it as making the change: the gloves then
    # originate by formula and the 11% set with them.
    calc = Evaluator(workbook(store, KOREA_TRACED_SET_OVER_EXAMPLE))
    assert calc.value("Set materials", "B6") == "cotton yarn from China"
    calc.set("Set materials", "F6", 1)
    assert (calc.value("Sets", "P6"), calc.name("Set_all_originating"), calc.name("Set_verdict")) == (
        1, 1, "originates")
    # Or who weighs the yarn at 0.0035 kg, 7.00% of the gloves: Article 4.2.7 forgives it.
    calc = Evaluator(workbook(store, KOREA_TRACED_SET_OVER_EXAMPLE))
    calc.set("Set materials", "E6", 0.0035)
    assert calc.value("Sets", "P6") == 1
    calc.set("Set materials", "E6", 0.0036)
    assert calc.value("Sets", "P6") == 0


def test_the_workbook_names_the_rule_each_traced_good_took_and_quotes_its_article(store):
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE, KOREA_TRACED_SET_EXAMPLE
    texts = {(r["agreement"], r["passage"]): r for r in map(json.loads, TEXTS.read_text(encoding="utf-8").splitlines())}
    for example, key in ((KOREA_TRACED_SET_EXAMPLE, ("KORUS", "Article 4.2.8")),
                         (HONDURAS_SET_EXAMPLE, ("CAFTA-DR", "Article 3.25.9"))):
        book = workbook(store, example)
        assert book["Sets"]["A2"].value.strip("“”") in fta_rules.flat(texts[key]["text"])
        sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
        assert sources["  %s from" % key[1]] == texts[key]["url"]
        rule = sources["  knitted cotton gloves (6116.92.64)"]
        assert rule.startswith("Annex 4-A, rule of 61.13-61.17, way 1: “A change to heading 61.13 through 61.17"
                               if key[0] == "KORUS" else "Annex 4.1, rule of 61.13-61.17, way 1: “A change")
        assert book["Sets"]["S6"].value.startswith("non-originating: it does not meet the rule of 61.13-61.17")


# -- The brief: the set slide names the goods traced and typed -------------------------------------------------------

def set_slide(browser, example):
    from urllib.parse import urlencode
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    deck = Presentation(io.BytesIO(response.data))
    for slide in deck.slides:
        if slide.shapes.title is not None and slide.shapes.title.text.startswith("Goods put up in a set"):
            (table,) = [[[c.text for c in row.cells] for row in s.table.rows] for s in slide.shapes if s.has_table]
            text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
            return slide.shapes.title.text, table, text, slide.notes_slide.notes_text_frame.text
    raise AssertionError("no set slide")


def test_the_brief_s_set_slide_names_the_goods_traced_and_typed(browser):
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE, KOREA_SET_EXAMPLE, KOREA_TRACED_SET_OVER_EXAMPLE
    title, table, text, notes = set_slide(browser, KOREA_TRACED_SET_OVER_EXAMPLE)
    assert title == "Goods put up in a set, Article 4.2.8: the set does not originate"
    assert table[0] == ["Good of the set", "Value", "Origin", "Found by", "Share of the customs value"]
    assert table[2] == ["knitted cotton gloves (6116.92.64)", "2.20", "non-originating", "its own rule", "11.00%"]
    assert "Traced by its own rule: knitted cotton scarf (6117.10.60); knitted cotton gloves (6116.92.64)." in text
    assert ("knitted cotton gloves (6116.92.64): non-originating: it does not meet the rule of 61.13-61.17 "
            "(Annex 4-A).") in notes
    _, table, text, _ = set_slide(browser, KOREA_SET_EXAMPLE)
    assert table[2][3] == "typed" and "Origin as typed: knitted cotton scarf (6117.10.60); knitted cotton gloves" in text
    title, table, text, notes = set_slide(browser, HONDURAS_SET_EXAMPLE)
    assert title == "Goods put up in a set, Article 3.25.9: the set does not originate"
    assert table[-1] == ["Non-originating goods", "1.40", "", "", "14.00%"]
    assert "Article 3.25.9: “%s”" % dict((p[0], p[3]) for p in fta_rules.TEXTILE_PROVISIONS)["cafta_3_25_9"] in notes
    assert "typed originating, which its rule does not bear out" in notes


# -- SharePoint: the published origin check records that the set was traced ----------------------------------------

def test_an_origin_check_of_a_set_is_published_with_the_set_columns(store):
    from urllib.parse import urlencode
    from test_sharepoint import FakeGraph, library
    from tariffatlas.customs import sharepoint
    from tariffatlas.web.origin_pages import HONDURAS_SET_EXAMPLE, KOREA_SET_EXAMPLE
    graph = FakeGraph()
    version = sharepoint.OriginVersion(urlencode(HONDURAS_SET_EXAMPLE), datetime.date(2026, 12, 17))
    published = library(graph).publish_origin(store, version, datetime.date(2026, 12, 18))
    assert [name for name, _ in published] == ["CAFTA-DR-origin-%s-workbook.xlsx" % version.id,
                                               "CAFTA-DR-origin-%s-brief.pptx" % version.id]
    workbook_columns, deck_columns = (r.json() for r in graph.sent("PATCH"))
    assert (workbook_columns["Document"], deck_columns["Document"]) == ("Origin workbook", "Origin brief")
    assert workbook_columns["SetOrigin"] == "Every good traced"
    assert workbook_columns["SetGoods"].splitlines() == [
        "knitted cotton scarf (6117.10.60), $8.60: originating, traced (originating: it meets the rule of "
        "61.13-61.17 (Annex 4.1))",
        "knitted cotton gloves (6116.92.64), $1.40: non-originating, traced (non-originating: it does not meet the "
        "rule of 61.13-61.17 (Annex 4.1); typed originating, which its rule does not bear out)",
        "Article 3.25.9: The non-originating goods are worth $1.40, 14.00% of the adjusted value of the set, $10 (the "
        "goods' values added): more than 10%, so the set does not originate."]
    assert (workbook_columns["HTSCode"], workbook_columns["ScheduleDate"], workbook_columns["KeptLink"]) == (
        "61171060", "2026-12-17", urlencode(HONDURAS_SET_EXAMPLE))
    assert set(workbook_columns) | {"Origin", "TotalDuty", "DepositCompany", "DrawbackRule", "DepositRate"} == {
        name for name, _, _ in sharepoint.COLUMNS}
    # The same set typed: the column says so.
    graph = FakeGraph()
    library(graph).publish_origin(store, sharepoint.OriginVersion(urlencode(KOREA_SET_EXAMPLE),
                                                                  datetime.date(2026, 12, 17)),
                                  datetime.date(2026, 12, 18))
    assert graph.sent("PATCH")[0].json()["SetOrigin"] == "Every good typed"


def test_the_review_leaves_published_origin_checks_alone(store):
    from test_sharepoint import FakeGraph, library
    item = {"id": "item-9", "webUrl": "", "fields": {
        "KeptVersionId": "abc", "Document": "Origin workbook", "ScheduleDate": "2026-12-17",
        "KeptLink": "agreement=KORUS&set_goods=x", "FileLeafRef": "KORUS-origin-abc-workbook.xlsx"}}
    graph = FakeGraph([{"value": [item]}])
    assert library(graph).review(store) == []
    assert graph.sent("PATCH") == []


def test_the_command_publishes_an_origin_link(store):
    from urllib.parse import urlencode
    import sharepoint_library
    from test_sharepoint import ENVIRONMENT, FakeGraph, StubCredential
    from tariffatlas.web.origin_pages import KOREA_TRACED_SET_EXAMPLE
    out, graph = io.StringIO(), FakeGraph()
    link = "http://localhost/origin?" + urlencode(KOREA_TRACED_SET_EXAMPLE) + "&kept_on=2026-12-17"
    code = sharepoint_library.main(["publish-origin", link, "--entry-date", "2026-12-18"], environ=ENVIRONMENT,
                                   send=graph, store=store, out=out, credential=StubCredential())
    lines = out.getvalue().splitlines()
    assert code == 0 and lines[0].endswith("worked out on the data of 2026-12-17:")
    assert lines[1].strip().startswith("KORUS-origin-") and graph.sent("PATCH")[0].json()["SetOrigin"] == \
        "Every good traced"

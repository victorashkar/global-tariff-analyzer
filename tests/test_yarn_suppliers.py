"""Bought-in yarns traced to their supplier's fibers (customs/yarn_suppliers.py): a yarn is originating only if it meets
its own rule, and the good's rule counts it as its supplier block finds it, in place of the user's mark.

The hand calculation, as docs/HOW_IT_WORKS.md works it. KORUS Annex 4-A and CAFTA-DR Annex 4.1 print the same rule
for cotton yarn: "A change to heading 52.01 through 52.07 from any other chapter, except from ..." (fiber forward).

    yarn of 5205.12.10 spun in Korea from US cotton (5201.00.18): the US is a Party, so the cotton is originating; no
        non-originating material is left, so the yarn meets its rule: originating.
    the same yarn from Indian cotton: India is not a Party; 52.01 is in the yarn's own chapter 52, so the cotton does
        not make the change; it is 0.19 kg of the 0.19 kg yarn, 100.00%, over the 7% of Article 4.2.7: not
        originating.
    T-shirt of 6109.10.00 (KORUS Annex 4-A, 61.09 through 61.11: from any other chapter, except from 52.04 through
        52.12 and others; yarn forward), body 0.2 kg:
        knit from the US-cotton yarn: the yarn is originating, so nothing is tested: the shirt meets the rule.
        knit from the Indian-cotton yarn: excepted, 0.19 / 0.2 = 95.00%, over 7%: it fails.
        body yarn from US cotton (0.184 kg) and stripes of 5205.22 yarn from Indian cotton (0.016 kg):
            0.016 / 0.2 = 8.00%: over KORUS's 7%, so it fails; within CAFTA-DR's 10% (Article 3.25.7), so the
            same shirt sewn in Honduras, its stripe yarn spun in Guatemala from Indian cotton, meets the rule.
            Stripes of 0.012 kg: 6.00%, within KORUS's 7%: it meets.
"""
import io

import pytest


def page(store, example, **changes):
    from tariffatlas.web import origin_pages
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result


def supplier(text):
    from tariffatlas.customs import yarn_suppliers
    (found,) = yarn_suppliers.read_suppliers(text)
    return found


# -- Reading the supplier block --------------------------------------------------------------------------------------

def test_a_supplier_block_reads_the_yarn_where_it_was_spun_and_its_fibers():
    from tariffatlas.customs import yarn_suppliers
    blocks = yarn_suppliers.read_suppliers("5205.12.10, South Korea, cotton yarn, 190 g\n"
                                           "  - 5201.00.18, usa, raw cotton, 0.18 kg\n"
                                           "- 5201.00.18, India, raw cotton, 0.01 kg\n"
                                           "5205.22.00, Guatemala")
    yarn, other = blocks
    assert (yarn.code, yarn.spun_in, yarn.name, yarn.weight) == ("5205121000"[:8], "Korea", "cotton yarn", 0.19)
    assert [(f.code, f.formed_in, f.weight) for f in yarn.fibers] == [("52010018", "United States", 0.18),
                                                                       ("52010018", "India", 0.01)]
    assert (other.spun_in, other.weight, other.fibers) == ("Guatemala", None, ())
    assert yarn.matches("5205121000") and yarn.matches("520512") and not yarn.matches("52052200")


@pytest.mark.parametrize("text, message", [
    ("5201.00.18, Korea, raw cotton", "5201.00.18 is a fiber, not a yarn or a fabric"),
    ("- 5201.00.18, India", "must follow the yarn it is of"),
    ("5205.12.10, 0.19", "the second field is the country where the yarn was spun"),
    ("5205.12.10", "write the code and the country"),
    ("52, Korea", "HTS code of 6, 8 or 10 digits"),
])
def test_a_bad_supplier_line_is_named(text, message):
    from tariffatlas.customs import yarn_suppliers
    with pytest.raises(yarn_suppliers.SupplierError, match=message):
        yarn_suppliers.read_suppliers(text)


def test_a_material_line_ending_originating_is_the_user_s_mark():
    from tariffatlas.customs import tariff_shift
    (m,) = tariff_shift.read_materials("5205.12.10, 1.90, cotton yarn, 0.19 kg, originating")
    assert (m.name, m.weight, m.ticked_originating) == ("cotton yarn", 0.19, True)
    (m,) = tariff_shift.read_materials("5205.12.10, 1.90, non-originating cotton yarn")
    assert not m.ticked_originating


# -- The yarn's own rule -----------------------------------------------------------------------------------------------

def test_cotton_yarn_spun_in_korea_from_us_cotton_is_originating_and_from_indian_cotton_is_not(store):
    from tariffatlas.customs import yarn_suppliers
    us = yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn, 0.19 kg\n"
                                                   "- 5201.00.18, United States, raw cotton, 0.19 kg"), "KORUS", 1.9)
    assert (us.originating, us.basis, us.outside) == (True, "traced", [])
    assert (us.rule.printed, us.rule.chapter, us.way.forward) == ("52.01-52.07", "52", "fiber")
    assert us.rule.text.startswith("A change to heading 52.01 through 52.07 from any other chapter, except from")
    assert us.why == ("originating: spun in Korea; every fiber was formed in the Parties; it meets the rule of "
                      "52.01-52.07 (Annex 4-A)")
    india = yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn, 0.19 kg\n"
                                                      "- 5201.00.18, India, raw cotton, 0.19 kg"), "KORUS", 1.9)
    assert (india.originating, [f.formed_in for f in india.outside]) == (False, ["India"])
    assert "raw cotton (5201.00.18), formed in India: does not make the change; chapter 52 is the good's own " \
           "chapter." in india.lines
    assert any("100.00% of the 0.19 kg" in l and "more than 7%" in l for l in india.lines)
    assert india.why.endswith("it does not meet the rule of 52.01-52.07 (Annex 4-A)")


def test_a_few_foreign_fibers_are_forgiven_by_weight_and_a_yarn_spun_outside_the_parties_never_originates(store):
    from tariffatlas.customs import yarn_suppliers
    # 0.01 kg of Indian cotton in a 0.19 kg yarn: 0.01 / 0.19 = 5.26%, within 7%.
    mixed = yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn, 0.19 kg\n"
                                                      "- 5201.00.18, United States, raw cotton, 0.18 kg\n"
                                                      "- 5201.00.18, India, raw cotton, 0.01 kg"), "KORUS", 1.9)
    assert mixed.originating and any("5.26% of the 0.19 kg" in l and "no more than 7%" in l for l in mixed.lines)
    # Without weights de minimis cannot be applied, so the Indian cotton fails the yarn.
    unweighed = yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn\n"
                                                          "- 5201.00.18, United States, raw cotton\n"
                                                          "- 5201.00.18, India, raw cotton"), "KORUS", 1.9)
    assert not unweighed.originating
    china = yarn_suppliers.trace(store.book, supplier("5205.12.10, China, cotton yarn\n"
                                                      "- 5201.00.18, United States, raw cotton"), "KORUS", 1.9)
    assert (china.originating, china.trace, china.spun_in_party) == (False, None, False)
    assert china.why.startswith("non-originating: spun in China, outside the territory of the Parties (Korea, "
                                "United States)")
    # Under CAFTA-DR Korea is not a Party; Guatemala is.
    assert not yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn\n"
                                                         "- 5201.00.18, United States, raw cotton"), "CAFTA-DR").originating
    assert yarn_suppliers.trace(store.book, supplier("5205.12.10, Guatemala, cotton yarn\n"
                                                     "- 5201.00.18, United States, raw cotton"), "CAFTA-DR").originating


def test_a_yarn_whose_rule_cannot_be_read_keeps_the_user_s_mark(store):
    from tariffatlas.customs import yarn_suppliers
    # KORUS Annex 4-A's rule of 55.08 through 55.11 is kept as text (parsed 0): the mark decides.
    block = supplier("5509.11.00, Korea, nylon staple yarn\n- 5503.11, China, nylon staple fiber")
    marked = yarn_suppliers.trace(store.book, block, "KORUS", 1.0, ticked=True)
    assert (marked.originating, marked.basis) == (True, "typed")
    assert marked.why == ("originating as marked: its rule cannot be decided here (the program could not read the words "
                          "of the rule of 5509.11.00)")
    assert yarn_suppliers.trace(store.book, block, "KORUS", 1.0).basis == "not given"
    with pytest.raises(yarn_suppliers.SupplierError, match="list the fibers of cotton yarn"):
        yarn_suppliers.trace(store.book, supplier("5205.12.10, Korea, cotton yarn"), "KORUS")


def test_every_yarn_rule_is_read_by_sql_from_the_stored_rules(store):
    """The rule each trace takes is the row of fta_origin_rules tariff_book's SQL returns for the yarn's code."""
    from tariffatlas.customs import yarn_suppliers
    for agreement, code, rule in (("KORUS", "5205.12.10", "52.01-52.07"), ("CAFTA-DR", "5205.22.00", "52.01-52.07"),
                                  ("KORUS", "5402.45.90", "54.01-54.06"), ("CAFTA-DR", "5106.10.00", "51.06-51.10")):
        found = yarn_suppliers.trace(store.book, supplier("%s, United States, yarn\n- 5201.00.18, India, cotton"
                                                          % code), agreement)
        assert found.rule.printed == rule
        assert [r.printed for r in store.book.origin_rules(code, agreement)] == [rule]


# -- The good's rule takes the yarn's origin in place of the mark ------------------------------------------------------

def test_the_t_shirt_of_us_cotton_yarn_passes_and_of_indian_cotton_yarn_fails(store):
    from tariffatlas.web.origin_pages import KOREA_YARN_EXAMPLE, KOREA_YARN_INDIA_EXAMPLE
    result = page(store, KOREA_YARN_EXAMPLE)
    (found,) = result["bought_in"].found
    assert (found.originating, found.basis) == (True, "traced")
    # The yarn left the materials tested; its $1.90 moved from VNM to VOM.
    assert result["materials"] == [] and result["shift"].materials == []
    assert (result["costs"].non_originating, result["costs"].originating) == (0.0, 3.1)
    assert result["shift"].verdict == "meets"
    result = page(store, KOREA_YARN_INDIA_EXAMPLE)
    assert result["bought_in"].found[0].originating is False
    assert (result["costs"].non_originating, result["costs"].originating) == (1.9, 1.2)
    (way,) = result["shift"].rules[0].results
    assert way.checks[0].passes is False and "the rule excepts 52.04 to 52.12" in way.checks[0].reason
    assert any("95.00% of the 0.2 kg" in l and "more than 7%" in l for l in way.lines)
    assert result["shift"].verdict == "fails"


def test_stripes_of_indian_cotton_yarn_fail_at_7_percent_under_korus_and_pass_at_10_under_cafta_dr(store):
    from tariffatlas.web.origin_pages import HONDURAS_STRIPES_EXAMPLE, KOREA_STRIPES_EXAMPLE
    korus = page(store, KOREA_STRIPES_EXAMPLE)
    body, stripes = korus["bought_in"].found
    assert (body.originating, stripes.originating) == (True, False)
    assert [m.code for m in korus["shift"].materials] == ["52052200"]
    (way,) = korus["shift"].rules[0].results
    assert way.shares[0][1:] == (0.016, pytest.approx(8.0))
    assert korus["shift"].verdict == "fails"
    cafta = page(store, HONDURAS_STRIPES_EXAMPLE)
    assert [f.supplier.spun_in for f in cafta["bought_in"].found] == ["Honduras", "Guatemala"]
    assert [f.originating for f in cafta["bought_in"].found] == [True, False]
    (way,) = cafta["shift"].rules[0].results
    assert any("8.00% of the 0.2 kg" in l and "no more than 10%" in l and "Article 3.25.7" in l for l in way.lines)
    assert cafta["shift"].verdict == "meets"
    # Stripes of 0.012 kg (6.00%): KORUS's 7% forgives them.
    lighter = page(store, KOREA_STRIPES_EXAMPLE,
                   materials=KOREA_STRIPES_EXAMPLE["materials"].replace("0.184", "0.188").replace("0.016", "0.012"))
    assert lighter["shift"].rules[0].results[0].shares[0][2] == pytest.approx(6.0)
    assert lighter["shift"].verdict == "meets"


def test_the_supplier_overrides_the_mark_and_the_mark_stands_only_where_no_supplier_is_given(store):
    from tariffatlas.web.origin_pages import KOREA_YARN_EXAMPLE, KOREA_YARN_INDIA_EXAMPLE
    marked = KOREA_YARN_EXAMPLE["materials"] + ", originating"
    # Marked originating, but its supplier spun it from Indian cotton: counted non-originating, and the page says so.
    result = page(store, KOREA_YARN_INDIA_EXAMPLE, materials=marked)
    (found,) = result["bought_in"].found
    assert (found.ticked, found.originating, found.basis) == (True, False, "traced")
    assert found.why.endswith("; marked originating, which its supplier's fibers do not bear out")
    assert result["shift"].verdict == "fails"
    # Marked with no supplier: counted as marked, typed.
    result = page(store, KOREA_YARN_EXAMPLE, materials=marked, suppliers="")
    (found,) = result["bought_in"].found
    assert (found.originating, found.basis, found.supplier) == (True, "typed", None)
    assert result["bought_in"].typed == [found] and result["shift"].verdict == "meets"
    # Neither: non-originating, as before this change.
    result = page(store, KOREA_YARN_EXAMPLE, suppliers="")
    assert result["bought_in"] is None and result["shift"].verdict == "fails"


def test_notes_for_a_supplier_no_material_matches_and_for_usmca(store):
    from tariffatlas.web.origin_pages import KOREA_YARN_EXAMPLE
    result = page(store, KOREA_YARN_EXAMPLE, suppliers=KOREA_YARN_EXAMPLE["suppliers"].replace("5205.12.10", "5205.13.10"))
    assert result["supplier_note"].startswith("No material of the good has the code of cotton yarn from a Korean "
                                              "spinner (5205.13.10)")
    assert result["shift"].verdict == "fails"
    result = page(store, KOREA_YARN_EXAMPLE, agreement="USMCA", total_cost="7")
    assert result["supplier_note"].startswith("A bought-in yarn or fabric is traced to its supplier's yarns and fibers "
                                              "under KORUS and CAFTA-DR; under USMCA")
    from tariffatlas.web import origin_pages
    assert origin_pages.assess(dict(KOREA_YARN_EXAMPLE, suppliers="5201.00.18, Korea, cotton"), store)["problem"] == (
        "Supplier line 1: 5201.00.18 is a fiber, not a yarn or a fabric; a supplier block is for yarns (headings "
        "50.04-50.06, 51.06-51.10, 52.04-52.07, 53.06-53.08, 54.01-54.06, 55.08-55.11) and fabrics (50.07, 51.11-51.13, "
        "52.08-52.12, 53.09-53.11, 54.07-54.08, 55.12-55.16, 58.01-58.02, 60.01-60.06).")


def test_the_page_shows_each_yarn_its_supplier_and_its_rule(browser):
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import KOREA_STRIPES_EXAMPLE, KOREA_YARN_EXAMPLE
    html = browser.text("/origin?" + urlencode(KOREA_STRIPES_EXAMPLE))
    assert "Bought-in yarns: is each itself originating?" in html
    assert "raw cotton (5201.00.18) from India, 0.016 kg" in html
    assert "<td>its supplier</td><td>non-originating</td>" in html
    assert "the rule of 52.01-52.07 applied to its fibers" in html
    marked = dict(KOREA_YARN_EXAMPLE, suppliers="", materials=KOREA_YARN_EXAMPLE["materials"] + ", originating")
    html = browser.text("/origin?" + urlencode(marked))
    assert "<td>no supplier given</td>" in html and "<td>your mark</td>" in html
    assert "Taken on your word" in html


# -- The dbt seed of the yarn rules used ---------------------------------------------------------------------------------

def test_the_seed_of_yarn_rules_used_is_what_the_app_finds_and_each_is_a_stored_rule_row(store):
    import csv
    import sys
    from tariffatlas.paths import ROOT
    sys.path.insert(0, str(ROOT / "scripts"))
    import yarn_traces
    with open(yarn_traces.SEED, newline="", encoding="utf-8") as handle:
        committed = list(csv.DictReader(handle))
    assert committed == [{k: str(v) for k, v in row.items()} for row in yarn_traces.rows(store)]
    yarns = [r for r in committed if r["stage"] == "yarn" and not r["of_fabric"]]
    assert [(r["trace_case"], r["code"], r["agreement"], r["rule"], r["originating"]) for r in yarns] == [
        ("korea_us_cotton", "52051210", "KORUS", "672", "1"), ("korea_indian_cotton", "52051210", "KORUS", "672", "0"),
        ("korea_stripes", "52051210", "KORUS", "672", "1"), ("korea_stripes", "52052200", "KORUS", "672", "0"),
        ("honduras_stripes", "52051210", "CAFTA-DR", "401", "1"),
        ("honduras_stripes", "52052200", "CAFTA-DR", "401", "0")]
    with open(yarn_traces.SEEDS / "fta_origin_rules.csv", newline="", encoding="utf-8") as handle:
        stored = {(r["agreement"], r["rule"], r["way"]): r for r in csv.DictReader(handle)}
    for row in yarns:
        rule = stored[(row["agreement"], row["rule"], row["way"])]
        assert (rule["first"], rule["last"], rule["rule_text"], rule["forward"]) == (
            row["rule_first"], row["rule_last"], row["rule_text"], row["forward"])
        assert row["forward"] == "fiber"


# -- The workbook: a Suppliers sheet of formulas the Origin check counts from -------------------------------------------

def workbook(store, example, **changes):
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, page(store, example, **changes))))


def test_the_suppliers_sheet_gives_the_page_s_verdicts_by_formula(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import YARN_EXAMPLES
    # (verdict, yarns counted as originating, VNM, VOM) of each worked shirt.
    expected = [("meets", 1, 0.0, 3.1), ("does not meet", 0, 1.9, 1.2), ("does not meet", 1, 0.15, 2.95),
                ("meets", 1, 0.15, 2.95)]
    for example, (verdict, counted, vnm, vom) in zip(YARN_EXAMPLES, expected):
        book = workbook(store, example)
        assert "Suppliers" in book.sheetnames and book.sheetnames[-1] == "Sources"
        calc = Evaluator(book)
        assert calc.name("Verdict") == verdict
        assert calc.name("Suppliers_originating") == counted
        assert (calc.name("Non_originating_total"), calc.name("Originating_total")) == (
            pytest.approx(vnm), pytest.approx(vom))
        assert calc.name("Yarn_weight_percent") == pytest.approx(0.07 if example["agreement"] == "KORUS" else 0.10)
    # The stripes under KORUS: row 8 the body yarn, row 9 the stripe yarn; their fibers on rows 13 and 14.
    calc = Evaluator(workbook(store, YARN_EXAMPLES[2]))
    assert [calc.value("Suppliers", "%s8" % c) for c in "EFJKMOP"] == ["Korea", 1, 0, 0, 1, "traced", 1]
    assert [calc.value("Suppliers", "%s9" % c) for c in "EFJKMOP"] == ["Korea", 1, 1, pytest.approx(0.016), 0,
                                                                       "traced", 0]
    assert [calc.value("Suppliers", "%s14" % c) for c in "ADFGH"] == [2, "India", 0, 0, 1]


def test_a_reviewer_who_changes_where_a_fiber_was_formed_changes_the_good_s_verdict(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_YARN_EXAMPLE, KOREA_YARN_INDIA_EXAMPLE
    calc = Evaluator(workbook(store, KOREA_YARN_INDIA_EXAMPLE))
    assert calc.value("Suppliers", "D12") == "India" and calc.name("Verdict") == "does not meet"
    calc.set("Suppliers", "D12", "United States")
    assert (calc.value("Suppliers", "P8"), calc.value("Origin check", "E16"), calc.name("Verdict")) == (1, 1, "meets")
    # Half the cotton from India: 0.095 of 0.19 kg = 50%, over 7%; 0.0133 kg = 7.00% exactly, within it.
    calc = Evaluator(workbook(store, KOREA_YARN_INDIA_EXAMPLE))
    calc.set("Suppliers", "E12", 0.095)
    assert calc.value("Suppliers", "M8") == 0
    calc.set("Suppliers", "E12", 0.0133)
    assert (calc.value("Suppliers", "M8"), calc.name("Verdict")) == (1, "meets")
    # A yarn spun in China is not originating whatever its fibers.
    calc = Evaluator(workbook(store, KOREA_YARN_EXAMPLE))
    calc.set("Suppliers", "E8", "China")
    assert (calc.value("Suppliers", "F8"), calc.value("Suppliers", "P8"), calc.name("Verdict")) == (0, 0, "does not meet")


def test_a_mark_without_a_supplier_is_typed_in_the_workbook_and_the_sources_quote_the_yarn_s_rule(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_STRIPES_EXAMPLE, KOREA_YARN_EXAMPLE
    marked = dict(KOREA_YARN_EXAMPLE, suppliers="", materials=KOREA_YARN_EXAMPLE["materials"] + ", originating")
    calc = Evaluator(workbook(store, marked))
    assert [calc.value("Suppliers", "%s8" % c) for c in "DMNOP"] == [0, "", 1, "typed", 1]
    assert calc.name("Verdict") == "meets"
    book = workbook(store, KOREA_STRIPES_EXAMPLE)
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    assert sources["Rule of the yarn combed cotton yarn for the stripes (5205.22.00)"].startswith(
        "Annex 4-A, rule of 52.01-52.07, way 1: “A change to heading 52.01 through 52.07 from any other chapter")


# -- The brief: a slide of the bought-in yarns --------------------------------------------------------------------------

def yarn_slide(browser, example):
    from urllib.parse import urlencode
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    deck = Presentation(io.BytesIO(response.data))
    for slide in deck.slides:
        if slide.shapes.title is not None and slide.shapes.title.text.startswith("Bought-in yarns"):
            (table,) = [[[c.text for c in row.cells] for row in s.table.rows] for s in slide.shapes if s.has_table]
            text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
            return slide.shapes.title.text, table, text, slide.notes_slide.notes_text_frame.text
    return None


def test_the_brief_has_a_slide_of_the_bought_in_yarns(browser):
    from tariffatlas.web.origin_pages import HONDURAS_STRIPES_EXAMPLE, KOREA_SHIRT_EXAMPLE, KOREA_YARN_EXAMPLE
    title, table, text, notes = yarn_slide(browser, HONDURAS_STRIPES_EXAMPLE)
    assert title == "Bought-in yarns: 1 of 2 counted as originating"
    assert table[0] == ["Bought-in yarn", "Spun in", "Fibers formed outside the Parties", "Its rule", "Found by",
                        "Counted as"]
    assert table[2] == ["combed cotton yarn for the stripes (5205.22.00)", "Guatemala",
                        "raw cotton (5201.00.18) from India", "52.01-52.07", "its supplier", "non-originating"]
    assert "With these yarns, the good meets the rule of 6109.10.00." in text
    assert ("rule of 52.01-52.07 (CAFTA-DR Annex 4.1): “A change to heading 52.01 through 52.07 from any other "
            "chapter, except from heading 54.01 through 54.05 or 55.01 through 55.07.”") in notes
    marked = dict(KOREA_YARN_EXAMPLE, suppliers="", materials=KOREA_YARN_EXAMPLE["materials"] + ", originating")
    title, table, text, _ = yarn_slide(browser, marked)
    assert table[1][1:] == ["not given", "", "", "the mark", "originating"]
    assert "Taken on the user's word, with no supplier given: cotton yarn from a Korean spinner (5205.12.10)." in text
    assert yarn_slide(browser, KOREA_SHIRT_EXAMPLE) is None

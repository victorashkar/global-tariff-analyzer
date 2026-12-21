"""Bought-in fabrics traced to their supplier's yarns (customs/fabric_suppliers.py), and the goods of a set carrying
their own supplier blocks (customs/korus_textiles.py).

The hand calculation, as docs/HOW_IT_WORKS.md works it.

    Men's woven cotton shirt of 6205.20.20 cut and sewn in Korea (KORUS), body 0.25 kg, of bleached cotton shirting of
    5208.21.40 (0.25 kg, $4.50) bought from a Korean mill that wove it from combed cotton yarn of 5205.26.00 (0.25 kg)
    spun in Korea. Three rules, each read from the stored Annex 4-A:
        yarn, 52.01-52.07: "from any other chapter" (fiber forward); raw cotton of 52.01 is in chapter 52.
        fabric, 52.08-52.12: "from any heading outside that group, except from heading ... 52.05 through 52.06" (yarn
            forward).
        shirt, 6205.20-6205.30: "from any other chapter, except from heading ... 52.04 through 52.12".
    US cotton: the US is a Party, so the cotton is originating; the yarn has no non-originating material and meets its
        rule; so the fabric has none and meets its rule; so the shirt has none: VNM $0, VOM $2.50 + $4.50 = $7.00, and
        it meets its rule.
    Indian cotton: 0.25 kg of the 0.25 kg yarn, 100.00%, over the 7% of Article 4.2.7: the yarn fails. The yarn is then
        a non-originating material of the fabric, excepted (52.05): 0.25 / 0.25 = 100.00%, the fabric fails. The fabric
        is a non-originating material of the shirt, excepted (52.08): 0.25 / 0.25 = 100.00%, the shirt fails. VNM $4.50,
        VOM $2.50.
    Two yarns in the fabric, 0.235 kg from US cotton and 0.015 kg from Indian cotton: the second fails, 0.015 / 0.25 =
        6.00% of the fabric, within 7%: the fabric meets its rule. At 0.02 kg, 8.00%: over 7% (KORUS), within the 10%
        of CAFTA-DR Article 3.25.7.

    Gift box from Guatemala (CAFTA-DR Article 3.25.9), adjusted value $10 (the goods' values added): a scarf of
    6117.10.60 ($8.60) knit from raw cotton bought in India, which changes chapter and is not excepted by the rule of
    61.13-61.17, so it originates; gloves of 6116.92.64 ($1.40, 0.05 kg).
        Gloves typed originating, no materials: every good originating, the set originates, but the gloves are typed.
        Gloves traced through knitted cotton fabric of 6006.21.90 (0.045 kg) knit in Guatemala from yarn spun in
            Guatemala from US cotton: the yarn, the fabric (60.03-60.06, except chapter 52: fiber forward) and the
            gloves (61.13-61.17, except 60.01-60.06) are originating: every good traced, the set originates.
        From Indian cotton: the yarn fails (100%), the fabric fails (100%), the gloves fail (0.045 / 0.05 = 90.00%, over
            10%): $1.40 / $10 = 14.00%, over 10%: the set does not originate.
"""
import pytest


def page(store, example, **changes):
    from tariffatlas.web import origin_pages
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result


def fabric(text):
    from tariffatlas.customs import yarn_suppliers
    (found,) = yarn_suppliers.read_suppliers(text)
    return found


SHIRTING = "5208.21.40, Korea, cotton shirting, 0.25 kg\n"


# -- Reading the fabric's block -----------------------------------------------------------------------------------------

def test_a_fabric_block_reads_its_yarns_typed_or_with_their_fibers():
    from tariffatlas.customs import fabric_suppliers, yarn_suppliers
    blocks = yarn_suppliers.read_suppliers("5205.12.10, Korea, cotton yarn, 0.19 kg\n- 5201.00.18, India, raw cotton\n"
                                           "6006.21.90, gt, knitted cotton fabric, 45 g\n"
                                           "- 5205.12.10, Guatemala, cotton yarn, 0.03 kg\n"
                                           "-- 5201.00.18, usa, raw cotton, 0.03 kg\n"
                                           "- 5402.45.90, Guatemala, nylon yarn, non-originating, 0.015 kg")
    yarn, knit = blocks
    assert isinstance(yarn, yarn_suppliers.Supplier) and len(yarn.fibers) == 1
    assert isinstance(knit, fabric_suppliers.Fabric)
    assert (knit.code, knit.made_in, knit.name, knit.weight, knit.made_word) == (
        "60062190", "Guatemala", "knitted cotton fabric", 0.045, "knit")
    cotton, nylon = knit.yarns
    assert (cotton.spun_in, cotton.weight, cotton.typed, [(f.code, f.formed_in) for f in cotton.fibers]) == (
        "Guatemala", 0.03, None, [("52010018", "United States")])
    assert (nylon.name, nylon.weight, nylon.typed, nylon.fibers) == ("nylon yarn", 0.015, False, ())
    assert knit.matches("6006219000") and not knit.matches("60062200")


@pytest.mark.parametrize("text, message", [
    ("5205.26.00, Korea, yarn\n-- 5201.00.18, India", "a fiber of a fabric's yarn \\(a line starting with --\\) must "
                                                      "follow that yarn, under its fabric"),
    (SHIRTING + "-- 5201.00.18, India", "must follow that yarn, under its fabric"),
    (SHIRTING + "- 5208.11.20, Korea, other fabric", "5208.11.20 is a fabric, not a yarn; the lines under a fabric "
                                                     "are its yarns"),
    (SHIRTING + "- 5205.26.00, 0.25", "the second field is the country where the yarn was spun"),
    ("5208.21.40, 0.25", "the country where the fabric was woven or knit"),
    (SHIRTING + "--- 5201.00.18, India", "start a fiber of a fabric's yarn with --"),
])
def test_a_bad_fabric_line_is_named(text, message):
    from tariffatlas.customs import yarn_suppliers
    with pytest.raises(yarn_suppliers.SupplierError, match=message):
        yarn_suppliers.read_suppliers(text)


# -- The fabric's own rule --------------------------------------------------------------------------------------------

def test_shirting_woven_in_korea_from_yarn_of_us_cotton_is_originating_and_of_indian_cotton_is_not(store):
    from tariffatlas.customs import fabric_suppliers
    us = fabric_suppliers.trace(store.book, fabric(SHIRTING + "- 5205.26.00, Korea, combed cotton yarn, 0.25 kg\n"
                                                              "-- 5201.00.18, United States, raw cotton, 0.25 kg"),
                                "KORUS", 4.5)
    assert (us.originating, us.basis, us.outside) == (True, "traced", [])
    (yarn,) = us.yarns
    assert (yarn.originating, yarn.basis, yarn.rule.printed) == (True, "traced", "52.01-52.07")
    assert (us.rule.printed, us.rule.chapter, us.way.forward) == ("52.08-52.12", "52", "yarn")
    assert us.rule.text.startswith("A change to heading 52.08 through 52.12 from any heading outside that group, "
                                   "except from heading 51.06 through 51.10, 52.05 through 52.06")
    assert us.why == ("originating: woven in Korea; every yarn is originating; it meets the rule of 52.08-52.12 "
                      "(Annex 4-A)")
    india = fabric_suppliers.trace(store.book, fabric(SHIRTING + "- 5205.26.00, Korea, combed cotton yarn, 0.25 kg\n"
                                                                 "-- 5201.00.18, India, raw cotton, 0.25 kg"),
                                   "KORUS", 4.5)
    assert (india.originating, [y.supplier.code for y in india.outside]) == (False, ["52052600"])
    assert india.yarns[0].why.endswith("it does not meet the rule of 52.01-52.07 (Annex 4-A)")
    assert "combed cotton yarn (5205.26.00), spun in Korea, non-originating (its fibers): does not make the change; " \
           "the rule excepts 52.05 to 52.06." in india.lines
    assert any("100.00% of the 0.25 kg" in l and "more than 7%" in l for l in india.lines)
    assert india.why == ("non-originating: woven in Korea; its non-originating yarns: combed cotton yarn (5205.26.00) "
                         "spun in Korea; it does not meet the rule of 52.08-52.12 (Annex 4-A)")


def test_a_few_foreign_yarns_are_forgiven_by_weight_at_7_percent_under_korus_and_10_under_cafta_dr(store):
    from tariffatlas.customs import fabric_suppliers
    block = (SHIRTING + "- 5205.26.00, Korea, combed cotton yarn, 0.235 kg\n-- 5201.00.18, United States, raw cotton\n"
             "- 5205.26.00, Korea, combed cotton yarn for the selvedge, 0.015 kg\n-- 5201.00.18, India, raw cotton")
    six = fabric_suppliers.trace(store.book, fabric(block), "KORUS", 4.5)
    assert [y.originating for y in six.yarns] == [True, False]
    assert six.originating and any("6.00% of the 0.25 kg" in l and "no more than 7%" in l for l in six.lines)
    eight = block.replace("0.235", "0.23").replace("0.015", "0.02")
    assert not fabric_suppliers.trace(store.book, fabric(eight), "KORUS", 4.5).originating
    honduras = fabric_suppliers.trace(store.book, fabric(eight.replace("Korea", "Honduras")), "CAFTA-DR", 4.5)
    assert honduras.originating and any("8.00% of the 0.25 kg" in l and "no more than 10%" in l for l in honduras.lines)


def test_a_typed_yarn_is_taken_as_typed_and_a_fabric_or_yarn_made_outside_the_parties_never_originates(store):
    from tariffatlas.customs import fabric_suppliers, yarn_suppliers
    typed = fabric_suppliers.trace(store.book, fabric(SHIRTING + "- 5205.26.00, Korea, combed cotton yarn, "
                                                                 "originating, 0.25 kg"), "KORUS")
    assert (typed.originating, typed.yarns[0].basis, typed.typed_yarns) == (True, "typed", typed.yarns)
    assert typed.why.endswith("; combed cotton yarn (5205.26.00) typed, not traced")
    assert typed.yarns[0].why == ("originating as typed: spun in Korea; no fibers were given, so its own rule is not "
                                  "applied")
    # Spun in China: non-originating, whatever was typed, and no fibers are needed to say so.
    china = fabric_suppliers.trace(store.book, fabric(SHIRTING + "- 5205.26.00, China, combed cotton yarn, "
                                                                 "originating, 0.25 kg"), "KORUS")
    assert (china.yarns[0].originating, china.yarns[0].basis, china.originating) == (False, "traced", False)
    woven = fabric_suppliers.trace(store.book, fabric("5208.21.40, Viet Nam, cotton shirting\n"
                                                      "- 5205.26.00, Korea, yarn, originating"), "KORUS")
    assert (woven.originating, woven.trace, woven.made_in_party) == (False, None, False)
    assert woven.why.startswith("non-originating: woven in Viet Nam, outside the territory of the Parties (Korea, "
                                "United States)")
    with pytest.raises(yarn_suppliers.SupplierError, match="write originating or non-originating at the end of the "
                                                           "line of combed cotton yarn"):
        fabric_suppliers.trace(store.book, fabric(SHIRTING + "- 5205.26.00, Korea, combed cotton yarn"), "KORUS")
    with pytest.raises(yarn_suppliers.SupplierError, match="list the yarns of cotton shirting"):
        fabric_suppliers.trace(store.book, fabric(SHIRTING), "KORUS")


def test_every_fabric_rule_is_read_by_sql_from_the_stored_rules(store):
    """The rule each trace takes is the row of fta_origin_rules tariff_book's SQL returns for the fabric's code."""
    from tariffatlas.customs import fabric_suppliers
    for agreement, code, rule, forward in (("KORUS", "5208.21.40", "52.08-52.12", "yarn"),
                                           ("CAFTA-DR", "5208.21.40", "52.08-52.12", "yarn"),
                                           ("KORUS", "6006.21.90", "60.01-60.06", "fiber"),
                                           ("CAFTA-DR", "6006.21.90", "60.03-60.06", "fiber"),
                                           ("KORUS", "5512.11.00", "55.12-55.16", "yarn")):
        found = fabric_suppliers.trace(store.book, fabric("%s, United States, fabric\n- 5205.26.00, China, yarn"
                                                          % code), agreement)
        assert (found.rule.printed, found.way.forward) == (rule, forward)
        assert [r.printed for r in store.book.origin_rules(code, agreement)] == [rule]


# -- The good's rule takes the fabric's origin -------------------------------------------------------------------------

def test_the_korean_shirt_of_us_cotton_meets_its_rule_and_of_indian_cotton_fails(store):
    from tariffatlas.web.origin_pages import KOREA_FABRIC_EXAMPLE, KOREA_FABRIC_INDIA_EXAMPLE
    result = page(store, KOREA_FABRIC_EXAMPLE)
    (found,) = result["bought_in"].fabrics
    assert (found.originating, found.basis, result["bought_in"].found) == (True, "traced", [])
    assert result["materials"] == [] and result["shift"].materials == []
    assert (result["costs"].non_originating, result["costs"].originating) == (0.0, 7.0)
    assert (result["shift"].rules[0].rule.printed, result["shift"].verdict) == ("6205.20-6205.30", "meets")
    result = page(store, KOREA_FABRIC_INDIA_EXAMPLE)
    assert result["bought_in"].fabrics[0].originating is False
    assert (result["costs"].non_originating, result["costs"].originating) == (4.5, 2.5)
    (way,) = result["shift"].rules[0].results
    assert way.checks[0].passes is False and "the rule excepts 52.04 to 52.12" in way.checks[0].reason
    assert any("100.00% of the 0.25 kg" in l and "more than 7%" in l for l in way.lines)
    assert result["shift"].verdict == "fails"


def test_a_fabric_marked_originating_is_overruled_by_its_supplier_and_stands_without_one(store):
    from tariffatlas.web.origin_pages import KOREA_FABRIC_EXAMPLE, KOREA_FABRIC_INDIA_EXAMPLE
    marked = KOREA_FABRIC_EXAMPLE["materials"] + ", originating"
    result = page(store, KOREA_FABRIC_INDIA_EXAMPLE, materials=marked)
    (found,) = result["bought_in"].fabrics
    assert (found.ticked, found.originating) == (True, False)
    assert found.why.endswith("; marked originating, which its supplier's yarns do not bear out")
    assert result["shift"].verdict == "fails"
    result = page(store, KOREA_FABRIC_EXAMPLE, materials=marked, suppliers="")
    assert (result["bought_in"].fabrics, result["bought_in"].typed[0].basis) == ([], "typed")
    assert result["shift"].verdict == "meets"
    result = page(store, KOREA_FABRIC_EXAMPLE, suppliers=KOREA_FABRIC_EXAMPLE["suppliers"].replace("5208.21.40",
                                                                                                   "5208.22.40"))
    assert result["supplier_note"].startswith("No material of the good has the code of bleached cotton shirting from "
                                              "a Korean mill (5208.22.40)")
    assert result["shift"].verdict == "fails"


def test_the_page_shows_each_fabric_its_yarns_and_its_rule(browser):
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import KOREA_FABRIC_INDIA_EXAMPLE
    html = browser.text("/origin?" + urlencode(KOREA_FABRIC_INDIA_EXAMPLE))
    assert "Bought-in fabrics: is each itself originating?" in html
    assert "combed cotton yarn (5205.26.00), spun in Korea: non-originating (its fibers)" in html
    assert "the rule of 52.08-52.12 applied to its yarns" in html
    assert "combed cotton yarn (5205.26.00), a yarn of bleached cotton shirting from a Korean mill (5208.21.40): the " \
           "rule of 52.01-52.07 applied to its fibers" in html
    assert "Bought-in yarns: is each itself originating?" not in html


# -- A set whose goods carry their own supplier blocks -----------------------------------------------------------------

def test_the_guatemalan_set_flips_from_typed_to_traced_when_the_gloves_are_traced_through_their_fabric(store):
    from tariffatlas.web.origin_pages import (GUATEMALA_SET_INDIA_EXAMPLE, GUATEMALA_SET_TRACED_EXAMPLE,
                                              GUATEMALA_SET_TYPED_EXAMPLE)
    typed = page(store, GUATEMALA_SET_TYPED_EXAMPLE)["set"]
    scarf, gloves = typed.goods
    assert (scarf.basis, gloves.basis, gloves.originating) == ("traced", "typed", True)
    assert (typed.basis, typed.originates, typed.share) == ("some goods typed", True, 0.0)
    traced = page(store, GUATEMALA_SET_TRACED_EXAMPLE)["set"]
    gloves = traced.goods[1]
    assert (gloves.basis, gloves.originating, traced.basis, traced.originates) == (
        "traced", True, "every good traced", True)
    (cloth,) = gloves.bought.fabrics
    assert (cloth.originating, cloth.rule.printed, cloth.way.forward) == (True, "60.03-60.06", "fiber")
    assert gloves.bought.tested == [] and gloves.way.checks == []
    assert gloves.why == ("originating: it meets the rule of 61.13-61.17 (Annex 4.1); its fabric knitted cotton fabric "
                          "from a Guatemalan mill (6006.21.90) found originating by its supplier's yarns")
    india = page(store, GUATEMALA_SET_INDIA_EXAMPLE)["set"]
    gloves = india.goods[1]
    assert (gloves.basis, gloves.originating, gloves.bought.fabrics[0].originating) == ("traced", False, False)
    (way,) = gloves.trace.rules[0].results
    assert way.shares[0][1:] == (0.045, pytest.approx(90.0))
    assert (india.non_originating, india.share, india.originates) == (1.4, pytest.approx(14.0), False)
    assert india.lines[-1] == ("The non-originating goods are worth $1.40, 14.00% of the adjusted value of the set, "
                               "$10 (the goods' values added): more than 10%, so the set does not originate.")


def test_set_supplier_lines_are_named_by_their_line_in_the_set(store):
    from tariffatlas.customs import korus_textiles
    from tariffatlas.web.origin_pages import GUATEMALA_SET_TRACED_EXAMPLE
    goods = korus_textiles.read_set(GUATEMALA_SET_TRACED_EXAMPLE["set_goods"])
    (cloth,) = goods[1].suppliers
    assert (cloth.line, cloth.yarns[0].line, cloth.yarns[0].fibers[0].line) == (5, 6, 7)
    with pytest.raises(korus_textiles.SetError, match="Set line 7: a fiber of a fabric's yarn"):
        korus_textiles.read_set(GUATEMALA_SET_TRACED_EXAMPLE["set_goods"].replace("> - 5205", "> 5205"))
    with pytest.raises(korus_textiles.SetError, match="Set line 1: a supplier line"):
        korus_textiles.read_set("> 6006.21.90, Guatemala, fabric")
    with pytest.raises(korus_textiles.SetError, match="Set line 2: the supplier lines under knitted cotton gloves"):
        korus_textiles.read_set("6116.92.64, 1.40, knitted cotton gloves, originating\n> 6006.21.90, Guatemala")
    unmatched = GUATEMALA_SET_TRACED_EXAMPLE["set_goods"].replace("> 6006.21.90", "> 6006.22.90")
    with pytest.raises(korus_textiles.SetError, match="Set line 5: no material of knitted cotton gloves"):
        korus_textiles.assess_set(store.book, korus_textiles.read_set(unmatched), None, "CAFTA-DR", True)


def test_the_page_shows_the_set_good_s_fabric_trace(browser):
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import GUATEMALA_SET_INDIA_EXAMPLE
    html = browser.text("/origin?" + urlencode(GUATEMALA_SET_INDIA_EXAMPLE))
    assert ("knitted cotton gloves (6116.92.64): knitted cotton fabric from a Guatemalan mill (6006.21.90), "
            "non-originating by its supplier (the rule of 60.03-60.06)") in html
    assert "cotton yarn (5205.12.10), spun in Guatemala: non-originating: spun in Guatemala" in html


# -- The dbt seed gains the fabric rules used ---------------------------------------------------------------------------

def test_the_seed_holds_the_fabric_rules_used_each_a_stored_rule_row(store):
    import csv
    import yarn_traces
    with open(yarn_traces.SEED, newline="", encoding="utf-8") as handle:
        committed = list(csv.DictReader(handle))
    assert committed == [{k: str(v) for k, v in row.items()} for row in yarn_traces.rows(store)]
    fabrics = [(r["trace_case"], r["code"], r["agreement"], r["rule"], r["forward"], r["materials_outside"],
                r["originating"]) for r in committed if r["stage"] == "fabric"]
    assert fabrics == [
        ("korea_shirting_us_cotton", "52082140", "KORUS", "673", "yarn", "", "1"),
        ("korea_shirting_indian_cotton", "52082140", "KORUS", "673", "yarn", "52052600:Korea", "0"),
        ("guatemala_set_us_cotton", "60062190", "CAFTA-DR", "424", "fiber", "", "1"),
        ("guatemala_set_indian_cotton", "60062190", "CAFTA-DR", "424", "fiber", "52051210:Guatemala", "0")]
    under = [(r["trace_case"], r["code"], r["of_fabric"], r["originating"]) for r in committed if r["of_fabric"]]
    assert under == [("korea_shirting_us_cotton", "52052600", "52082140", "1"),
                     ("korea_shirting_indian_cotton", "52052600", "52082140", "0"),
                     ("guatemala_set_us_cotton", "52051210", "60062190", "1"),
                     ("guatemala_set_indian_cotton", "52051210", "60062190", "0")]
    with open(yarn_traces.SEEDS / "fta_origin_rules.csv", newline="", encoding="utf-8") as handle:
        stored = {(r["agreement"], r["rule"], r["way"]): r for r in csv.DictReader(handle)}
    for row in committed:
        rule = stored[(row["agreement"], row["rule"], row["way"])]
        assert (rule["first"], rule["last"], rule["rule_text"], rule["forward"]) == (
            row["rule_first"], row["rule_last"], row["rule_text"], row["forward"])
        assert "50" <= rule["chapter"] <= ("60" if row["stage"] == "fabric" else "55")


# -- The workbook: a Fabric suppliers sheet of formulas over the Suppliers sheet ----------------------------------------

def workbook(store, example, **changes):
    import io
    from openpyxl import load_workbook
    from tariffatlas.customs import origin_workbook
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, page(store, example, **changes))))


def test_the_fabric_suppliers_sheet_gives_the_page_s_verdicts_by_formula(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import FABRIC_EXAMPLES
    # (verdict, fabrics counted as originating, VNM, VOM) of each worked shirt.
    for example, (verdict, counted, vnm, vom) in zip(FABRIC_EXAMPLES, [("meets", 1, 0.0, 7.0),
                                                                       ("does not meet", 0, 4.5, 2.5)]):
        book = workbook(store, example)
        assert book.sheetnames[-3:] == ["Suppliers", "Fabric suppliers", "Sources"]
        calc = Evaluator(book)
        assert (calc.name("Verdict"), calc.name("Fabrics_originating"), calc.name("Suppliers_originating")) == (
            verdict, counted, 0)
        assert (calc.name("Non_originating_total"), calc.name("Originating_total")) == (
            pytest.approx(vnm), pytest.approx(vom))
        assert calc.name("Fabric_weight_percent") == pytest.approx(0.07)
    # Indian cotton: the yarn is row 8 of the Suppliers sheet, its fiber row 12; the fabric row 8 of the Fabric
    # suppliers sheet, its yarn row 12, read from the Suppliers sheet's row 8.
    calc = Evaluator(workbook(store, FABRIC_EXAMPLES[1]))
    assert [calc.value("Suppliers", "%s8" % c) for c in "CDEFJKMOP"] == ["52052600", 1, "Korea", 1, 1,
                                                                         pytest.approx(0.25), 0, "traced", 0]
    assert [calc.value("Fabric suppliers", "%s8" % c) for c in "DEFHIJKLNO"] == [
        "Korea", 1, 0.25, 1, 1, pytest.approx(0.25), 0, 0, "traced", 0]
    assert [calc.value("Fabric suppliers", "%s12" % c) for c in "ACDEFGHIJ"] == [1, "52052600", 8, 0, 0.25, 0, 1,
                                                                                 pytest.approx(0.25), 0]


def test_a_reviewer_who_changes_where_the_cotton_was_grown_changes_the_yarn_the_fabric_and_the_shirt(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import FABRIC_EXAMPLES
    calc = Evaluator(workbook(store, FABRIC_EXAMPLES[1]))
    assert calc.value("Suppliers", "D12") == "India"
    calc.set("Suppliers", "D12", "United States")
    assert (calc.value("Suppliers", "P8"), calc.value("Fabric suppliers", "O8"), calc.value("Origin check", "E16"),
            calc.name("Verdict")) == (1, 1, 1, "meets")
    # Woven in Viet Nam: not originating whatever its yarns.
    calc = Evaluator(workbook(store, FABRIC_EXAMPLES[0]))
    calc.set("Fabric suppliers", "D8", "Viet Nam")
    assert (calc.value("Fabric suppliers", "O8"), calc.name("Verdict")) == (0, "does not meet")
    # A second yarn's weight: 0.0175 kg of the 0.25 kg fabric failing is 7.00%, within KORUS's 7% exactly.
    calc = Evaluator(workbook(store, FABRIC_EXAMPLES[1]))
    calc.set("Suppliers", "G8", 0.0175)
    assert (calc.value("Fabric suppliers", "J8"), calc.value("Fabric suppliers", "O8")) == (pytest.approx(0.0175), 1)
    calc.set("Suppliers", "G8", 0.018)
    assert calc.value("Fabric suppliers", "O8") == 0


def test_a_typed_yarn_of_a_fabric_is_typed_on_the_suppliers_sheet_and_the_sources_quote_both_rules(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import KOREA_FABRIC_EXAMPLE
    typed = KOREA_FABRIC_EXAMPLE["suppliers"].split("\n- ")[0] + "\n- 5205.26.00, Korea, combed cotton yarn, 0.25 kg, " \
                                                                 "originating"
    calc = Evaluator(workbook(store, KOREA_FABRIC_EXAMPLE, suppliers=typed))
    assert [calc.value("Suppliers", "%s8" % c) for c in "DMNOP"] == [0, "", 1, "typed", 1]
    assert (calc.value("Fabric suppliers", "O8"), calc.name("Verdict")) == (1, "meets")
    book = workbook(store, KOREA_FABRIC_EXAMPLE)
    sources = {row[0].value: row[1].value for row in book["Sources"].iter_rows(min_row=3) if row[0].value}
    assert sources["Rule of the fabric bleached cotton shirting from a Korean mill (5208.21.40)"].startswith(
        "Annex 4-A, rule of 52.08-52.12, way 1: “A change to heading 52.08 through 52.12 from any heading outside")
    assert sources["  rule of its yarn combed cotton yarn (5205.26.00)"].startswith(
        "Annex 4-A, rule of 52.01-52.07, way 1: “A change to heading 52.01 through 52.07 from any other chapter")


def test_the_set_workbook_counts_the_gloves_as_their_fabric_trace_finds_them(store):
    from formula_evaluator import Evaluator
    from tariffatlas.web.origin_pages import FABRIC_SET_EXAMPLES
    for example, verdict in zip(FABRIC_SET_EXAMPLES, ("originates", "originates", "does not originate")):
        calc = Evaluator(workbook(store, example))
        assert calc.name("Set_verdict") == verdict


# -- The brief: a slide of the bought-in fabrics ------------------------------------------------------------------------

def fabric_slide(browser, example):
    import io
    from urllib.parse import urlencode
    from pptx import Presentation
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200
    for slide in Presentation(io.BytesIO(response.data)).slides:
        if slide.shapes.title is not None and slide.shapes.title.text.startswith("Bought-in fabrics"):
            (table,) = [[[c.text for c in row.cells] for row in s.table.rows] for s in slide.shapes if s.has_table]
            text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
            return slide.shapes.title.text, table, text, slide.notes_slide.notes_text_frame.text
    return None


def test_the_brief_has_a_slide_of_the_bought_in_fabrics(browser):
    from tariffatlas.web.origin_pages import KOREA_FABRIC_EXAMPLE, KOREA_FABRIC_INDIA_EXAMPLE, KOREA_YARN_EXAMPLE
    title, table, text, notes = fabric_slide(browser, KOREA_FABRIC_INDIA_EXAMPLE)
    assert title == "Bought-in fabrics: 0 of 1 counted as originating"
    assert table[0] == ["Bought-in fabric", "Woven or knit in", "Its yarns", "Its rule", "Found by", "Counted as"]
    assert table[1] == ["bleached cotton shirting from a Korean mill (5208.21.40)", "Korea",
                        "combed cotton yarn (5205.26.00), spun in Korea: non-originating (its fibers)", "52.08-52.12",
                        "its supplier", "non-originating"]
    assert "With these fabrics, the good does not meet the rule of 6205.20.20." in text
    assert "combed cotton yarn (5205.26.00): rule of 52.01-52.07 (KORUS Annex 4-A)" in notes
    title, _, text, _ = fabric_slide(browser, KOREA_FABRIC_EXAMPLE)
    assert title == "Bought-in fabrics: 1 of 1 counted as originating"
    assert "With these fabrics, the good meets the rule of 6205.20.20." in text
    assert fabric_slide(browser, KOREA_YARN_EXAMPLE) is None

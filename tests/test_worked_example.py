"""Every amount in docs/WORKED_EXAMPLE_SHIPMENT.md is recomputed here."""
import re

import pytest

from dataclasses import replace

from tariffatlas.customs import drawback, rates
from tariffatlas.customs.entry import Entry, assess
from tariffatlas.customs.valuation import Sale, customs_value, total
from tariffatlas.paths import ROOT

DOC = (ROOT / "docs" / "WORKED_EXAMPLE_SHIPMENT.md").read_text(encoding="utf-8")
SALE = Sale(price=48000, terms="CIF", freight=2400, insurance=180, assists=1500)


def section(letter):
    body = re.search(r"^## %s\. .*?(?=^## )" % letter, DOC, re.S | re.M).group(0)
    rows = re.findall(r"^\| ([^|]+?) \| [^|]+ \| ([\d,]+\.\d\d) \|$", body, re.M)
    return {label: float(amount.replace(",", "")) for label, amount in rows}


def computed(result):
    out = {"Entered value": result.entered_value, "Duty and fees owed": result.owed,
           "Landed cost": result.landed_cost}
    for step in result.steps:
        label = step.label.split(",")[0].split(" (")[0]
        out["Heading " + label if label.startswith("9903") else label] = step.amount
    return out


def case(letter):
    entry = Entry("CHN", SALE, rates.parse("2.4¢/kg + 5%"), quantity=8000)
    return {"A": entry, "B": replace(entry, origin="JPN"), "C": replace(entry, product_lists=("9903.82.02",)),
            "D": replace(entry, sale=replace(SALE, first_sale=40000)),
            "G": replace(entry, filing="manual", conveyance="vessel", food=True),
            "F": Entry("CHN", Sale(price=2200, freight=150), rates.parse("5%"), transport="air",
                       entry_type="informal automated")}[letter]


@pytest.mark.parametrize("letter,lines", [("A", 7), ("B", 3), ("C", 4), ("D", 7), ("F", 6), ("G", 6)])
def test_the_tables_are_what_the_program_computes(store, letter, lines):
    results, printed = computed(assess(store, case(letter))), section(letter)
    assert len(printed) == lines
    for label, amount in printed.items():
        assert results[label] == pytest.approx(amount, abs=0.005), label


def test_the_cif_paragraph():
    cif = total(customs_value(SALE, "CIF"))
    assert cif == 49500 and "start from 49,500" in DOC
    assert "%.2f%%" % (5 * cif / 46920) == "5.27%" and "= 5.27%" in DOC


def test_the_drawback_table(store):
    body = re.search(r"^## E\. .*?(?=^## )", DOC, re.S | re.M).group(0)
    printed = {label: [float(a.replace(",", "")) for a in amounts] for label, *amounts in
               re.findall(r"^\| ([^|]+?) \| [^|]+ \| ([\d,]+\.\d\d) \| ([\d,]+\.\d\d) \| ([\d,]+\.\d\d) \|$",
                          body, re.M)}
    result = assess(store, case("C"))
    china = {"2026-06960 (13)(a)", "2026-06960 (13)(b)", "2026-06960 (13)(d)"}
    for column, (kind, declared) in enumerate((("unused", ()), ("manufacturing", ()), ("manufacturing", china))):
        refunds = drawback.refunds(result, store.programs, 0.4, kind, None, declared)
        assert {r.label.split(",")[0].split(" (")[0]: r.refunded for r in refunds} == {
            label.replace("Heading ", ""): amounts[column] for label, amounts in printed.items()}


def test_the_savings_sentences(store):
    first, last = assess(store, case("D")), assess(store, case("A"))
    assert "%.2f" % (last.owed - first.owed) == "974.04" and "saves 8,624.18 - 7,650.14 = 974.04" in DOC
    formal = assess(store, replace(case("F"), entry_type="formal"))
    assert "%.2f" % (formal.owed - assess(store, case("F")).owed) == "31.81" and "saves $31.81" in DOC


def test_the_fees_paragraph_of_case_g(store):
    from tariffatlas.customs import batch, fees
    assert "%.2f" % (fees.merchandise_processing(1000000) + fees.manual_surcharge(filing="manual")) == "675.01"
    rows = "".join("%s,CHN,48000,CIF,2400,180,1500,2.4¢/kg + 5%%,8000,ocean,manual,vessel,V-1\n" % r for r in "ABC")
    assessed, _ = batch.assess_file(store, "reference,origin,price,terms,freight,insurance,assists,rate,quantity,"
                                           "transport,filing,conveyance,arrival\n" + rows)
    charged = [s.amount for a in assessed for s in a.result.steps if s.per == "arrival"]
    assert charged == [3059.61, 0, 0] and "%.2f" % (3 * 3059.61) == "9178.83" and "3 x 3,059.61 = 9,178.83" in DOC
    assert (fees.inspection("truck", 61, True), fees.inspection("truck", 62, True)) == (0.60, 0)
    assert "61st crossing of the calendar year pays 870.60 - 60 x 14.50 = 0.60" in DOC

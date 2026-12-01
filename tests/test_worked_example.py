"""Every amount in docs/WORKED_EXAMPLE_SHIPMENT.md is recomputed here."""
import re

import pytest

from tariffatlas.customs import rates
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


@pytest.mark.parametrize("letter,origin,lists,lines", [
    ("A", "CHN", (), 7), ("B", "JPN", (), 3), ("C", "CHN", ("9903.82.02",), 4)])
def test_the_tables_are_what_the_program_computes(store, letter, origin, lists, lines):
    entry = Entry(origin, SALE, rates.parse("2.4¢/kg + 5%"), quantity=8000, product_lists=lists)
    results, printed = computed(assess(store, entry)), section(letter)
    assert len(printed) == lines
    for label, amount in printed.items():
        assert results[label] == pytest.approx(amount, abs=0.005), label


def test_the_cif_paragraph():
    cif = total(customs_value(SALE, "CIF"))
    assert cif == 49500 and "start from 49,500" in DOC
    assert "%.2f%%" % (5 * cif / 46920) == "5.27%" and "= 5.27%" in DOC

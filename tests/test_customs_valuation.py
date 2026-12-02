import pytest

from tariffatlas.customs.valuation import (Sale, ValuationError, customs_value,
                                           delivered_cost_before_duty, total)


def value(basis="FOB", **fields):
    return total(customs_value(Sale(**fields), basis))


def test_fob_sale_by_hand():
    """10,000 + 300 packing + 500 assists = 10,800; freight 900 counts only on the CIF basis."""
    sale = dict(price=10000, packing=300, assists=500, freight=900, insurance=100)
    assert value(**sale) == 10800
    assert value("CIF", **sale) == 11800


def test_the_same_goods_have_the_same_customs_value_under_every_term():
    fob = dict(price=10000, terms="FOB", freight=900, insurance=100)
    cfr = dict(price=10900, terms="CFR", freight=900, insurance=100)
    cif = dict(price=11000, terms="CIF", freight=900, insurance=100)
    for basis, expected in (("FOB", 10000), ("CIF", 11000)):
        assert {value(basis, **s) for s in (fob, cfr, cif)} == {expected}
    assert {delivered_cost_before_duty(Sale(**s)) for s in (fob, cfr, cif)} == {11000}


def test_exw_inland_freight_counts_for_cif_and_not_for_fob():
    sale = dict(price=9700, terms="EXW", inland_freight=300, freight=900, insurance=100)
    assert value(**sale) == 9700 and value("CIF", **sale) == 11000
    assert delivered_cost_before_duty(Sale(**sale)) == 11000


@pytest.mark.parametrize("field", ["packing", "selling_commission", "assists", "royalties", "proceeds"])
def test_each_addition_raises_the_value_dollar_for_dollar(field):
    assert value(price=100, **{field: 7}) == 107


def test_the_cif_value_is_never_below_the_fob_value():
    for terms in ("EXW", "FOB", "CFR", "CIF"):
        sale = dict(price=1000, terms=terms, freight=50, insurance=5, inland_freight=10)
        assert value("CIF", **sale) >= value("FOB", **sale)


@pytest.mark.parametrize("fields,message", [
    (dict(price=0), "more than zero"), (dict(price=float("nan")), "more than zero"),
    (dict(price=10, terms="XYZ"), "Unknown sale terms"),
    (dict(price=10, terms="DDP"), "contains the duty"), (dict(price=10, freight=-1), "Freight cannot be negative")])
def test_wrong_sales_are_refused(fields, message):
    with pytest.raises(ValuationError, match=message):
        Sale(**fields)


def test_freight_larger_than_a_cif_price_is_refused():
    with pytest.raises(ValuationError, match="larger than the price"):
        customs_value(Sale(price=100, terms="CIF", freight=200))


def test_first_sale_replaces_the_price_and_keeps_the_additions():
    """The middleman paid 40,000; the importer pays 48,000 CIF with 2,580 of freight and insurance inside.
    First-sale value 40,000 + 1,500 assists = 41,500, against 46,920 on the last sale."""
    sale = dict(price=48000, terms="CIF", freight=2400, insurance=180, assists=1500)
    assert value(**sale) == 46920
    assert value(first_sale=40000, **sale) == 41500


def test_a_cif_country_ignores_the_first_sale():
    sale = dict(price=48000, terms="CIF", freight=2400, insurance=180)
    assert value("CIF", first_sale=40000, **sale) == value("CIF", **sale) == 48000


@pytest.mark.parametrize("first_sale,message", [(0, "more than zero"), (45420, "would not lower")])
def test_a_first_sale_that_cannot_be_used_is_refused(first_sale, message):
    with pytest.raises(ValuationError, match=message):
        value(price=48000, terms="CIF", freight=2400, insurance=180, first_sale=first_sale)

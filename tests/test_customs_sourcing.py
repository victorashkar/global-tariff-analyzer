from dataclasses import replace

import pytest

from tariffatlas.customs import rates, sourcing
from tariffatlas.customs.entry import Entry, assess
from tariffatlas.customs.valuation import Sale


def shipment(**fields):
    return Entry("CHN", Sale(price=10000), rates.parse("4%"), transport="air", **fields)


def test_origins_are_ranked_by_what_they_owe_by_hand(store):
    """Fee 34.64 everywhere. China 4% + 12.5 = 1,650; Japan 12.5% in all = 1,250; Albania 4% = 400."""
    rows = sourcing.compare(store, shipment(), ["CHN", "JPN", "ALB"])
    assert [(origin, result.owed) for origin, result, _ in rows] == [
        ("ALB", 434.64), ("JPN", 1284.64), ("CHN", 1684.64)]


def test_the_goods_cost_the_same_from_everywhere(store):
    rows = sourcing.compare(store, shipment(), ["CHN", "JPN", "ALB"])
    assert {result.goods_cost for _, result, _ in rows} == {10000}


def test_a_list_that_names_one_origin_is_reported_for_the_others(store):
    """Heading 9903.88.03 covers products of China."""
    rows = sourcing.compare(store, shipment(product_lists=("9903.88.03",)), ["JPN", "CHN"])
    assert rows[0][0] == "CHN" and rows[0][1].owed > 0
    assert rows[1][:2] == ("JPN", None) and "not a live product-list heading" in rows[1][2]


def test_repeated_origins_and_the_united_states_are_dropped(store):
    assert [r[0] for r in sourcing.compare(store, shipment(), ["CHN", "USA", "CHN"])] == ["CHN"]


def test_break_even_price_by_hand(store):
    """China's landed cost is 10,000 + 1,650 + 34.64 = 11,684.64. From Japan 1.125 p + fee = 11,684.64,
    with the fee 0.3464% of p above its floor: p = 11,684.64 / 1.128464 = 10,354.46."""
    china = assess(store, shipment())
    assert sourcing.break_even_price(store, shipment(), "JPN", china.landed_cost) == pytest.approx(10354.46, abs=1)


def test_the_break_even_price_really_breaks_even(store):
    sale = Sale(price=80000, terms="CIF", freight=4000, insurance=300)
    entry = Entry("CHN", sale, rates.parse("2¢/kg + 3%"), quantity=20000)
    target = assess(store, entry).landed_cost
    for origin in ("CHN", "JPN", "BRA", "ALB"):
        price = sourcing.break_even_price(store, entry, origin, target)
        again = assess(store, replace(entry, origin=origin, sale=replace(sale, price=price)))
        assert again.landed_cost == pytest.approx(target, abs=1)
    assert sourcing.break_even_price(store, entry, "CHN", target) == pytest.approx(80000, abs=1)


def test_an_impossible_target_has_no_break_even_price(store):
    assert sourcing.break_even_price(store, shipment(), "JPN", 10.0) is None


def test_deposits_stay_with_the_origin_under_the_order(store):
    """A 100% antidumping deposit on China adds 10,000; Japan's row and break-even price ignore it."""
    rows = dict((o, r) for o, r, _ in sourcing.compare(store, shipment(antidumping=1.0), ["CHN", "JPN"]))
    assert rows["CHN"].owed == pytest.approx(11684.64) and rows["JPN"].owed == pytest.approx(1284.64)
    target = rows["CHN"].landed_cost
    assert (sourcing.break_even_price(store, shipment(antidumping=1.0), "JPN", target)
            == sourcing.break_even_price(store, shipment(), "JPN", target))


def test_a_first_sale_stays_with_the_origin_of_its_producer(store):
    entry = Entry("CHN", Sale(price=10000, first_sale=8000), rates.parse("4%"), transport="air")
    rows = dict((o, r) for o, r, _ in sourcing.compare(store, entry, ["CHN", "JPN"]))
    assert rows["CHN"].entered_value == 8000 and rows["JPN"].entered_value == 10000
    assert sourcing.break_even_price(store, entry, "JPN", 11000) == sourcing.break_even_price(
        store, shipment(), "JPN", 11000)


def test_a_looked_up_rate_is_looked_up_again_for_a_column_2_origin(store):
    """Asses from Japan at 6.8%; from Russia the same code pays column 2, 15%."""
    from tariffatlas.customs.reading import read_entry
    from tariffatlas.customs.sourcing import from_origin
    entry = read_entry({"origin": "JPN", "price": "10000", "hts": "0101.30.00.00"}, store.book)
    russian = from_origin(entry, "RUS", store.book)
    assert russian.rate.ad_valorem == pytest.approx(0.15) and russian.schedule.column == "column 2"
    assert from_origin(entry, "VNM", store.book).rate.ad_valorem == pytest.approx(0.068)

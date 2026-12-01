from tariffatlas.customs import rates, sourcing
from tariffatlas.customs.entry import Entry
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

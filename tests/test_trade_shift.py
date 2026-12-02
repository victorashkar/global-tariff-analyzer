import pytest

from tariffatlas import diversion, trade_shift
from tariffatlas.store import US, WORLD


def test_markets_use_the_stored_tables(store):
    markets = dict(trade_shift.markets_for(store, "CHN", "additive", 10, 0.5)[0])
    row, world = store.table(US, "CHN").rows["Metals"], store.table(US, WORLD).rows["Metals"]
    metals = markets["Metals"]
    assert metals.target == row["import_kusd"] * 1000
    assert metals.target + metals.rest == pytest.approx(world["import_kusd"] * 1000)
    assert metals.extra == pytest.approx(0.05)
    average = (metals.target * metals.target_rate + metals.rest * metals.rest_rate) / (metals.target + metals.rest)
    assert average == pytest.approx(world["ahs_weighted"] / 100)


def test_no_country_sells_more_than_the_world_total(store):
    for iso3 in store.countries:
        if store.gap(US, iso3) is None:
            _, skipped = trade_shift.markets_for(store, iso3, "additive", 10, 1)
            assert not any("exceed" in why for _, why in skipped), iso3


def test_totals_are_the_sum_of_the_groups(store):
    result = trade_shift.run(store, "CHN", points=25)
    for method in diversion.METHODS:
        for field in ("target", "rest", "total"):
            assert result["totals"][method][field] == pytest.approx(sum(g[method][field] for g in result["groups"]))


def test_diversion_matters_more_for_a_big_supplier(store):
    """The single elasticity and CES agree for a small origin and part ways for a large one."""
    def gap(iso3):
        totals = trade_shift.run(store, iso3, points=25)["totals"]
        return 1 - totals["ces"]["target"] / totals["single"]["target"]
    assert gap("ALB") < 0.01 < gap("CHN")


def test_a_country_without_a_table_gives_the_reason(store):
    assert "no tariff averages" in trade_shift.run(store, "TWN")["problem"]


def test_every_origin_adds_up_and_loses_trade(store):
    result = trade_shift.every_origin(store)
    assert result["change"] == pytest.approx(sum(r["change"] for r in result["rows"]) + result["rest"]["change"])
    assert result["before"] == pytest.approx(store.table(US, WORLD).rows["All Products"]["import_kusd"] * 1000,
                                             rel=0.01)
    assert result["change"] < 0 and result["rows"][0]["heading"] is not None


def test_origins_without_a_duty_gain_when_buyers_switch_more_easily_than_they_stop(store):
    rows = trade_shift.every_origin(store)["rows"]
    free = [r for r in rows if r["heading"] is None and r["before"] > 1e9]
    assert free and all(r["change"] > 0 for r in free)


def test_with_nothing_covered_nothing_moves(store):
    result = trade_shift.every_origin(store, coverage=0)
    assert result["change"] == pytest.approx(0, abs=1) and all(abs(r["change"]) < 1 for r in result["rows"])


def test_canada_and_mexico_are_flagged_for_their_own_exceptions(store):
    assert {"CAN", "MEX"} <= set(trade_shift.every_origin(store)["own_exceptions"])

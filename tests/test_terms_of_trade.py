import math

import pytest

from tariffatlas.terms_of_trade import (INFINITE, TermsError, optimal_tariff, outcome,
                                        supply_from_pass_through)


def test_a_case_by_hand():
    """eta = eps = 1, t = 21%: p = 1.21^-0.5 = 1/1.1, P = 1.1, Q = 1/1.1.
    Revenue 0.21 / 1.21 = 0.173554. Terms of trade (1 - 1/1.1) / 1.1 = 0.082645.
    Importers lose ln 1.1 = 0.0953102, of which 0.1 / 1.1 = 0.0909091 is paying more: deadweight 0.0044011."""
    o = outcome(0.21, 1, 1)
    assert (o.seller_price, o.buyer_price, o.quantity) == (pytest.approx(1 / 1.1), pytest.approx(1.1),
                                                           pytest.approx(1 / 1.1))
    assert o.revenue == pytest.approx(0.173554, abs=1e-6)
    assert o.terms_of_trade == pytest.approx(0.082645, abs=1e-6)
    assert o.deadweight == pytest.approx(0.0044011, abs=1e-7)
    assert o.national_gain == pytest.approx(o.revenue - math.log(1.1))


def test_a_small_country_pays_all_of_the_tariff_and_always_loses():
    o = outcome(0.10, 2, INFINITE)
    assert o.seller_price == 1 and o.terms_of_trade == 0 and o.national_gain < 0
    assert optimal_tariff(INFINITE) == 0


@pytest.mark.parametrize("demand,supply", [(2.53, 5.0), (1.0, 2.0), (0.5, 10.0), (4.0, 1.5)])
def test_the_national_gain_peaks_at_one_over_the_supply_elasticity(demand, supply):
    grid = [i / 10000 for i in range(1, 15000)]
    best = max(grid, key=lambda t: outcome(t, demand, supply).national_gain)
    assert best == pytest.approx(optimal_tariff(supply), abs=2e-4)


@pytest.mark.parametrize("tariff", [0.05, 0.2, 0.5, 2.0])
def test_identities(tariff):
    o = outcome(tariff, 2.53, 4.0)
    assert o.revenue == pytest.approx((o.buyer_price - o.seller_price) * o.quantity)
    assert o.deadweight >= 0 and o.world_gain < 0
    assert o.foreign_loss >= o.terms_of_trade                 # sellers also lose on the sales that vanish


def test_pass_through_gives_the_supply_elasticity():
    """95% pass-through with eta = 2.53: eps = 0.95 x 2.53 / 0.05 = 48.07, so t* = 2.08%."""
    supply = supply_from_pass_through(0.95, 2.53)
    assert supply == pytest.approx(48.07) and optimal_tariff(supply) == pytest.approx(0.0208, abs=1e-4)
    o = outcome(0.10, 2.53, supply)
    assert math.log(o.buyer_price) / math.log(1.10) == pytest.approx(0.95)
    assert supply_from_pass_through(1, 2.53) == INFINITE


@pytest.mark.parametrize("call", [lambda: supply_from_pass_through(0, 2), lambda: outcome(0.1, 0, 1),
                                  lambda: outcome(-0.1, 2, 1), lambda: outcome(0.1, 2, -1)])
def test_unusable_inputs_are_refused(call):
    with pytest.raises(TermsError):
        call()

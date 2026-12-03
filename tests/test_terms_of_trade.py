import math

import pytest

from tariffatlas.terms_of_trade import (INFINITE, Side, TermsError, free_trade_patience, highest_discount_rate,
                                        optimal_tariff, outcome, patience_for_free_trade, supply_from_pass_through,
                                        trade_war)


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


def test_a_symmetric_trade_war_leaves_both_worse_off_than_free_trade():
    """Each gains by setting 1/eps whatever the other does, yet both lose when both do."""
    side = Side(demand=2.0, supply=4.0, imports=100.0)
    table = trade_war(side, side)
    t = optimal_tariff(4.0)
    free, home_only, partner_only, both = table[(0, 0)], table[(t, 0)], table[(0, t)], table[(t, t)]
    assert free == (0, 0)
    assert home_only[0] > free[0] and both[0] > partner_only[0]                 # dominant for home
    assert partner_only[1] > free[1] and both[1] > home_only[1]                 # and for the partner
    assert both[0] < 0 and both[1] < 0 and both[0] == pytest.approx(both[1])


def test_trade_war_by_hand():
    """Home alone at its optimum: home gains its national gain on 100; the partner loses the foreign loss on 100."""
    home, partner = Side(1.0, 1.0, 100.0), Side(1.0, INFINITE, 50.0)
    o = outcome(1.0, 1.0, 1.0)
    assert trade_war(home, partner)[(1.0, 0.0)] == (pytest.approx(100 * o.national_gain),
                                                    pytest.approx(-100 * o.foreign_loss))
    assert set(trade_war(home, partner, home_tariff=0.21)) == {(0, 0), (0.21, 0)}     # the partner's optimum is 0


def test_patience_for_free_trade_by_hand():
    """Cheating gains 3, the war costs 1 a year: 0 >= 3 + d(-1)/(1 - d) when d >= 3 / (3 + 1) = 0.75,
    which is a yearly discount rate of 1 / 0.75 - 1 = 33.3%."""
    assert patience_for_free_trade(3.0, -1.0) == 0.75
    assert highest_discount_rate(0.75) == pytest.approx(1 / 3)
    assert patience_for_free_trade(0.0, -1.0) == 0.0 and highest_discount_rate(0.0) == INFINITE
    assert patience_for_free_trade(3.0, 0.5) == INFINITE and highest_discount_rate(INFINITE) is None


def test_at_the_threshold_keeping_free_trade_and_cheating_are_worth_the_same():
    side = Side(demand=2.0, supply=4.0, imports=100.0)
    d, partner_d = free_trade_patience(side, side)
    assert d == partner_d
    t = optimal_tariff(4.0)
    war = trade_war(side, side)
    cheat = war[(t, 0.0)][0] + d / (1 - d) * war[(t, t)][0]
    assert cheat == pytest.approx(0.0, abs=1e-9)


def test_symmetric_patience_is_the_national_gain_over_the_foreign_loss():
    """Equal sides: cheating gains G = national gain, the war gives G - F a year, so d = G / F.
    eta = 2, eps = 4, t = 25%: p = 1.25^(-1/3) = 0.928318, G = 0.034129, F = (1 - p^5) / 5 = 0.062116, d = 0.549."""
    o = outcome(0.25, 2.0, 4.0)
    assert o.national_gain == pytest.approx(0.034129, abs=1e-6) and o.foreign_loss == pytest.approx(0.062116, abs=1e-6)
    d = free_trade_patience(Side(2.0, 4.0, 100.0), Side(2.0, 4.0, 100.0))[0]
    assert d == pytest.approx(o.national_gain / o.foreign_loss) and d == pytest.approx(0.5494, abs=1e-4)


def test_a_partner_with_no_tariff_to_answer_with_cannot_hold_free_trade_by_threat():
    """A small partner (infinite supply of your goods) has optimal tariff 0: cheating costs home nothing later."""
    home, partner = Side(2.0, 4.0, 100.0), Side(2.0, INFINITE, 100.0)
    assert free_trade_patience(home, partner) == (INFINITE, 0.0)

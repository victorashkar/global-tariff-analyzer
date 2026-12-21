import math

import pytest

from tariffatlas.terms_of_trade import (INFINITE, LINEAR, Side, TermsError, free_trade_patience,
                                        highest_discount_rate, is_credible, linear_outcome, optimal_tariff, outcome,
                                        patience_for_free_trade, punished, punishment_tariff,
                                        supply_from_pass_through, trade_war)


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


# Straight lines, worked on paper. Demand Q = 1 - (P - 1) and supply Q = 1 + (p - 1) (both elasticities 1), $1 of
# imports each way. A duty t splits evenly: sellers get 1 - t/2, buyers pay 1 + t/2, Q = 1 - t/2; trade stops at t = 2.
# Optimal duty (1 + 1) / (1 x (2 + 1)) = 2/3: Q = 2/3, terms of trade 1/3 x 2/3 = 2/9, deadweight 1/3 x 1/3 / 2 = 1/18,
# national gain T = 2/9 - 1/18 = 1/6. Sellers lose the trapezoid 1/3 x (1 + 2/3) / 2 = 5/18.
LINES = Side(demand=1.0, supply=1.0, imports=1.0, shape=LINEAR)


def test_straight_lines_by_hand():
    o = linear_outcome(2 / 3, 1.0, 1.0)
    assert (o.seller_price, o.buyer_price, o.quantity) == (pytest.approx(2 / 3), pytest.approx(4 / 3),
                                                           pytest.approx(2 / 3))
    assert o.terms_of_trade == pytest.approx(2 / 9) and o.deadweight == pytest.approx(1 / 18)
    assert o.national_gain == pytest.approx(1 / 6) and o.foreign_loss == pytest.approx(5 / 18)
    assert o.revenue == pytest.approx((o.buyer_price - o.seller_price) * o.quantity)
    assert (LINES.optimal, LINES.prohibitive) == (pytest.approx(2 / 3), pytest.approx(2.0))
    stopped = linear_outcome(5.0, 1.0, 1.0)                       # above the prohibitive duty, as at it
    assert stopped.quantity == pytest.approx(0) and stopped.foreign_loss == pytest.approx(0.5)


@pytest.mark.parametrize("demand,supply", [(1.0, 1.0), (2.0, 1.0), (0.5, 3.0)])
def test_the_straight_line_gain_peaks_at_its_optimal_duty(demand, supply):
    side = Side(demand, supply, 1.0, LINEAR)
    grid = [i / 10000 for i in range(1, int(side.prohibitive * 10000))]
    assert max(grid, key=lambda t: side.outcome(t).national_gain) == pytest.approx(side.optimal, abs=2e-4)


def test_straight_lines_refuse_a_supply_that_would_pay_sellers_below_zero():
    with pytest.raises(TermsError):
        linear_outcome(0.1, 1.0, 0.5)


def test_no_punishment_holds_no_free_trade():
    """At zero the 'war' is free trade with the cheater keeping its tariff: T every year, so cheating always pays."""
    point = punished(LINES, LINES, 0.0)
    assert point.against_home == 0 and point.home_patience == INFINITE and point.partner_patience == INFINITE


def test_the_optimal_punishment_gives_todays_patience():
    """d = T / F(t*) = (1/6) / (5/18) = 3/5."""
    point = punished(LINES, LINES, 1.0)
    assert point.home_patience == pytest.approx(0.6) and point.partner_patience == pytest.approx(0.6)
    assert (point.home_patience, point.partner_patience) == pytest.approx(free_trade_patience(LINES, LINES))
    constant = Side(2.0, 4.0, 100.0)
    assert punished(constant, constant, 1.0).home_patience == pytest.approx(0.549432552, abs=1e-9)


def test_twice_the_optimal_punishment_by_hand():
    """s = 4/3: sellers get 1 - 2/3 = 1/3, Q = 1/3, sellers lose 2/3 x (1 + 1/3) / 2 = 4/9; d = (1/6) / (4/9) = 3/8.
    The punisher's own gain at 4/3: terms of trade 2/3 x 1/3 = 2/9, deadweight 2/3 x 2/3 / 2 = 2/9, so 0: it gives up
    the 1/6 it would have at its optimal duty."""
    point = punished(LINES, LINES, 2.0)
    assert point.against_home == pytest.approx(4 / 3)
    assert point.home_patience == pytest.approx(3 / 8)
    assert point.partner_cost == pytest.approx(1 / 6)


def test_the_prohibitive_punishment_is_as_far_as_the_threat_goes():
    """At s = 2 trade stops: sellers lose the whole triangle 1 x 1 / 2, d = (1/6) / (1/2) = 1/3, and the punisher
    loses its buyers' whole triangle 1/2 as well: 1/6 + 1/2 = 2/3 against its optimal duty."""
    point = punished(LINES, LINES, 3.0)
    assert point.against_home == pytest.approx(2.0) and point.home_patience == pytest.approx(1 / 3)
    assert point.partner_cost == pytest.approx(2 / 3)
    beyond = punished(LINES, LINES, 4.0)                         # a harsher threat cannot stop more trade
    assert beyond.against_home == pytest.approx(2.0) and beyond.home_patience == pytest.approx(1 / 3)


def test_patience_falls_as_the_punishment_rises_up_to_the_prohibitive_tariff():
    """Demand elasticity 2, supply 1: optimal duty 3/5, trade stops at 3/2, which is 250% of the optimum."""
    side = Side(2.0, 1.0, 1.0, LINEAR)
    assert side.optimal == pytest.approx(0.6) and side.prohibitive == pytest.approx(1.5)
    shares = [i / 20 for i in range(0, 61)]
    patience = [punished(side, side, k).home_patience for k in shares]
    finite = [(k, d) for k, d in zip(shares, patience) if d != INFINITE]
    assert finite[0][0] > 0.5                                     # a mild threat holds nothing
    rising = [d for k, d in finite if k <= 2.5]
    assert all(a > b for a, b in zip(rising, rising[1:]))
    assert {round(d, 12) for k, d in finite if k >= 2.5} == {round(punished(side, side, 2.5).home_patience, 12)}
    assert punished(side, side, 3.0).against_home == pytest.approx(1.5)


def test_patience_falls_with_constant_elasticities_too():
    side = Side(2.0, 4.0, 100.0)
    patience = [punished(side, side, k / 10).home_patience for k in range(5, 31)]
    assert all(a > b for a, b in zip(patience, patience[1:]))
    assert punishment_tariff(Side(2.0, 0.05, 1.0), 3.0) == 10.0  # 3 x 1/0.05 = 6000%, capped at the model's 1000%


@pytest.mark.parametrize("share,credible", [(0.0, True), (0.5, True), (1.0, True), (1.01, False), (2.0, False)])
def test_a_punishment_is_credible_only_up_to_the_optimal_tariff(share, credible):
    """Above the optimum the punisher's own gain falls with every point (1/6 at 2/3, 0 at 4/3), so it would not
    carry the threat out."""
    point = punished(LINES, LINES, share)
    assert point.partner_credible is credible and point.home_credible is credible
    assert is_credible(LINES, punishment_tariff(LINES, share)) is credible
    assert (point.partner_cost > 0) is (share != 1.0)


def test_a_negative_punishment_is_refused():
    with pytest.raises(TermsError):
        punishment_tariff(LINES, -0.1)

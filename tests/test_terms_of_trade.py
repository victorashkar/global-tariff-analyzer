import math

import pytest

from tariffatlas.terms_of_trade import (INFINITE, Partner, Side, TermsError, discounted_years, free_trade_patience,
                                        highest_discount_rate, optimal_tariff, outcome, patience_for_free_trade,
                                        punishment_tariff, supply_from_pass_through, trade_war, yearly_game)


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


# The yearly game with chosen punishments and several partners. The cases below share eta = 2 and eps = 4 on both
# sides (optimal tariff 25%), where, per dollar of imports, the national gain at 25% is G = 0.034129 and the foreign
# loss F(25%) = 0.062116 (test_symmetric_patience_is_the_national_gain_over_the_foreign_loss).
EQUAL = Side(demand=2.0, supply=4.0, imports=100.0)


def test_one_partner_at_the_optimal_tariff_is_unchanged():
    """T = 100 G = 3.4129, W = 100 (G - F) = -2.7988: d = T / (T - W) = 3.4129 / 6.2116 = 0.5494, as before."""
    assert free_trade_patience(EQUAL, EQUAL, multiple=1, years=INFINITE) == free_trade_patience(EQUAL, EQUAL)
    game = yearly_game(2.0, [Partner("A", 4.0, 100.0, 100.0)], 2.0, 4.0)
    assert game.cheat_gain == pytest.approx(3.4129, abs=1e-4) and game.war_gain == pytest.approx(-2.7988, abs=1e-4)
    assert game.your_patience == pytest.approx(0.5494, abs=1e-4)
    assert game.your_patience == pytest.approx(game.cheat_gain / (game.cheat_gain - game.war_gain))
    assert game.rows[0].its_patience == pytest.approx(game.your_patience)


def test_a_punishment_at_twice_the_optimal_tariff_by_hand():
    """The punisher sets 2 x 25% = 50%. Sellers' price p = 1.5^(-2/6) = 0.873580, p^5 = 1.5^(-5/3) = 0.508762, so the
    punished country loses F(50%) = (1 - 0.508762) / 5 = 0.098248 per dollar. T = G = 0.034129 as before, W = G - F(50%)
    = -0.064119, and d = 0.034129 / (0.034129 + 0.064119) = 0.034129 / 0.098248 = 0.3474: rates up to 187.9% a year."""
    assert punishment_tariff(4.0, 2) == 0.5
    punished = outcome(0.5, 2.0, 4.0)
    assert punished.seller_price == pytest.approx(0.873580, abs=1e-6)
    assert punished.foreign_loss == pytest.approx(0.098248, abs=1e-6)
    d = free_trade_patience(EQUAL, EQUAL, multiple=2)
    assert d[0] == pytest.approx(0.3474, abs=1e-4) and d[0] == pytest.approx(0.034129 / 0.098248, abs=1e-5)
    assert highest_discount_rate(d[0]) == pytest.approx(1.879, abs=1e-3)
    game = yearly_game(2.0, [Partner("A", 4.0, 100.0, 100.0)], 2.0, 4.0, multiple=2)
    assert game.your_patience == pytest.approx(d[0]) and game.rows[0].it_punishes_at == 0.5
    # punishing above the optimal tariff costs the punisher: at 50% it gains 0.017524 a dollar a year, not 0.034129
    assert game.rows[0].its_gain_punishing == pytest.approx(1.7524, abs=1e-4)
    assert game.rows[0].its_gain_punishing < game.rows[0].its_gain


def test_a_three_year_punishment_by_hand():
    """Cheat once for T = 0.034129, then three years at W = -0.027988, then free trade again. Cheating is worth
    T + W (d + d^2 + d^3), so free trade holds when d + d^2 + d^3 >= T / -W = 0.034129 / 0.027988 = 1.21942.
    At d = 0.6131: 0.6131 + 0.3759 + 0.2305 = 1.2195. A punishment for ever needed only 0.5494."""
    d = free_trade_patience(EQUAL, EQUAL, years=3)[0]
    assert d == pytest.approx(0.6131, abs=1e-4)
    assert d + d ** 2 + d ** 3 == pytest.approx(0.034129 / 0.027988, abs=1e-4)
    assert discounted_years(d, 3) == pytest.approx(1.21942, abs=1e-4)
    assert yearly_game(2.0, [Partner("A", 4.0, 100.0, 100.0)], 2.0, 4.0, years=3).your_patience == pytest.approx(d)


def test_patience_with_a_limited_punishment_by_hand():
    """One year: d >= T / -W, so 3 against 4 needs 0.75. Two years: d + d^2 = 3/4 at d = 0.5. Three years:
    d + d^2 + d^3 = 7/8 at d = 0.5. When T / -W is at least the number of years, no d below 1 is enough."""
    assert patience_for_free_trade(3.0, -4.0, years=1) == pytest.approx(0.75)
    assert patience_for_free_trade(3.0, -4.0, years=2) == pytest.approx(0.5)
    assert patience_for_free_trade(7.0, -8.0, years=3) == pytest.approx(0.5)
    assert patience_for_free_trade(3.0, -1.0, years=3) == INFINITE
    assert patience_for_free_trade(3.0, -1.0, years=4) < 1
    with pytest.raises(TermsError):
        patience_for_free_trade(3.0, -1.0, years=2.5)


def test_two_partners_by_hand():
    """You (eta = 2) buy 60 from A (eps 4, your optimal tariff 25%) and 40 from B (eps 2, 50%), and sell them 60 and
    40; both buy your goods at eta = 2 and eps = 4. At 50% on B: p = 1.5^(-2/4) = 0.816497, Q = 1.224745^-2 = 0.666667,
    G_B = 0.088662 per dollar. Cheating on both: T = 60 x 0.034129 + 40 x 0.088662 = 2.0477 + 3.5465 = 5.5942.
    Both punish at 25%: you lose 100 x 0.062116 = 6.2116 a year, so W = 5.5942 - 6.2116 = -0.6174 and
    d = 5.5942 / 6.2116 = 0.9006. If B answered alone it could not hold you: its 6.2116 x 0.4 = 2.4846 is less
    than the 3.5465 your tariff on it gains you. A alone needs 0.5494, as one partner does."""
    a, b = Partner("A", 4.0, 60.0, 60.0), Partner("B", 2.0, 40.0, 40.0)
    assert outcome(0.5, 2.0, 2.0).national_gain == pytest.approx(0.088662, abs=1e-6)
    game = yearly_game(2.0, [a, b], 2.0, 4.0)
    assert game.cheat_gain == pytest.approx(5.5942, abs=1e-4) and game.war_gain == pytest.approx(-0.6174, abs=1e-4)
    assert game.your_patience == pytest.approx(0.9006, abs=1e-4)
    assert [r.your_tariff for r in game.rows] == [0.25, 0.5]
    assert game.rows[0].your_patience_alone == pytest.approx(0.5494, abs=1e-4)
    assert game.rows[1].your_patience_alone == INFINITE and game.your_patience_each_alone == INFINITE
    # each partner cheating on you alone: B gains 40 G = 1.3651 and your 50% punishment costs it 40 x F_B(50%)
    f_b = outcome(0.5, 2.0, 2.0).foreign_loss
    assert game.rows[1].its_patience == pytest.approx(0.034129 / (0.034129 - (0.034129 - f_b)), abs=1e-5)


def test_splitting_a_partner_in_two_changes_nothing():
    whole = yearly_game(2.53, [Partner("A", 5.0, 100.0, 80.0)], 1.04, 3.12, multiple=1.5, years=4)
    split = yearly_game(2.53, [Partner("A1", 5.0, 30.0, 24.0), Partner("A2", 5.0, 70.0, 56.0)], 1.04, 3.12,
                        multiple=1.5, years=4)
    assert split.your_patience == pytest.approx(whole.your_patience)


@pytest.mark.parametrize("years", [1, 3, 10, INFINITE])
def test_a_milder_punishment_raises_the_patience_free_trade_needs(years):
    """Each step down from 3 times the optimal tariff to a quarter of it raises the threshold, for any length;
    a longer punishment lowers it. At the optimal tariff for ever: half of it needs 0.9574, not 0.5494."""
    needed = [free_trade_patience(EQUAL, EQUAL, multiple=m, years=years)[0] for m in (3, 2, 1, 0.75, 0.5, 0.25)]
    finite = [d for d in needed if d != INFINITE]
    assert finite == sorted(finite) and len(set(finite)) == len(finite)
    assert needed.index(finite[-1]) == len(finite) - 1         # once no d holds, a milder one holds none either
    assert free_trade_patience(EQUAL, EQUAL, multiple=0.5)[0] == pytest.approx(0.9574, abs=1e-4)
    lengths = [free_trade_patience(EQUAL, EQUAL, multiple=2, years=n)[0] for n in (1, 2, 3, 5, 10, INFINITE)]
    assert lengths == sorted(lengths, reverse=True)


def test_at_the_threshold_a_limited_punishment_makes_cheating_worth_nothing():
    game = yearly_game(2.53, [Partner("A", 5.0, 100.0, 80.0), Partner("B", 9.0, 50.0, 70.0)], 1.04, 3.12,
                       multiple=1.5, years=4)
    d = game.your_patience
    assert 0 < d < 1
    assert game.cheat_gain + game.war_gain * discounted_years(d, 4) == pytest.approx(0.0, abs=1e-9)


def test_a_game_without_partners_or_with_a_wrong_punishment_is_refused():
    for call in (lambda: yearly_game(2.0, [], 2.0, 4.0), lambda: punishment_tariff(4.0, -1),
                 lambda: yearly_game(2.0, [Partner("A", 4.0, 0.0, 0.0)], 2.0, 4.0),
                 lambda: yearly_game(2.0, [Partner("A", 4.0, 1.0, 1.0)], 2.0, 4.0, years=0)):
        with pytest.raises(TermsError):
            call()

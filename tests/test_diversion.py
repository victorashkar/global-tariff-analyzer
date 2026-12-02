import pytest

from tariffatlas import diversion
from tariffatlas.diversion import Change, DiversionError, Market
from tariffatlas.paths import ROOT

# 100 of the target's goods among 400 in all, no duty before, 25% extra: k = 1.25.
BASE = Market(100.0, 300.0, 0.0, 0.0, 0.25)


def test_single_elasticity_by_hand():
    """1.25**-2 = 0.64, so 36 of 100 is lost and nobody else gains."""
    assert diversion.single(BASE, 2) == Change(pytest.approx(-36), 0.0)


def test_ces_by_hand():
    """Share 1/4, sigma 2: index = 1/(0.25/1.25 + 0.75) = 1/0.95. eta 1: pull = 1/0.95 = 1.0526316.
    Target 100 x 0.64 x 1.0526316 = 67.368; others 300 x 1.0526316 = 315.789."""
    change = diversion.ces(BASE, 2, 1)
    assert change.target == pytest.approx(-32.6316, abs=1e-4)
    assert change.rest == pytest.approx(15.7895, abs=1e-4)


def test_ces_keeps_spending_constant_when_demand_for_the_group_has_elasticity_one():
    """eta = 1 means buyers spend the same on the group, duty included."""
    market = Market(80.0, 50.0, 0.10, 0.04, 0.30)
    change = diversion.ces(market, 3.1, 1.0)
    before = 80 * 1.10 + 50 * 1.04
    after = (80 + change.target) * 1.40 + (50 + change.rest) * 1.04
    assert after == pytest.approx(before)


def test_ces_with_a_tiny_supplier_is_the_single_elasticity():
    market = Market(1e-6, 1e6, 0.02, 0.02, 0.25)
    assert diversion.ces(market, 2.5, 1.5).target == pytest.approx(diversion.single(market, 2.5).target, rel=1e-6)


def test_ces_with_the_only_supplier_falls_with_the_demand_elasticity():
    market = Market(100.0, 0.0, 0.0, 0.0, 0.25)
    assert diversion.ces(market, 5.0, 1.5).target == pytest.approx(100 * (1.25 ** -1.5 - 1))


def test_ces_does_not_divert_when_the_two_elasticities_are_equal():
    assert diversion.ces(BASE, 2.0, 2.0).rest == pytest.approx(0)


def test_ces_is_continuous_at_sigma_one():
    assert diversion.ces(BASE, 1.0, 0.5).target == pytest.approx(diversion.ces(BASE, 1.00001, 0.5).target, abs=1e-3)


def test_smart_by_hand():
    """Creation = 100 x 1.5 x 0.25 = 37.5 lost. sigma 2: ratio 0.64, moved = 100 x 300 x (-0.36) / (64 + 300)
    = -29.6703. Target loses 67.1703; others gain 29.6703."""
    change = diversion.smart(BASE, 2, 1.5)
    assert change.target == pytest.approx(-67.1703, abs=1e-4) and change.rest == pytest.approx(29.6703, abs=1e-4)
    assert not change.capped


def test_smart_moves_buyers_so_that_the_ratio_of_sales_follows_sigma():
    """With no creation (eta 0) the total is fixed and target/rest falls by exactly k**-sigma."""
    change = diversion.smart(BASE, 2, 0)
    assert change.total == pytest.approx(0)
    assert (100 + change.target) / (300 + change.rest) == pytest.approx(0.64 * 100 / 300)


def test_smart_is_capped_where_its_straight_line_passes_zero():
    change = diversion.smart(Market(100.0, 300.0, 0.0, 0.0, 1.0), 1.5, 1.5)
    assert change.target == -100 and change.capped


@pytest.mark.parametrize("method", [diversion.single, diversion.ces, diversion.smart])
def test_no_extra_duty_changes_nothing(method):
    change = method(Market(100.0, 300.0, 0.05, 0.02, 0.0))
    assert change.target == pytest.approx(0) and change.rest == pytest.approx(0)


def test_others_never_gain_more_than_the_target_loses_at_the_default_elasticities():
    for share in (0.05, 0.3, 0.8):
        for extra in (0.05, 0.25, 0.6):
            market = Market(100 * share, 100 * (1 - share), 0.02, 0.02, extra)
            for change in (diversion.ces(market), diversion.smart(market)):
                assert 0 < change.rest and change.total < 0


def test_the_rest_of_the_world_rate_averages_back():
    """World 400 at 3%, target 100 at 9%: the other 300 must average 1%."""
    assert diversion.rest_of_world_rate(400, 0.03, 100, 0.09) == pytest.approx(0.01)
    assert diversion.rest_of_world_rate(100, 0.03, 100, 0.03) == 0


def test_impossible_markets_are_refused():
    with pytest.raises(DiversionError, match="exceed"):
        Market(100.0, -1.0, 0, 0, 0.1)
    with pytest.raises(DiversionError, match="no imports"):
        Market(0.0, 10.0, 0, 0, 0.1)


def test_compare_adds_up_groups():
    rows = diversion.compare([BASE, BASE])
    assert rows["ces"]["target"] == pytest.approx(2 * diversion.ces(BASE).target)
    assert rows["single"]["total"] == rows["single"]["target"]


def test_the_table_in_the_worked_example():
    doc = (ROOT / "docs" / "WORKED_EXAMPLE_DIVERSION.md").read_text(encoding="utf-8")
    results = {"One elasticity": diversion.single(BASE, 2), "Two-level CES": diversion.ces(BASE, 2, 1),
               "SMART": diversion.smart(BASE, 2, 1)}
    for name, change in results.items():
        line = "| %s | %.2f | %.2f | %.2f |" % (name, change.target, change.rest, change.total)
        assert line in doc


def test_the_same_duty_on_every_origin_diverts_nothing():
    """k = 1.25 on both sides. CES with eta 1: every origin keeps 1/1.25 = 0.8. SMART: no diversion, creation
    100 x 0.25 = 25 and 300 x 0.25 = 75."""
    both = Market(100.0, 300.0, 0.0, 0.0, 0.25, rest_extra=0.25)
    ces = diversion.ces(both, 2, 1)
    assert (ces.target, ces.rest) == (pytest.approx(-20), pytest.approx(-60))
    smart = diversion.smart(both, 2, 1)
    assert (smart.target, smart.rest, smart.capped) == (pytest.approx(-25), pytest.approx(-75), False)


def test_a_smaller_duty_on_the_others_by_hand():
    """A 25%, others 10%. CES, sigma 2, eta 1: index = 1 / (0.25 / 1.25 + 0.75 / 1.1) = 1.134021.
    A: 100 x 1.25^-2 x 1.134021 = 72.577; others: 300 x 1.1^-2 x 1.134021 = 281.162."""
    market = Market(100.0, 300.0, 0.0, 0.0, 0.25, rest_extra=0.10)
    change = diversion.ces(market, 2, 1)
    assert change.target == pytest.approx(72.577 - 100, abs=1e-3)
    assert change.rest == pytest.approx(281.162 - 300, abs=1e-3)


def test_the_others_gain_less_the_higher_their_own_duty():
    gains = [diversion.ces(Market(100.0, 300.0, 0.05, 0.03, 0.25, rest_extra=r)).rest for r in (0, 0.05, 0.1, 0.25)]
    assert gains == sorted(gains, reverse=True) and gains[0] > 0 > gains[-1]


def test_smart_stops_either_side_at_zero():
    change = diversion.smart(Market(100.0, 300.0, 0.0, 0.0, 0.10, rest_extra=1.0), 1.5, 1.53)
    assert change.capped and change.rest == -300


def test_the_worked_example_with_a_duty_on_the_others():
    doc = (ROOT / "docs" / "WORKED_EXAMPLE_DIVERSION.md").read_text(encoding="utf-8")
    section = doc.split("## If the others pay 10% too")[1]
    market = Market(100.0, 300.0, 0.0, 0.0, 0.25, rest_extra=0.10)
    for name, change in (("Two-level CES", diversion.ces(market, 2, 1)), ("SMART", diversion.smart(market, 2, 1))):
        assert "| %s | %.2f | %.2f | %.2f |" % (name, change.target, change.rest, change.total) in section


def test_ces_with_many_origins_is_ces_when_there_are_two():
    market = Market(80.0, 50.0, 0.10, 0.04, 0.30, rest_extra=0.05)
    two = diversion.ces(market, 3.1, 1.2)
    many = diversion.ces_many([diversion.Origin(80.0, 0.10, 0.30), diversion.Origin(50.0, 0.04, 0.05)], 3.1, 1.2)
    assert many == [pytest.approx(two.target), pytest.approx(two.rest)]


def test_splitting_an_origin_in_two_changes_nothing():
    whole = diversion.ces_many([diversion.Origin(100, 0, 0.25), diversion.Origin(300, 0.02, 0.1)])
    split = diversion.ces_many([diversion.Origin(100, 0, 0.25), diversion.Origin(120, 0.02, 0.1),
                                diversion.Origin(180, 0.02, 0.1)])
    assert split[0] == pytest.approx(whole[0]) and split[1] + split[2] == pytest.approx(whole[1])


def test_three_origins_by_hand():
    """No duty before; A +25%, B +10%, C none; 100 each, sigma 2, eta 1.
    Index = 1 / ((0.8 + 1/1.1 + 1) / 3) = 1.107383. A: 100 x 0.64 x 1.107383 = 70.872;
    B: 100 / 1.21 x 1.107383 = 91.519; C: 110.738."""
    changes = diversion.ces_many([diversion.Origin(100, 0, 0.25), diversion.Origin(100, 0, 0.10),
                                  diversion.Origin(100, 0, 0.0)], 2, 1)
    assert changes == [pytest.approx(-29.128, abs=1e-3), pytest.approx(-8.481, abs=1e-3),
                       pytest.approx(10.738, abs=1e-3)]

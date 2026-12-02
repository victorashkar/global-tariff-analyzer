import random

import pytest

from tariffatlas.customs.regional_value import AGREEMENTS, ContentError, Costs, qualify, score

# A good sold for 10,000: 4,000 of non-originating parts, 3,000 of regional parts, and 3,000 of
# the producer's own labour, overhead and profit. Its total cost is 9,000, of which 1,000 is
# selling costs and royalties.
GOOD = Costs(value=10000, non_originating=4000, originating=3000, total_cost=9000, excluded_costs=1000)


@pytest.mark.parametrize("method,content,base", [
    ("build-down", 60.0, 10000), ("build-up", 30.0, 10000), ("transaction value", 60.0, 10000),
    ("net cost", 50.0, 8000)])
def test_each_formula_by_hand(method, content, base):
    result = score(GOOD, method)
    assert result.content == pytest.approx(content) and result.base == base


def test_the_formula_text_shows_the_figures():
    assert score(GOOD, "build-down").formula == "(AV - VNM) / AV = (10,000 - 4,000) / 10,000"
    assert score(GOOD, "net cost").formula == "(NC - VNM) / NC = (8,000 - 4,000) / 8,000"
    assert score(Costs(1234.5, 0, 1000.25), "build-up").formula == "VOM / AV = 1,000.25 / 1,234.50"


def test_korus_passes_on_build_down_although_build_up_fails():
    tests, skipped = qualify(GOOD, AGREEMENTS["KORUS"].thresholds)
    result = {t.score.method: t.passes for t in tests}
    assert result == {"build-down": True, "build-up": False} and not skipped


def test_a_score_equal_to_the_threshold_passes():
    tests, _ = qualify(GOOD, AGREEMENTS["USMCA"].thresholds)
    assert all(t.passes for t in tests)
    assert [t.score.content for t in tests] == [pytest.approx(60.0), pytest.approx(50.0)]


def test_the_margin_is_the_material_that_could_move_before_the_threshold():
    # 45% build-down: VNM may reach 55% of 10,000 = 5,500, which is 1,500 more than now.
    assert score(GOOD, "build-down").margin(45) == pytest.approx(1500)
    assert score(GOOD, "net cost").margin(55) == pytest.approx(-400)
    # 35% build-up needs 3,500 of regional materials: 500 short.
    assert score(GOOD, "build-up").margin(35) == pytest.approx(-500)
    more = Costs(10000, 5500, 3000)
    assert score(more, "build-down").content == pytest.approx(45)


def test_net_cost_is_skipped_with_a_reason_when_the_total_cost_is_not_given():
    tests, skipped = qualify(Costs(10000, 4000), AGREEMENTS["USMCA"].thresholds)
    assert [t.score.method for t in tests] == ["transaction value"]
    assert skipped == [("net cost", "The net cost method needs the producer's total cost.")]


def test_unknown_origin_material_lowers_build_down_but_not_build_up():
    known = Costs(10000, non_originating=3000, originating=3000)
    unknown = Costs(10000, non_originating=3000 + 1000, originating=3000)
    assert score(unknown, "build-down").content == score(known, "build-down").content - 10
    assert score(unknown, "build-up").content == score(known, "build-up").content


def test_invariants_on_random_goods():
    rng = random.Random(4)
    for _ in range(500):
        value = rng.uniform(1, 1e6)
        vnm = rng.uniform(0, value)
        vom = rng.uniform(0, value - vnm)
        total = rng.uniform(vnm + 1, value)                 # a producer who sells above cost
        costs = Costs(value, vnm, vom, total, rng.uniform(0, total - vnm - 0.5))
        down, up = score(costs, "build-down").content, score(costs, "build-up").content
        assert 0 <= up <= down + 1e-9 <= 100 + 1e-9
        assert score(costs, "net cost").content <= score(costs, "transaction value").content + 1e-9


@pytest.mark.parametrize("costs,message", [
    (dict(value=0, non_originating=0), "more than zero"),
    (dict(value=100, non_originating=-1), "negative"),
    (dict(value=100, non_originating=80, originating=30), "more than the good is worth"),
    (dict(value=100, non_originating=10, total_cost=50, excluded_costs=50), "smaller than the total cost")])
def test_wrong_figures_are_refused(costs, message):
    with pytest.raises(ContentError, match=message):
        Costs(**costs)


def test_net_cost_below_the_materials_is_refused():
    with pytest.raises(ContentError, match="more than the net cost"):
        score(Costs(100, 60, 0, total_cost=70, excluded_costs=20), "net cost")

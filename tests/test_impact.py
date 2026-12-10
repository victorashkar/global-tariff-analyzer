import numpy as np
import pytest

from tariffatlas import impact
from tariffatlas.impact import Range

ONE = [{"imports": 100.0, "old_rate": 0.0, "extra_rate": 0.10}]


def test_worked_example_full_pass_through():
    """By hand: price 1.10, quantity 1.1**-2 = 0.826446; duty 10% of 82.6446."""
    e = impact.group_effect(100, 0.0, 0.10, elasticity=2, pass_through=1, coverage=1)
    assert e["new_imports"] == pytest.approx(82.6446, abs=1e-4)
    assert e["lost_sales"] == pytest.approx(17.3554, abs=1e-4)
    assert e["extra_duty"] == pytest.approx(8.26446, abs=1e-4)
    assert e["buyer_cost"] == pytest.approx(8.26446, abs=1e-4)
    assert e["triangle"] == pytest.approx(0.5 * 0.1 * 17.3554, abs=1e-4)


def test_worked_example_half_pass_through_on_top_of_an_old_rate():
    """By hand: t0=0.25, d=0.25, r=0.5 -> price 1.10; s=1 -> quantity 1/1.1 = 0.909091;
    seller price 1.10*1.25/1.50 = 0.916667; sales 100*0.909091*0.916667 = 83.3333."""
    e = impact.group_effect(100, 0.25, 0.25, elasticity=1, pass_through=0.5, coverage=1)
    assert e["new_imports"] == pytest.approx(83.3333, abs=1e-3)
    assert e["extra_duty"] == pytest.approx(0.5 * 83.3333 - 25, abs=1e-3)
    assert e["buyer_cost"] == pytest.approx(0.10 * 1.25 * 90.9091, abs=1e-3)


def test_duty_is_split_between_buyer_and_seller():
    """Extra duty equals what buyers overpay plus what sellers give up on the goods still sold."""
    e = impact.group_effect(100, 0.0, 0.20, elasticity=1.7, pass_through=0.6, coverage=1)
    quantity = (1 + 0.6 * 0.2) ** -1.7
    seller_gives_up = 100 * quantity - e["new_imports"]
    assert e["extra_duty"] == pytest.approx(e["buyer_cost"] + seller_gives_up)


def test_no_extra_rate_changes_nothing():
    e = impact.group_effect(100, 0.05, 0.0, 2.5, 0.95, 1)
    assert e["new_imports"] == pytest.approx(100) and e["extra_duty"] == pytest.approx(0)


def test_coverage_scales_the_rate_that_applies():
    half = impact.group_effect(100, 0, 0.2, 2, 1, 0.5)
    full = impact.group_effect(100, 0, 0.1, 2, 1, 1.0)
    assert half["new_imports"] == pytest.approx(full["new_imports"])


def test_total_headings_absorb_the_ordinary_duty():
    assert impact.effective_extra(12.5, "total", 4.0) == 8.5
    assert impact.effective_extra(12.5, "total", 20.0) == 0.0
    assert impact.effective_extra(12.5, "additive", 4.0) == 12.5
    with pytest.raises(ValueError):
        impact.effective_extra(25, "partial", 0)


def test_simulation_is_repeatable_and_ordered():
    a = impact.simulate(ONE, impact.US_IMPORTS, draws=500)
    assert a == impact.simulate(ONE, impact.US_IMPORTS, draws=500)
    for band in a.values():
        assert band["p5"] <= band["p50"] <= band["p95"]


def test_simulation_with_fixed_assumptions_equals_the_formula():
    fixed = {"elasticity": Range(2, 2, 2, ""), "pass_through": Range(1, 1, 1, ""),
             "coverage": Range(1, 1, 1, "")}
    band = impact.simulate(ONE, fixed, draws=10)["lost_sales"]
    assert band["p5"] == band["p95"] == pytest.approx(17.3554, abs=1e-4)


def test_simulated_band_matches_triangular_quantiles():
    """Only coverage varies and the response is made linear (elasticity 0, full pass-through):
    extra duty = 10 * coverage, so percentiles are those of the triangular distribution.
    For (0, 0.5, 1): p5 = sqrt(0.05/2) = 0.1581, p95 = 1 - 0.1581."""
    ranges = {"elasticity": Range(0, 0, 0, ""), "pass_through": Range(1, 1, 1, ""),
              "coverage": Range(0, 0.5, 1, "")}
    band = impact.simulate(ONE, ranges, draws=200000)["extra_duty"]
    assert band["p5"] == pytest.approx(1.581, abs=0.02)
    assert band["p95"] == pytest.approx(8.419, abs=0.02)


def test_sensitivity_ranks_the_largest_swing_first():
    rows = impact.sensitivity(ONE, impact.US_IMPORTS)
    swings = [r["swing"] for r in rows]
    assert swings == sorted(swings, reverse=True) and len(rows) == 4
    # A group without trade by HTS code has no conditional list, so condition_met moves nothing.
    assert [r["swing"] for r in rows if r["assumption"] == "condition_met"] == [0.0]


def test_code_level_shares_replace_the_flat_coverage():
    """80% is left after the unconditional lists and 20% if every conditional list is met too.
    With half the conditional trade qualifying: 0.8 - 0.5 * (0.8 - 0.2) = 0.5, whatever the flat coverage."""
    group = dict(ONE[0], cover_high=0.8, cover_low=0.2)
    assert impact.group_coverage(group, coverage=0.75, condition_met=0.5) == pytest.approx(0.5)
    assert impact.group_coverage(group, coverage=0.75, condition_met=0.0) == pytest.approx(0.8)
    assert impact.group_coverage(ONE[0], coverage=0.75, condition_met=0.0) == 0.75
    flat = impact.total_effect([group], elasticity=0, pass_through=1, coverage=1.0, condition_met=0.5)
    assert flat["extra_duty"] == pytest.approx(100 * 0.10 * 0.5)


def test_ranges_must_be_ordered():
    with pytest.raises(ValueError):
        Range(2, 1, 3, "")


def test_an_empty_list_of_groups_gives_zero():
    assert impact.simulate([], impact.US_IMPORTS, draws=10)["lost_sales"]["p95"] == 0
    assert isinstance(impact.central([], impact.US_IMPORTS)["triangle"], float)
    assert np.isfinite(impact.central(ONE, impact.US_IMPORTS)["triangle"])

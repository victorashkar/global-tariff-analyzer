import itertools
import math

import numpy as np
import pytest

from make_synthetic_returns import make
from tariffatlas import events, placebo


def iso(day):
    s = str(day)
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:])


def test_empirical_p_by_hand():
    """Placebo averages -0.3, -0.1, 0, 0.2, 0.4.
    Real 0.3: one of five at or above it (0.4), four at or below: 2 x 1/5 = 0.4.
    Real -0.1: two at or below (-0.3, -0.1), four at or above: 2 x 2/5 = 0.8.
    Real 0.5: none at or above, so 0; real 0: three on each side, 2 x 3/5 = 1.2, capped at 1."""
    values = [-0.3, -0.1, 0.0, 0.2, 0.4]
    assert placebo.empirical_p(0.3, values) == pytest.approx(0.4)
    assert placebo.empirical_p(-0.1, values) == pytest.approx(0.8)
    assert placebo.empirical_p(0.5, values) == 0
    assert placebo.empirical_p(0.0, values) == 1


def test_a_tiny_draw_by_hand():
    """Four ordinary days with abnormal returns 1, -1, 2 and 0; each run draws two of them.
    The six possible pairs average 0, 1.5, 0.5, 0.5, -0.5 and 1. A real average of 1.2 has five
    of the six at or below it and one (1.5) at or above: p = 2 x 1/6 = 1/3.
    The pair (1, 2): mean 1.5, standard deviation 0.7071, standard error 0.5, t = 3; with one degree
    of freedom the two-sided p is 2/pi x atan(1/3) = 0.2048."""
    table = np.array([[1.0, -1.0, 2.0, 0.0]])
    pairs = list(itertools.combinations(range(4), 2))
    means = sorted(table[0, list(pair)].mean() for pair in pairs)
    assert means == [-0.5, 0, 0.5, 0.5, 1, 1.5]
    assert placebo.empirical_p(1.2, means) == pytest.approx(1 / 3)
    mean, t, p = placebo.averages(table[:, [0, 2]])
    assert mean[0] == 1.5 and t[0] == pytest.approx(3)
    assert p[0] == pytest.approx(2 / math.pi * math.atan(1 / 3)) and p[0] == pytest.approx(0.2048, abs=1e-4)

    # Drawn at random, every pair is about equally likely and each run's average is its pair's.
    pool = np.array([100, 110, 120, 130])
    simulated = placebo.simulate(table, pool, {"raise": 2}, runs=6000, seed=1)
    for picked, mean in zip(simulated["draws"], simulated["means"]["raise"][:, 0]):
        assert mean == pytest.approx(table[0, picked].mean())
    counts = {pair: 0 for pair in pairs}
    for picked in simulated["draws"]:
        counts[tuple(sorted(picked))] += 1
    assert all(abs(n / 6000 - 1 / 6) < 0.02 for n in counts.values())
    assert placebo.empirical_p(1.2, simulated["means"]["raise"][:, 0]) == pytest.approx(1 / 3, abs=0.03)


def test_candidates_never_share_a_day_with_an_event_window():
    dates, _, _, _ = make(seed=1, days=400, events=1)
    blocked = [200, 201, 260]
    pool = placebo.candidates(dates, blocked, start="2019-01-01")
    for i in pool:
        assert all(not placebo.overlaps(i, b) for b in blocked)
        assert {i, i + 1}.isdisjoint({200, 201, 202, 260, 261})
    assert 199 not in pool and 203 in pool and 258 in pool and 259 not in pool
    # The first day has 120 days of fit and a gap of 10 before it; the last leaves room for its second day.
    assert pool[0] == events.GAP_DAYS + events.ESTIMATION_DAYS and pool[-1] == 398


def test_drawn_windows_never_overlap_each_other():
    pool = np.arange(130, 160)                       # neighbouring days, so overlaps would be common
    rng = np.random.default_rng(5)
    for _ in range(300):
        days = np.sort(pool[placebo.draw(rng, pool, 8)])
        assert np.all(np.diff(days) >= 2)
    with pytest.raises(ValueError):
        placebo.draw(rng, pool, 40)


def synthetic_study(seed=7, effect=-1.5):
    dates, series, market, indices = make(seed=seed, effect=effect)
    event_dates = [iso(dates[i]) for i in indices]
    study = {"data_through": int(dates[-1]), "window": list(events.WINDOW),
             "directions": {"raise": events.study(dates, series, market, event_dates)}}
    return dates, series, market, study, event_dates


def test_a_planted_effect_stands_out_from_its_placebo_days_and_a_quiet_industry_does_not():
    dates, series, market, study, event_dates = synthetic_study()
    out = placebo.run(dates, series, market, study, event_dates, runs=500)
    hit = out["directions"]["raise"]["Hit"]
    assert hit["real"] < hit["percentiles"][0] and hit["share_below"] == 0
    assert hit["p"] < 0.01 and hit["p_t"] < 0.01
    # Twelve placebo days per run, as many as the real events, from days clear of every event window.
    assert out["draw"] == {"raise": 12} and out["runs"] == 500
    assert sum(out["passed"]["runs_by_count"].values()) == 500 and out["passed"]["tested"] == 2


def test_over_ten_synthetic_series_the_effect_is_always_found_and_the_quiet_industry_rarely():
    """The quiet industry has no effect, so about one series in twenty should pass 5% by luck.
    Seed 7 does (its own t is -2.41), which is what luck looks like."""
    found, false_alarms = 0, []
    for seed in range(1, 11):
        dates, series, market, study, event_dates = synthetic_study(seed=seed)
        block = placebo.run(dates, series, market, study, event_dates, runs=500)["directions"]["raise"]
        found += block["Hit"]["p"] < 0.01
        if block["Quiet"]["p"] < 0.05:
            false_alarms.append(seed)
    assert found == 10 and false_alarms == [7]


def test_with_no_effect_the_placebo_p_is_spread_out():
    dates, series, market, study, event_dates = synthetic_study(seed=11, effect=0.0)
    out = placebo.run(dates, series, market, study, event_dates, runs=500)
    assert out["directions"]["raise"]["Hit"]["p"] > 0.05


def test_the_same_seed_gives_the_same_stored_figures():
    dates, series, market, study, event_dates = synthetic_study()
    first = placebo.run(dates, series, market, study, event_dates, runs=200, seed=3)
    assert placebo.run(dates, series, market, study, event_dates, runs=200, seed=3) == first
    assert placebo.run(dates, series, market, study, event_dates, runs=200, seed=4) != first


def test_returns_other_than_the_studys_are_refused():
    dates, series, market, study, event_dates = synthetic_study()
    assert placebo.same_returns(dates, series, market, study, {"raise": event_dates})
    revised = dict(series, Hit=series["Hit"].copy())
    i = events.event_index(dates, event_dates[0])
    revised["Hit"][i] += 0.5
    assert not placebo.same_returns(dates, revised, market, study, {"raise": event_dates})


def test_cut_keeps_days_up_to_the_last_one():
    dates, series, market, _ = make(seed=1, days=300, events=1)
    kept, columns, cut_market = placebo.cut(dates, series, market, int(dates[99]))
    assert len(kept) == 100 and len(columns["Hit"]) == 100 and len(cut_market) == 100

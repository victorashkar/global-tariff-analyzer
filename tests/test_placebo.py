import itertools
import math
import statistics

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


# The design matched to the market move.

def test_market_move_and_decile_by_hand():
    """Market returns 0.5, -1.5, 2.0, 0.25: the two-day windows starting on the first three days move
    |0.5 - 1.5| = 1.0, |-1.5 + 2.0| = 0.5 and |2.0 + 0.25| = 2.25.
    Ten candidate moves 1 to 10 have cut points 1.9, 2.8, ..., 9.1 (numpy's linear percentiles):
    a move of 1 is in decile 1, 2 in decile 2, 10 in decile 10, and 9.1 itself in decile 10 (a cut point
    goes to the decile above)."""
    market = np.array([0.5, -1.5, 2.0, 0.25])
    assert placebo.market_moves(market, [0, 1, 2]) == pytest.approx([1.0, 0.5, 2.25])
    cutoffs = placebo.decile_cutoffs(np.arange(1, 11))
    assert cutoffs == pytest.approx([1.9, 2.8, 3.7, 4.6, 5.5, 6.4, 7.3, 8.2, 9.1])
    assert list(placebo.decile(np.arange(1, 11), cutoffs)) == list(range(1, 11))
    assert list(placebo.decile([0.0, 1.9, 9.1, 50.0], cutoffs)) == [1, 2, 10, 10]


def hand_made_market(days=400):
    """Returns 0.1, -0.3, 0.6, -1.2, 2.0 over and over, so a two-day window starting on day i moves
    0.2, 0.3, 0.6, 0.8 or 2.1, by i modulo 5: five levels, each a fifth of the days."""
    return np.tile([0.1, -0.3, 0.6, -1.2, 2.0], days // 5)


def test_every_matched_draw_falls_in_its_events_decile_and_clear_of_every_window():
    dates, _, _, _ = make(seed=1, days=400, events=1)
    market_returns = hand_made_market()
    raise_days, ease_days = [200, 232, 261], [304, 214]   # moves 0.2, 0.6, 0.3, 2.1 and 2.1
    study = {"directions": {"raise": {"used_days": [int(dates[i]) for i in raise_days]},
                            "ease": {"used_days": [int(dates[i]) for i in ease_days]}}}
    blocked = raise_days + ease_days
    pool = placebo.candidates(dates, blocked, start="2019-01-01")
    found = placebo.matching(dates, market_returns, study, pool)
    moves = placebo.market_moves(market_returns, pool)
    assert sorted(set(np.round(moves, 6))) == [0.2, 0.3, 0.6, 0.8, 2.1]
    event_moves = placebo.market_moves(market_returns, blocked)
    assert event_moves == pytest.approx([0.2, 0.6, 0.3, 2.1, 2.1])
    # With five equal levels, each decile holds one level and the event's decile is its level's.
    for d, positions in found["bins"].items():
        assert len(set(np.round(moves[positions], 6))) <= 1
    table = np.random.default_rng(0).normal(size=(1, len(pool)))
    simulated = placebo.simulate_matched(dates, market_returns, study, table, pool, {"raise": 3, "ease": 2},
                                         runs=300, seed=2)
    for picked in simulated["draws"]:
        days = pool[picked]
        # Each placebo day sits in the decile of the event it stands in for, so it has the same move.
        assert list(placebo.decile(moves[picked], found["cutoffs"])) == found["wanted"]
        assert placebo.market_moves(market_returns, days) == pytest.approx(event_moves)
        # No window shares a day with an event window or with another placebo window.
        for i in days:
            assert all(not placebo.overlaps(i, b) for b in blocked)
        assert np.all(np.diff(np.sort(days)) >= 2)
    # Both stormy events (2.1) need two separate days of the same level, and they always get them.
    assert all(len(set(pool[picked][[3, 4]])) == 2 for picked in simulated["draws"])


def test_matched_draw_refuses_a_decile_with_too_few_days():
    with pytest.raises(ValueError):
        placebo.draw_matched(np.random.default_rng(1), {1: np.array([0]), 2: np.array([1, 2])}, [1, 1, 2],
                             np.array([100, 110, 120]))


def four_day_example():
    """The example of docs/HOW_IT_WORKS.md. Candidate days A, B (calm: market moves 0.2 and 0.4) and C, D
    (stormy: 1.5 and 2.1) have abnormal returns 0.2, -0.2, 2.0 and -1.6. The real study has two tariff
    days, one calm and one stormy, and their average is 1.0."""
    return np.array([[0.2, -0.2, 2.0, -1.6]]), np.array([100, 110, 120, 130]), {1: np.array([0, 1]), 2: np.array([2, 3])}


def test_four_day_example_by_hand():
    """Any two days: six pairs average 0, 1.1, -0.7, 0.9, -0.9 and 0.2. One (1.1) is at or above 1.0:
    p = 2 x 1/6 = 0.33. Matched, one calm and one stormy day: four pairs average 1.1, -0.7, 0.9 and -0.9.
    One of four is at or above 1.0: p = 2 x 1/4 = 0.5. Next to equally stormy days, 1.0 is less unusual."""
    table, pool, bins = four_day_example()
    anywhere = sorted(round(table[0, list(pair)].mean(), 6) for pair in itertools.combinations(range(4), 2))
    assert anywhere == [-0.9, -0.7, 0, 0.2, 0.9, 1.1]
    assert placebo.empirical_p(1.0, anywhere) == pytest.approx(1 / 3)
    matched = sorted(round(table[0, [a, b]].mean(), 6) for a in bins[1] for b in bins[2])
    assert matched == [-0.9, -0.7, 0.9, 1.1]
    assert placebo.empirical_p(1.0, matched) == pytest.approx(0.5)

    # Drawn at random, only the four calm-and-stormy pairs turn up, about equally often.
    simulated = placebo.simulate(table, pool, {"raise": 2}, runs=4000, seed=3,
                                 picker=lambda rng: placebo.draw_matched(rng, bins, [1, 2], pool))
    counts = {}
    for picked in simulated["draws"]:
        counts[tuple(picked)] = counts.get(tuple(picked), 0) + 1
    assert set(counts) == {(0, 2), (0, 3), (1, 2), (1, 3)}
    assert all(abs(n / 4000 - 1 / 4) < 0.03 for n in counts.values())

    # The stored p is the count by hand: a run of each of the four pairs gives one of four at or above 1.0.
    four_runs = {"means": {"raise": np.array([[1.1], [-0.7], [0.9], [-0.9]])},
                 "ts": {"raise": np.array([[1.0], [-1.0], [2.0], [-2.0]])}, "passed": np.zeros(4, dtype=int)}
    market = {"directions": {"raise": {"industries": {"X": {"mean_car": 1.0, "t": 1.5, "events": 2}}}}}
    row = placebo.compare(market, ["X"], four_runs)["directions"]["raise"]["X"]
    assert row["p"] == 0.5 and row["share_below"] == 0.75
    # Its t of 1.5: one run (2.0) at or above, three at or below: 2 x 1/4.
    assert row["p_t"] == 0.5


def test_the_matched_design_with_the_same_seed_gives_the_same_figures():
    dates, series, market, study, event_dates = synthetic_study()
    first = placebo.run(dates, series, market, study, event_dates, runs=200, seed=3)
    again = placebo.run(dates, series, market, study, event_dates, runs=200, seed=3)
    assert again["matched"] == first["matched"]
    assert sum(first["matched"]["events_by_decile"]["raise"]) == 12
    assert sum(first["matched"]["candidates_by_decile"]) == first["candidate_days"]
    assert placebo.run(dates, series, market, study, event_dates, runs=200, seed=4)["matched"] != first["matched"]


def test_a_planted_effect_also_stands_out_from_matched_days():
    dates, series, market, study, event_dates = synthetic_study()
    hit = placebo.run(dates, series, market, study, event_dates, runs=500)["matched"]["directions"]["raise"]["Hit"]
    assert hit["p"] < 0.01 and hit["share_below"] == 0


# The design matched to each industry's own volatility before the event.

def two_industries(days=300, seed=12):
    """SYNTHETIC: 300 trading days, two industries whose volatility rises and falls together over time
    (a calm half-year, a stormy one, and back), "Stormy" always twice "Calm" (its own shocks, not Calm's).
    Four events, at positions 150 and 190 (raise) and 230 and 270 (ease)."""
    rng = np.random.default_rng(seed)
    dates, _, _, _ = make(seed=1, days=days, events=1)
    level = 1 + 0.6 * np.sin(np.arange(days) / 25)
    market = rng.normal(0, 1, days)
    industries = {"Calm": level * rng.normal(0, 1, days), "Stormy": 2 * level * rng.normal(0, 1, days)}
    raise_days, ease_days = [150, 190], [230, 270]
    study = {"directions": {"raise": {"used_days": [int(dates[i]) for i in raise_days]},
                            "ease": {"used_days": [int(dates[i]) for i in ease_days]}}}
    return dates, industries, market, study, raise_days + ease_days


def test_the_sql_query_spans_the_same_sixty_days_as_the_python_path():
    """The frame is fixed in the SQL text: 60 days ending 11 days before the window, the event study's gap of 10."""
    text = placebo.VOLATILITY_SQL.read_text()
    first, last = events.GAP_DAYS + placebo.VOLATILITY_DAYS, events.GAP_DAYS + 1
    assert "ROWS BETWEEN %d PRECEDING AND %d PRECEDING" % (first, last) in text and first - last + 1 == 60
    assert "WHERE n = %d" % placebo.VOLATILITY_DAYS in text


def test_pre_event_volatility_of_one_event_by_hand():
    """Returns +1 and -1 by turns: any 60 of them have mean 0 and squares summing to 60, so the sample standard
    deviation is sqrt(60 / 59) = 1.00844. Then one event of the two-industry fixture: its 60 returns summed and
    squared in plain Python."""
    series = np.tile([1.0, -1.0], 60)
    assert placebo.pre_event_volatility(series, [80]) == pytest.approx([math.sqrt(60 / 59)], abs=1e-12)
    assert placebo.volatility_sql({"X": series}, [80])["X"] == pytest.approx([math.sqrt(60 / 59)], abs=1e-12)
    assert math.sqrt(60 / 59) == pytest.approx(1.00844, abs=1e-5)
    # Too few days before the window: no figure, from either path.
    assert np.isnan(placebo.pre_event_volatility(series, [69])[0]) and np.isnan(placebo.volatility_sql({"X": series}, [69])["X"][0])

    dates, industries, market, study, event_days = two_industries()
    day = event_days[1]                                     # position 190
    values = [float(v) for v in industries["Stormy"][day - 70:day - 10]]
    assert len(values) == 60                                # positions 120 to 179
    mean = sum(values) / 60
    by_hand = math.sqrt(sum((v - mean) ** 2 for v in values) / 59)
    assert by_hand == pytest.approx(statistics.stdev(values), abs=1e-12)
    assert abs(placebo.pre_event_volatility(industries["Stormy"], [day])[0] - by_hand) < 1e-9
    assert abs(placebo.volatility_sql(industries, [day])["Stormy"][0] - by_hand) < 1e-9


def test_sql_and_python_agree_on_every_day_of_a_long_series():
    dates, series, market, _ = make(seed=3, days=1500)
    positions = list(range(70, 1500))
    by_sql = placebo.volatility_sql(series, positions)
    for name, values in series.items():
        assert np.nanmax(np.abs(placebo.pre_event_volatility(values, positions) - by_sql[name])) < 1e-9


def test_volatility_deciles_per_industry_and_every_draw_in_its_events_decile():
    dates, industries, market, study, event_days = two_industries()
    pool = placebo.candidates(dates, event_days, start="2019-01-01")
    found = placebo.volatility_matching(dates, industries, study, pool)
    calm, stormy = found["Calm"], found["Stormy"]
    for name, f in found.items():
        # The cut points are the 10th to 90th percentiles of that industry's own candidate days.
        own = placebo.pre_event_volatility(industries[name], pool)
        assert f["cutoffs"] == pytest.approx(np.percentile(own, np.arange(10, 100, 10)))
        # Each decile holds a tenth of the candidates (to within one day).
        sizes = [len(f["bins"][d]) for d in range(1, 11)]
        assert sum(sizes) == len(pool) and max(sizes) - min(sizes) <= 1
        for d in range(1, 11):
            inside = own[f["bins"][d]]
            low = f["cutoffs"][d - 2] if d > 1 else -np.inf
            high = f["cutoffs"][d - 1] if d < 10 else np.inf
            assert np.all((inside >= low) & (inside < high))
        # The events' deciles are their own measure placed against these cut points.
        event_sd = placebo.pre_event_volatility(industries[name], event_days)
        assert f["event_sd"] == pytest.approx(event_sd)
        assert f["wanted"] == [int(np.searchsorted(f["cutoffs"], v, side="right")) + 1 for v in event_sd]
    # Stormy has twice Calm's volatility, so its cut points are about twice Calm's.
    ratio = np.array(stormy["cutoffs"]) / np.array(calm["cutoffs"])
    assert np.all((ratio > 1.6) & (ratio < 2.4))

    table = np.random.default_rng(0).normal(size=(2, len(pool)))
    simulated = placebo.simulate_volatility(table, ["Calm", "Stormy"], pool, {"raise": 2, "ease": 2}, found,
                                            runs=300, seed=2)
    for name, f in found.items():
        own = placebo.pre_event_volatility(industries[name], pool)
        assert len(simulated["draws"][name]) == 300
        for picked in simulated["draws"][name]:
            # Every drawn day lies in the decile, for this industry, of the event it stands in for.
            assert list(placebo.decile(own[picked], f["cutoffs"])) == f["wanted"]
            days = pool[picked]
            assert all(not placebo.overlaps(i, b) for i in days for b in event_days)
            assert np.all(np.diff(np.sort(days)) >= 2)
    # Each industry draws its own days: they differ between the two in most runs.
    differ = sum(set(a) != set(b) for a, b in zip(simulated["draws"]["Calm"], simulated["draws"]["Stormy"]))
    assert differ > 250
    # Each run's averages are those of its own days.
    for run in (0, 99):
        picked = simulated["draws"]["Stormy"][run]
        assert simulated["means"]["raise"][run, 1] == pytest.approx(table[1, picked[:2]].mean())
        assert simulated["means"]["ease"][run, 1] == pytest.approx(table[1, picked[2:]].mean())


def test_scaling_an_industry_leaves_its_deciles_unchanged():
    """An industry that is exactly twice another has every volatility exactly twice, so the same deciles."""
    dates, industries, market, study, event_days = two_industries()
    pool = placebo.candidates(dates, event_days, start="2019-01-01")
    found = placebo.volatility_matching(dates, {"A": industries["Calm"], "B": 2 * industries["Calm"]}, study, pool)
    assert np.array(found["B"]["cutoffs"]) == pytest.approx(2 * np.array(found["A"]["cutoffs"]))
    assert found["B"]["wanted"] == found["A"]["wanted"]
    assert all(np.array_equal(found["A"]["bins"][d], found["B"]["bins"][d]) for d in range(1, 11))


def test_the_volatility_design_with_the_same_seed_gives_the_same_figures():
    dates, series, market, study, event_dates = synthetic_study()
    first = placebo.run(dates, series, market, study, event_dates, runs=200, seed=3)
    again = placebo.run(dates, series, market, study, event_dates, runs=200, seed=3)
    assert again["volatility_matched"] == first["volatility_matched"]
    block = first["volatility_matched"]
    assert set(block["industries"]) == {"Hit", "Quiet"}
    for name, f in block["industries"].items():
        assert sum(f["events_by_decile"]["raise"]) == 12 and sum(f["candidates_by_decile"]) == first["candidate_days"]
        assert len(f["cutoffs"]) == 9 and f["cutoffs"] == sorted(f["cutoffs"])
    assert sum(block["passed"]["runs_by_count"].values()) == 200
    assert placebo.run(dates, series, market, study, event_dates, runs=200, seed=4)["volatility_matched"] != block


def test_a_planted_effect_also_stands_out_from_volatility_matched_days():
    dates, series, market, study, event_dates = synthetic_study()
    hit = placebo.run(dates, series, market, study, event_dates, runs=500)["volatility_matched"]["directions"]["raise"]["Hit"]
    assert hit["p"] < 0.01 and hit["share_below"] == 0


def test_how_it_works_volatility_example_by_hand():
    """docs/HOW_IT_WORKS.md: cars on four candidate days with prior volatility 0.8, 1.0, 2.1 and 2.6 and abnormal
    returns 0.3, -0.5, 2.4 and -2.2; one cut point (1.5) makes two groups. The tariff day's volatility is 2.3 and its
    abnormal return 2.0. Any day: one of four at or above 2.0, p = 0.5. Same group: one of two, p = 1."""
    volatility, cars = np.array([0.8, 1.0, 2.1, 2.6]), np.array([0.3, -0.5, 2.4, -2.2])
    groups = placebo.decile(volatility, [1.5])
    assert list(groups) == [1, 1, 2, 2] and placebo.decile([2.3], [1.5])[0] == 2
    assert placebo.empirical_p(2.0, cars) == pytest.approx(0.5)
    assert placebo.empirical_p(2.0, cars[groups == 2]) == pytest.approx(1.0)
    pool = np.array([100, 110, 120, 130])
    bins = {1: np.flatnonzero(groups == 1), 2: np.flatnonzero(groups == 2)}
    rng = np.random.default_rng(1)
    drawn = {int(placebo.draw_matched(rng, bins, [2], pool)[0]) for _ in range(400)}
    assert drawn == {2, 3} and set(cars[sorted(drawn)]) == {2.4, -2.2}       # only days C and D


# The fourth design: the whole set of real windows moved by one offset.

def three_event_toy():
    """Trading days 0 to 22 (dates 100 to 122) and a two-day window (-2, -1). Three real events at positions 10, 11
    and 14 have windows {8, 9}, {9, 10} and {12, 13}: the first two share day 9, so the real set shares 1 day.
    A candidate window touches none of days 8 to 13 and lies inside the data: positions 2 to 8 (windows up to
    {6, 7}) and 16 to 22 (windows from {14, 15}). One industry's abnormal return on each candidate day:
        position  2    3    4    5    6    7    8   |  16   17   18   19   20   21   22
        CAR      0.1 -0.3  0.4  0.0  0.2  0.2  0.2  | 0.6  0.5 -0.5  0.3  0.1  0.9  1.7"""
    dates = 100 + np.arange(23)
    pool = np.array([2, 3, 4, 5, 6, 7, 8, 16, 17, 18, 19, 20, 21, 22])
    cars = np.array([[0.1, -0.3, 0.4, 0.0, 0.2, 0.2, 0.2, 0.6, 0.5, -0.5, 0.3, 0.1, 0.9, 1.7]])
    market = {"directions": {"raise": {"used_days": [110, 111, 114],
                                       "industries": {"X": {"mean_car": 0.45, "t": 2.0, "events": 3}}}}}
    return dates, pool, cars, market, (-2, -1)


def test_three_event_toy_offsets_and_averages_by_hand():
    """Allowed offsets k need 10 + k, 11 + k and 14 + k all candidates. Moving back: 14 + k <= 8 and 10 + k >= 2,
    so k = -8, -7 or -6. Moving on: 10 + k >= 16 and 14 + k <= 22, so k = 6, 7 or 8. No k puts the set astride the
    real windows (10 + k <= 8 and 14 + k >= 16 at once is impossible). Six offsets.
    Under k = 7 the windows start at 17, 18 and 21: average (0.5 - 0.5 + 0.9) / 3 = 0.3, and the windows {15, 16}
    and {16, 17} still share one day. The six averages:
        k = -8: (0.1 - 0.3 + 0.2) / 3 = 0.0    k = 6: (0.6 + 0.5 + 0.1) / 3 = 0.4
        k = -7: (-0.3 + 0.4 + 0.2) / 3 = 0.1   k = 7: (0.5 - 0.5 + 0.9) / 3 = 0.3
        k = -6: (0.4 + 0.0 + 0.2) / 3 = 0.2    k = 8: (-0.5 + 0.3 + 1.7) / 3 = 0.5
    A real average of 0.45 has one of six (0.5) at or above it: p = 2 x 1/6 = 1/3."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    assert list(real) == [10, 11, 14]
    offsets = placebo.allowed_offsets(real, pool)
    assert list(offsets) == [-8, -7, -6, 6, 7, 8]
    positions = np.searchsorted(pool, real + 7)
    assert list(pool[positions]) == [17, 18, 21]
    assert placebo.averages(cars[:, positions])[0][0] == pytest.approx(0.3)
    moved = placebo.shifted_windows(dates, real, {"raise": 3}, 7, window)["raise"]
    assert moved == [[115, 116], [116, 117], [119, 120]] and events.overlap(moved)["shared_days"] == 1
    by_hand = {-8: 0.0, -7: 0.1, -6: 0.2, 6: 0.4, 7: 0.3, 8: 0.5}
    for k, mean in by_hand.items():
        assert cars[0, np.searchsorted(pool, real + k)].mean() == pytest.approx(mean)
    assert placebo.empirical_p(0.45, list(by_hand.values())) == pytest.approx(1 / 3)

    # Drawn at random: only the six offsets come up, each about a sixth of the time, and each run's average is its
    # offset's; the numpy and SQL counts agree and every draw shares the real day.
    simulated = placebo.simulate_shifted(dates, market, cars, pool, {"raise": 3}, runs=6000, seed=2, window=window)
    assert simulated["check"] == {"real": {"raise": 1}, "offsets_checked": 6}
    counts = {k: int((simulated["drawn"] == k).sum()) for k in by_hand}
    assert sum(counts.values()) == 6000 and all(abs(n / 6000 - 1 / 6) < 0.02 for n in counts.values())
    for k, mean in zip(simulated["drawn"], simulated["means"]["raise"][:, 0]):
        assert mean == pytest.approx(by_hand[int(k)])
    assert placebo.empirical_p(0.45, simulated["means"]["raise"][:, 0]) == pytest.approx(1 / 3, abs=0.03)
    assert placebo.shared_in_runs(simulated["draws"], pool, {"raise": 3}, window) == {"raise": 1.0}


def bunched_example(seed):
    """Real events that bunch as tariff actions did (some a day or two apart), in two directions, and a pool of
    every position whose ten-day window touches no real window, from a long run of trading days."""
    rng = np.random.default_rng(seed)
    dates = 100 + np.arange(900)
    raise_days = np.sort(rng.choice(np.arange(700, 800), size=8, replace=False))
    ease_days = np.sort(rng.choice(np.arange(720, 790), size=4, replace=False))
    window = events.PRE_WINDOW
    taken = {int(i) + d for i in np.concatenate([raise_days, ease_days]) for d in range(window[0], window[1] + 1)}
    pool = np.array([i for i in range(140, 900) if not taken & set(range(i + window[0], i + window[1] + 1))])
    market = {"directions": {"raise": {"used_days": [int(dates[i]) for i in raise_days]},
                             "ease": {"used_days": [int(dates[i]) for i in ease_days]}}}
    return dates, pool, market, window, {"raise": 8, "ease": 4}


@pytest.mark.parametrize("seed", range(5))
def test_every_shifted_draw_shares_the_real_sets_days_and_touches_no_real_window(seed):
    dates, pool, market, window, sizes = bunched_example(seed)
    real = placebo.real_positions(dates, market)
    table = np.random.default_rng(seed).normal(size=(2, len(pool)))
    simulated = placebo.simulate_shifted(dates, market, table, pool, sizes, runs=300, seed=seed, window=window)
    real_windows = placebo.shifted_windows(dates, real, sizes, 0, window)
    shared = {d: events.overlap(w)["shared_days"] for d, w in real_windows.items()}
    assert shared["raise"] > 0                                    # the example does bunch
    real_days = {day for w in real_windows.values() for one in w for day in one}
    for picked, k in zip(simulated["draws"], simulated["drawn"]):
        # One draw at a time, its windows share exactly the real days in each direction.
        assert placebo.shared_in_runs([picked], pool, sizes, window) == {d: float(n) for d, n in shared.items()}
        assert list(pool[picked]) == list(real + k)
        moved = placebo.shifted_windows(dates, real, sizes, int(k), window)
        assert real_days.isdisjoint({day for w in moved.values() for one in w for day in one})
    assert set(simulated["drawn"]) <= set(simulated["offsets"]) and 0 not in simulated["offsets"]


def test_shifted_draws_stop_when_the_sql_query_and_numpy_disagree(monkeypatch):
    dates, pool, cars, market, window = three_event_toy()
    real = events.overlap_sql
    monkeypatch.setattr(events, "overlap_sql", lambda rows: {k: dict(v, shared_days=v["shared_days"] + 1)
                                                             for k, v in real(rows).items()})
    with pytest.raises(ValueError, match="SQL query and numpy disagree"):
        placebo.simulate_shifted(dates, market, cars, pool, {"raise": 3}, runs=10, window=window)


def test_a_moved_set_sharing_other_days_than_the_real_one_is_refused(monkeypatch):
    """Moved together, a set always shares the real days. If the windows of an offset came apart (here spread three
    days from one another), numpy and SQL would agree on 0 shared days, and the check stops on 0 against 1."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    whole = placebo.shifted_windows

    def apart(dates, real, sizes, offset, window):
        return whole(dates, real, sizes, offset, window) if offset == 0 else \
            {"raise": [events.window_days(dates, 2 + 3 * e, window) for e in range(3)]}

    monkeypatch.setattr(placebo, "shifted_windows", apart)
    with pytest.raises(ValueError, match="share 0 days, the real ones 1"):
        placebo.check_shifted_shared(dates, real, {"raise": 3}, [-8], window)


def test_the_shifted_design_runs_only_where_windows_may_share_days():
    dates, series, market, study, event_dates = synthetic_study()
    prepared = placebo.prepare(dates, series, market, study, event_dates)
    with pytest.raises(ValueError, match="pre-event window"):
        placebo.run_design(placebo.SHIFTED, dates, series, market, study, prepared, runs=10)
    with pytest.raises(ValueError, match="pre-event window"):
        placebo.run_design(placebo.SHIFTED_FORWARD, dates, series, market, study, prepared, runs=10)
    with pytest.raises(ValueError, match="pre-event window"):
        placebo.run_design(placebo.GROUPED, dates, series, market, study, prepared, runs=10)
    assert placebo.keys_for(True) == placebo.DESIGN_KEYS
    assert placebo.keys_for(False)[-3:] == (placebo.SHIFTED, placebo.SHIFTED_FORWARD, placebo.GROUPED)
    out = placebo.run(dates, series, market, study, event_dates, runs=20)
    assert not {"shifted", "shifted_forward", "grouped_forward", "shifted_draws"} & set(out)


def test_a_pre_event_run_on_bunched_synthetic_events_stores_the_shifted_design():
    """Synthetic returns, twelve events placed in pairs a few days apart and studied over the pre-event window
    with every event kept: the shifted design's runs share exactly the real days, unlike the any-day draws."""
    dates, series, market, _ = make(seed=11, days=1500)
    indices = [600, 603, 640, 642, 700, 705, 900, 902, 1000, 1004, 1200, 1203]
    event_dates = [iso(dates[i]) for i in indices]
    pre = {"data_through": int(dates[-1]), "window": list(events.PRE_WINDOW),
           "directions": {"raise": events.study(dates, series, market, event_dates, events.PRE_WINDOW, True)}}
    taken = sorted({i + d for i in indices for d in range(events.PRE_WINDOW[0], events.WINDOW[1] + 1)})
    out = placebo.run(dates, series, market, pre, event_dates, runs=200, blocked_days=taken, separate=False)
    real = pre["directions"]["raise"]["overlap"]["shared_days"]
    # Ten-day windows k days apart share 10 - k: pairs 3, 2, 5, 2, 4 and 3 days apart, 7 + 8 + 5 + 8 + 6 + 7.
    assert real == 41
    assert out["shifted"]["shared_days_every_draw"] == {"raise": real}
    assert out["shared_days"]["shifted"] == {"raise": float(real)}
    assert out["shared_days"]["placebo"]["raise"] < real
    assert out["shifted"]["offsets_checked_sql_and_numpy"] == out["shifted"]["offsets_allowed"]
    assert sum(out["shifted"]["passed"]["runs_by_count"].values()) == 200
    # Moved on: the last event (1203) can go at most 1499 - 1203 = 296 days, and the moved windows must miss the
    # real ones, so every forward offset lies in 1 to 296; the forward draws keep the 41 shared days too.
    forward = out["shifted_forward"]
    assert forward["side"] == "after" and out["shifted"]["side"] == "before"
    assert forward["trading_days_after_last_window"] == 1499 - 1202
    assert out["shifted_draws"] == {"before": 200, "after": 200, "after_by_group": 200}
    assert 0 < forward["offset_range"][0] <= forward["offset_range"][1] <= 296
    assert out["shifted"]["offset_range"][1] < 0
    assert forward["shared_days_every_draw"] == {"raise": real} and out["shared_days"]["shifted_forward"] == {
        "raise": float(real)}
    assert forward["offsets_checked_sql_and_numpy"] == forward["moved_days_checked_sql_and_numpy"] == \
        forward["offsets_allowed"]
    assert forward["beyond"]["averages"] == 2 and 0 <= forward["beyond"]["mean_share"] <= 1
    # Group by group: the six pairs are six groups (pairs 40 or more days apart share nothing), each moved on alone.
    grouped = out["grouped_forward"]
    assert grouped["groups"] == 6 and grouped["windows_by_group"] == [2] * 6 and grouped["draws"] == 200
    assert grouped["shared_days_every_draw"] == {"raise": real} and out["shared_days"]["grouped_forward"] == {
        "raise": float(real)}
    assert grouped["draws_checked_sql_and_numpy"] == 200
    assert grouped["moved_days_checked_sql_and_numpy"] == sum(grouped["offsets_by_group"])
    # Each pair spans its two windows: 3 + 10, 2 + 10, 5 + 10, 2 + 10, 4 + 10 and 3 + 10 days.
    assert grouped["room"]["days_needed"] == 79 and grouped["room"]["days_needed"] < grouped["room"]["days_free"]


# Both sides of the shifted design: offsets back and on.

def test_forward_offsets_never_touch_a_real_window_or_run_past_the_data_by_hand():
    """The three-event toy (positions 0 to 22, real windows {8, 9}, {9, 10} and {12, 13}). Moved on by k, the
    windows start at 8 + k, 9 + k and 12 + k and end at 9 + k, 10 + k and 13 + k:
        k = 1 to 5   the first window starts on or before 13, inside the real windows: refused
        k = 6, 7, 8  the windows {14, 15} to {21, 22}: clear of the real days and inside the data
        k = 9        the last event moves to position 23, a day the data does not have: refused
        k = 10       the last window is {22, 23}: day 23 is past the end
    SQL (sql/moved_window_days.sql) and numpy count the same moved days for every k, and only 6, 7 and 8 find none
    on a real window and none past the end."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    assert list(placebo.allowed_offsets(real, pool, "after")) == [6, 7, 8]
    assert list(placebo.allowed_offsets(real, pool, "before")) == [-8, -7, -6]
    blocked = placebo.real_window_days(real, window)
    assert blocked == [8, 9, 10, 12, 13]
    last = len(dates) - 1
    assert placebo.moved_days(real, {"raise": 3}, 5, window, blocked, last) == {
        "raise": {"event_days": 6, "on_blocked": 1, "past_end": 0}}           # windows {13,14} {14,15} {17,18}
    assert placebo.moved_days(real, {"raise": 3}, 10, window, blocked, last) == {
        "raise": {"event_days": 6, "on_blocked": 0, "past_end": 1}}           # windows {18,19} {19,20} {22,23}
    rows = [(k, "raise", int(i), int(i) + k + d) for k in range(1, 11) for i in real for d in (-2, -1)]
    by_sql = placebo.moved_days_sql(rows, blocked, last)
    for k in range(1, 11):
        by_numpy = placebo.moved_days(real, {"raise": 3}, k, window, blocked, last)["raise"]
        assert by_sql[(k, "raise")] == by_numpy
        clear = by_numpy["on_blocked"] == 0 and by_numpy["past_end"] == 0 and 14 + k <= last
        assert clear == (k in (6, 7, 8))
    assert placebo.check_moved_days(real, {"raise": 3}, [6, 7, 8], window, blocked, last) == 3
    with pytest.raises(ValueError, match="fall on a real window"):
        placebo.check_moved_days(real, {"raise": 3}, [5], window, blocked, last)
    with pytest.raises(ValueError, match="past the data's end"):
        placebo.check_moved_days(real, {"raise": 3}, [10], window, blocked, last)


def test_forward_draws_by_hand_share_the_real_days_and_sql_agrees():
    """Drawn on only: the offsets 6, 7 and 8, averages 0.4, 0.3 and 0.5 (worked out above). The real 0.45 has one
    of three at or above it, so a third of the placebo averages lie beyond it; moved back (0.0, 0.1, 0.2) none do.
    The windows of every forward offset share one day, counted alike by SQL and numpy."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    assert placebo.check_shifted_shared(dates, real, {"raise": 3}, [6, 7, 8], window) == {
        "real": {"raise": 1}, "offsets_checked": 3}
    rows = [(str(k), "raise", w[0], day) for k in (6, 7, 8)
            for w in placebo.shifted_windows(dates, real, {"raise": 3}, k, window)["raise"] for day in w]
    for k in ("6", "7", "8"):
        assert events.overlap_sql(rows)[(k, "raise")]["shared_days"] == 1
    forward = placebo.simulate_shifted(dates, market, cars, pool, {"raise": 3}, runs=3000, seed=5, window=window,
                                       side="after")
    assert set(forward["drawn"]) == {6, 7, 8} and forward["moved_checked"] == 3
    by_hand = {6: 0.4, 7: 0.3, 8: 0.5}
    for k, mean in zip(forward["drawn"], forward["means"]["raise"][:, 0]):
        assert mean == pytest.approx(by_hand[int(k)])
    share = placebo.share_beyond(0.45, forward["means"]["raise"][:, 0])
    assert share == pytest.approx((forward["drawn"] == 8).mean()) and abs(share - 1 / 3) < 0.03
    back = placebo.simulate_shifted(dates, market, cars, pool, {"raise": 3}, runs=300, seed=5, window=window,
                                    side="before")
    assert set(back["drawn"]) == {-8, -7, -6}
    assert placebo.share_beyond(0.45, back["means"]["raise"][:, 0]) == 0.0
    assert placebo.share_beyond(-0.25, [-0.3, -0.25, 0.0, 0.4]) == 0.5        # at or below a negative real one


def test_a_side_no_offset_fits_stores_no_runs_and_the_closest_offset():
    """The toy cut at position 18 (dates 100 to 118), the candidates after the real windows only 16, 17 and 18.
    Moved on, the last event (14) may go at most 4 days: k = 1 puts the events on 11, 12, 15 (none a candidate),
    k = 2 on 12, 13, 16 (two off), k = 3 on 13, 14, 17 (two off), k = 4 on 14, 15, 18 (two off). No offset fits; the
    closest is k = 2, two of three windows off, out of four offsets that keep the set in the data. Moved back the
    offsets -8, -7 and -6 still fit. 18 - 13 = 5 trading days follow the last real window ({12, 13})."""
    dates, pool, cars, market, window = three_event_toy()
    dates, keep = dates[:19], pool <= 18
    pool, cars = pool[keep], cars[:, keep]
    real = placebo.real_positions(dates, market)
    assert not placebo.allowed_offsets(real, pool, "after").size
    assert placebo.closest_offset(real, pool, len(dates), window, "after") == {
        "offset": 2, "windows_off": 2, "windows": 3, "fit_in_data": 4}
    prepared = {"window": window, "pool": pool, "names": ["X"], "table": cars, "sizes": {"raise": 3},
                "blocked_days": None}
    block, simulated = placebo.shifted_block(dates, market, prepared, 50, 1, "after")
    assert simulated is None
    assert block["offsets_allowed"] == 0 and block["draws"] == 0 and "directions" not in block
    assert block["trading_days_after_last_window"] == 5
    back, simulated = placebo.shifted_block(dates, market, prepared, 50, 1, "before")
    assert back["offsets_allowed"] == 3 and back["draws"] == 50 and back["offset_range"] == [-8, -6]
    assert back["directions"]["raise"]["X"]["share_beyond"] == 0.0
    assert back["beyond"] == {"averages": 1, "mean_share": 0.0, "under_2_5_percent": 1}


@pytest.mark.parametrize("seed", range(5))
def test_forward_draws_of_bunched_events_share_the_real_days_and_stay_in_the_data(seed):
    """Real events on days 700 to 800 of 0 to 899: moved on, a set fits only where every window lands after the
    real ones and before day 900."""
    dates, pool, market, window, sizes = bunched_example(seed)
    real = placebo.real_positions(dates, market)
    offsets = placebo.allowed_offsets(real, pool, "after")
    if not offsets.size:
        pytest.skip("no forward offset fits this draw of events")
    table = np.random.default_rng(seed).normal(size=(2, len(pool)))
    simulated = placebo.simulate_shifted(dates, market, table, pool, sizes, runs=100, seed=seed, window=window,
                                         side="after")
    real_days = {int(i) + d for i in real for d in range(window[0], window[1] + 1)}
    for k in simulated["drawn"]:
        moved = {int(i) + int(k) + d for i in real for d in range(window[0], window[1] + 1)}
        assert k > 0 and real_days.isdisjoint(moved) and max(moved) <= len(dates) - 1


# The fifth design: each group of windows that share days moved on by its own offset.

def test_every_allowed_pair_of_group_offsets_on_the_three_event_toy_by_hand():
    """The three-event toy: real windows {8, 9}, {9, 10} and {12, 13}. The first two share day 9, so they are group
    A (events 10 and 11); the third shares no day, so it is group B (event 14) on its own.
    Moved on by its own k > 0, each group must land on candidate days (16 to 22 after the real windows):
        A: 10 + kA >= 16 and 11 + kA <= 22, so kA = 6 to 11 (six offsets)
        B: 14 + kB >= 16 and 14 + kB <= 22, so kB = 2 to 8 (seven offsets)
    That is 42 pairs. Moved, A covers days 8 + kA to 10 + kA and B days 12 + kB to 13 + kB. They share no day when B
    ends before A starts (13 + kB < 8 + kA, kB <= kA - 6) or A ends before B starts (10 + kA < 12 + kB,
    kB >= kA - 1), so a pair clashes exactly when kA - 5 <= kB <= kA - 2:
        kA = 6:  kB 2, 3, 4 clash;     allowed kB = 5, 6, 7, 8
        kA = 7:  kB 2 to 5 clash;      allowed kB = 6, 7, 8
        kA = 8:  kB 3 to 6 clash;      allowed kB = 2, 7, 8
        kA = 9:  kB 4 to 7 clash;      allowed kB = 2, 3, 8
        kA = 10: kB 5 to 8 clash;      allowed kB = 2, 3, 4
        kA = 11: kB 6 to 8 clash;      allowed kB = 2, 3, 4, 5
    20 allowed pairs. Under (8, 2), B lands on 16 (window {14, 15}) and A on 18 and 19 (windows {16, 17} and
    {17, 18}): the groups swap places, share no day, and A's windows still share one day. Average
    (0.6 - 0.5 + 0.3) / 3 = 0.4 / 3. Under (6, 5): A on 16 and 17, B on 19: (0.6 + 0.5 + 0.3) / 3 = 1.4 / 3."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    groups = placebo.window_groups(real, window)
    assert [list(g) for g in groups] == [[0, 1], [2]]
    choices = placebo.group_offsets(real, groups, pool)
    assert [list(c) for c in choices] == [[6, 7, 8, 9, 10, 11], [2, 3, 4, 5, 6, 7, 8]]
    by_hand = {6: [5, 6, 7, 8], 7: [6, 7, 8], 8: [2, 7, 8], 9: [2, 3, 8], 10: [2, 3, 4], 11: [2, 3, 4, 5]}
    pairs = [(a, b) for a, bs in by_hand.items() for b in bs]
    assert len(pairs) == 20
    assert placebo.allowed_group_offsets(real, groups, pool, window) == pairs
    assert placebo.group_spans(real, groups, (8, 2), window) == [(16, 18), (14, 15)]
    assert list(placebo.clashing([(16, 18), (14, 15)])) == [False, False]
    assert list(placebo.clashing(placebo.group_spans(real, groups, (8, 3), window))) == [True, True]
    # The groups cover 3 + 2 = 5 days; candidate windows after the first real one cover days 14 to 22, 9 - 1 = 8
    # (positions 16 to 22, 22 - 16 + 2).
    assert placebo.room(real, groups, pool, window) == {"days_needed": 5, "days_free": 8}

    # Drawn at random: only the 20 pairs come up, each about a twentieth of the time, each run's average is its pair's.
    simulated = placebo.simulate_grouped(dates, market, cars, pool, {"raise": 3}, runs=4000, seed=3, window=window)
    drawn = [tuple(d) for d in simulated["drawn"]]
    assert set(drawn) == set(pairs) and all(abs(drawn.count(p) / 4000 - 1 / 20) < 0.015 for p in pairs)
    for (a, b), mean in zip(drawn, simulated["means"]["raise"][:, 0]):
        assert mean == pytest.approx(cars[0, np.searchsorted(pool, real + np.array([a, a, b]))].mean())
    assert simulated["means"]["raise"][drawn.index((8, 2)), 0] == pytest.approx(0.4 / 3)
    assert simulated["means"]["raise"][drawn.index((6, 5)), 0] == pytest.approx(1.4 / 3)
    # 6 + 7 offsets checked for blocked days and the data's end; every draw checked for shared days.
    assert simulated["moved_checked"] == 13 and simulated["check"] == {"real": {"raise": 1}, "draws_checked": 4000}


@pytest.mark.parametrize("seed", range(4))
def test_grouped_draws_keep_every_shared_day_and_no_two_moved_groups_overlap(seed):
    """Real events bunched as tariff actions were, in a long run of days with room after them: every draw shares, in
    each direction, exactly the real days, its moved groups share no day with one another, no moved window touches a
    real one or leaves the data, and every group moves on."""
    rng = np.random.default_rng(seed)
    dates = 100 + np.arange(1400)
    raise_days = np.sort(rng.choice(np.arange(700, 800), size=8, replace=False))
    ease_days = np.sort(rng.choice(np.arange(720, 790), size=4, replace=False))
    window = events.PRE_WINDOW
    real_days = {int(i) + d for i in np.concatenate([raise_days, ease_days]) for d in range(window[0], window[1] + 1)}
    pool = np.array([i for i in range(140, 1400) if not real_days & set(range(i + window[0], i + window[1] + 1))])
    market = {"directions": {"raise": {"used_days": [int(dates[i]) for i in raise_days]},
                             "ease": {"used_days": [int(dates[i]) for i in ease_days]}}}
    sizes = {"raise": 8, "ease": 4}
    table = rng.normal(size=(2, len(pool)))
    simulated = placebo.simulate_grouped(dates, market, table, pool, sizes, runs=200, seed=seed, window=window)
    real = placebo.real_positions(dates, market)
    groups = simulated["groups"]
    assert len(simulated["drawn"]) == 200
    real_windows = placebo.shifted_windows(dates, real, sizes, 0, window)
    shared = {d: events.overlap(w)["shared_days"] for d, w in real_windows.items()}
    assert shared["raise"] > 0
    label = np.empty(len(real), dtype=int)
    for g, members in enumerate(groups):
        label[members] = g
    for offsets, picked in zip(simulated["drawn"], simulated["draws"]):
        moved = real + np.asarray(offsets)[label]
        assert min(offsets) > 0 and list(pool[picked]) == list(moved)
        assert placebo.shared_in_runs([picked], pool, sizes, window) == {d: float(n) for d, n in shared.items()}
        days = [set(range(int(moved[members].min()) + window[0], int(moved[members].max()) + window[1] + 1))
                for members in groups]
        for a in range(len(days)):
            assert real_days.isdisjoint(days[a]) and max(days[a]) <= len(dates) - 1
            for b in range(a + 1, len(days)):
                assert days[a].isdisjoint(days[b])


def test_sql_and_numpy_count_moved_groups_and_their_shared_days_alike():
    """On the toy, by group: sql/moved_window_days.sql and numpy count the same moved days for every group and every
    offset 1 to 10, and of those only A's 6 to 10 and B's 2 to 8 are clear. For a draw,
    sql/shared_event_days.sql and numpy count 1 shared day within the groups and none between; a draw whose groups
    clash, (8, 3), shares B's window day 16 with A's first window, so 1 more day, between the groups."""
    dates, pool, cars, market, window = three_event_toy()
    real = placebo.real_positions(dates, market)
    groups = placebo.window_groups(real, window)
    blocked, last = placebo.real_window_days(real, window), len(dates) - 1
    directions = ["raise"] * 3
    rows = [(g, k, "raise", int(real[i]), int(real[i]) + k + d) for g, members in enumerate(groups)
            for k in range(1, 11) for i in members for d in (-2, -1)]
    by_sql = placebo.moved_days_sql(rows, blocked, last, by_group=True)
    for g, members in enumerate(groups):
        for k in range(1, 11):
            by_numpy = placebo.moved_group_days(real, directions, members, k, window, blocked, last)["raise"]
            assert by_sql[(g, k, "raise")] == by_numpy
            clear = not by_numpy["on_blocked"] and not by_numpy["past_end"] and int(real[members].max()) + k <= last
            assert clear == (k in (range(6, 11) if g == 0 else range(2, 9)))
    # Group A moved 2: windows {10, 11} and {11, 12}; days 10 and 12 are real window days (11 is not).
    assert placebo.moved_group_days(real, directions, groups[0], 2, window, blocked, last) == {
        "raise": {"event_days": 4, "on_blocked": 2, "past_end": 0}}
    choices = placebo.group_offsets(real, groups, pool)
    assert placebo.check_moved_groups(real, {"raise": 3}, groups, choices, window, blocked, last) == 13
    with pytest.raises(ValueError, match="fall on a real window"):
        placebo.check_moved_groups(real, {"raise": 3}, groups, [np.array([2]), np.array([2])], window, blocked, last)

    rows = [("0", "raise", 18, 16, 0), ("0", "raise", 18, 17, 0), ("0", "raise", 19, 17, 0), ("0", "raise", 19, 18, 0),
            ("0", "raise", 16, 14, 1), ("0", "raise", 16, 15, 1)]
    counts = events.overlap_sql(rows, by_group=True)[("0", "raise")]
    assert counts == events.overlap_by_group([[16, 17], [17, 18], [14, 15]], [0, 0, 1])
    assert (counts["shared_days"], counts["shared_days_within_groups"], counts["shared_days_between_groups"],
            counts["event_groups"]) == (1, 1, 0, 2)
    assert placebo.check_grouped_shared(real, {"raise": 3}, groups, [(8, 2), (6, 5)], window) == {
        "real": {"raise": 1}, "draws_checked": 2}
    with pytest.raises(ValueError, match="1 days within and 1 between"):
        placebo.check_grouped_shared(real, {"raise": 3}, groups, [(8, 3)], window)
    # Without groups, the query gives the counts it always gave.
    assert events.overlap_sql([r[:4] for r in rows]) == {("0", "raise"): events.overlap([[16, 17], [17, 18], [14, 15]])}


def test_grouped_draws_stop_when_the_sql_query_and_numpy_disagree(monkeypatch):
    dates, pool, cars, market, window = three_event_toy()
    real = events.overlap_sql
    monkeypatch.setattr(events, "overlap_sql", lambda rows, by_group=False: {
        k: dict(v, shared_days_between_groups=v["shared_days_between_groups"] + 1)
        for k, v in real(rows, by_group).items()})
    with pytest.raises(ValueError, match="disagree on shared days by group"):
        placebo.simulate_grouped(dates, market, cars, pool, {"raise": 3}, runs=10, window=window)


def test_where_no_grouped_draw_fits_the_closest_is_stored():
    """The toy cut at position 18: after the real windows only 16, 17 and 18 are candidates, so A may move 6 or 7 and
    B 2, 3 or 4. Candidate windows there cover days 14 to 17, 18 - 16 + 2 = 4 days, and the groups need 3 + 2 = 5:
    no draw can fit. Indeed every one of the 6 pairs clashes (A covers 14 to 16 or 15 to 17, B 14 to 15, 15 to 16 or
    16 to 17), so the closest still has both groups sharing a day."""
    dates, pool, cars, market, window = three_event_toy()
    dates, keep = dates[:19], pool <= 18
    pool, cars = pool[keep], cars[:, keep]
    real = placebo.real_positions(dates, market)
    groups = placebo.window_groups(real, window)
    assert [list(c) for c in placebo.group_offsets(real, groups, pool)] == [[6, 7], [2, 3, 4]]
    assert placebo.allowed_group_offsets(real, groups, pool, window) == []
    prepared = {"window": window, "pool": pool, "names": ["X"], "table": cars, "sizes": {"raise": 3},
                "blocked_days": None}
    block, simulated = placebo.grouped_block(dates, market, prepared, 50, 1)
    assert simulated is None and "directions" not in block
    assert block["room"] == {"days_needed": 5, "days_free": 4}
    assert (block["draws"], block["groups"], block["windows_by_group"], block["offsets_by_group"]) == (0, 2, [2, 1],
                                                                                                         [2, 3])
    assert block["closest"]["groups_clashing"] == 2 and block["closest"]["tries"] == placebo.GROUP_TRIES
    assert block["closest"]["offsets"][0] in (6, 7) and block["closest"]["offsets"][1] in (2, 3, 4)
    assert block["moved_days_checked_sql_and_numpy"] == 5 and block["groups_without_offset"] == 0

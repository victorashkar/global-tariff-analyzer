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

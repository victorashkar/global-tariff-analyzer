"""Placebo dates: the same event study on random days with no tariff action.

If tariff news moved an industry, its average on the real signing days should look
unusual next to averages on ordinary days. So:

  1. Candidate days: trading days from PLACEBO_START to the end of the stored study whose
     window shares no day with the window of any listed or left-out tariff document.
  2. One run: draw as many days as the real study used in each direction (windows never
     overlap each other), then compute the same averages, t statistics and t-test p-values.
  3. Repeat RUNS times with a fixed seed, so a refresh on the same data stores the same figures.

Empirical p-value of a real average: the share of runs whose average is at least as far out
on the same side, doubled for a two-sided reading (and at most 1). It assumes nothing about
the shape of returns, only that the candidate days are like the event days apart from the news.
They are not in one way: days of tariff news can be stormier in both directions. The same
empirical p of the t statistic divides each average by its own events' spread, so it asks
whether the moves leaned one way, not only whether they were large.

Only the distribution is stored: percentiles, the empirical p-values, and how many of the
averages passed 5% in each run. The raw returns stay in the ignored cache.
"""
import math

import numpy as np

from . import events, significance

PLACEBO_START = "2016-01-01"
RUNS = 2000
SEED = 20250402
PERCENTILES = (2.5, 5, 25, 50, 75, 95, 97.5)
LEVEL = 0.05


def event_indices(dates, iso_dates):
    found = (events.event_index(dates, d) for d in iso_dates)
    return sorted({i for i in found if i is not None})


def overlaps(i, j, window=events.WINDOW):
    """Do the windows that start at trading days i and j share a day?"""
    return abs(i - j) <= window[1] - window[0]


def candidates(dates, blocked, start=PLACEBO_START, window=events.WINDOW):
    """Trading days on or after `start` with a full estimation period and a window inside the data
    that shares no day with the window of any blocked (event) day."""
    first = events.to_int(start)
    blocked = np.array(sorted(blocked), dtype=int)
    out = []
    for i in range(events.GAP_DAYS + events.ESTIMATION_DAYS - window[0], len(dates) - window[1]):
        if dates[i] < first:
            continue
        if blocked.size and np.abs(blocked - i).min() <= window[1] - window[0]:
            continue
        out.append(i)
    return np.array(out, dtype=int)


def car_table(dates, industries, market, pool, window=events.WINDOW):
    """(pool kept, names, array industries x days of abnormal returns). Days where any industry has
    no result (a missing return) are dropped from the pool."""
    names = list(industries)
    columns, kept = [], []
    for i in pool:
        results = [events.abnormal(dates, industries[name], market, int(i), window) for name in names]
        if all(results):
            kept.append(int(i))
            columns.append([r["car"] for r in results])
    return np.array(kept, dtype=int), names, np.array(columns).T.reshape(len(names), len(kept))


def draw(rng, pool, total, window=events.WINDOW, tries=10000):
    """Positions in the pool of `total` days whose windows do not overlap, in random order.
    Every such set is equally likely: a draw that overlaps is thrown away and drawn again."""
    if total > len(pool):
        raise ValueError("the pool has %d days, fewer than the %d asked for" % (len(pool), total))
    for _ in range(tries):
        picked = rng.choice(len(pool), size=total, replace=False)
        days = np.sort(pool[picked])
        if np.all(np.diff(days) > window[1] - window[0]):
            return picked
    raise ValueError("no set of %d separate windows found in %d tries" % (total, tries))


def averages(cars):
    """Mean, t and t-test p of each row of abnormal returns (industries x events), as in events.study."""
    n = cars.shape[1]
    mean = cars.mean(axis=1)
    se = cars.std(axis=1, ddof=1) / math.sqrt(n)
    t = mean / se
    return mean, t, np.array([significance.student_p(float(x), n - 1) for x in t])


def simulate(table, pool, sizes, runs=RUNS, seed=SEED, window=events.WINDOW):
    """{"means" and "ts": {direction: array runs x industries}, "passed": array of how many averages per run
    had a t-test p below LEVEL, "draws": the positions drawn, "sizes": days per direction}."""
    rng = np.random.default_rng(seed)
    means = {d: np.empty((runs, table.shape[0])) for d in sizes}
    ts = {d: np.empty((runs, table.shape[0])) for d in sizes}
    passed = np.zeros(runs, dtype=int)
    draws = []
    for run in range(runs):
        picked = draw(rng, pool, sum(sizes.values()), window)
        draws.append(picked)
        start = 0
        for direction, size in sizes.items():
            mean, t, p = averages(table[:, picked[start:start + size]])
            means[direction][run], ts[direction][run] = mean, t
            passed[run] += int((p < LEVEL).sum())
            start += size
    return {"means": means, "ts": ts, "passed": passed, "draws": draws, "sizes": dict(sizes)}


def empirical_p(real, placebo):
    """Two-sided: the smaller share of placebo values at or beyond the real one on either side, doubled."""
    placebo = np.asarray(placebo, dtype=float)
    below, above = float((placebo <= real).mean()), float((placebo >= real).mean())
    return min(1.0, 2 * min(below, above))


def summarize(market, names, simulated, seed, pool_dates):
    """The stored figures. `market` is the stored real study; its averages are compared with the runs."""
    runs = len(simulated["passed"])
    out = {"seed": seed, "runs": runs, "start": PLACEBO_START, "data_through": market["data_through"],
           "window": market["window"], "candidate_days": len(pool_dates),
           "first_day": int(pool_dates[0]), "last_day": int(pool_dates[-1]), "level": LEVEL,
           "draw": dict(simulated["sizes"]),
           "percentiles": list(PERCENTILES), "directions": {}}
    for direction, means in simulated["means"].items():
        block = {}
        for k, name in enumerate(names):
            stored = market["directions"][direction]["industries"][name]
            real, values = stored["mean_car"], means[:, k]
            block[name] = {"real": round(real, 4), "real_t": round(stored["t"], 4),
                           "p_t": round(empirical_p(stored["t"], simulated["ts"][direction][:, k]), 4),
                           "percentiles": [round(float(v), 4) for v in np.percentile(values, PERCENTILES)],
                           "share_below": round(float((values < real).mean()), 4),
                           "p": round(empirical_p(real, values), 4)}
        out["directions"][direction] = block
    real_passed = sum(significance.student_p(r["t"], r["events"] - 1) < LEVEL
                      for block in market["directions"].values() for r in block["industries"].values()
                      if r["t"] is not None)
    counts = np.bincount(simulated["passed"])
    out["passed"] = {"real": real_passed, "tested": sum(len(n) for n in out["directions"].values()),
                     "runs_by_count": {str(c): int(n) for c, n in enumerate(counts) if n},
                     "share_at_least_real": round(float((simulated["passed"] >= real_passed).mean()), 4),
                     "mean": round(float(simulated["passed"].mean()), 3)}
    return out


def same_returns(dates, industries, market_returns, market, event_dates, tolerance=1e-6):
    """Do these returns give the stored study's averages? The library revises past returns, so a
    cache from another download can differ; the placebo runs must use the returns the study used."""
    for direction, block in market["directions"].items():
        again = events.study(dates, industries, market_returns, event_dates[direction], tuple(market["window"]))
        if again["used_days"] != block["used_days"]:
            return False
        for name, stored in block["industries"].items():
            mean = again["industries"][name]["mean_car"]
            if (mean is None) != (stored["mean_car"] is None) or (mean is not None and abs(mean - stored["mean_car"]) > tolerance):
                return False
    return True


def cut(dates, industries, market_returns, last_day):
    keep = dates <= last_day
    return dates[keep], {name: series[keep] for name, series in industries.items()}, market_returns[keep]


def run(dates, industries, market_returns, market, blocked_dates, runs=RUNS, seed=SEED):
    """The whole placebo study on returns already cut at the stored study's last day."""
    window = tuple(market["window"])
    pool = candidates(dates, event_indices(dates, blocked_dates), window=window)
    pool, names, table = car_table(dates, industries, market_returns, pool, window)
    sizes = {d: len(block["used_days"]) for d, block in market["directions"].items()}
    simulated = simulate(table, pool, sizes, runs, seed, window)
    return summarize(market, names, simulated, seed, dates[pool])

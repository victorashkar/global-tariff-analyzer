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

A second design answers that. Matched to the market move: each event day's market move is the
market return over its window with the sign dropped (|signing day + next day|). The candidate
days' moves are cut into ten deciles, and each event day stands for one placebo day drawn from
the candidates in its own decile, so a run has as many stormy days as the real study had. Its
averages then ask whether industries moved more on tariff days than on equally stormy days
without tariff news. The same seed, number of runs and non-overlap rule apply.

A third design asks whether tariff days were unusual for each industry, not for the market. Matched
to each industry's own volatility: for every candidate and event day and every industry, the standard
deviation of that industry's daily returns over the 60 trading days ending 11 days before the window
(the event study's own gap, so the measure never touches the event). Each industry's candidate days are
cut into ten deciles of its own measure, and each event day stands for a placebo day drawn from the
event's decile for that industry. The draw is per industry, so each industry gets its own placebo days in
a run (still as many as the events, still never overlapping), and its figures are stored per industry.
The measure is computed twice: with numpy and with tariffatlas/sql/pre_event_volatility.sql in SQLite
over the same returns; the run refuses to go on if the two differ by more than 1e-9.

The pre-event window (events.PRE_WINDOW, the ten trading days before signing or before the first
dated announcement) gets the same three designs, run on their own (`pre_event` in the stored file).
Its candidate windows touch no day from ten days before any listed or left-out action's signing or
announcement to the day after its signing. The real pre-event windows share days, so the placebo windows
may too: a run draws distinct days and does not throw away draws whose windows overlap.

That is not the fair null for this window. Random days rarely bunch together the way tariff actions did, so the
placebo windows share far fewer days than the real ones, their averages are spread too narrowly, and the empirical
p-values come out too small. A fourth design, for the pre-event window only, keeps the bunching. Shifted together:
each run moves the whole set of real windows (both directions at once) by one offset of trading days, drawn with
the same seed from every offset that makes each moved window a candidate window (inside the sample, from
PLACEBO_START on, with returns for every industry, and touching no day the real actions block, so outside every
real window). Two real windows k days apart are still k days apart after the move, so every draw shares exactly
the days the real set shares. The shared days of every allowed offset are counted with numpy and with
tariffatlas/sql/shared_event_days.sql; the run refuses to go on unless the two agree and equal the real count.

Offsets run both ways. Moved back (`shifted`), the set lands in the years before the actions; moved on
(`shifted_forward`), it lands after them, in the same market regime, wherever the whole moved set still fits: every
moved window ends on or before the data's last day and touches no blocked day. The two sides are run apart, each
from its own generator, as two parallel tasks; each stores how many offsets its side allows and how many runs it
drew, and for each real average the share of its placebo averages at or beyond it on its own side. For every
offset of a side, tariffatlas/sql/moved_window_days.sql counts the moved days that fall on a blocked day or past
the data's end, beside numpy; both must find none. A side no offset fits stores no runs, and says which offset came
closest (the fewest moved windows off the candidate days) instead.

Moved on whole, the set needs as many trading days after the actions as the actions themselves spanned, and the
returns may not run that far for a long time. A fifth design (`grouped_forward`) keeps the bunching in less room.
The real windows split into groups that share days: windows that share a day, directly or through a chain of windows
each sharing a day with the next, are one group, so windows of different groups share none. Each group moves on by
its own offset, drawn with the seed from the offsets that keep each of its windows a candidate window, and a draw is
kept only if the moved groups share no day with one another (otherwise it is thrown away whole and drawn again, so
every allowed combination is equally likely). Inside a group the windows keep their spacing, so a draw shares within
its groups exactly the days the real set shares, and nothing between them. sql/moved_window_days.sql counts, by group
and offset, the moved days on a blocked day or past the data's end, and sql/shared_event_days.sql the shared days of
every kept draw within and between groups, beside numpy; the run stops unless they agree. The stored block says how
many offsets each group allows, how many days the moved groups need against the days candidate windows can cover,
and how many runs fit; where none does, which of the tries came closest (the fewest groups sharing a day).

Each design starts its own random generator from the seed, so the designs can run apart (the Airflow DAG
airflow/dags/refresh_markets.py runs them as parallel tasks) and give the figures they give together: `prepare`
finds the candidate days and their abnormal returns, `run_design` runs one design, `assemble` puts the stored
block together, and `run` does them all in turn (the fourth and fifth only where windows may share days).

Only the distribution is stored: percentiles, the empirical p-values, and how many of the
averages passed 5% in each run, for each design. The raw returns stay in the ignored cache.
"""
import itertools
import math
import sqlite3
from pathlib import Path

import numpy as np

from . import events, significance

PLACEBO_START = "2016-01-01"
RUNS = 2000
SEED = 20250402
PERCENTILES = (2.5, 5, 25, 50, 75, 95, 97.5)
LEVEL = 0.05
VOLATILITY_DAYS = 60
VOLATILITY_SQL = Path(__file__).resolve().parent / "sql" / "pre_event_volatility.sql"
MOVED_SQL = Path(__file__).resolve().parent / "sql" / "moved_window_days.sql"
SQL_TOLERANCE = 1e-9


def event_indices(dates, iso_dates):
    found = (events.event_index(dates, d) for d in iso_dates)
    return sorted({i for i in found if i is not None})


def overlaps(i, j, window=events.WINDOW):
    """Do the windows that start at trading days i and j share a day?"""
    return abs(i - j) <= window[1] - window[0]


def candidates(dates, blocked, start=PLACEBO_START, window=events.WINDOW, blocked_days=None):
    """Trading days on or after `start` with a full estimation period and a window inside the data
    that shares no day with the window of any blocked (event) day, or, with `blocked_days` (positions),
    that contains none of those days."""
    first = events.to_int(start)
    blocked = np.array(sorted(blocked), dtype=int)
    taken = None if blocked_days is None else np.zeros(len(dates) + 1, dtype=int)
    if taken is not None:
        taken[np.array(sorted(set(blocked_days)), dtype=int) + 1] = 1
        taken = np.cumsum(taken)                   # taken[k]: blocked days before position k
    out = []
    for i in range(events.GAP_DAYS + events.ESTIMATION_DAYS - window[0], len(dates) - max(window[1], 0)):
        if dates[i] < first:
            continue
        if taken is not None:
            if taken[i + window[1] + 1] - taken[i + window[0]]:
                continue
        elif blocked.size and np.abs(blocked - i).min() <= window[1] - window[0]:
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


def separate_enough(days, window, separate):
    """Sorted days: windows that never overlap, or with `separate` False only no day twice."""
    return bool(np.all(np.diff(days) > (window[1] - window[0] if separate else 0)))


def draw(rng, pool, total, window=events.WINDOW, tries=10000, separate=True):
    """Positions in the pool of `total` days whose windows do not overlap (with `separate` False: distinct days whose
    windows may overlap), in random order. Every such set is equally likely: a draw that breaks the rule is thrown
    away and drawn again."""
    if total > len(pool):
        raise ValueError("the pool has %d days, fewer than the %d asked for" % (len(pool), total))
    for _ in range(tries):
        picked = rng.choice(len(pool), size=total, replace=False)
        days = np.sort(pool[picked])
        if separate_enough(days, window, separate):
            return picked
    raise ValueError("no set of %d separate windows found in %d tries" % (total, tries))


def market_moves(market_returns, pool, window=events.WINDOW):
    """Absolute market return over the window that starts at each day of the pool, in percentage points."""
    return np.array([abs(float(market_returns[i + window[0]:i + window[1] + 1].sum())) for i in pool])


def decile_cutoffs(moves):
    """The nine cut points (10th to 90th percentile) of the candidate days' moves."""
    return np.percentile(np.asarray(moves, dtype=float), np.arange(10, 100, 10))


def decile(moves, cutoffs):
    """Decile 1 (calmest) to 10 (stormiest) of each move. A move equal to a cut point goes to the decile above."""
    return np.searchsorted(cutoffs, np.asarray(moves, dtype=float), side="right") + 1


def draw_matched(rng, bins, wanted, pool, window=events.WINDOW, tries=10000, separate=True):
    """Positions in the pool, one per event, each drawn from the candidates in that event's decile
    (`bins`: decile -> positions; `wanted`: the decile of each event in order). No day twice and no
    two windows overlapping: a set that breaks either is thrown away whole and drawn again, so every
    allowed set is equally likely. With `separate` False, windows may overlap but no day is drawn twice."""
    for d in set(wanted):
        if list(wanted).count(d) > len(bins.get(d, ())):
            raise ValueError("decile %d has %d candidate days, fewer than its %d events"
                             % (d, len(bins.get(d, ())), list(wanted).count(d)))
    for _ in range(tries):
        picked = np.array([rng.choice(bins[d]) for d in wanted], dtype=int)
        days = np.sort(pool[picked])
        if separate_enough(days, window, separate):
            return picked
    raise ValueError("no set of %d separate matched windows found in %d tries" % (len(wanted), tries))


def averages(cars):
    """Mean, t and t-test p of each row of abnormal returns (industries x events), as in events.study."""
    n = cars.shape[1]
    mean = cars.mean(axis=1)
    se = cars.std(axis=1, ddof=1) / math.sqrt(n)
    t = mean / se
    return mean, t, np.array([significance.student_p(float(x), n - 1) for x in t])


def simulate(table, pool, sizes, runs=RUNS, seed=SEED, window=events.WINDOW, picker=None, separate=True):
    """{"means" and "ts": {direction: array runs x industries}, "passed": array of how many averages per run
    had a t-test p below LEVEL, "draws": the positions drawn, "sizes": days per direction}.
    `picker(rng)` gives one run's positions in direction order; by default any candidate days."""
    rng = np.random.default_rng(seed)
    means = {d: np.empty((runs, table.shape[0])) for d in sizes}
    ts = {d: np.empty((runs, table.shape[0])) for d in sizes}
    passed = np.zeros(runs, dtype=int)
    draws = []
    for run in range(runs):
        picked = picker(rng) if picker else draw(rng, pool, sum(sizes.values()), window, separate=separate)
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


def compare(market, names, simulated):
    """Real averages and t statistics against one design's runs: {"directions": ..., "passed": ...}."""
    out = {"directions": {}}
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


def summarize(market, runs, sizes, seed, pool_dates, compared, matched=None, volatility=None):
    """The stored figures. `market` is the stored real study; `compared` is the first design's comparison of its
    averages with the runs (see compare). `matched`, when given, is the block of the design matched to the market
    move, and `volatility` that of the design matched to each industry's own volatility (see run)."""
    out = {"seed": seed, "runs": runs, "start": PLACEBO_START, "data_through": market["data_through"],
           "window": market["window"], "candidate_days": len(pool_dates),
           "first_day": int(pool_dates[0]), "last_day": int(pool_dates[-1]), "level": LEVEL,
           "draw": dict(sizes),
           "percentiles": list(PERCENTILES)}
    out.update(compared)
    if matched is not None:
        out["matched"] = matched
    if volatility is not None:
        out["volatility_matched"] = volatility
    return out


def same_returns(dates, industries, market_returns, market, event_dates, tolerance=1e-6, keep_overlaps=False):
    """Do these returns give the stored study's averages? The library revises past returns, so a
    cache from another download can differ; the placebo runs must use the returns the study used."""
    for direction, block in market["directions"].items():
        again = events.study(dates, industries, market_returns, event_dates[direction], tuple(market["window"]),
                             keep_overlaps)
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


def matching(dates, market_returns, market, pool, window=events.WINDOW):
    """The deciles of the matched design: {"cutoffs", "bins": decile -> positions in the pool,
    "wanted": the decile of each real event day in direction order, "event_moves": their moves}."""
    cutoffs = decile_cutoffs(market_moves(market_returns, pool, window))
    pool_deciles = decile(market_moves(market_returns, pool, window), cutoffs)
    bins = {d: np.flatnonzero(pool_deciles == d) for d in range(1, 11)}
    used = [int(np.searchsorted(dates, day)) for block in market["directions"].values() for day in block["used_days"]]
    moves = market_moves(market_returns, used, window)
    return {"cutoffs": cutoffs, "bins": bins, "wanted": [int(d) for d in decile(moves, cutoffs)], "event_moves": moves}


def simulate_matched(dates, market_returns, market, table, pool, sizes, runs=RUNS, seed=SEED, window=events.WINDOW,
                     separate=True):
    """The runs of the matched design, with its deciles under "matching"."""
    found = matching(dates, market_returns, market, pool, window)
    simulated = simulate(table, pool, sizes, runs, seed, window,
                         picker=lambda rng: draw_matched(rng, found["bins"], found["wanted"], pool, window,
                                                         separate=separate))
    simulated["matching"] = found
    return simulated


# The design matched to each industry's own volatility before the event.

def pre_event_volatility(series, positions, window=events.WINDOW, days=VOLATILITY_DAYS, gap=events.GAP_DAYS):
    """Sample standard deviation (n - 1) of `series` over the `days` trading days ending `gap` + 1 days before
    the window that starts at each position: series[s - gap - days : s - gap], s = position + window[0].
    NaN where that span leaves the data or has a missing return."""
    series = np.asarray(series, dtype=float)
    out = np.full(len(positions), np.nan)
    for k, i in enumerate(positions):
        start = int(i) + window[0] - gap - days
        if start < 0:
            continue
        values = series[start:start + days]
        if len(values) == days and np.isfinite(values).all():
            out[k] = values.std(ddof=1)
    return out


def volatility_sql(industries, positions, window=events.WINDOW):
    """The same measure from tariffatlas/sql/pre_event_volatility.sql run in SQLite over the returns:
    {industry: array over positions}, NaN where the query has no row. Only the days the positions need are loaded."""
    positions = [int(i) + window[0] for i in positions]
    low = max(0, min(positions) - events.GAP_DAYS - VOLATILITY_DAYS)
    high = max(positions) + 1
    connection = sqlite3.connect(":memory:")
    try:
        try:
            connection.execute("SELECT sqrt(4)")
        except sqlite3.OperationalError:        # SQLite built without its math functions
            connection.create_function("sqrt", 1, math.sqrt, deterministic=True)
        connection.execute("CREATE TABLE daily_return (industry TEXT, position INTEGER, ret REAL)")
        connection.executemany("INSERT INTO daily_return VALUES (?, ?, ?)",
                               ((name, p, float(v) if np.isfinite(v) else None)
                                for name, series in industries.items()
                                for p, v in zip(range(low, min(high, len(series))), series[low:high])))
        found = {}
        for name, position, sd in connection.execute(VOLATILITY_SQL.read_text(encoding="utf-8")):
            found[(name, position)] = sd
    finally:
        connection.close()
    return {name: np.array([found.get((name, p), np.nan) for p in positions], dtype=float) for name in industries}


def volatility_matching(dates, industries, market, pool, window=events.WINDOW):
    """For each industry: {"cutoffs", "bins": decile -> positions in the pool, "wanted": the decile of each real
    event day in direction order, "event_sd": their volatilities, "pool_sd"}. The numpy figures must agree with
    the SQL query's within SQL_TOLERANCE."""
    used = [int(np.searchsorted(dates, day)) for block in market["directions"].values() for day in block["used_days"]]
    positions = list(pool) + used
    by_sql = volatility_sql(industries, positions, window)
    out = {}
    for name, series in industries.items():
        sd = pre_event_volatility(series, positions, window)
        if not np.array_equal(np.isnan(sd), np.isnan(by_sql[name])) or \
                np.nanmax(np.abs(sd - by_sql[name]), initial=0) > SQL_TOLERANCE:
            raise ValueError("%s: the SQL query and numpy disagree on the pre-event volatility" % name)
        pool_sd, event_sd = sd[:len(pool)], sd[len(pool):]
        if np.isnan(event_sd).any():
            raise ValueError("%s: an event day has no %d days of returns before it" % (name, VOLATILITY_DAYS))
        known = np.isfinite(pool_sd)
        cutoffs = decile_cutoffs(pool_sd[known])
        pool_deciles = np.where(known, decile(np.nan_to_num(pool_sd), cutoffs), 0)
        out[name] = {"cutoffs": cutoffs, "bins": {d: np.flatnonzero(pool_deciles == d) for d in range(1, 11)},
                     "wanted": [int(d) for d in decile(event_sd, cutoffs)], "event_sd": event_sd, "pool_sd": pool_sd}
    return out


def simulate_volatility(table, names, pool, sizes, found, runs=RUNS, seed=SEED, window=events.WINDOW, separate=True):
    """Runs of the design matched to each industry's volatility: in each run, each industry in turn gets its own
    placebo days, one per event from that event's decile for the industry. Same shape as simulate, but
    "draws" is {industry: [positions per run]}."""
    rng = np.random.default_rng(seed)
    means = {d: np.empty((runs, len(names))) for d in sizes}
    ts = {d: np.empty((runs, len(names))) for d in sizes}
    passed = np.zeros(runs, dtype=int)
    draws = {name: [] for name in names}
    for run in range(runs):
        for k, name in enumerate(names):
            picked = draw_matched(rng, found[name]["bins"], found[name]["wanted"], pool, window, separate=separate)
            draws[name].append(picked)
            start = 0
            for direction, size in sizes.items():
                mean, t, p = averages(table[k:k + 1, picked[start:start + size]])
                means[direction][run, k], ts[direction][run, k] = mean[0], t[0]
                passed[run] += int(p[0] < LEVEL)
                start += size
    return {"means": means, "ts": ts, "passed": passed, "draws": draws, "sizes": dict(sizes)}


def shared_in_runs(draws, pool, sizes, window):
    """Mean over runs of the days the drawn windows share, pair by pair, per direction (the count of
    events.overlap's "shared_days"). Two windows of L days that start k days apart share max(0, L - k).
    `draws`: one array of positions per run, or {industry: such a list}, averaged over industries."""
    if isinstance(draws, dict):
        found = [shared_in_runs(d, pool, sizes, window) for d in draws.values()]
        return {direction: round(float(np.mean([f[direction] for f in found])), 3) for direction in sizes}
    length = window[1] - window[0] + 1
    out = {}
    start = 0
    for direction, size in sizes.items():
        totals = []
        for picked in draws:
            days = pool[np.asarray(picked)[start:start + size]]
            apart = np.abs(days[:, None] - days[None, :])
            totals.append(np.triu(np.maximum(0, length - apart), 1).sum())
        out[direction] = round(float(np.mean(totals)), 3)
        start += size
    return out


def by_direction(wanted, sizes):
    counts, start = {}, 0
    for direction, size in sizes.items():
        counts[direction] = [wanted[start:start + size].count(d) for d in range(1, 11)]
        start += size
    return counts


# The three designs of both windows, by the key each is stored under ("any" is stored at the top level of the file).
DESIGN_KEYS = ("any", "matched", "volatility_matched")
# The designs of the pre-event window only, where the real windows share days: the real set moved together, back
# (to the years before the actions) and on (to the months after them), and each group moved on by its own offset.
SHIFTED = "shifted"
SHIFTED_FORWARD = "shifted_forward"
SIDES = {SHIFTED: "before", SHIFTED_FORWARD: "after"}
# The fifth design, also of the pre-event window only: each group of real windows that share days moved on by its
# own offset.
GROUPED = "grouped_forward"
PRE_EVENT_KEYS = DESIGN_KEYS + (SHIFTED, SHIFTED_FORWARD, GROUPED)


def keys_for(separate):
    """The designs of a window: the three of DESIGN_KEYS where windows never overlap, all five where they may."""
    return DESIGN_KEYS if separate else PRE_EVENT_KEYS


# The fourth design: the whole set of real windows moved by one offset.

def real_positions(dates, market):
    """Positions of the real event days the stored study used, in direction order (as the runs are sliced)."""
    return np.array([int(np.searchsorted(dates, day)) for block in market["directions"].values()
                     for day in block["used_days"]], dtype=int)


def allowed_offsets(real, pool, side=None):
    """Every offset k (in trading days) such that each real position moved by k is a candidate day of the pool,
    ascending; with `side` "before" only k < 0, with "after" only k > 0. A candidate window touches no blocked day
    and ends inside the data, so no moved window shares a day with a real window or runs past the last day, and
    k = 0 is never allowed."""
    real = np.asarray(real, dtype=int)
    pool = np.asarray(pool, dtype=int)
    if not real.size or not pool.size:
        return np.array([], dtype=int)
    inside = np.zeros(int(pool.max()) + 1, dtype=bool)
    inside[pool] = True
    out = []
    for k in pool - real.min():
        if (side == "before" and k >= 0) or (side == "after" and k <= 0):
            continue
        moved = real + k
        if moved.min() >= 0 and moved.max() < len(inside) and inside[moved].all():
            out.append(int(k))
    return np.array(sorted(out), dtype=int)


def closest_offset(real, pool, days, window, side):
    """Where no offset of a side fits: {"offset", "windows_off", "windows", "fit_in_data"}, the offset of that side
    that keeps every moved window inside the `days` trading days of the data and moves the fewest windows off the
    candidate days (the nearest such offset on a tie), and how many offsets keep the set inside the data at all.
    None when no offset of the side keeps it inside."""
    real = np.asarray(real, dtype=int)
    inside = np.zeros(days, dtype=bool)
    inside[np.asarray(pool, dtype=int)] = True
    if side == "after":
        offsets = range(1, days - max(window[1], 0) - int(real.max()))
    else:
        offsets = range(-1, -int(real.min()) - window[0] - 1, -1)
    best, fit = None, 0
    for k in offsets:
        fit += 1
        off = int((~inside[real + k]).sum())
        if best is None or off < best["windows_off"]:
            best = {"offset": int(k), "windows_off": off}
    if best is None:
        return None
    return dict(best, windows=int(real.size), fit_in_data=fit)


def moved_days_sql(rows, blocked, last, by_group=False):
    """Run sql/moved_window_days.sql: `rows` (offset, direction, event, position) of every moved window day, or with
    `by_group` (group, offset, direction, event, position); `blocked` the positions no window may touch, `last` the
    data's last position. Returns {(offset, direction): {"event_days", "on_blocked", "past_end"}}, keyed
    (group, offset, direction) with `by_group`."""
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE TABLE moved_window (move_group INTEGER, offset_days INTEGER, direction TEXT, "
                           "event INTEGER, position INTEGER)")
        connection.execute("CREATE TABLE blocked_day (position INTEGER PRIMARY KEY)")
        connection.execute("CREATE TABLE data_end (last_position INTEGER)")
        connection.executemany("INSERT INTO moved_window VALUES (?, ?, ?, ?, ?)",
                               (tuple(r) if by_group else (0,) + tuple(r) for r in rows))
        connection.executemany("INSERT INTO blocked_day VALUES (?)", ((int(b),) for b in sorted(set(blocked))))
        connection.execute("INSERT INTO data_end VALUES (?)", (int(last),))
        cursor = connection.execute(MOVED_SQL.read_text(encoding="utf-8"))
        return {(r[0], r[1], r[2]) if by_group else (r[1], r[2]):
                {"event_days": r[3], "on_blocked": r[4], "past_end": r[5]} for r in cursor.fetchall()}
    finally:
        connection.close()


def moved_days(real, sizes, offset, window, blocked, last):
    """numpy's count of what moved_days_sql gives for one offset: {direction: {"event_days", "on_blocked",
    "past_end"}}."""
    blocked = np.array(sorted(set(blocked)), dtype=int)
    out, start = {}, 0
    for direction, size in sizes.items():
        days = (np.asarray(real[start:start + size], dtype=int)[:, None] + offset
                + np.arange(window[0], window[1] + 1)[None, :]).ravel()
        out[direction] = {"event_days": int(days.size), "on_blocked": int(np.isin(days, blocked).sum()),
                          "past_end": int((days > last).sum())}
        start += size
    return out


def check_moved_days(real, sizes, offsets, window, blocked, last):
    """For every offset: the moved windows' days on a blocked day and past the data's last position, counted by
    sql/moved_window_days.sql and by numpy. Raises ValueError unless the two agree and both find none. Returns how
    many offsets were checked."""
    rows, by_numpy = [], {}
    for k in offsets:
        k = int(k)
        for direction, found in moved_days(real, sizes, k, window, blocked, last).items():
            by_numpy[(k, direction)] = found
        start = 0
        for direction, size in sizes.items():
            rows += [(k, direction, int(i), int(i) + k + d) for i in real[start:start + size]
                     for d in range(window[0], window[1] + 1)]
            start += size
    by_sql = moved_days_sql(rows, blocked, last)
    for key, expected in by_numpy.items():
        got = by_sql.get(key)
        if got != expected:
            raise ValueError("offset %d, %s: the SQL query and numpy disagree on moved days: %s vs %s"
                             % (key[0], key[1], got, expected))
        if expected["on_blocked"] or expected["past_end"]:
            raise ValueError("offset %d, %s: %d moved days fall on a real window and %d past the data's end"
                             % (key[0], key[1], expected["on_blocked"], expected["past_end"]))
    return len(offsets)


def share_beyond(real, values):
    """Share of placebo values at or beyond the real one on its own side: at or above a real value of zero or more,
    at or below a negative one."""
    values = np.asarray(values, dtype=float)
    return float((values >= real).mean() if real >= 0 else (values <= real).mean())


def shifted_windows(dates, real, sizes, offset, window):
    """{direction: [days of each window]} of the real set moved by `offset` trading days."""
    out, start = {}, 0
    for direction, size in sizes.items():
        out[direction] = [events.window_days(dates, int(i) + offset, window) for i in real[start:start + size]]
        start += size
    return out


def check_shifted_shared(dates, real, sizes, offsets, window):
    """Count the shared days of the real set moved by each offset with numpy (events.overlap) and with
    sql/shared_event_days.sql, one window_name per offset. Raises ValueError unless the two agree and every moved
    set shares exactly the days of the real set, direction by direction. Returns {"real": {direction: shared days},
    "offsets_checked": how many}."""
    real_counts = {d: events.overlap(w)["shared_days"] for d, w in shifted_windows(dates, real, sizes, 0, window).items()}
    rows, by_numpy = [], {}
    for k in offsets:
        for direction, windows in shifted_windows(dates, real, sizes, int(k), window).items():
            by_numpy[(str(int(k)), direction)] = events.overlap(windows)
            rows += [(str(int(k)), direction, w[0], day) for w in windows for day in w]
    by_sql = events.overlap_sql(rows)
    for key, expected in by_numpy.items():
        got = by_sql.get(key, events.overlap([]))
        if got != expected:
            raise ValueError("offset %s, %s: the SQL query and numpy disagree on shared days: %s vs %s"
                             % (key[0], key[1], got, expected))
        if expected["shared_days"] != real_counts[key[1]]:
            raise ValueError("offset %s, %s: the moved windows share %d days, the real ones %d"
                             % (key[0], key[1], expected["shared_days"], real_counts[key[1]]))
    return {"real": real_counts, "offsets_checked": len(offsets)}


def real_window_days(real, window):
    """Positions of every day of the real windows."""
    return sorted({int(i) + d for i in real for d in range(window[0], window[1] + 1)})


def simulate_shifted(dates, market, table, pool, sizes, runs=RUNS, seed=SEED, window=events.WINDOW, side=None,
                     blocked_days=None):
    """Runs of the shifted design: each run draws one allowed offset (of `side`, "before" or "after", or either when
    None) and moves every real window by it. Same shape as simulate, with "offsets" (the allowed offsets), "drawn"
    (the offset of each run), "check" (see check_shifted_shared) and "moved_checked" (offsets whose moved days
    sql/moved_window_days.sql and numpy both found clear of `blocked_days`, by default the real windows' days, and
    of the data's end) added."""
    real = real_positions(dates, market)
    offsets = allowed_offsets(real, pool, side)
    if not offsets.size:
        raise ValueError("no offset moves every real window into the candidate days")
    check = check_shifted_shared(dates, real, sizes, offsets, window)
    blocked = real_window_days(real, window) if blocked_days is None else blocked_days
    moved_checked = check_moved_days(real, sizes, offsets, window, blocked, len(dates) - 1)
    drawn = []

    def picker(rng):
        k = int(rng.choice(offsets))
        drawn.append(k)
        return np.searchsorted(pool, real + k)

    simulated = simulate(table, pool, sizes, runs, seed, window, picker=picker)
    simulated.update(offsets=offsets, drawn=np.array(drawn, dtype=int), check=check, moved_checked=moved_checked)
    return simulated


# The fifth design: each group of real windows that share days moved on by its own offset.

GROUP_TRIES = 10000


def window_groups(real, window):
    """The real windows split into groups that share days: a list of arrays of indices into `real`, in order of
    position, the groups in order of their first window. Two windows are in one group when a chain of windows, each
    sharing a day with the next, joins them, whatever their direction; windows of different groups share no day."""
    real = np.asarray(real, dtype=int)
    length = window[1] - window[0] + 1
    groups = []
    for idx in np.argsort(real, kind="stable"):
        if groups and real[idx] - real[groups[-1][-1]] < length:
            groups[-1].append(int(idx))
        else:
            groups.append([int(idx)])
    return [np.array(g, dtype=int) for g in groups]


def group_offsets(real, groups, pool):
    """For each group, every offset k > 0 that makes each of its moved positions a candidate day of the pool (so
    each moved window touches no blocked day and ends inside the data), ascending."""
    real = np.asarray(real, dtype=int)
    return [allowed_offsets(real[g], pool, "after") for g in groups]


def group_spans(real, groups, offsets, window):
    """(first day, last day) of the moved windows of each group, as positions: the windows of a group form one run
    of days, since each shares a day with the next."""
    real = np.asarray(real, dtype=int)
    return [(int(real[g].min()) + int(k) + window[0], int(real[g].max()) + int(k) + window[1])
            for g, k in zip(groups, offsets)]


def clashing(spans):
    """Which groups share a day with another group, from their spans: a boolean per group."""
    spans = np.asarray(spans, dtype=int).reshape(-1, 2)
    first, last = spans[:, 0], spans[:, 1]
    meets = (first[:, None] <= last[None, :]) & (first[None, :] <= last[:, None])
    np.fill_diagonal(meets, False)
    return meets.any(axis=1)


def allowed_group_offsets(real, groups, pool, window):
    """Every allowed combination of offsets, one per group (each from group_offsets), whose moved groups share no
    day with one another, in order. Lists them all, so it is for small calendars; the runs draw instead."""
    out = []
    for offsets in itertools.product(*group_offsets(real, groups, pool)):
        if not clashing(group_spans(real, groups, offsets, window)).any():
            out.append(tuple(int(k) for k in offsets))
    return out


def room(real, groups, pool, window):
    """{"days_needed", "days_free"}: the days the moved groups cover between them (each group's span, first day to
    last day of its windows), and the days candidate windows can cover after the first real window's position
    (each run of consecutive candidate positions a to b covers b - a + window length days). Moved groups share no
    day, so where more days are needed than are free no draw can fit."""
    real = np.asarray(real, dtype=int)
    length = window[1] - window[0] + 1
    needed = sum(int(real[g].max() - real[g].min()) + length for g in groups)
    after = np.asarray(pool, dtype=int)
    after = after[after > real.min()]
    free = 0
    if after.size:
        breaks = np.flatnonzero(np.diff(after) > 1)
        starts = np.concatenate([[after[0]], after[breaks + 1]])
        ends = np.concatenate([after[breaks], [after[-1]]])
        free = int((ends - starts + length).sum())
    return {"days_needed": needed, "days_free": free}


def draw_grouped(rng, choices, real, groups, window, tries=GROUP_TRIES):
    """One combination of offsets, each group's drawn from its own allowed offsets (`choices`), kept only if the
    moved groups share no day with one another; a combination that breaks the rule is thrown away whole and drawn
    again, so every allowed combination is equally likely. Returns (offsets or None after `tries`, tries used,
    the closest combination seen: {"offsets", "groups_clashing"})."""
    sizes = np.array([len(c) for c in choices])
    closest = None
    for attempt in range(1, tries + 1):
        picked = rng.integers(0, sizes)
        offsets = [int(c[i]) for c, i in zip(choices, picked)]
        clash = int(clashing(group_spans(real, groups, offsets, window)).sum())
        if closest is None or clash < closest["groups_clashing"]:
            closest = {"offsets": offsets, "groups_clashing": clash}
        if not clash:
            return offsets, attempt, closest
    return None, tries, closest


def directions_of(sizes):
    """The direction of each real position, in direction order."""
    return [direction for direction, size in sizes.items() for _ in range(size)]


def moved_group_days(real, directions, members, offset, window, blocked, last):
    """numpy's count of what moved_days_sql gives for one group (`members`: its indices into `real`) moved by
    `offset`: {direction: {"event_days", "on_blocked", "past_end"}} for the directions the group has."""
    blocked = np.array(sorted(set(blocked)), dtype=int)
    out = {}
    for direction in sorted({directions[i] for i in members}):
        mine = np.array([real[i] for i in members if directions[i] == direction], dtype=int)
        days = (mine[:, None] + offset + np.arange(window[0], window[1] + 1)[None, :]).ravel()
        out[direction] = {"event_days": int(days.size), "on_blocked": int(np.isin(days, blocked).sum()),
                          "past_end": int((days > last).sum())}
    return out


def check_moved_groups(real, sizes, groups, choices, window, blocked, last):
    """For every group and every offset it allows: its moved windows' days on a blocked day and past the data's last
    position, counted by sql/moved_window_days.sql (by group) and by numpy. Raises ValueError unless the two agree
    and both find none. Returns how many (group, offset) pairs were checked."""
    directions = directions_of(sizes)
    rows, by_numpy = [], {}
    for g, (members, offsets) in enumerate(zip(groups, choices)):
        for k in offsets:
            k = int(k)
            for direction, found in moved_group_days(real, directions, members, k, window, blocked, last).items():
                by_numpy[(g, k, direction)] = found
            rows += [(g, k, directions[i], int(real[i]), int(real[i]) + k + d) for i in members
                     for d in range(window[0], window[1] + 1)]
    by_sql = moved_days_sql(rows, blocked, last, by_group=True)
    if set(by_sql) != set(by_numpy):
        raise ValueError("the SQL query and numpy count moved days for different groups and offsets")
    for key, expected in by_numpy.items():
        if by_sql[key] != expected:
            raise ValueError("group %d, offset %d, %s: the SQL query and numpy disagree on moved days: %s vs %s"
                             % (key + (by_sql[key], expected)))
        if expected["on_blocked"] or expected["past_end"]:
            raise ValueError("group %d, offset %d, %s: %d moved days fall on a real window and %d past the data's "
                             "end" % (key + (expected["on_blocked"], expected["past_end"])))
    return sum(len(c) for c in choices)


def check_grouped_shared(real, sizes, groups, drawn, window):
    """Count the shared days of every drawn combination's moved windows by group, with numpy
    (events.overlap_by_group) and with sql/shared_event_days.sql, one window_name per draw, days as positions.
    Raises ValueError unless the two agree and, direction by direction, every draw shares within its groups exactly
    the days the real set shares and nothing between groups. Returns {"real": {direction: shared days},
    "draws_checked": how many}."""
    real = np.asarray(real, dtype=int)
    directions = directions_of(sizes)
    label = np.empty(len(real), dtype=int)
    for g, members in enumerate(groups):
        label[members] = g

    def windows(offsets):
        moved = real + np.asarray(offsets, dtype=int)[label]
        return {d: [(i, label[i], list(range(int(moved[i]) + window[0], int(moved[i]) + window[1] + 1)))
                    for i in range(len(real)) if directions[i] == d] for d in sizes}

    real_counts = {d: events.overlap([w for _, _, w in found])["shared_days"]
                   for d, found in windows(np.zeros(len(groups), dtype=int)).items()}
    rows, by_numpy = [], {}
    for run, offsets in enumerate(drawn):
        for direction, found in windows(offsets).items():
            by_numpy[(str(run), direction)] = events.overlap_by_group([w for _, _, w in found],
                                                                      [g for _, g, _ in found])
            rows += [(str(run), direction, i, day, int(g)) for i, g, w in found for day in w]
    by_sql = events.overlap_sql(rows, by_group=True)
    for key, expected in by_numpy.items():
        got = by_sql.get(key)
        if got != expected:
            raise ValueError("draw %s, %s: the SQL query and numpy disagree on shared days by group: %s vs %s"
                             % (key[0], key[1], got, expected))
        if expected["shared_days_between_groups"] or expected["shared_days_within_groups"] != real_counts[key[1]]:
            raise ValueError("draw %s, %s: the moved groups share %d days within and %d between them, the real "
                             "windows %d" % (key[0], key[1], expected["shared_days_within_groups"],
                                             expected["shared_days_between_groups"], real_counts[key[1]]))
    return {"real": real_counts, "draws_checked": len(drawn)}


def simulate_grouped(dates, market, table, pool, sizes, runs=RUNS, seed=SEED, window=events.PRE_WINDOW,
                     blocked_days=None, tries=GROUP_TRIES):
    """Runs of the grouped design: each run draws one allowed combination of offsets (draw_grouped) and moves every
    group of real windows on by its own. {"groups", "choices" (the offsets each group allows), "moved_checked"
    (see check_moved_groups), "tries": tries used in all, "closest"} and, when every run found a combination within
    `tries`, the shape of simulate with "drawn" (the offsets of each run, one per group) and "check" (see
    check_grouped_shared); otherwise no runs ("drawn" empty) and "closest" the combination with the fewest groups
    sharing a day with another among the tries of the run that found none."""
    real = real_positions(dates, market)
    groups = window_groups(real, window)
    choices = group_offsets(real, groups, pool)
    blocked = real_window_days(real, window) if blocked_days is None else blocked_days
    out = {"groups": groups, "choices": choices, "tries": 0, "closest": None, "drawn": []}
    if any(not c.size for c in choices):
        out["moved_checked"] = 0
        return out
    out["moved_checked"] = check_moved_groups(real, sizes, groups, choices, window, blocked, len(dates) - 1)
    rng = np.random.default_rng(seed)
    drawn = []
    for _ in range(runs):
        offsets, used, closest = draw_grouped(rng, choices, real, groups, window, tries)
        out["tries"] += used
        if offsets is None:
            out["closest"] = closest
            return out
        drawn.append(offsets)
    label = np.empty(len(real), dtype=int)
    for g, members in enumerate(groups):
        label[members] = g
    check = check_grouped_shared(real, sizes, groups, drawn, window)
    moves = iter(drawn)
    simulated = simulate(table, pool, sizes, runs, seed, window,
                         picker=lambda rng: np.searchsorted(pool, real + np.asarray(next(moves))[label]))
    out.update(simulated, drawn=drawn, check=check)
    return out


def grouped_block(dates, market, prepared, runs, seed):
    """The stored block of the grouped design and its simulated runs (None when no run fits)."""
    window, pool, names, table, sizes = (prepared[k] for k in ("window", "pool", "names", "table", "sizes"))
    real = real_positions(dates, market)
    simulated = simulate_grouped(dates, market, table, pool, sizes, runs, seed, window, prepared.get("blocked_days"))
    groups, choices = simulated["groups"], simulated["choices"]
    block = {"design": "each group of real windows that share days moved on, after the actions, by its own random "
                       "offset of trading days, drawn from the offsets that keep each of its windows a candidate "
                       "window; a draw is kept only if the moved groups share no day with one another, so the moved "
                       "windows share days exactly as the real ones do",
             "side": "after", "groups": len(groups), "windows_by_group": [int(len(g)) for g in groups],
             "offsets_by_group": [int(len(c)) for c in choices],
             "room": room(real, groups, pool, window),
             "trading_days_after_last_window": int(len(dates) - 1 - (real.max() + window[1])),
             "moved_days_checked_sql_and_numpy": simulated["moved_checked"], "tries": simulated["tries"]}
    if not simulated["drawn"]:
        closest = simulated["closest"]
        block.update(draws=0, closest=closest and dict(closest, groups=len(groups), tries=simulated["tries"]),
                     groups_without_offset=int(sum(not c.size for c in choices)))
        return block, None
    drawn = simulated["drawn"]
    block.update({"draws": len(drawn), "combinations_drawn": len(set(map(tuple, drawn))),
                  "shared_days_every_draw": simulated["check"]["real"],
                  "draws_checked_sql_and_numpy": simulated["check"]["draws_checked"]})
    compare_beyond(block, market, names, simulated)
    return block, simulated


def prepare(dates, industries, market_returns, market, blocked_dates, blocked_days=None):
    """What every design of one window shares: {"window", "pool" (positions of the candidate days), "names",
    "table" (industries x candidate days of abnormal returns), "sizes" (days drawn per direction)}.
    `blocked_days`, when given, are the positions no candidate window may touch (instead of the windows of
    `blocked_dates`)."""
    window = tuple(market["window"])
    pool = candidates(dates, event_indices(dates, blocked_dates), window=window, blocked_days=blocked_days)
    pool, names, table = car_table(dates, industries, market_returns, pool, window)
    sizes = {d: len(block["used_days"]) for d, block in market["directions"].items()}
    return {"window": window, "pool": pool, "names": names, "table": table, "sizes": sizes,
            "blocked_days": None if blocked_days is None else sorted(int(b) for b in blocked_days)}


SIDE_TEXT = {"before": "back, to the years before the actions", "after": "on, to the months after the actions"}


def shifted_block(dates, market, prepared, runs, seed, side):
    """The stored block of one side of the shifted design and its simulated runs (None when no offset fits)."""
    window, pool, names, table, sizes = (prepared[k] for k in ("window", "pool", "names", "table", "sizes"))
    real = real_positions(dates, market)
    block = {"design": "the whole set of real windows moved together by one random offset of trading days, %s, "
                       "drawn from every offset of that side that keeps each moved window a candidate window, so the "
                       "moved windows share days exactly as the real ones do" % SIDE_TEXT[side],
             "side": side, "trading_days_after_last_window": int(len(dates) - 1 - (real.max() + window[1]))}
    if not allowed_offsets(real, pool, side).size:
        block.update(offsets_allowed=0, draws=0,
                     closest=closest_offset(real, pool, len(dates), window, side))
        return block, None
    simulated = simulate_shifted(dates, market, table, pool, sizes, runs, seed, window, side,
                                 prepared.get("blocked_days"))
    offsets, drawn = simulated["offsets"], simulated["drawn"]
    block.update({"offsets_allowed": int(offsets.size), "offset_range": [int(offsets[0]), int(offsets[-1])],
                  "draws": int(drawn.size), "offsets_drawn": int(np.unique(drawn).size),
                  "shared_days_every_draw": simulated["check"]["real"],
                  "offsets_checked_sql_and_numpy": simulated["check"]["offsets_checked"],
                  "moved_days_checked_sql_and_numpy": simulated["moved_checked"]})
    compare_beyond(block, market, names, simulated)
    return block, simulated


def compare_beyond(block, market, names, simulated):
    """Add to a block of a shifted design its comparison (see compare) and, for each real average, the share of its
    placebo averages beyond it on its own side, with their summary under "beyond"."""
    block.update(compare(market, names, simulated))
    beyond = []
    for direction, by_industry in block["directions"].items():
        for k, name in enumerate(names):
            found = by_industry[name]
            found["share_beyond"] = round(share_beyond(found["real"], simulated["means"][direction][:, k]), 4)
            beyond.append(found["share_beyond"])
    block["beyond"] = {"averages": len(beyond), "mean_share": round(float(np.mean(beyond)), 4),
                       "under_2_5_percent": int(sum(b < 0.025 for b in beyond))}
    return block


def run_design(key, dates, industries, market_returns, market, prepared, runs=RUNS, seed=SEED, separate=True):
    """One design (a key of DESIGN_KEYS) on a prepared window: {"block": its stored figures, "shared": mean days
    the drawn windows share per direction, or None when `separate`}. Each design starts its own generator from
    `seed`, so the designs can run apart, in any order or at once, and give the same figures."""
    window, pool, names, table, sizes = (prepared[k] for k in ("window", "pool", "names", "table", "sizes"))
    if key == "any":
        simulated = simulate(table, pool, sizes, runs, seed, window, separate=separate)
        block = compare(market, names, simulated)
    elif key == "matched":
        simulated = simulate_matched(dates, market_returns, market, table, pool, sizes, runs, seed, window, separate)
        found = simulated["matching"]
        block = {"design": "each placebo day drawn from candidate days in the same decile of absolute market "
                           "return over the window as the event day it stands in for",
                 "cutoffs": [round(float(c), 4) for c in found["cutoffs"]],
                 "candidates_by_decile": [len(found["bins"][d]) for d in range(1, 11)],
                 "events_by_decile": by_direction(found["wanted"], sizes)}
        block.update(compare(market, names, simulated))
    elif key == "volatility_matched":
        by_industry = volatility_matching(dates, {name: industries[name] for name in names}, market, pool, window)
        simulated = simulate_volatility(table, names, pool, sizes, by_industry, runs, seed, window, separate)
        block = {"design": "each industry's placebo days drawn from candidate days in the same decile of that "
                           "industry's own volatility (standard deviation of daily returns over the %d trading "
                           "days ending %d days before the window) as the event day each stands in for"
                           % (VOLATILITY_DAYS, events.GAP_DAYS + 1),
                 "volatility_days": VOLATILITY_DAYS, "gap_days": events.GAP_DAYS,
                 "industries": {name: {"cutoffs": [round(float(c), 4) for c in f["cutoffs"]],
                                       "candidates_by_decile": [len(f["bins"][d]) for d in range(1, 11)],
                                       "events_by_decile": by_direction(f["wanted"], sizes)}
                                for name, f in by_industry.items()}}
        block.update(compare(market, names, simulated))
    elif key in SIDES:
        if separate:
            raise ValueError("the shifted design is for windows that share days (the pre-event window)")
        block, simulated = shifted_block(dates, market, prepared, runs, seed, SIDES[key])
        if simulated is None:
            return {"block": block, "shared": None}
    elif key == GROUPED:
        if separate:
            raise ValueError("the grouped design is for windows that share days (the pre-event window)")
        block, simulated = grouped_block(dates, market, prepared, runs, seed)
        if simulated is None:
            return {"block": block, "shared": None}
    else:
        raise ValueError("unknown placebo design %r; choose from %s" % (key, ", ".join(PRE_EVENT_KEYS)))
    return {"block": block, "shared": None if separate else shared_in_runs(simulated["draws"], pool, sizes, window)}


def assemble(market, pool_days, sizes, parts, runs=RUNS, seed=SEED, separate=True):
    """The stored placebo study of one window from its designs (`parts`: key -> run_design result; the shifted
    designs, when given and the windows may share days, are stored under their keys, "shifted", "shifted_forward" and
    "grouped_forward").
    `pool_days`: the candidate days (YYYYMMDD) and `sizes` the days drawn per direction, as `prepare` gave them."""
    out = summarize(market, runs, sizes, seed, pool_days, parts["any"]["block"],
                    parts["matched"]["block"], parts["volatility_matched"]["block"])
    out["separate_windows"] = separate
    if not separate:
        # Placebo windows may share days; how many they share in an average run, against the real windows.
        out["shared_days"] = {"real": {d: b["overlap"]["shared_days"] for d, b in market["directions"].items()},
                              "placebo": parts["any"]["shared"], "matched": parts["matched"]["shared"],
                              "volatility_matched": parts["volatility_matched"]["shared"]}
        for key in SIDES:
            if key in parts:
                out[key] = parts[key]["block"]
                out["shared_days"][key] = parts[key]["shared"]
        if GROUPED in parts:
            out[GROUPED] = parts[GROUPED]["block"]
            out["shared_days"][GROUPED] = parts[GROUPED]["shared"]
        if all(key in parts for key in SIDES):
            # How many runs each side drew: a side no offset fits draws none.
            out["shifted_draws"] = {side: parts[key]["block"]["draws"] for key, side in SIDES.items()}
            if GROUPED in parts:
                out["shifted_draws"]["after_by_group"] = parts[GROUPED]["block"]["draws"]
    return out


def run(dates, industries, market_returns, market, blocked_dates, runs=RUNS, seed=SEED, blocked_days=None,
        separate=True):
    """The whole placebo study, every design of the window (keys_for), on returns already cut at the stored study's
    last day.
    `market` is the stored study of one window ({"window", "data_through", "directions"}). `blocked_days`, when
    given, are the positions no candidate window may touch (instead of the windows of `blocked_dates`);
    `separate` False lets placebo windows share days, as the real pre-event windows do."""
    prepared = prepare(dates, industries, market_returns, market, blocked_dates, blocked_days)
    parts = {key: run_design(key, dates, industries, market_returns, market, prepared, runs, seed, separate)
             for key in keys_for(separate)}
    return assemble(market, dates[prepared["pool"]], prepared["sizes"], parts, runs, seed, separate)

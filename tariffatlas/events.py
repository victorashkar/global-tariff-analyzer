"""Event study: how far did each US industry move from its usual link to the market?

For one industry and one event day:
  1. Fit  industry = a + b * market  on the 120 trading days ending 11 days before.
  2. Abnormal return = actual - (a + b * market), summed over the event window.
  3. Its standard error uses the spread of the fitted days and the uncertainty in a and b.
Two windows per event:
  signing window  (0, 1)    the signing day and the next trading day. Events closer than that to
                            an earlier one are dropped (`spaced`), so no two windows share a day.
  pre-event       (-10, -1) the ten trading days ending the day before signing, or before the first
                            dated public announcement where a stored document gives one (events.json,
                            "announced"). It fills the gap between the estimation period and the event,
                            so the fit is the same, and it catches leaks and announcements. Every event
                            is kept, so events up to two weeks apart share days.

Across events, three tests of the average:
  t test          mean CAR / (spread of the CARs / sqrt(n)), n - 1 degrees of freedom. Assumes the
                  events are independent, which events that share days are not.
  calendar time   on each trading day that lies in at least one window, the average abnormal return of
                  the events live that day; the mean of that daily series is tested with its own
                  day-to-day spread (T days, T - 1 degrees of freedom). A shared day enters once.
  adjusted t      the t test with the covariance of events that share days added to the variance.
                  Abnormal returns on different days are taken as independent with the same variance
                  s^2 / L per day (s^2 the spread of the CARs, L the window length), and two events on
                  the same day share that day's return, so cov(CAR_e, CAR_f) = shared days * s^2 / L:

                      var(mean) = s^2 / n^2 * (n + sum over pairs e != f of shared_ef / L)

                  With no shared days it is the t test.
Shared days are counted with numpy and with tariffatlas/sql/shared_event_days.sql; they must agree exactly.

This describes the past. It does not say what a share will do next.
"""
import datetime
import math
import sqlite3
from pathlib import Path

import numpy as np

from . import significance

ESTIMATION_DAYS = 120
GAP_DAYS = 10
WINDOW = (0, 1)          # the signing day and the next trading day
PRE_WINDOW = (-GAP_DAYS, -1)   # the ten trading days before signing or the announcement
SHARED_SQL = Path(__file__).resolve().parent / "sql" / "shared_event_days.sql"


def to_int(iso_date):
    return int(iso_date.replace("-", ""))


def event_index(dates, iso_date):
    """First trading day on or after the date, or None when outside the data."""
    target = to_int(iso_date)
    i = int(np.searchsorted(dates, target))
    if i >= len(dates):
        return None
    found = datetime.date(*(int(x) for x in (str(dates[i])[:4], str(dates[i])[4:6], str(dates[i])[6:])))
    wanted = datetime.date.fromisoformat(iso_date)
    return i if (found - wanted).days <= 5 else None


def market_model(y, x):
    """Least squares y = a + b x. Returns a, b, residual variance, and sums for the forecast error."""
    x_mean = x.mean()
    sxx = ((x - x_mean) ** 2).sum()
    b = ((x - x_mean) * (y - y.mean())).sum() / sxx
    a = y.mean() - b * x_mean
    residual = y - a - b * x
    return a, b, (residual ** 2).sum() / (len(x) - 2), x_mean, sxx


def abnormal(dates, industry, market, index, window=WINDOW):
    """{"car", "se", "t", "beta"} in percentage points, or None without enough clean days."""
    start, stop = index - GAP_DAYS - ESTIMATION_DAYS, index - GAP_DAYS
    low, high = index + window[0], index + window[1] + 1
    if start < 0 or low < 0 or high > len(dates):
        return None
    y, x = industry[start:stop], market[start:stop]
    ey, ex = industry[low:high], market[low:high]
    if not (np.isfinite(y).all() and np.isfinite(x).all() and np.isfinite(ey).all()
            and np.isfinite(ex).all()):
        return None
    a, b, variance, x_mean, sxx = market_model(y, x)
    days = len(ey)
    car = float((ey - a - b * ex).sum())
    # Forecast error of a sum of `days` days: noise + uncertainty in a + uncertainty in b.
    spread = variance * (days + days ** 2 / len(x) + (ex - x_mean).sum() ** 2 / sxx)
    se = math.sqrt(spread)
    return {"car": car, "se": se, "t": car / se, "beta": float(b), "daily": ey - a - b * ex}


def window_days(dates, index, window):
    """The trading days (as YYYYMMDD integers) of the window that starts from `index`."""
    return [int(d) for d in dates[index + window[0]:index + window[1] + 1]]


def spaced(indices, window=WINDOW):
    """Keep events whose windows do not overlap an earlier kept one."""
    kept, length = [], window[1] - window[0] + 1
    for i in sorted(set(indices)):
        if not kept or i - kept[-1] >= length:
            kept.append(i)
    return kept


def shared_matrix(windows):
    """n x n counts of the days each pair of windows shares (zero diagonal). `windows`: one list of day keys each."""
    days = sorted({d for w in windows for d in w})
    where = {d: k for k, d in enumerate(days)}
    live = np.zeros((len(windows), len(days)), dtype=int)
    for e, w in enumerate(windows):
        live[e, [where[d] for d in w]] = 1
    shared = live @ live.T
    np.fill_diagonal(shared, 0)
    return shared


def overlap(windows):
    """How the windows share days: the numbers tariffatlas/sql/shared_event_days.sql gives for one group."""
    shared = shared_matrix(windows)
    upper = np.triu(shared, 1)
    return {"events": len(windows), "event_days": int(sum(len(w) for w in windows)),
            "calendar_days": len({d for w in windows for d in w}),
            "pairs_sharing": int((upper > 0).sum()), "shared_days": int(upper.sum()),
            "events_sharing": int((shared > 0).any(axis=1).sum())}


GROUP_COLUMNS = ("event_groups", "shared_days_within_groups", "shared_days_between_groups")


def overlap_by_group(windows, groups):
    """`overlap` with the counts by group that shared_event_days.sql adds: "event_groups" (distinct groups),
    "shared_days_within_groups" and "shared_days_between_groups" (shared days of pairs in the same group and in
    different groups). `groups`: the group of each window."""
    shared = np.triu(shared_matrix(windows), 1) if windows else np.zeros((0, 0), dtype=int)
    groups = np.asarray(groups)
    same = groups[:, None] == groups[None, :] if len(groups) else np.zeros((0, 0), dtype=bool)
    return dict(overlap(windows), event_groups=len(set(groups.tolist())),
                shared_days_within_groups=int(shared[same].sum()),
                shared_days_between_groups=int(shared[~same].sum()))


def overlap_sql(rows, by_group=False):
    """Run shared_event_days.sql over a window table. `rows`: (window_name, direction, event, day) tuples, or with
    `by_group` (window_name, direction, event, day, group). Returns {(window_name, direction): the same dict as
    `overlap`, or with `by_group` as `overlap_by_group`}."""
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE TABLE event_window (window_name TEXT, direction TEXT, event INTEGER, day INTEGER, "
                           "event_group INTEGER)")
        connection.executemany("INSERT INTO event_window VALUES (?, ?, ?, ?, ?)",
                               (tuple(r) if by_group else tuple(r) + (0,) for r in rows))
        cursor = connection.execute(SHARED_SQL.read_text(encoding="utf-8"))
        names = [c[0] for c in cursor.description]
        out = {(r[0], r[1]): dict(zip(names[2:], r[2:])) for r in cursor.fetchall()}
        if not by_group:
            out = {key: {k: v for k, v in found.items() if k not in GROUP_COLUMNS} for key, found in out.items()}
        return out
    finally:
        connection.close()


def calendar_time(windows, daily):
    """Calendar-time portfolio: {"days", "mean" (per day), "se", "t"}. `windows`: day keys of each event,
    `daily`: its abnormal returns on those days. Each day's figure is the mean over the events live that day."""
    by_day = {}
    for days, values in zip(windows, daily):
        for d, v in zip(days, values):
            by_day.setdefault(d, []).append(float(v))
    series = np.array([np.mean(by_day[d]) for d in sorted(by_day)])
    t_days = len(series)
    if t_days < 2:
        return {"days": t_days, "mean": float(series.mean()) if t_days else None, "se": None, "t": None}
    se = float(series.std(ddof=1) / math.sqrt(t_days))
    mean = float(series.mean())
    return {"days": t_days, "mean": mean, "se": se, "t": mean / se if se else None}


def adjusted_t(cars, shared, length):
    """{"se", "t", "correlation"}: the t test of the mean CAR with the covariance of shared days added
    (module docstring). `shared`: the matrix of `shared_matrix`; `length`: days in each window.
    "correlation" is the average correlation the shared days imply between two events."""
    cars = np.asarray(cars, dtype=float)
    n = len(cars)
    if n < 2:
        return {"se": None, "t": None, "correlation": None}
    variance = cars.var(ddof=1)
    extra = float(np.asarray(shared).sum()) / length          # sum over ordered pairs e != f
    se = math.sqrt(variance / n ** 2 * (n + extra))
    mean = float(cars.mean())
    return {"se": se, "t": mean / se if se else None, "correlation": extra / (n * (n - 1))}


def study(dates, industries, market, event_dates, window=WINDOW, keep_overlaps=False):
    """Average abnormal return per industry over the events, with the three tests of the module docstring.
    Events on the same trading day count once; with `keep_overlaps` events whose windows share days are all kept,
    otherwise only those whose windows do not overlap an earlier kept one."""
    found = [event_index(dates, d) for d in event_dates]
    known = sorted({i for i in found if i is not None})
    indices = known if keep_overlaps else spaced(known, window)
    length = window[1] - window[0] + 1
    windows = {i: window_days(dates, i, window) for i in indices}
    summary = {}
    for name, series in industries.items():
        kept = [(i, r) for i, r in ((i, abnormal(dates, series, market, i, window)) for i in indices) if r]
        cars = np.array([r["car"] for _, r in kept])
        n = len(cars)
        mean = float(cars.mean()) if n else None
        se = float(cars.std(ddof=1) / math.sqrt(n)) if n > 1 else None
        calendar = calendar_time([windows[i] for i, _ in kept], [r["daily"] for _, r in kept])
        adjusted = adjusted_t(cars, shared_matrix([windows[i] for i, _ in kept]), length)
        summary[name] = {"events": n, "mean_car": mean, "se": se,
                         "t": mean / se if se else None,
                         "share_negative": float((cars < 0).mean()) if n else None,
                         "calendar_days": calendar["days"], "calendar_mean": calendar["mean"],
                         "calendar_se": calendar["se"], "calendar_t": calendar["t"],
                         "adjusted_se": adjusted["se"], "adjusted_t": adjusted["t"]}
    return {"used_days": [int(dates[i]) for i in indices],
            "outside_data": sum(i is None for i in found), "industries": summary,
            "windows": {str(int(dates[i])): windows[i] for i in indices},
            "overlap": overlap([windows[i] for i in indices])}


def p_values(row):
    """Two-sided p of the t test, the calendar-time test and the adjusted t of one industry's summary."""
    out = {}
    for key, t, freedom in (("p", row["t"], row["events"] - 1),
                            ("calendar_p", row["calendar_t"], row["calendar_days"] - 1),
                            ("adjusted_p", row["adjusted_t"], row["events"] - 1)):
        out[key] = significance.student_p(t, freedom) if t is not None and freedom > 0 else None
    return out


def check_overlap_sql(blocks):
    """`blocks`: {window_name: {direction: study result}}. Raises unless the SQL query's shared-day counts equal
    numpy's for every block; returns the SQL figures."""
    rows = [(name, direction, int(event), int(day))
            for name, by_direction in blocks.items() for direction, block in by_direction.items()
            for event, days in block["windows"].items() for day in days]
    by_sql = overlap_sql(rows)
    for name, by_direction in blocks.items():
        for direction, block in by_direction.items():
            expected = overlap(list(block["windows"].values()))
            got = by_sql.get((name, direction), overlap([]))   # an empty block has no row
            if got != expected:
                raise ValueError("%s %s: the SQL query and numpy disagree on shared days: %s vs %s"
                                 % (name, direction, got, expected))
    return by_sql

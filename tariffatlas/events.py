"""Event study: how far did each US industry move from its usual link to the market?

For one industry and one event day:
  1. Fit  industry = a + b * market  on the 120 trading days ending 11 days before.
  2. Abnormal return = actual - (a + b * market), summed over the event window.
  3. Its standard error uses the spread of the fitted days and the uncertainty in a and b.
Across events, the average is compared with a t statistic over events that are at
least `window` days apart, so one day is never counted twice.

This describes the past. It does not say what a share will do next.
"""
import datetime
import math

import numpy as np

ESTIMATION_DAYS = 120
GAP_DAYS = 10
WINDOW = (0, 1)          # the signing day and the next trading day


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
    return {"car": car, "se": se, "t": car / se, "beta": float(b)}


def spaced(indices, window=WINDOW):
    """Keep events whose windows do not overlap an earlier kept one."""
    kept, length = [], window[1] - window[0] + 1
    for i in sorted(set(indices)):
        if not kept or i - kept[-1] >= length:
            kept.append(i)
    return kept


def study(dates, industries, market, event_dates, window=WINDOW):
    """Average abnormal return per industry over the events, with a cross-event t statistic."""
    found = [event_index(dates, d) for d in event_dates]
    indices = spaced([i for i in found if i is not None], window)
    summary = {}
    for name, series in industries.items():
        results = [r for r in (abnormal(dates, series, market, i, window) for i in indices) if r]
        cars = np.array([r["car"] for r in results])
        n = len(cars)
        mean = float(cars.mean()) if n else None
        se = float(cars.std(ddof=1) / math.sqrt(n)) if n > 1 else None
        summary[name] = {"events": n, "mean_car": mean, "se": se,
                         "t": mean / se if se else None,
                         "share_negative": float((cars < 0).mean()) if n else None}
    return {"used_days": [int(dates[i]) for i in indices],
            "outside_data": sum(i is None for i in found), "industries": summary}

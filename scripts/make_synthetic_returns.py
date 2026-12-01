"""SYNTHETIC daily returns with a known effect planted on known days.

Used only by tests and the benchmark, to check that the event study finds what is
there and nothing else. These are random numbers, not market data.

    python scripts/make_synthetic_returns.py     prints a short sample
"""
import datetime

import numpy as np


def trading_days(count, start=datetime.date(2020, 1, 1)):
    days, day = [], start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(int(day.strftime("%Y%m%d")))
        day += datetime.timedelta(days=1)
    return np.array(days)


def make(seed, days=1500, events=12, effect=-1.0, beta=1.2, noise=0.6):
    """(dates, {"Hit": series, "Quiet": series}, market, event indices). Percent returns.

    "Hit" moves by `effect` points in total over each event day and the next one.
    """
    rng = np.random.default_rng(seed)
    dates = trading_days(days)
    market = rng.normal(0.04, 1.0, days)
    hit = 0.01 + beta * market + rng.normal(0, noise, days)
    quiet = 0.01 + 0.8 * market + rng.normal(0, noise, days)
    indices = np.linspace(200, days - 50, events).astype(int)
    for i in indices:
        hit[i] += effect / 2
        hit[i + 1] += effect / 2
    return dates, {"Hit": hit, "Quiet": quiet}, market, indices


if __name__ == "__main__":
    dates, series, market, indices = make(seed=1)
    print("SYNTHETIC data, not market data. Event days:", [int(dates[i]) for i in indices][:5])

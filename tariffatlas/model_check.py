"""Does the every-origin model point the same way as recorded trade?

The every-origin model (`trade_shift.every_origin`) puts each origin under its own live country-wide US duty and
says how much its sales to the US would change. The IMF says how much they really changed from one year to the
next (`recorded.shift`). This module lines the two up, origin by origin, and asks two questions:

    rank correlation   Spearman: rank the origins by predicted % change and by recorded % change, then take the
                       ordinary correlation of the two lists of ranks. +1 means the same order, 0 no relation,
                       -1 the reverse order. Ties share the average of their ranks.
    direction          the model says an origin "loses ground" when its predicted % change is below the predicted
                       change of all imports; the record says it lost ground when its % change is below that of
                       all US imports, which is the same as losing share. A hit is an origin where both agree.

The p-value of the correlation uses the usual t approximation, t = r * sqrt((n - 2) / (1 - r^2)) with n - 2
degrees of freedom, so it is a guide for a few dozen origins, not an exact figure.

Only origins with at least `smallest` dollars of recorded imports in the base year count: a small partner can
double on one cargo, which says nothing about duties.
"""
import math

from . import recorded, significance, trade_shift


def order_ranks(values):
    """Ranks from 1 of the values themselves (not their sizes); ties share the average of their ranks."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out, start = [0.0] * len(values), 0
    while start < len(order):
        stop = start
        while stop + 1 < len(order) and values[order[stop + 1]] == values[order[start]]:
            stop += 1
        for position in range(start, stop + 1):
            out[order[position]] = (start + stop) / 2 + 1
        start = stop + 1
    return out


def correlation(xs, ys):
    """Pearson correlation; None when either list does not vary."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def spearman(xs, ys):
    """(rank correlation, two-sided p-value by the t approximation)."""
    r = correlation(order_ranks(xs), order_ranks(ys))
    if r is None or len(xs) < 3:
        return r, None
    if abs(r) >= 1:
        return r, 0.0
    t = r * math.sqrt((len(xs) - 2) / (1 - r * r))
    return r, significance.student_p(t, len(xs) - 2)


def compare(model, record, smallest):
    """Line up a model result (rows with iso3, before, change) and a recorded shift.

    `model` has the shape of `trade_shift.every_origin`, `record` that of `recorded.shift`.
    """
    model_pct = model["change"] / model["before"] * 100
    record_pct = record["world_change"] / record["world_before"] * 100
    seen = {r["iso3"]: r for r in record["rows"]}
    pairs = []
    for row in model["rows"]:
        actual = seen.get(row["iso3"])
        if not row["before"] or actual is None or actual["before"] < smallest:
            continue
        pairs.append({"iso3": row["iso3"], "name": actual["name"], "imports_base": actual["before"],
                      "predicted_pct": row["change"] / row["before"] * 100, "recorded_pct": actual["change_pct"]})
    if len(pairs) < 3:
        raise ValueError("Fewer than three origins to compare.")
    r, p = spearman([x["predicted_pct"] for x in pairs], [x["recorded_pct"] for x in pairs])
    for x in pairs:
        x["model_says_loses"] = x["predicted_pct"] < model_pct
        x["record_says_lost"] = x["recorded_pct"] < record_pct
    hits = sum(x["model_says_loses"] == x["record_says_lost"] for x in pairs)
    return {"pairs": sorted(pairs, key=lambda x: x["predicted_pct"]), "n": len(pairs), "spearman": r, "p": p,
            "hits": hits, "model_pct": model_pct, "record_pct": record_pct,
            "base": record["base"], "latest": record["latest"], "smallest": smallest}


def run(store, base=2024, latest=2025, smallest=5e9):
    """The comparison on the stored data, with the model at its defaults."""
    return compare(trade_shift.every_origin(store), recorded.shift(store, base, latest), smallest)

"""Applies the significance tests to the stored event study."""
from statistics import median

from . import significance


def event_values(market, direction, industry):
    """One abnormal return per separate event window, the windows the stored average uses."""
    used, values = set(market["directions"][direction]["used_days"]), {}
    for event in market["events"]:
        result = event["cars"].get(industry)
        if event["direction"] == direction and event["trading_day"] in used and result:
            values[event["trading_day"]] = result["car"]
    return list(values.values())


def tabulate(market):
    """One row per direction and industry, smallest p first. Corrections span every row."""
    rows = []
    for direction, block in market["directions"].items():
        for industry, stored in block["industries"].items():
            if stored["t"] is None:
                continue
            values = event_values(market, direction, industry)
            rows.append({"direction": direction, "industry": industry, "events": stored["events"],
                         "mean": stored["mean_car"], "median": median(values), "t": stored["t"],
                         "p": significance.student_p(stored["t"], stored["events"] - 1),
                         "sign": significance.sign_test(values), "rank": significance.signed_rank(values)})
    raw = [row["p"] for row in rows]
    for row, strict, rate in zip(rows, significance.holm(raw), significance.bh(raw)):
        row.update(holm=strict, bh=rate)
    return sorted(rows, key=lambda row: row["p"])


def count_below(rows, level=0.05):
    return {name: sum(row[name] < level for row in rows) for name in ("p", "sign", "rank", "bh", "holm")}

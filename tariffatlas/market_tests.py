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


def tabulate(market, placebo=None):
    """One row per direction and industry, smallest p first. Corrections span every row.
    With the stored placebo study, each row also gets the empirical p-values of its average and its t
    (see placebo.py), and Holm's correction of the first over every row."""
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
    if placebo:
        for row in rows:
            found = placebo["directions"][row["direction"]][row["industry"]]
            row.update(placebo=found["p"], placebo_t=found["p_t"])
        for row, strict in zip(rows, significance.holm([row["placebo"] for row in rows])):
            row["placebo_holm"] = strict
    return sorted(rows, key=lambda row: row["p"])


def count_below(rows, level=0.05):
    names = ("p", "sign", "rank", "bh", "holm") + (("placebo", "placebo_t", "placebo_holm") if rows and "placebo" in rows[0] else ())
    return {name: sum(row[name] < level for row in rows) for name in names}

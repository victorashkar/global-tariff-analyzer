"""Applies the significance tests to the stored event study."""
from statistics import median

from . import events, significance

# The two windows: name in the rows, label on the page.
WINDOWS = (("signing", "signing day and next"), ("pre", "ten days before"))


def window_block(market, window):
    """The stored study of one window: {"window", "directions"}."""
    return market if window == "signing" else market["pre_event"]


def event_values(market, direction, industry, window="signing"):
    """One abnormal return per event window the stored average uses (one per trading day)."""
    used, values = set(window_block(market, window)["directions"][direction]["used_days"]), {}
    for event in market["events"]:
        found = event if window == "signing" else event["pre"]
        result = found["cars"].get(industry)
        if event["direction"] == direction and found["trading_day"] in used and result:
            values[found["trading_day"]] = result["car"]
    return list(values.values())


# The matched placebo designs: column name in the rows, key in the stored placebo file.
DESIGNS = (("matched", "matched"), ("volatility", "volatility_matched"))
# The design of the pre-event window only: the real windows shifted together by one offset (placebo.py), moved
# back ("shifted") and moved on ("shifted_forward"), and each group of windows that share days moved on by its own
# offset ("grouped_forward"). Each is a column where its design drew runs.
SHIFTED = "shifted"
SHIFTED_FORWARD = "shifted_forward"
GROUPED_FORWARD = "grouped_forward"
SHIFTED_KEYS = (SHIFTED, SHIFTED_FORWARD, GROUPED_FORWARD)


def tabulate(market, placebo=None):
    """One row per window, direction and industry, smallest p first. Corrections span every row of both windows.
    Each row has the t test that assumes independent events ("p"), the calendar-time portfolio test
    ("calendar_p") and the t test with the covariance of shared days ("adjusted_p"), see events.py.
    With the stored placebo study, each row also gets the empirical p-values of its average and its t
    (see placebo.py) from the placebo runs of its own window, and Holm's correction of the first over every row:
    "placebo" against any ordinary days, "matched" against days matched to the market move of the event days,
    "volatility" against days matched to each industry's own volatility before the event. Pre-event rows also get
    "shifted", against the real set of pre-event windows moved together by one offset back before the actions, and
    "shifted_forward", moved on after them (where any offset of that side fits), and "grouped_forward", each group of
    windows that share days moved on by its own offset (where any draw fits), with Holm's and Benjamini-Hochberg's
    corrections over the pre-event rows (the set they were run on); signing rows have None there."""
    rows = []
    for window, _ in WINDOWS:
        if window == "pre" and "pre_event" not in market:
            continue
        for direction, block in window_block(market, window)["directions"].items():
            for industry, stored in block["industries"].items():
                if stored["t"] is None:
                    continue
                values = event_values(market, direction, industry, window)
                row = {"window": window, "direction": direction, "industry": industry, "events": stored["events"],
                       "shared": block.get("overlap", {}).get("events_sharing", 0),
                       "mean": stored["mean_car"], "median": median(values), "t": stored["t"],
                       "calendar_days": stored.get("calendar_days"), "calendar_mean": stored.get("calendar_mean"),
                       "calendar_t": stored.get("calendar_t"), "adjusted_t": stored.get("adjusted_t"),
                       "sign": significance.sign_test(values), "rank": significance.signed_rank(values)}
                if "calendar_t" in stored:
                    row.update(events.p_values(stored))
                else:
                    row.update(p=significance.student_p(stored["t"], stored["events"] - 1))
                rows.append(row)
    for name in ("p", "calendar_p", "adjusted_p"):
        if rows and rows[0].get(name) is not None:
            raw = [row[name] for row in rows]
            prefix = "" if name == "p" else name[:-1]
            for row, strict, rate in zip(rows, significance.holm(raw), significance.bh(raw)):
                row.update({prefix + "holm": strict, prefix + "bh": rate})
    if placebo:
        for row in rows:
            source = placebo if row["window"] == "signing" else placebo["pre_event"]
            found = source["directions"][row["direction"]][row["industry"]]
            row.update(placebo=found["p"], placebo_t=found["p_t"])
            for name, key in DESIGNS:
                if key in source:
                    found = source[key]["directions"][row["direction"]][row["industry"]]
                    row.update({name: found["p"], name + "_t": found["p_t"]})
        for name in ("placebo",) + tuple(name for name, _ in DESIGNS):
            if name in rows[0]:
                for row, strict in zip(rows, significance.holm([row[name] for row in rows])):
                    row[name + "_holm"] = strict
        for key in SHIFTED_KEYS:
            if "directions" not in placebo.get("pre_event", {}).get(key, {}):
                continue
            for row in rows:
                found = placebo["pre_event"][key]["directions"][row["direction"]][row["industry"]] \
                    if row["window"] == "pre" else {}
                row.update({key: found.get("p"), key + "_t": found.get("p_t"), key + "_holm": None, key + "_bh": None})
            pre = [row for row in rows if row["window"] == "pre"]
            raw = [row[key] for row in pre]
            for row, strict, rate in zip(pre, significance.holm(raw), significance.bh(raw)):
                row.update({key + "_holm": strict, key + "_bh": rate})
    return sorted(rows, key=lambda row: row["p"])


def count_below(rows, level=0.05):
    names = ("p", "sign", "rank", "bh", "holm")
    if rows and rows[0].get("calendar_p") is not None:
        names += ("calendar_p", "calendar_bh", "calendar_holm", "adjusted_p", "adjusted_bh", "adjusted_holm")
    for design in ("placebo",) + tuple(name for name, _ in DESIGNS):
        if rows and design in rows[0]:
            names += (design, design + "_t", design + "_holm")
    for key in SHIFTED_KEYS:
        if rows and key in rows[0]:
            names += (key, key + "_t", key + "_holm", key + "_bh")
    return {name: sum(row[name] is not None and row[name] < level for row in rows) for name in names}

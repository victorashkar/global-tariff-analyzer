"""The event study of US industries and its exports, for the 12 or the 49 industries of the French library.

Every page and CSV takes ?industries=12 (the default) or 49. The corrections for testing many averages (Holm,
Benjamini-Hochberg) run over all averages of the set chosen, so the same p-value is corrected more in the 49.
"""
import json

from flask import Blueprint, render_template, request

from .. import charts, market_refresh, market_tests
from ..paths import DATA
from ..sources.french import NAMES_BY_SET
from .csvfile import csv_response
from .formatting import day_text


def read_set(text):
    """(set of industries, error): 12 when the field is empty, the set named when it is 12 or 49, otherwise 12 with
    a message naming the field."""
    text = (text or "").strip()
    if not text:
        return 12, None
    if text.isdigit() and int(text) in NAMES_BY_SET:
        return int(text), None
    return 12, "Industries: choose 12 or 49 (got %r); the 12 industries are shown." % text[:20]


def market_pages(store):
    pages = Blueprint("market", __name__)
    studies = {size: json.loads(market_refresh.study_file(DATA, size).read_text(encoding="utf-8"))
               for size in NAMES_BY_SET}
    placebos = {size: json.loads(market_refresh.placebo_file(DATA, size).read_text(encoding="utf-8"))
                for size in NAMES_BY_SET}
    market_events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))

    def chosen():
        size, error = read_set(request.args.get("industries"))
        return size, error, studies[size], placebos[size], NAMES_BY_SET[size]

    @pages.get("/markets")
    def markets():
        size, error, market, placebo, names = chosen()
        chart = {}
        for direction, block in market["directions"].items():
            rows = []
            for code, r in block["industries"].items():
                if r["se"] is not None:
                    rows.append((names[code], r["mean_car"] - 2 * r["se"], r["mean_car"],
                                 r["mean_car"] + 2 * r["se"]))
            chart[direction] = charts.intervals("Average abnormal return", sorted(rows, key=lambda r: r[2]), "")
        tests = market_tests.tabulate(market, placebo)
        runs = placebo["runs"]
        luck = {"at_least_one": 1 - placebo["passed"]["runs_by_count"].get("0", 0) / runs,
                "matched_at_least_one": 1 - placebo["matched"]["passed"]["runs_by_count"].get("0", 0) / runs,
                "volatility_at_least_one":
                    1 - placebo["volatility_matched"]["passed"]["runs_by_count"].get("0", 0) / runs,
                "volatility_top_two": sum(sum(n[8:]) for found in placebo["volatility_matched"]["industries"].values()
                                          for n in found["events_by_decile"].values()),
                "volatility_bottom_two": sum(sum(n[:2]) for found in placebo["volatility_matched"]["industries"].values()
                                             for n in found["events_by_decile"].values()),
                "volatility_pairs": len(placebo["volatility_matched"]["industries"]) * sum(placebo["draw"].values()),
                "counts": sorted((int(c), n / runs) for c, n in placebo["passed"]["runs_by_count"].items()),
                "first": day_text(placebo["first_day"]), "last": day_text(placebo["last_day"])}
        pre = placebo["pre_event"]
        luck["pre"] = {"at_least_one": 1 - pre["passed"]["runs_by_count"].get("0", 0) / runs,
                       "first": day_text(pre["first_day"]), "last": day_text(pre["last_day"])}
        if "shifted" in pre:
            luck["pre"]["shifted_at_least_one"] = 1 - pre["shifted"]["passed"]["runs_by_count"].get("0", 0) / runs
            luck["pre"]["pre_rows"] = sum(r["window"] == "pre" for r in tests)
            luck["pre"]["below_any"] = sum(r["window"] == "pre" and r["placebo"] < 0.05 for r in tests)
            below = market_tests.count_below(tests)
            luck["pre"]["sides"] = []
            for key, label in (("shifted", "Moved back, before the actions"),
                               ("shifted_forward", "Moved on, after the actions")):
                side = pre.get(key)
                if side is None:
                    continue
                found = {"label": label, "offsets": side["offsets_allowed"], "draws": side["draws"]}
                if side["draws"]:
                    found.update(at_least_one=1 - side["passed"]["runs_by_count"].get("0", 0) / side["draws"],
                                 below=below[key], mean_beyond=side["beyond"]["mean_share"],
                                 under=side["beyond"]["under_2_5_percent"])
                luck["pre"]["sides"].append(found)
            grouped = pre.get("grouped_forward")
            if grouped is not None:
                found = {"label": "Moved on group by group, after the actions", "draws": grouped["draws"],
                         "offsets": "%d groups, %d to %d each" % (grouped["groups"], min(grouped["offsets_by_group"]),
                                                                  max(grouped["offsets_by_group"]))
                         if grouped["offsets_by_group"] else "no groups"}
                if grouped["draws"]:
                    found.update(at_least_one=1 - grouped["passed"]["runs_by_count"].get("0", 0) / grouped["draws"],
                                 below=below["grouped_forward"], mean_beyond=grouped["beyond"]["mean_share"],
                                 under=grouped["beyond"]["under_2_5_percent"])
                else:
                    found["why"] = "no draw fits" if grouped["room"]["days_needed"] <= grouped["room"]["days_free"] \
                        else "no draw fits: the groups need more days than are free"
                luck["pre"]["sides"].append(found)
        luck["through"] = day_text(market["data_through"])
        used = sorted(d for block in market["pre_event"]["directions"].values() for d in block["used_days"])
        luck["pre"]["real_first"], luck["pre"]["real_last"] = day_text(used[0]), day_text(used[-1])
        announced = {e["document"]: e["announced"] for e in market_events["events"] if e.get("announced")}
        return render_template("markets.html", market=market, chart=chart, left_out=market_events["left_out"],
                               documents=store.documents, tests=tests, below=market_tests.count_below(tests),
                               through=day_text(market["data_through"]), source=store.manifest["events"],
                               placebo=placebo, luck=luck, announced=announced, windows=market_tests.WINDOWS,
                               size=size, sizes=list(NAMES_BY_SET), error=error, industry_names=names,
                               query="?industries=%d" % size if size != 12 else "")

    @pages.get("/export/events.csv")
    def export_events():
        size, _, market, placebo, names = chosen()
        rows = []
        for e in market["events"]:
            for code, r in e["cars"].items():
                before = e["pre"]["cars"].get(code)
                rows.append([e["signed"], e["trading_day"], e["direction"], e["label"], names[code],
                             r and r["car"], r and r["t"], e["pre"]["anchor"], e["pre"]["trading_day"],
                             before and before["car"], before and before["t"], e["url"]])
        return csv_response("event_study.csv" if size == 12 else "event_study_%d.csv" % size, ["signed", "trading_day", "direction", "action", "industry",
                                                "abnormal_return_pct", "t", "pre_window_ends_before",
                                                "pre_window_next_trading_day", "pre_abnormal_return_pct", "pre_t",
                                                "document_url"], rows)

    @pages.get("/export/event-tests.csv")
    def export_event_tests():
        size, _, market, placebo, names = chosen()
        header = ["window", "direction", "industry", "events", "events_sharing_days", "mean", "median", "t", "p",
                  "sign", "rank", "bh", "holm", "calendar_days", "calendar_mean", "calendar_t", "calendar_p",
                  "calendar_bh", "calendar_holm", "adjusted_t", "adjusted_p", "adjusted_bh", "adjusted_holm",
                  "placebo", "placebo_t", "placebo_holm", "matched", "matched_t", "matched_holm",
                  "volatility", "volatility_t", "volatility_holm", "shifted", "shifted_t", "shifted_holm",
                  "shifted_bh", "shifted_forward", "shifted_forward_t", "shifted_forward_holm", "shifted_forward_bh",
                  "grouped_forward", "grouped_forward_t", "grouped_forward_holm", "grouped_forward_bh"]
        tests = [dict(r, events_sharing_days=r["shared"]) for r in market_tests.tabulate(market, placebo)]
        tests = [dict({name: None for name in header}, **r) for r in tests]
        return csv_response("event_tests.csv" if size == 12 else "event_tests_%d.csv" % size, header,
                            [[r[name] for name in header] for r in tests])

    @pages.get("/export/event-placebo.csv")
    def export_event_placebo():
        size, _, market, placebo, names = chosen()
        header = ["window", "design", "direction", "industry", "real_average"] + ["placebo_p%s" % str(q).replace(".", "_")
                                                                       for q in placebo["percentiles"]]
        header += ["share_of_placebo_averages_below_real", "empirical_p_average", "real_t", "empirical_p_t",
                   "share_of_placebo_averages_beyond_real"]
        shifted = (("shifted", "the real windows shifted together by one offset"),
                   ("shifted_forward", "the real windows shifted together by one offset on, after the actions"),
                   ("grouped_forward", "each group of real windows that share days shifted on by its own offset"))
        rows = [[window, design, direction, names[code], r["real"]] + r["percentiles"]
                + [r["share_below"], r["p"], r["real_t"], r["p_t"], r.get("share_beyond")]
                for window, study in (("signing", placebo), ("pre", placebo["pre_event"]))
                for design, found in (("any ordinary day", study), ("matched to the market move", study["matched"]),
                                      ("matched to each industry's own volatility", study["volatility_matched"]))
                + tuple((label, study[key]) for key, label in shifted if study.get(key, {}).get("draws"))
                for direction, block in found["directions"].items() for code, r in block.items()]
        return csv_response("event_placebo.csv" if size == 12 else "event_placebo_%d.csv" % size, header, rows)

    return pages

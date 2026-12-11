"""The event study of US industries and its exports."""
import json

from flask import Blueprint, render_template

from .. import charts, market_tests
from ..paths import DATA
from ..sources.french import NAMES
from .csvfile import csv_response
from .formatting import day_text


def market_pages(store):
    pages = Blueprint("market", __name__)
    market = json.loads((DATA / "markets" / "event_study.json").read_text(encoding="utf-8"))
    market_events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))
    placebo = json.loads((DATA / "markets" / "placebo.json").read_text(encoding="utf-8"))

    @pages.get("/markets")
    def markets():
        chart = {}
        for direction, block in market["directions"].items():
            rows = []
            for code, r in block["industries"].items():
                if r["se"] is not None:
                    rows.append((NAMES[code], r["mean_car"] - 2 * r["se"], r["mean_car"],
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
        announced = {e["document"]: e["announced"] for e in market_events["events"] if e.get("announced")}
        return render_template("markets.html", market=market, chart=chart, left_out=market_events["left_out"],
                               documents=store.documents, tests=tests, below=market_tests.count_below(tests),
                               through=day_text(market["data_through"]), source=store.manifest["events"],
                               placebo=placebo, luck=luck, announced=announced, windows=market_tests.WINDOWS)

    @pages.get("/export/events.csv")
    def export_events():
        rows = []
        for e in market["events"]:
            for code, r in e["cars"].items():
                before = e["pre"]["cars"].get(code)
                rows.append([e["signed"], e["trading_day"], e["direction"], e["label"], NAMES[code],
                             r and r["car"], r and r["t"], e["pre"]["anchor"], e["pre"]["trading_day"],
                             before and before["car"], before and before["t"], e["url"]])
        return csv_response("event_study.csv", ["signed", "trading_day", "direction", "action", "industry",
                                                "abnormal_return_pct", "t", "pre_window_ends_before",
                                                "pre_window_next_trading_day", "pre_abnormal_return_pct", "pre_t",
                                                "document_url"], rows)

    @pages.get("/export/event-tests.csv")
    def export_event_tests():
        header = ["window", "direction", "industry", "events", "events_sharing_days", "mean", "median", "t", "p",
                  "sign", "rank", "bh", "holm", "calendar_days", "calendar_mean", "calendar_t", "calendar_p",
                  "calendar_bh", "calendar_holm", "adjusted_t", "adjusted_p", "adjusted_bh", "adjusted_holm",
                  "placebo", "placebo_t", "placebo_holm", "matched", "matched_t", "matched_holm",
                  "volatility", "volatility_t", "volatility_holm"]
        tests = [dict(r, events_sharing_days=r["shared"]) for r in market_tests.tabulate(market, placebo)]
        return csv_response("event_tests.csv", header,
                            [[r[name] for name in header] for r in tests])

    @pages.get("/export/event-placebo.csv")
    def export_event_placebo():
        header = ["window", "design", "direction", "industry", "real_average"] + ["placebo_p%s" % str(q).replace(".", "_")
                                                                       for q in placebo["percentiles"]]
        header += ["share_of_placebo_averages_below_real", "empirical_p_average", "real_t", "empirical_p_t"]
        rows = [[window, design, direction, NAMES[code], r["real"]] + r["percentiles"]
                + [r["share_below"], r["p"], r["real_t"], r["p_t"]]
                for window, study in (("signing", placebo), ("pre", placebo["pre_event"]))
                for design, found in (("any ordinary day", study), ("matched to the market move", study["matched"]),
                                      ("matched to each industry's own volatility", study["volatility_matched"]))
                for direction, block in found["directions"].items() for code, r in block.items()]
        return csv_response("event_placebo.csv", header, rows)

    return pages

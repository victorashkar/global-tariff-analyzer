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
        tests = market_tests.tabulate(market)
        return render_template("markets.html", market=market, chart=chart, left_out=market_events["left_out"],
                               documents=store.documents, tests=tests, below=market_tests.count_below(tests),
                               through=day_text(market["data_through"]), source=store.manifest["events"])

    @pages.get("/export/events.csv")
    def export_events():
        rows = []
        for e in market["events"]:
            for code, r in e["cars"].items():
                rows.append([e["signed"], e["trading_day"], e["direction"], e["label"], NAMES[code],
                             r and r["car"], r and r["t"], e["url"]])
        return csv_response("event_study.csv", ["signed", "trading_day", "direction", "action", "industry",
                                                "abnormal_return_pct", "t", "document_url"], rows)

    @pages.get("/export/event-tests.csv")
    def export_event_tests():
        header = ["direction", "industry", "events", "mean", "median", "t", "p", "sign", "rank", "bh", "holm"]
        return csv_response("event_tests.csv", header,
                            [[r[name] for name in header] for r in market_tests.tabulate(market)])

    return pages

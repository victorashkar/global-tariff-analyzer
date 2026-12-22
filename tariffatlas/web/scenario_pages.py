"""The scenario page: a panel of rows (country, product group, duty) and the impact dashboard, its JSON for the
page's script and its Excel workbook. The scenario lives in the address, so a link shares it and the page works
without JavaScript."""
from urllib.parse import urlencode

from flask import Blueprint, Response, jsonify, render_template, request

from .. import scenario
from ..scenario_workbook import scenario_workbook
from .customs_pages import xlsx_response
from .formatting import money, pct

# The table's columns: (key, heading, numeric); ?sort=key&dir=asc|desc sorts it without JavaScript.
COLUMNS = (("group", "Product group", False), ("origin", "Origin", False), ("imports", "Imports before", True),
           ("rate", "Ordinary rate", True), ("extra", "Extra duty charged", True), ("change", "Change", True),
           ("percent", "Change, %", True), ("duty", "Duty collected", True))
SORT_KEYS = {"group": lambda c: (c["group"], c["origin"]), "origin": lambda c: (c["origin"], c["group"]),
             "imports": lambda c: c["imports"], "rate": lambda c: c["old_rate"], "extra": lambda c: c["extra"],
             "change": lambda c: c["change"], "percent": lambda c: c["percent"], "duty": lambda c: c["duty"]}
# Duties on metals from three origins, the buyer's case of the scenario page's guide; typed, not live, duties.
EXAMPLE = [{"country": iso3, "group": "Metals", "mode": "points", "duty": "25"} for iso3 in ("CAN", "MEX", "BRA")]


def sources_of(result):
    out = [dict(result["world_citation"], what="US imports from the world by product group, and its average rate")]
    for iso3, src in result["sources"].items():
        out.append(dict(src["citation"], what="Imports and ordinary rates of %s (%s)" % (iso3, src["from"])))
        if "covered" in src:
            out.append(dict(src["covered"], what="Share of %s's goods the duty reaches" % iso3))
    return out


def view(result, sort="change", direction="asc"):
    """What the page shows and the JSON gives the script: raw figures with the page's text beside them."""
    tiles = result["tiles"]
    cells = [{"group": c["group"], "origin": c["name"], "iso3": c["iso3"], "row": c["row"],
              "imports": c["imports"], "old_rate": c["old_rate"], "points": c["points"], "covered": c["covered"],
              "covered_from": c["covered_from"], "extra": c["extra"], "share": c["share"],
              "cost_factor": c["cost_factor"], "change": c["change"], "after": c["after"], "duty": c["duty"],
              "percent": 100 * c["change"] / c["imports"],
              "text": {"imports": money(c["imports"]), "rate": pct(100 * c["old_rate"]),
                       "extra": pct(100 * c["extra"]), "change": money(c["change"]),
                       "percent": pct(100 * c["change"] / c["imports"], 1), "duty": money(c["duty"])}}
             for c in result["cells"]]
    cells.sort(key=SORT_KEYS.get(sort, SORT_KEYS["change"]), reverse=direction == "desc")
    widest = max([abs(o["change"]) for o in result["origins"]] + [1e-9])
    return {"ok": True, "errors": [],
            "tiles": {key: {"value": tiles[key], "text": money(tiles[key])}
                      for key in ("duty", "lost", "diverted", "before")},
            "origins": [{"name": o["name"], "iso3": o["iso3"], "before": o["before"], "change": o["change"],
                         "duty": o["duty"], "text": money(o["change"]),
                         "size": round(50 * abs(o["change"]) / widest, 3)} for o in result["origins"]],
            "cells": cells, "sort": sort if sort in SORT_KEYS else "change", "direction": direction,
            "rows": [{k: a[k] for k in ("row", "iso3", "name", "group", "kind", "points", "heading", "typed",
                                        "words")} for a in result["rows"]],
            "skipped": result["skipped"], "sources": sources_of(result),
            "settings": {"sigma": result["sigma"], "eta": result["eta"], "coverage": result["coverage"],
                         "window": result["window"]}}


def scenario_pages(store):
    pages = Blueprint("scenario", __name__)
    cache = {}

    def modelled():
        if "countries" not in cache:
            cache["countries"] = scenario.modelled_countries(store)
        return cache["countries"]

    def work(args):
        """(raw rows, result or None, view or None, [messages])."""
        raw = scenario.raw_rows(args)
        try:
            rows = scenario.read_rows(store, args, modelled())
        except scenario.ScenarioError as exc:
            return raw, None, None, exc.messages
        if not rows:
            return raw, None, None, []
        result = scenario.run(store, rows)
        sort, direction = args.get("sort", "change"), "desc" if args.get("dir") == "desc" else "asc"
        return raw, result, view(result, sort, direction), []

    @pages.get("/scenario")
    def page():
        raw, result, shown, errors = work(request.args)
        query = urlencode(scenario.query_of(raw))
        shown_rows = raw[:scenario.MAX_ROWS]           # a longer query gets its message, not a page of rows
        removes = [urlencode(scenario.query_of(raw[:i] + raw[i + 1:])) for i in range(len(shown_rows))]
        blanks = 2 if request.args.get("add") else 1
        return render_template("scenario.html", raw=shown_rows, view=shown, errors=errors, query=query, removes=removes,
                               blanks=blanks, countries=modelled(), groups=scenario.groups_of(store),
                               all_groups=scenario.ALL, modes=scenario.MODES, max_rows=scenario.MAX_ROWS,
                               columns=COLUMNS, example=urlencode(scenario.query_of(EXAMPLE)),
                               sort_link=lambda key: urlencode(scenario.query_of(raw) + [
                                   ("sort", key), ("dir", "desc" if shown and shown["sort"] == key
                                                   and shown["direction"] == "asc" else "asc")]))

    @pages.get("/api/scenario")
    def api():
        raw, result, shown, errors = work(request.args)
        if errors:
            # A message for the page's script to show, not a failed request: 200, with ok false.
            return jsonify(ok=False, errors=errors)
        if shown is None:
            return jsonify(ok=True, errors=[], empty=True, query="")
        return jsonify(dict(shown, empty=False, query=urlencode(scenario.query_of(raw))))

    @pages.get("/export/scenario.xlsx")
    def export():
        raw, result, shown, errors = work(request.args)
        if errors:
            return Response(" ".join(errors), status=400, mimetype="text/plain")
        if result is None or not result["markets"]:
            return Response("Add a row with a country to export the scenario.", status=400, mimetype="text/plain")
        return xlsx_response("tariff_scenario.xlsx", scenario_workbook(result))

    return pages

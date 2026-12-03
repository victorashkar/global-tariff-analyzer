"""Where US imports really went, from the IMF's recorded trade by partner."""
from flask import Blueprint, Response, render_template, request

from .. import charts, recorded
from .csvfile import csv_response

SHOWN = 12


def recorded_pages(store):
    pages = Blueprint("recorded", __name__)

    def read_years(args):
        available = recorded.years(store)
        try:
            base = int(args.get("base") or available[-2])
            latest = int(args.get("latest") or available[-1])
        except ValueError:
            raise recorded.YearError("Choose years from %s." % ", ".join(map(str, available)))
        return base, latest

    @pages.get("/us-imports")
    def page():
        error = None
        try:
            result = recorded.shift(store, *read_years(request.args))
        except recorded.YearError as exc:
            error = str(exc)
            available = recorded.years(store)
            result = recorded.shift(store, available[-2], available[-1])
        largest = sorted(result["rows"], key=lambda r: -r["after"])[:SHOWN]
        chart = charts.paired_bars("Share of US imports, %d and %d" % (result["base"], result["latest"]),
                                   [(r["name"], r["share_before"], r["share_after"]) for r in largest],
                                   (str(result["base"]), str(result["latest"])))
        return render_template("us_imports.html", result=result, error=error, chart=chart, shown=SHOWN,
                               available=recorded.years(store), manifest=store.manifest,
                               wits_year=store.table("USA", "WLD").year)

    @pages.get("/export/us-imports.csv")
    def export():
        try:
            result = recorded.shift(store, *read_years(request.args))
        except recorded.YearError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        rows = [[r["iso3"], r["name"], round(r["before"]), round(r["after"]), round(r["change"]),
                 None if r["change_pct"] is None else round(r["change_pct"], 2), round(r["share_before"], 3),
                 round(r["share_after"], 3), round(r["share_points"], 3), store.manifest["imf"]["url"],
                 store.manifest["imf"]["retrieved"]] for r in result["rows"]]
        b, a = result["base"], result["latest"]
        return csv_response("us_imports_%d_%d.csv" % (b, a), [
            "iso3", "partner", "imports_%d_usd" % b, "imports_%d_usd" % a, "change_usd", "change_pct",
            "share_%d_pct" % b, "share_%d_pct" % a, "share_change_points", "source_url", "retrieved"], rows)

    return pages

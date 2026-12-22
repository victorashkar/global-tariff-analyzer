"""Pages that set countries next to each other."""
from flask import Blueprint, Response, render_template, request

from .. import charts, comparison, ranking
from ..store import US
from .csvfile import csv_response
from .formatting import money, pct
from .inputs import read_points

SHOWN = 15


def ranking_settings(args):
    order = args.get("order", "lost_sales")
    if order not in ranking.ORDERS:
        raise ValueError("Choose an order from the list.")
    return {"order": order, "points": read_points(args.get("points"))}


def ranking_chart(rows, order):
    if order == "name":
        return ""
    label = {"lost_sales": money, "points": lambda v: "%g" % v}.get(order, lambda v: pct(v * 100))
    return charts.bars("Countries by %s" % ranking.ORDERS[order], [(r["name"], r[order]) for r in rows[:SHOWN]], label)


def comparison_pages(store):
    pages = Blueprint("comparison", __name__)

    @pages.get("/ranking")
    def ranking_page():
        error = None
        try:
            chosen = ranking_settings(request.args)
        except ValueError as exc:
            chosen, error = ranking_settings({}), str(exc)
        have, lack = ranking.rank(store, **chosen)
        return render_template("ranking.html", have=have, lack=lack, error=error, orders=ranking.ORDERS,
                               order=chosen["order"], points=chosen["points"], shown=SHOWN, args=request.args,
                               chart=ranking_chart(have, chosen["order"]), manifest=store.manifest,
                               covered_by_code=sorted(store.name(iso3) for iso3 in store.covered_partners()))

    @pages.get("/export/ranking.csv")
    def export_ranking():
        try:
            have, lack = ranking.rank(store, **ranking_settings(request.args))
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        header = ["iso3", "name", "kind", "points", "basis", "before", "lost_sales", "lost_share", "exposure", "missing"]
        return csv_response("ranking.csv", header + ["own_exceptions"], [
            [r[name] for name in header] + [" ".join(r["exceptions"])] for r in have + lack])

    @pages.get("/compare")
    def compare():
        places = sorted((c for c in store.countries.values() if c["iso3"] != US), key=lambda c: c["name"])
        wanted = [request.args.get(name, default) for name, default in (("a", "CHN"), ("b", "VNM"))]
        found = [store.find_country(code) for code in wanted]
        if any(place is None or place["iso3"] == US for place in found):
            return render_template("compare.html", places=places, wanted=wanted, pair=None, error="Choose two "
                                   "countries from the lists. The United States is the other side of both."), 400
        codes = [place["iso3"] for place in found]
        tables = [store.table(US, code) for code in codes]
        rows = comparison.group_rows(store, codes)
        pair = [comparison.profile(store, code) for code in codes]
        chart = charts.paired_bars("Ordinary US rate by product group", [r[:3] for r in rows],
                                   [p["name"] for p in pair])
        return render_template("compare.html", places=places, wanted=codes, pair=pair, rows=rows, chart=chart,
                               error=None, sources=[store.citation(t) for t in tables if t])

    return pages

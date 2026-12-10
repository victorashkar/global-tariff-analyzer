"""Pages that set countries next to each other."""
from flask import Blueprint, Response, render_template, request

from .. import analysis, charts, ranking, structure
from ..store import US, WORLD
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

    def profile(iso3):
        """The figures of one country that the side-by-side page shows, each with its reason when missing."""
        charged, on_us, ordinary = store.table(iso3, WORLD), store.table(iso3, US), store.table(US, iso3)

        def total(table, reporter, partner):
            gap = store.gap(reporter, partner)
            return {"value": None if gap else table.total["ahs_weighted"], "why": gap,
                    "period": None if gap else table.year}
        index = structure.summary(structure.weighted_rates(charged)) if charged else None
        return {"iso3": iso3, "name": store.name(iso3), "line": ranking.row_for(store, iso3),
                "headings": store.country_wide(iso3), "gdp": store.economy_figure(iso3, "gdp_usd"),
                "index": index, "charged": total(charged, iso3, WORLD), "on_us": total(on_us, iso3, US),
                "ordinary": total(ordinary, US, iso3)}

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
        rows = []
        if all(tables):
            for group in tables[0].rows:
                both = [t.rows.get(group) for t in tables]
                if group in analysis.PRODUCERS and all(both):
                    rows.append((group, *[analysis.usable_rate(r)[0] for r in both],
                                 *[(r["import_kusd"] or 0) * 1000 for r in both]))
        pair = [profile(code) for code in codes]
        chart = charts.paired_bars("Ordinary US rate by product group", [r[:3] for r in rows],
                                   [p["name"] for p in pair])
        return render_template("compare.html", places=places, wanted=codes, pair=pair, rows=rows, chart=chart,
                               error=None, sources=[store.citation(t) for t in tables if t])

    return pages

"""Routes. Every figure on a page comes from the store with its citation."""
import json

from flask import Flask, Response, abort, jsonify, render_template, request

from .. import analysis, charts, impact, market_tests
from ..chat import Chatbot
from ..news import STUBS, NewsDesk
from ..paths import DATA
from ..sources.french import NAMES
from ..store import US, WORLD, default_store
from . import mapdata
from .comparison_pages import comparison_pages
from .csvfile import csv_response
from .customs_pages import customs_pages
from .diversion_pages import diversion_pages
from .formatting import day_text, dollars, fixed, money, pct
from .inputs import read_points
from .structure_pages import structure_pages

MAX_UPLOAD_BYTES = 1_000_000


def create_app(store=None, news=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    store = store or default_store()
    news = news or NewsDesk()
    bot = Chatbot(store)
    market = json.loads((DATA / "markets" / "event_study.json").read_text(encoding="utf-8"))
    market_events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))
    for e in market["events"]:
        e["trading_day_text"] = day_text(e["trading_day"])
    app.jinja_env.filters.update(money=money, dollars=dollars, pct=pct, fixed=fixed)
    app.jinja_env.globals.update(industry_names=NAMES, disclaimer=analysis.DISCLAIMER)

    app.register_blueprint(comparison_pages(store))
    app.register_blueprint(customs_pages(store))
    app.register_blueprint(diversion_pages(store))
    app.register_blueprint(structure_pages(store))

    def country_or_404(iso3):
        place = store.find_country(iso3)
        if place is None:
            abort(404)
        return place

    def tables_for(iso3):
        """The three WITS views of a country, each with its table or the reason it is missing."""
        wanted = [("charges", iso3, WORLD, "Tariffs %s charges on all partners")]
        if iso3 != US:
            wanted += [("on_us", iso3, US, "Tariffs %s charges on US goods"),
                       ("us_on", US, iso3, "Ordinary US tariffs on goods from %s")]
        views = []
        for key, reporter, partner, title in wanted:
            table = store.table(reporter, partner)
            rows = table.products() if table else []
            view = {"key": key, "title": title % store.name(iso3), "table": table, "rows": rows,
                    "gap": store.gap(reporter, partner),
                    "citation": store.citation(table) if table else None, "chart": ""}
            if table and not view["gap"]:
                view["chart"] = charts.paired_bars(
                    view["title"], [(r["group"], r["ahs_weighted"], r["mfn_weighted"]) for r in rows],
                    ("Applied rate", "MFN rate"))
            views.append(view)
        return views

    def scenario(iso3):
        points = read_points(request.args.get("points"))
        retaliation = read_points(request.args.get("retaliation"), 0.0)
        return analysis.analyse(store, iso3, points, retaliation)

    @app.get("/")
    def home():
        return render_template("home.html", metrics=mapdata.METRICS,
                               countries=sorted(store.countries.values(), key=lambda r: r["name"]),
                               manifest=store.manifest, release=store.release)

    @app.get("/country/<iso3>")
    def country(iso3):
        place = country_or_404(iso3)
        iso3, error, result = place["iso3"], None, None
        try:
            result = scenario(iso3)
        except ValueError as exc:
            error = str(exc)
            result = analysis.analyse(store, iso3)
        bands = {}
        for side in ("imports", "exports"):
            run = result[side]
            if run and any(run["band"][k]["p95"] for k in run["band"]):
                names = {"lost_sales": "Lost sales", "extra_duty": "Duty collected",
                         "buyer_cost": "Extra cost to buyers", "triangle": "Lost-trade triangle"}
                bands[side] = charts.intervals(
                    "5th to 95th percentile", [(names[k], run["band"][k]["p5"] / 1e9, run["band"][k]["p50"] / 1e9,
                                                run["band"][k]["p95"] / 1e9) for k in names], " bn")
        live = [h for h in store.headings_for(iso3) if h["program"]["status"] == "in force"]
        ended = [h for h in store.headings_for(iso3, include_ended=True)
                 if h["program"]["status"] in ("ended", "lapsed", "suspended", "not started")]
        unreviewed = [h for h in store.headings_for(iso3) if h["program"]["status"] == "not reviewed"]
        return render_template("country.html", place=place, views=tables_for(iso3), result=result, error=error,
                               bands=bands, live=live, ended=ended, unreviewed=unreviewed,
                               notes=store.notes(iso3), all_origin=store.all_origin_headings(),
                               gdp=store.economy_figure(iso3, "gdp_usd"), release=store.release,
                               exports=store.economy_figure(iso3, "exports_usd"), manifest=store.manifest,
                               documents=store.documents, is_us=iso3 == US, args=request.args)

    @app.get("/markets")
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

    @app.get("/ask")
    def ask():
        question = request.args.get("q", "")
        return render_template("ask.html", question=question,
                               answer=bot.ask(question) if question.strip() else None)

    @app.get("/news")
    def news_page():
        return render_template("news.html")

    @app.get("/sources")
    def sources():
        missing = sorted(store.gaps.items())
        return render_template("sources.html", manifest=store.manifest, missing=missing, store=store,
                               programs=store.programs, stubs=STUBS)

    @app.get("/method")
    def method():
        return render_template("method.html", us=impact.describe(impact.US_IMPORTS),
                               foreign=impact.describe(impact.US_EXPORTS))

    # -- JSON -----------------------------------------------------------------
    @app.get("/api/map")
    def api_map():
        metric = request.args.get("metric", "mfn")
        if metric not in mapdata.METRICS:
            return jsonify(error="unknown metric"), 400
        return jsonify(mapdata.build(store, metric))

    @app.get("/api/country/<iso3>")
    def api_country(iso3):
        place = country_or_404(iso3)
        iso3 = place["iso3"]
        tables = {}
        for view in tables_for(iso3):
            tables[view["key"]] = {"title": view["title"], "gap": view["gap"], "citation": view["citation"],
                                   "total": view["table"].total if view["table"] else None}
        return jsonify(iso3=iso3, name=place["name"], notes=store.notes(iso3), tables=tables,
                       country_wide=[{"htsno": h["htsno"], "kind": h["kind"], "points": h["points"],
                                      "program": h["program"]["name"], "citation": store.heading_citation(h)}
                                     for h in store.country_wide(iso3)])

    @app.get("/api/ask")
    def api_ask():
        return jsonify(bot.ask(request.args.get("q", "")))

    @app.get("/api/news")
    def api_news():
        return jsonify(news.read_all())

    # -- exports --------------------------------------------------------------
    @app.get("/export/tariffs/<iso3>.csv")
    def export_tariffs(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        rows = []
        for view in tables_for(iso3):
            for r in view["rows"]:
                rows.append([view["title"], r["group"], r["import_kusd"], r["ahs_weighted"], r["ahs_simple"],
                             r["mfn_weighted"], r["mfn_simple"], view["citation"]["period"],
                             view["citation"]["url"], view["citation"]["retrieved"]])
        return csv_response("tariffs_%s.csv" % iso3, [
            "table", "product_group", "imports_thousand_usd", "applied_weighted_pct", "applied_simple_pct",
            "mfn_weighted_pct", "mfn_simple_pct", "year", "source_url", "retrieved"], rows)

    @app.get("/export/analysis/<iso3>.csv")
    def export_analysis(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        try:
            result = scenario(iso3)
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        rows = []
        for side in ("imports", "exports"):
            for g in (result[side] or {}).get("groups", []):
                rows.append([side, g["group"], g["imports"], g["old_rate"] * 100, g["extra_points"],
                             round(g["lost_sales"]), round(g["extra_duty"]), round(g["buyer_cost"]),
                             round(g["triangle"]), result["basis"], analysis.DISCLAIMER])
        return csv_response("analysis_%s.csv" % iso3, [
            "side", "product_group", "trade_before_usd", "old_rate_pct", "extra_points", "lost_sales_usd",
            "extra_duty_usd", "buyer_cost_usd", "triangle_usd", "scenario", "note"], rows)

    @app.get("/export/headings/<iso3>.csv")
    def export_headings(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        rows = [[h["htsno"], h["program"]["name"], h["program"]["status"], h["program"]["scope"], h["general"],
                 h["description"], h["url"], store.release["title"], store.manifest["hts"]["retrieved"]]
                for h in store.headings_for(iso3, include_ended=True)]
        return csv_response("headings_%s.csv" % iso3, [
            "heading", "program", "status", "scope", "rate_text", "description", "url", "hts_release",
            "retrieved"], rows)

    @app.get("/export/events.csv")
    def export_events():
        rows = []
        for e in market["events"]:
            for code, r in e["cars"].items():
                rows.append([e["signed"], e["trading_day"], e["direction"], e["label"], NAMES[code],
                             r and r["car"], r and r["t"], e["url"]])
        return csv_response("event_study.csv", ["signed", "trading_day", "direction", "action", "industry",
                                                "abnormal_return_pct", "t", "document_url"], rows)

    @app.get("/export/event-tests.csv")
    def export_event_tests():
        header = ["direction", "industry", "events", "mean", "median", "t", "p", "sign", "rank", "bh", "holm"]
        return csv_response("event_tests.csv", header,
                            [[r[name] for name in header] for r in market_tests.tabulate(market)])

    @app.get("/export/map.csv")
    def export_map():
        metric = request.args.get("metric", "mfn")
        if metric not in mapdata.METRICS:
            return Response("unknown metric", status=400, mimetype="text/plain")
        built = mapdata.build(store, metric)
        rows = [[c["iso3"], c["name"], c["value"], c.get("period", ""), c.get("why", "")]
                for c in built["countries"].values()]
        return csv_response("map_%s.csv" % metric, ["iso3", "name", built["label"], "period", "why_missing"], rows)

    @app.errorhandler(404)
    def not_found(_):
        return render_template("missing.html"), 404

    @app.errorhandler(413)
    def too_large(_):
        return render_template("too_large.html", limit=MAX_UPLOAD_BYTES), 413

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        return response

    return app

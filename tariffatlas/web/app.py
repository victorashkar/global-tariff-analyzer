"""Routes. Every figure on a page comes from the store with its citation."""
import csv
import io
import json

from flask import Flask, Response, abort, jsonify, render_template, request

from .. import analysis, charts
from ..chat import Chatbot
from ..news import NewsDesk
from ..paths import DATA
from ..sources.french import NAMES
from ..store import US, WORLD, default_store
from . import mapdata

MAX_POINTS = 300.0


def money(value):
    if value is None:
        return "no data"
    if abs(value) < 0.5:
        return "$0"                               # also keeps a rounding error from showing as -$0
    sign, value = ("-" if value < 0 else ""), abs(value)
    for size, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million"), (1e3, "thousand")):
        if value >= size:
            return "%s$%.1f %s" % (sign, value / size, word)
    return "%s$%.0f" % (sign, value)


def pct(value, digits=2):
    return "no data" if value is None else "%.*f%%" % (digits, value)


def fixed(value, digits=2):
    """Rounded text without a negative zero."""
    return "no data" if value is None else "%.*f" % (digits, round(value, digits) + 0.0)


def read_points(text, default=None):
    """A rate typed by the user. Raises ValueError with a message meant for the page."""
    if text is None or text.strip() == "":
        return default
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Enter the rate as a number, for example 25.")
    if not 0 <= value <= MAX_POINTS:              # also refuses nan and infinity
        raise ValueError("Enter a rate between 0 and %d." % MAX_POINTS)
    return value


def day_text(yyyymmdd):
    s = str(yyyymmdd or "")
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:]) if s else ""


def safe_cell(value):
    """A spreadsheet would run a cell that starts with = + - @; prefix text ones."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return "" if value is None else value


def csv_response(name, header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([[safe_cell(c) for c in row] for row in rows])
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def create_app(store=None, news=None):
    app = Flask(__name__)
    store = store or default_store()
    news = news or NewsDesk()
    bot = Chatbot(store)
    market = json.loads((DATA / "markets" / "event_study.json").read_text(encoding="utf-8"))
    market_events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))
    for e in market["events"]:
        e["trading_day_text"] = day_text(e["trading_day"])
    app.jinja_env.filters.update(money=money, pct=pct, fixed=fixed)
    app.jinja_env.globals.update(industry_names=NAMES, disclaimer=analysis.DISCLAIMER)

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
        tested = [r["t"] for b in market["directions"].values() for r in b["industries"].values()
                  if r["t"] is not None]
        return render_template("markets.html", market=market, chart=chart, left_out=market_events["left_out"],
                               documents=store.documents, tested=len(tested),
                               through=day_text(market["data_through"]),
                               above_two=sum(abs(t) > 2 for t in tested),
                               largest=max(abs(t) for t in tested), source=store.manifest["events"])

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
                               programs=store.programs, stubs=news_stubs())

    @app.get("/method")
    def method():
        from .. import impact
        return render_template("method.html", us=impact.describe(impact.US_IMPORTS),
                               foreign=impact.describe(impact.US_EXPORTS))

    def news_stubs():
        from ..news import STUBS
        return STUBS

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

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        return response

    return app

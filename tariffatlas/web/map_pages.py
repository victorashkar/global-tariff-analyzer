"""The map page, its figures and their export."""
from flask import Blueprint, Response, jsonify, render_template, request

from .. import recorded
from . import flowdata, mapdata
from .csvfile import csv_response


def map_pages(store):
    pages = Blueprint("map", __name__)

    @pages.get("/")
    def home():
        return render_template("home.html", metrics=mapdata.METRICS, flow_years=recorded.years(store),
                               flow_width=flowdata.MAX_WIDTH,
                               countries=sorted(store.countries.values(), key=lambda r: r["name"]),
                               manifest=store.manifest, release=store.release)

    @pages.get("/api/map")
    def api_map():
        metric = request.args.get("metric", "mfn")
        if metric not in mapdata.METRICS:
            return jsonify(error="unknown metric"), 400
        return jsonify(mapdata.build(store, metric))

    @pages.get("/api/flows")
    def api_flows():
        available = recorded.years(store)
        try:
            latest = int(request.args.get("year") or available[-1])
            base = int(request.args.get("base") or available[available.index(latest) - 1])
        except (ValueError, IndexError):
            return jsonify(error="Choose years from %s." % ", ".join(map(str, available))), 400
        try:
            return jsonify(flowdata.build(store, base, latest))
        except recorded.YearError as exc:
            return jsonify(error=str(exc)), 400

    @pages.get("/export/map.csv")
    def export_map():
        metric = request.args.get("metric", "mfn")
        if metric not in mapdata.METRICS:
            return Response("unknown metric", status=400, mimetype="text/plain")
        built = mapdata.build(store, metric)
        rows = [[c["iso3"], c["name"], c["value"], c.get("period", ""), c.get("why", "")]
                for c in built["countries"].values()]
        return csv_response("map_%s.csv" % metric, ["iso3", "name", built["label"], "period", "why_missing"], rows)

    return pages

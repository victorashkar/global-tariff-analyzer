"""The map page, its figures and their export."""
from flask import Blueprint, Response, jsonify, render_template, request

from . import mapdata
from .csvfile import csv_response


def map_pages(store):
    pages = Blueprint("map", __name__)

    @pages.get("/")
    def home():
        return render_template("home.html", metrics=mapdata.METRICS,
                               countries=sorted(store.countries.values(), key=lambda r: r["name"]),
                               manifest=store.manifest, release=store.release)

    @pages.get("/api/map")
    def api_map():
        metric = request.args.get("metric", "mfn")
        if metric not in mapdata.METRICS:
            return jsonify(error="unknown metric"), 400
        return jsonify(mapdata.build(store, metric))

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

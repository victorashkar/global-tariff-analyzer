"""Page and export on where lost trade goes."""
from flask import Blueprint, Response, abort, render_template, request

from .. import charts, diversion, trade_shift
from .csvfile import csv_response
from .formatting import money
from .inputs import read_number, read_points

NAMES = {"single": "One elasticity", "ces": "Two-level CES", "smart": "SMART"}

# The windows of months of the USMCA claims (analysis.USMCA_WINDOWS) and the suffix of their columns in the CSV files.
WINDOW_COLUMNS = {"latest 12 months": "latest_12_months", "all months": "all_months", "weighted": "weighted"}


def settings(args):
    """Keyword arguments for trade_shift.run; ValueError carries a message for the page."""
    return {"points": read_points(args.get("points")),
            "coverage": read_number(args.get("coverage"), "share of goods covered, in percent", 0, 100, 75.0) / 100,
            "sigma": read_number(args.get("sigma"), "elasticity between origins", 0, 10, diversion.SIGMA),
            "eta": read_number(args.get("eta"), "elasticity of the product group", 0, 10, diversion.ETA),
            "rest_points": read_points(args.get("rest"), 0.0)}


def list_settings(args):
    """The product lists chosen on the country's diversion page: list, list2 and the statement box, as on the
    country page."""
    first = (args.get("list") or "").strip() or None
    return {"list_heading": first, "second_list": ((args.get("list2") or "").strip() or None) if first else None,
            "stated": args.get("stated") == "1"}


def run_page(store, iso3, args):
    """(result, error): trade_shift.run with the page's settings and lists. A wrong number or a list that cannot be
    taken gives the starting values (and no list) with the message."""
    try:
        return trade_shift.run(store, iso3, **settings(args), **list_settings(args)), None
    except ValueError as exc:
        return trade_shift.run(store, iso3, **settings({})), str(exc)


def totals_chart(totals, place):
    """Losses and gains as bars of size, so each label carries its own direction."""
    rows = []
    for method, row in totals.items():
        for side, change in ((place, row["target"]), ("others", row["rest"])):
            if abs(change) >= 0.5:
                rows.append(("%s: %s %s" % (NAMES[method], side, "gain" if change > 0 else "lose"), abs(change)))
    return charts.bars("Sales lost and gained by origin", rows, money)


def model_settings(args):
    """Coverage, elasticities and the product list (list) for the every-origin page; ValueError carries a
    message."""
    chosen = settings(args)
    return dict({name: chosen[name] for name in ("coverage", "sigma", "eta")},
                list_heading=(args.get("list") or "").strip() or None)


def diversion_pages(store):
    pages = Blueprint("diversion", __name__)

    @pages.get("/diversion/every-origin")
    def every_origin():
        error = None
        try:
            result = trade_shift.every_origin(store, **model_settings(request.args))
        except ValueError as exc:
            result, error = trade_shift.every_origin(store, **model_settings({})), str(exc)
        losers = [r for r in result["rows"] if r["change"] < 0][:12]
        gainers = [r for r in reversed(result["rows"]) if r["change"] > 0][:12]
        chart = charts.bars("Largest losses of sales to the US", [(store.name(r["iso3"]), -r["change"])
                                                                   for r in losers], money)
        return render_template("every_origin.html", result=result, losers=losers, gainers=gainers, chart=chart,
                               error=error, args=request.args, store=store)

    @pages.get("/export/diversion/every-origin.csv")
    def export_every_origin():
        try:
            result = trade_shift.every_origin(store, **model_settings(request.args))
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        claims = result["usmca"]
        chosen = result["list"]
        windows = {w["window"]: w for w in result["usmca_windows"] or []}

        def by_window(iso3):
            """The claimed share and the change of Canada or Mexico under each window; blanks for the others."""
            out = []
            for name in WINDOW_COLUMNS:
                origin = windows[name]["origins"].get(iso3) if name in windows else None
                out += [round(origin["share"], 9), round(origin["change"])] if origin else ["", ""]
            return out

        rows = [[r["iso3"], store.name(r["iso3"]), r["heading"]["htsno"] if r["heading"] else "", round(r["before"]),
                 round(r["change"]), r["source"], r["covered_from"],
                 claims[r["iso3"]]["months"] if r["iso3"] in claims else "",
                 claims[r["iso3"]]["window"] if r["iso3"] in claims else "",
                 chosen["heading"] if chosen else "", r["list_rate"]["rate_heading"] if r["list_rate"] else "",
                 round(r["listed_before"]) if chosen else "", round(r["listed_change"]) if chosen else "",
                 *by_window(r["iso3"])]
                for r in result["rows"]]
        rows.append(["", "origins without a usable rate, pooled", "", round(result["rest"]["before"]),
                     round(result["rest"]["change"]), "", "", "", "", chosen["heading"] if chosen else "", "", "", "",
                     *[""] * (2 * len(WINDOW_COLUMNS))])
        return csv_response("diversion_every_origin.csv", [
            "iso3", "origin", "heading", "imports_before_usd", "change_usd", "imports_from", "covered_share_from",
            "usmca_claims_months", "usmca_claims_window", "list_heading", "list_rate_heading", "listed_before_usd",
            "listed_change_usd",
            *[c for name in WINDOW_COLUMNS for c in ("usmca_claimed_share_%s" % WINDOW_COLUMNS[name],
                                                     "change_usd_%s" % WINDOW_COLUMNS[name])]], rows)

    def country_or_404(iso3):
        place = store.find_country(iso3)
        if place is None or place["iso3"] == "USA":
            abort(404)
        return place

    @pages.get("/diversion/<iso3>")
    def page(iso3):
        place = country_or_404(iso3)
        result, error = run_page(store, place["iso3"], request.args)
        moved = not result["problem"] and any(abs(t["target"]) >= 0.5 or abs(t["rest"]) >= 0.5
                                              for t in result["totals"].values())
        return render_template("diversion.html", place=place, result=result, error=error, names=NAMES,
                               args=request.args, moved=moved, chart=totals_chart(result["totals"], place["name"]) if moved else "",
                               notes=store.notes(place["iso3"]))

    @pages.get("/export/diversion/<iso3>.csv")
    def export(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        try:
            result = trade_shift.run(store, iso3, **settings(request.args), **list_settings(request.args))
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        if result["problem"]:
            return Response(result["problem"], status=404, mimetype="text/plain")
        months = result["usmca"]["months"] if result["usmca"] else ""
        window = result["usmca"]["window"] if result["usmca"] else ""
        lists = " ".join(p["heading"] for p in (result["list_part"], result["second_part"]) if p)
        windows = {w["window"]: w for w in result["usmca_windows"] or []}

        def by_window(group, method):
            """The group's claimed share and the change for the country and the others under each window."""
            out = []
            for name in WINDOW_COLUMNS:
                g = windows[name]["groups"].get(group) if name in windows else None
                out += ["" if g["claimed_share"] is None else g["claimed_share"], round(g[method]["target"]),
                        round(g[method]["rest"])] if g else ["", "", ""]
            return out

        rows = [[g["group"], round(g["imports"]), round(g["share"], 4), round(g["extra"] * 100, 4), method,
                 round(g[method]["target"]), round(g[method]["rest"]), g[method]["capped"], result["basis"],
                 result["rest_points"], "" if g["claimed_share"] is None else g["claimed_share"],
                 months if g["claimed_share"] is not None else "", window if g["claimed_share"] is not None else "",
                 lists,
                 round(sum(s["imports"] for s in g["slices"] if s["name"] != "off the lists") / g["imports"], 6)
                 if g["slices"] else "", *by_window(g["group"], method)]
                for g in result["groups"] for method in diversion.METHODS]
        return csv_response("diversion_%s.csv" % iso3, [
            "product_group", "imports_usd", "share_of_us_imports", "extra_points_after_coverage", "method",
            "change_for_country_usd", "change_for_others_usd", "capped", "scenario",
            "extra_points_on_others", "usmca_claimed_share_off_note52", "usmca_claims_months", "usmca_claims_window",
            "list_headings", "share_on_the_lists",
            *[c % WINDOW_COLUMNS[name] for name in WINDOW_COLUMNS
              for c in ("usmca_claimed_share_%s", "change_for_country_usd_%s", "change_for_others_usd_%s")]], rows)

    return pages

"""The page, the JSON and the exports of one country."""
from flask import Blueprint, Response, abort, jsonify, render_template, request

from .. import analysis, charts, enacted, measures, unit_rates
from ..store import TRIPLE_PARTS, US, WORLD
from .csvfile import csv_response
from .inputs import read_points

EFFECTS = {"lost_sales": "Lost sales", "extra_duty": "Duty collected", "buyer_cost": "Extra cost to buyers",
           "triangle": "Lost-trade triangle"}


def band_chart(run):
    """Intervals of each effect in billions, or nothing when the scenario changes nothing."""
    if not run or not any(band["p95"] for band in run["band"].values()):
        return ""
    rows = [(label, *(run["band"][key][p] / 1e9 for p in ("p5", "p50", "p95"))) for key, label in EFFECTS.items()]
    return charts.intervals("5th to 95th percentile", rows, " bn")


def more_lists(args):
    """The fourth and further lists of the query: list4, list5, ... up to the first one missing or blank."""
    out, n = [], 4
    while (args.get("list%d" % n) or "").strip():
        out.append(args.get("list%d" % n).strip())
        n += 1
    return out


def chosen_headings(result):
    """The headings of the lists of a scenario, in the order chosen."""
    parts = [result.get(k) for k in ("list_part", "second_part", "third_part")] + list(result.get("more_parts") or [])
    return [p["heading"] for p in parts if p]


def country_pages(store):
    pages = Blueprint("country", __name__)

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
        heading = (request.args.get("list") or "").strip() or None
        list_points = read_points(request.args.get("list_points")) if heading else None
        second = (request.args.get("list2") or "").strip() or None
        third = (request.args.get("list3") or "").strip() or None
        stated = request.args.get("stated") == "1"
        share = analysis.read_share(request.args.get("condition_share")) if stated else None
        return analysis.analyse(store, iso3, points, retaliation, list_heading=heading, list_points=list_points,
                                second_list=second, list_stated=stated, third_list=third,
                                more_lists=more_lists(request.args), condition_share=share,
                                claim=request.args.get("claim"))

    @pages.get("/country/<iso3>")
    def country(iso3):
        place = country_or_404(iso3)
        iso3, error = place["iso3"], None
        try:
            result = scenario(iso3)
        except ValueError as exc:
            error = str(exc)
            result = analysis.analyse(store, iso3)
        bands = {side: band_chart(result[side]) for side in ("imports", "exports")}
        live = [h for h in store.headings_for(iso3) if h["program"]["status"] == "in force"]
        ended = [h for h in store.headings_for(iso3, include_ended=True)
                 if h["program"]["status"] in ("ended", "lapsed", "suspended", "not started")]
        unreviewed = [h for h in store.headings_for(iso3) if h["program"]["status"] == "not reviewed"]
        own = store.ordinary_rates(iso3)
        return render_template("country.html", place=place, views=tables_for(iso3), result=result, error=error,
                               bands=bands, live=live, ended=ended, unreviewed=unreviewed,
                               notes=store.notes(iso3), all_origin=store.all_origin_headings(),
                               gdp=store.economy_figure(iso3, "gdp_usd"), release=store.release,
                               exports=store.economy_figure(iso3, "exports_usd"), manifest=store.manifest,
                               recorded=store.recorded_imports(iso3),
                               bindings=store.bindings(iso3), bound_citation=store.bound_citation(),
                               by_line=store.bound_by_line(iso3), line_citation=store.line_bindings.citation(),
                               line_schedule=store.line_bindings.schedule_name(iso3),
                               line_edition=store.line_bindings.edition(iso3),
                               converted=store.line_bindings.converted(iso3),
                               line_missing=store.line_bindings.missing(iso3, place["name"]),
                               own_rates=own, partner_fob=store.partner_fob.get(iso3), tolerance=unit_rates.SCENARIO_TOLERANCE, other_lines=store.non_ad_valorem_lines(iso3),
                               world_table=store.table(US, WORLD), list_citation=store.list_citation(),
                               vehicles_wood=store.vehicles_wood_citation(),
                               own_citation=store.ordinary_citation(iso3, next(iter(own.values()))["year"]) if own else None,
                               claims=store.usmca_recent(iso3, result["usmca_scope"], analysis.SCENARIO_WINDOW)
                               if result["usmca_scope"] else {},
                               thirds=store.triple_thirds(iso3, result["list_part"]["heading"],
                                                          result["second_part"]["heading"])
                               if result["list_pair"] else [],
                               nexts=store.set_nexts(iso3, chosen_headings(result))
                               if result["list_triple"] and (result["list_set"] or not result["more_parts"]) else [],
                               triple_parts=TRIPLE_PARTS, documents=store.documents, is_us=iso3 == US,
                               notified=measures.view(store, iso3) if iso3 != US else None,
                               enacted=enacted.view(store, iso3, request.args.get("measures_on"),
                                                    request.args.get("measure_code")) if iso3 != US else None,
                               quota_year=store.quota_year(iso3, result["quota_parts"][0]["quota_heading"])
                               if result.get("quota_parts") else None,
                               args=request.args)

    @pages.get("/api/country/<iso3>")
    def api_country(iso3):
        place = country_or_404(iso3)
        iso3 = place["iso3"]
        tables = {}
        for view in tables_for(iso3):
            tables[view["key"]] = {"title": view["title"], "gap": view["gap"], "citation": view["citation"],
                                   "total": view["table"].total if view["table"] else None}
        notified = None
        if iso3 != US:
            points, symbols = store.partner_measures.added(iso3)
            notified = {"points": round(points, 4) if symbols else None, "symbols": symbols,
                        "reason": store.partner_measures.reason(iso3, place["name"]),
                        "notices": [{k: n[k] for k in ("symbol", "circulated", "status", "status_quote", "url")}
                                    for n in store.partner_measures.notices_for(iso3)]}
        return jsonify(iso3=iso3, name=place["name"], notes=store.notes(iso3), tables=tables, notified=notified,
                       bindings=store.bindings(iso3), bindings_by_line=store.bound_by_line(iso3),
                       country_wide=[{"htsno": h["htsno"], "kind": h["kind"], "points": h["points"],
                                      "program": h["program"]["name"], "citation": store.heading_citation(h)}
                                     for h in store.country_wide(iso3)])

    @pages.get("/export/tariffs/<iso3>.csv")
    def export_tariffs(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        rows = []
        for view in tables_for(iso3):
            for r in view["rows"]:
                rows.append([view["title"], r["group"], r["import_kusd"], r["ahs_weighted"], r["ahs_simple"],
                             r["mfn_weighted"], r["mfn_simple"], r["mfn_duty_free_share"],
                             r["ahs_duty_free_share"], view["citation"]["period"],
                             view["citation"]["url"], view["citation"]["retrieved"]])
        return csv_response("tariffs_%s.csv" % iso3, [
            "table", "product_group", "imports_thousand_usd", "applied_weighted_pct", "applied_simple_pct",
            "mfn_weighted_pct", "mfn_simple_pct", "mfn_duty_free_lines_pct", "applied_duty_free_lines_pct", "year",
            "source_url", "retrieved"], rows)

    @pages.get("/export/ordinary/<iso3>.csv")
    def export_ordinary(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        own = store.ordinary_rates(iso3)
        if not own:
            abort(404)
        citation = store.ordinary_citation(iso3, next(iter(own.values()))["year"])
        rows = [[g, r["year"], r["imports_usd"], r["ad_valorem_usd"], r["other_usd"], r["unmatched_usd"],
                 r["ad_valorem_lines"], r["other_lines"], r["simple_average"], r["weighted_average"], r["ave_usd"],
                 r["ave_lines"], r["simple_average_with_ave"], r["weighted_average_with_ave"], r["ave_hts8_usd"],
                 r["ave_hts8_lines"], r["simple_average_with_ave_hts8"], r["weighted_average_with_ave_hts8"],
                 r["covered_share_with_ave"], r["covered_share_with_ave_hts8"], r["scenario_basis"],
                 "FOB" if r["fob_to_cif"] is not None else "CIF", r["fob_to_cif"],
                 citation["url"], citation["retrieved"]] for g, r in own.items()]
        return csv_response("ordinary_rates_%s.csv" % iso3, [
            "product_group", "year", "imports_usd", "ad_valorem_usd", "other_usd", "unmatched_usd", "ad_valorem_lines",
            "other_lines", "simple_average_pct", "weighted_average_pct", "ave_usd", "ave_lines",
            "simple_average_with_ave_pct", "weighted_average_with_ave_pct", "ave_hts8_usd", "ave_hts8_lines",
            "simple_average_with_ave_hts8_pct", "weighted_average_with_ave_hts8_pct", "covered_share_with_ave_pct",
            "covered_share_with_ave_hts8_pct", "scenario_basis", "ave_valuation_basis", "fob_to_cif", "source_url",
            "retrieved"], rows)

    @pages.get("/export/bindings/<iso3>.csv")
    def export_bindings(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        citation = store.bound_citation()
        rows = [[r["product_group"], r["year"], r["bound_simple"], r["mfn_simple"], r["bound_lines_share"],
                 r["binding"], r["overhang"], r["why"] or "", citation["url"], citation["retrieved"]]
                for r in store.bindings(iso3)]
        return csv_response("bindings_%s.csv" % iso3, [
            "product_group", "year", "bound_simple_pct", "mfn_simple_pct", "bound_lines_pct", "binding",
            "overhang_points", "why_no_overhang", "source_url", "retrieved"], rows)

    @pages.get("/export/analysis/<iso3>.csv")
    def export_analysis(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        try:
            result = scenario(iso3)
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        rows = []
        for side in ("imports", "exports"):
            for g in (result[side] or {}).get("groups", []):
                part = result["list_part"] if side == "imports" else None
                second = result["second_part"] if side == "imports" else None
                third = result["third_part"] if side == "imports" else None
                found = result["list_set"] if side == "imports" else None
                rows.append([side, g["group"], g["imports"], g["old_rate"] * 100, g["extra_points"],
                             part["heading"] if part else "", g.get("list_share", 0.0) if part else "",
                             g.get("list_points", 0.0) if part else "",
                             round(g.get("list_duty", 0.0)) if part else "",
                             round(g["lost_sales"]), round(g["extra_duty"]), round(g["buyer_cost"]),
                             round(g["triangle"]), result["basis"], analysis.DISCLAIMER,
                             second["heading"] if second else "",
                             g.get("second_points", 0.0) if second else "",
                             g.get("first_only_share", 0.0) if second else "",
                             g.get("second_only_share", 0.0) if second else "",
                             g.get("both_share", 0.0) if second else "",
                             g.get("both_points", "") if second and g.get("both_share") else "",
                             g.get("claimed_share", "") if side == "imports" else "",
                             g.get("claimed_scope", "") if side == "imports" else "",
                             g.get("claimed_months", "") if side == "imports" else "",
                             third["heading"] if third else "",
                             g.get("third_points", 0.0) if third else "",
                             g.get("one_list_share", 0.0) if third else "",
                             g.get("two_lists_share", 0.0) if third else "",
                             g.get("all_three_share", 0.0) if third else "",
                             g.get("all_points", "") if third and g.get("all_three_share") else "",
                             g.get("vehicles_wood_share", "") if side == "imports" else "",
                             g.get("off_vehicles_wood", "") if side == "imports" else "",
                             " ".join(p["heading"] for p in result["more_parts"]) if found else "",
                             g.get("all_lists_share", 0.0) if found else "",
                             g.get("all_points", "") if found and g.get("all_lists_share") else "",
                             result["stated_heading"] or "" if side == "imports" else "",
                             result["condition_share"] if side == "imports" and result["stated_heading"] else "",
                             g.get("union_share", "") if side == "imports" and part else "",
                             result["claim"] if side == "imports" and second else "",
                             g.get("paired_headings", "") if side == "imports" else "",
                             g.get("uncertified_share", "") if side == "imports" else "",
                             g.get("paired_share", "") if side == "imports" else "",
                             round(g["paired_rate_share"] * g["imports"], 2)
                             if side == "imports" and "paired_rate_share" in g else "",
                             g.get("quota_heading", "") if side == "imports" else "",
                             g.get("within_quota_share", "") if side == "imports" else "",
                             g.get("quota_points", "") if side == "imports" and g.get("within_quota_share") else ""])
        return csv_response("analysis_%s.csv" % iso3, [
            "side", "product_group", "trade_before_usd", "old_rate_pct", "extra_points", "list_heading",
            "list_share", "list_points", "list_duty_usd", "lost_sales_usd",
            "extra_duty_usd", "buyer_cost_usd", "triangle_usd", "scenario", "note", "second_list_heading",
            "second_list_points", "first_only_share", "second_only_share", "both_share", "both_points",
            "usmca_claimed_share", "usmca_claims_scope", "usmca_claims_months", "third_list_heading",
            "third_list_points", "one_list_only_share", "two_lists_only_share", "all_three_share",
            "all_three_points", "vehicles_wood_share", "off_vehicles_wood_charged", "more_list_headings",
            "all_lists_share", "all_lists_points", "stated_list_heading", "condition_share", "on_any_list_share",
            "claimed_heading", "paired_headings", "uncertified_share", "uncertified_paired_share",
            "uncertified_paired_duty_usd", "quota_heading", "within_quota_share", "quota_points"], rows)

    @pages.get("/export/headings/<iso3>.csv")
    def export_headings(iso3):
        iso3 = country_or_404(iso3)["iso3"]
        rows = [[h["htsno"], h["program"]["name"], h["program"]["status"], h["program"]["scope"], h["general"],
                 h["description"], h["url"], store.release["title"], store.manifest["hts"]["retrieved"]]
                for h in store.headings_for(iso3, include_ended=True)]
        return csv_response("headings_%s.csv" % iso3, [
            "heading", "program", "status", "scope", "rate_text", "description", "url", "hts_release",
            "retrieved"], rows)

    return pages

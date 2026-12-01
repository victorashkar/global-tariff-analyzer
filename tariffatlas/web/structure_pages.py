"""Page and export on what a country's tariff average hides."""
from flask import Blueprint, Response, abort, render_template, request

from .. import charts, structure
from ..store import US, WORLD
from .csvfile import csv_response
from .formatting import pct
from .inputs import read_number

PARTNERS = {WORLD: "all partners", US: "the United States"}
MEASURES = {"applied": "Applied rate", "mfn": "MFN rate"}


def protection(args, stages):
    """The effective-protection form, started from the country's own stage rates."""
    rate = dict(stages)
    output = read_number(args.get("output"), "rate on the finished good", 0, 1000, rate["Consumer goods"] or 0.0)
    inputs = read_number(args.get("inputs"), "rate on its inputs", 0, 1000, rate["Intermediate goods"] or 0.0)
    share = read_number(args.get("share"), "share of inputs in value, in percent,", 0, 99, 60.0)
    return {"output": output, "inputs": inputs, "share": share,
            "rate": structure.effective_protection(output, inputs, share / 100)}


def structure_pages(store):
    pages = Blueprint("structure", __name__)

    def chosen(iso3):
        place = store.find_country(iso3)
        partner = request.args.get("partner", WORLD)
        if place is None or partner not in PARTNERS or place["iso3"] == partner:
            abort(404)
        return place, partner, store.table(place["iso3"], partner)

    @pages.get("/structure/<iso3>")
    def page(iso3):
        place, partner, table = chosen(iso3)
        gap = store.gap(place["iso3"], partner)
        if gap:
            return render_template("structure.html", place=place, partner=PARTNERS[partner], gap=gap)
        summaries = [(name, structure.summary(structure.weighted_rates(table, key)),
                      structure.rank(store, place["iso3"], partner, key)) for key, name in MEASURES.items()]
        stages = structure.escalation(table)
        error = None
        try:
            calculator = protection(request.args, stages)
        except ValueError as exc:
            calculator, error = protection({}, stages), str(exc)
        groups = sorted(structure.weighted_rates(table), key=lambda r: -r[2])
        return render_template(
            "structure.html", place=place, partner=PARTNERS[partner], partner_code=partner, gap=None, table=table,
            summaries=summaries, stages=stages, calculator=calculator, error=error, groups=groups,
            peak=structure.PEAK, citation=store.citation(table),
            stage_chart=charts.bars("Applied rate by stage", [s for s in stages if s[1] is not None], pct),
            group_chart=charts.bars("Applied rate by product group", [(g, r) for g, _, r in groups], pct))

    @pages.get("/export/structure/<iso3>.csv")
    def export(iso3):
        place, partner, table = chosen(iso3)
        gap = store.gap(place["iso3"], partner)
        if gap:
            return Response(gap, status=404, mimetype="text/plain")
        rows = []
        for key, name in MEASURES.items():
            found = structure.summary(structure.weighted_rates(table, key))
            if found:
                rows += [[name, "average", found["average"]], [name, "restrictiveness index", found["tri"]],
                         [name, "spread", found["spread"]], [name, "share of imports in peak groups", found["peak_share"]]]
            rows += [[name, stage, rate] for stage, rate in structure.escalation(table, key)]
        citation = store.citation(table)
        return csv_response("structure_%s.csv" % place["iso3"], ["measure", "item", "value", "year", "source_url"],
                            [[*row, citation["period"], citation["url"]] for row in rows])

    return pages

"""Page and export that score a good's regional value content under a trade agreement."""
from flask import Blueprint, Response, render_template, request

from .. import charts
from ..customs.regional_value import AGREEMENTS, METHODS, ContentError, Costs, qualify
from .csvfile import csv_response
from .inputs import read_number

MAX_AMOUNT = 1e12
EXAMPLE = {"agreement": "KORUS", "value": "10000", "non_originating": "4000", "originating": "3000",
           "total_cost": "9000", "excluded_costs": "1000"}
FIGURES = {"value": "Value of the good (adjusted or transaction value)",
           "non_originating": "Non-originating materials (VNM), unknown origin included",
           "originating": "Originating materials (VOM)", "total_cost": "Producer's total cost, for net cost",
           "excluded_costs": "Of which promotion, royalties, shipping, non-allowable interest"}


def field_name(method):
    return "threshold_" + method.replace(" ", "_").replace("-", "_")


def read(args):
    """(agreement code, Costs, thresholds). ValueError carries a message for the page."""
    code = args.get("agreement", "")
    if code not in AGREEMENTS:
        raise ValueError("Choose one of the agreements: %s." % ", ".join(AGREEMENTS))
    if not args.get("value", "").strip() or not args.get("non_originating", "").strip():
        raise ValueError("Enter the value of the good and its non-originating materials.")
    amounts = {name: read_number(args.get(name), name.replace("_", " "), 0, MAX_AMOUNT) for name in FIGURES}
    costs = Costs(amounts["value"], amounts["non_originating"], amounts["originating"] or 0.0,
                  amounts["total_cost"], amounts["excluded_costs"] or 0.0)
    thresholds = {method: read_number(args.get(field_name(method)), "%s threshold" % method, 0, 100, default)
                  for method, default in AGREEMENTS[code].thresholds.items()}
    return code, costs, thresholds


def assess(args):
    """Everything the page and the export show, or {"problem": message}."""
    try:
        code, costs, thresholds = read(args)
    except (ValueError, ContentError) as exc:
        return {"problem": str(exc)}
    tests, skipped = qualify(costs, thresholds)
    return {"problem": None, "code": code, "agreement": AGREEMENTS[code], "costs": costs, "tests": tests,
            "skipped": skipped, "passing": [t.score.method for t in tests if t.passes]}


def origin_pages():
    pages = Blueprint("origin", __name__)

    @pages.get("/origin")
    def page():
        example = not request.args
        args = EXAMPLE if example else request.args
        result = assess(args)
        chart = "" if result["problem"] else charts.paired_bars(
            "Regional value content and the threshold of each method",
            [(t.score.method, t.score.content, t.threshold) for t in result["tests"]], ("content", "threshold"))
        return render_template("origin.html", result=result, args=args, example=example, agreements=AGREEMENTS,
                               methods=METHODS, figures=FIGURES, field_name=field_name, chart=chart)

    @pages.get("/export/origin.csv")
    def export():
        result = assess(request.args)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        rows = [[result["code"], t.score.method, t.score.formula, round(t.score.content, 4), t.threshold,
                 "yes" if t.passes else "no", "" if t.score.headroom(t.threshold) is None
                 else round(t.score.headroom(t.threshold), 2)] for t in result["tests"]]
        rows += [[result["code"], method, reason, "", "", "not scored", ""] for method, reason in result["skipped"]]
        return csv_response("regional_value_content.csv", [
            "agreement", "method", "formula", "content_percent", "threshold_percent", "passes",
            "vnm_headroom_usd"], rows)

    return pages

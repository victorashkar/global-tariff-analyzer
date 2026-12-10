"""Page and export that test a good's origin under a trade agreement: its regional value content by each
method, and under USMCA the product-specific rule of its code (change of tariff classification, de minimis,
and value content where the rule asks for it)."""
from flask import Blueprint, Response, render_template, request

from .. import charts
from ..customs import tariff_shift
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
# An invented good, worked by hand in docs/HOW_IT_WORKS.md: a boiler part of 8402.90 made in Mexico.
SHIFT_EXAMPLE = {"agreement": "USMCA", "hts": "8402.90", "value": "10000", "total_cost": "9000", "excluded_costs": "1000",
                 "materials": "7308.90, 3000, steel structure\n8402.90, 900, boiler part"}
VERDICTS = {"meets": "meets", "fails": "does not meet", "unchecked": "meets, if the conditions below hold,",
            "unread": "cannot be decided here for", "depends": "may or may not meet, depending on which goods of the code it is,"}


def field_name(method):
    return "threshold_" + method.replace(" ", "_").replace("-", "_")


def read(args):
    """(agreement code, Costs, thresholds, materials, unlisted dollars). ValueError carries a message for the page.

    When materials are listed with their codes, the non-originating materials (VNM) default to their sum; a
    larger VNM leaves the difference without a code, a smaller one is refused."""
    code = args.get("agreement", "")
    if code not in AGREEMENTS:
        raise ValueError("Choose one of the agreements: %s." % ", ".join(AGREEMENTS))
    materials = tariff_shift.read_materials(args.get("materials", ""))
    if not args.get("value", "").strip() or not (args.get("non_originating", "").strip() or materials):
        raise ValueError("Enter the value of the good and its non-originating materials.")
    amounts = {name: read_number(args.get(name), name.replace("_", " "), 0, MAX_AMOUNT) for name in FIGURES}
    listed = sum(m.value for m in materials)
    vnm = amounts["non_originating"]
    if vnm is None:
        vnm = listed
    elif vnm < listed - 0.005:
        raise ValueError("The materials listed add up to %s, more than the non-originating materials (VNM) "
                         "of %s." % (tariff_shift.figure(listed), tariff_shift.figure(vnm)))
    costs = Costs(amounts["value"], vnm, amounts["originating"] or 0.0,
                  amounts["total_cost"], amounts["excluded_costs"] or 0.0)
    thresholds = {method: read_number(args.get(field_name(method)), "%s threshold" % method, 0, 100, default)
                  for method, default in AGREEMENTS[code].thresholds.items()}
    return code, costs, thresholds, materials, max(vnm - listed, 0.0)


def assess(args, store=None):
    """Everything the page and the export show, or {"problem": message}."""
    try:
        code, costs, thresholds, materials, unlisted = read(args)
        shift, shift_note = None, ""
        if args.get("hts", "").strip():
            if code != "USMCA":
                shift_note = "Product-specific rules are stored for USMCA only; the code was not used."
            elif store is not None:
                shift = tariff_shift.assess(store.book, args["hts"], materials, costs, unlisted)
        elif materials:
            shift_note = "Enter the good's HTS code to test the materials against the rule of origin of that code."
    except (ValueError, ContentError) as exc:
        return {"problem": str(exc)}
    tests, skipped = qualify(costs, thresholds)
    return {"problem": None, "code": code, "agreement": AGREEMENTS[code], "costs": costs, "tests": tests,
            "skipped": skipped, "passing": [t.score.method for t in tests if t.passes], "shift": shift,
            "shift_note": shift_note, "materials": materials, "unlisted": unlisted}


def shift_rows(result):
    """CSV rows for the product-specific rule: one per way to qualify."""
    shift = result.get("shift")
    if not shift:
        return []
    rows = []
    for rule_result in shift.rules:
        rule = rule_result.rule
        for r in rule_result.results:
            name = "rule %s%s, way %d of %d" % (rule.printed, " (%s)" % rule.scope if rule.scope else "",
                                               r.alternative.position, len(rule_result.results))
            rows.append([result["code"], name, r.alternative.text, "", "", r.status, "", "",
                         " | ".join(r.lines + r.caveats)])
    return rows


def origin_pages(store=None):
    pages = Blueprint("origin", __name__)

    @pages.get("/origin")
    def page():
        example = not request.args
        args = EXAMPLE if example else request.args
        result = assess(args, store)
        chart = "" if result["problem"] else charts.paired_bars(
            "Regional value content and the threshold of each method",
            [(t.score.method, t.score.content, t.threshold) for t in result["tests"]], ("content", "threshold"))
        invented = example or request.args.to_dict() == SHIFT_EXAMPLE
        return render_template("origin.html", result=result, args=args, example=invented, agreements=AGREEMENTS,
                               methods=METHODS, figures=FIGURES, field_name=field_name, chart=chart,
                               shift_example=SHIFT_EXAMPLE, verdicts=VERDICTS, dotted=tariff_shift.dotted,
                               rules_source=store.origin_rules_citation() if store else None)

    @pages.get("/export/origin.csv")
    def export():
        result = assess(request.args, store)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        rows = [[result["code"], t.score.method, t.score.formula, round(t.score.content, 4), t.threshold,
                 "yes" if t.passes else "no", t.score.counted, round(t.score.margin(t.threshold), 2), ""]
                for t in result["tests"]]
        rows += [[result["code"], method, reason, "", "", "not scored", "", "", ""] for method, reason in result["skipped"]]
        rows += shift_rows(result)
        return csv_response("regional_value_content.csv", [
            "agreement", "method", "formula", "content_percent", "threshold_percent", "passes",
            "material_counted", "margin_usd", "findings"], rows)

    return pages

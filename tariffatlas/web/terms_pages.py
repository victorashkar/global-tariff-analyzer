"""Page and export on the terms-of-trade gain and the optimal tariff."""
import math
from dataclasses import replace

from flask import Blueprint, Response, render_template, request

from .. import charts, impact
from ..terms_of_trade import (CONSTANT, HIGHEST_TARIFF, INFINITE, LINEAR, Side, TermsError, free_trade_patience,
                              highest_discount_rate, optimal_tariff, outcome, punished, supply_from_pass_through,
                              trade_war)
from ..terms_workbook import punishment_workbook
from .csvfile import csv_response
from .customs_pages import xlsx_response
from .formatting import money, pct
from .inputs import read_number

SWEEP = (0.0, 0.025, 0.05, 0.10, 0.25, 0.50)
SHAPES = {"constant": CONSTANT, "lines": LINEAR}    # the shape= of the address: the curves of the punishment section
CONSTANT_TOP = 300               # constant elasticities: punishments drawn up to 300% of each punisher's optimal tariff
MOST_POINTS = 300                # straight lines: the slider's step grows so that no more than about this many are drawn


def read(args):
    """Inputs of the page with their defaults; ValueError or TermsError carries a message."""
    demand = read_number(args.get("demand"), "import demand elasticity", 0.01, 20,
                         impact.US_IMPORTS["elasticity"].mid)
    supply = read_number(args.get("supply"), "foreign supply elasticity", 0.01, 1000)
    pass_through = read_number(args.get("pass_through"), "pass-through, in percent,", 0.1, 100,
                               100 * impact.US_IMPORTS["pass_through"].mid)
    if supply is None:
        supply = supply_from_pass_through(pass_through / 100, demand)
    imports = read_number(args.get("imports"), "imports before, in dollars,", 1, 1e13, 1e9)
    partner_demand = read_number(args.get("partner_demand"), "partner's import demand elasticity", 0.01, 20,
                                 impact.US_EXPORTS["elasticity"].mid)
    shape = args.get("shape") or "constant"
    if shape not in SHAPES:
        raise ValueError("Choose the shape of the curves as constant or lines.")
    partner_pass_through = read_number(args.get("partner_pass_through"), "partner's pass-through, in percent,", 0.1, 100,
                                       100 * impact.US_EXPORTS["pass_through"].mid)
    return {"demand": demand, "supply": supply, "pass_through": pass_through, "given_supply": bool(args.get("supply")),
            "tariff": read_number(args.get("tariff"), "tariff, in percent,", 0, 1000, 10.0) / 100, "imports": imports,
            "partner": Side(partner_demand, supply_from_pass_through(partner_pass_through / 100, partner_demand),
                            read_number(args.get("exports"), "exports before, in dollars,", 1, 1e13, imports)),
            "partner_pass_through": partner_pass_through, "shape": shape,
            # With straight lines any punishment above the prohibitive tariff is the prohibitive tariff, so a larger
            # number is taken and brought down to the slider's end (punishment_study); constant elasticities stop at 300.
            "punishment": read_number(args.get("punishment"), "punishment, in percent of the optimal tariff,", 0,
                                      CONSTANT_TOP if shape == "constant" else 1e6, 100.0)}


def war_grid(chosen, home_best, partner_best):
    """[[(home gain, partner gain)]]: rows are your tariff (none, optimal), columns the partner's."""
    war = trade_war(home_side(chosen), chosen["partner"])
    return [[war[(h, p)] for p in (0.0, partner_best)] for h in (0.0, home_best)]


def home_side(chosen):
    return Side(chosen["demand"], chosen["supply"], chosen["imports"])


def patience(chosen):
    """[(who, smallest discount factor, highest yearly discount rate)] for keeping free trade."""
    return [(who, d, highest_discount_rate(d))
            for who, d in zip(("you", "the partner"), free_trade_patience(home_side(chosen), chosen["partner"]))]


def patience_text(d):
    return "none below 1" if d == INFINITE else "%.3f" % d


def rate_text(d):
    rate = highest_discount_rate(d)
    return "no rate" if rate is None else ("any rate" if rate == INFINITE else pct(rate * 100, 1))


def describe(point, ends=None):
    """The figures of one punishment, as the page writes them (the script shows the same text as the slider moves).
    rows: [who, punishment it faces, smallest discount factor, rates up to, whether that punishment is credible].
    ends: with straight lines, punishment_ends(); a punishment past an end is the prohibitive tariff, said in words."""
    share = round(point.share * 100, 4)
    rows = [["You", pct(point.against_home * 100), patience_text(point.home_patience), rate_text(point.home_patience),
             "yes" if point.partner_credible else "no"],
            ["The partner", pct(point.against_partner * 100), patience_text(point.partner_patience),
             rate_text(point.partner_patience), "yes" if point.home_credible else "no"]]
    if point.partner_credible and point.home_credible:
        if share == 100:
            belief = ("Each punishment is the punisher's own optimal tariff, its best answer whatever the other does, "
                      "so the threat is credible (subgame perfect).")
        else:
            belief = ("Each punishment is milder than the punisher's optimal tariff. Carrying it out costs the partner "
                      "%s and you %s a year against setting its optimal tariff, but each would rather go higher, not "
                      "lower, so a cheater can count on at least this much: the threat is credible."
                      % (money(point.partner_cost), money(point.home_cost)))
    else:
        belief = ("Each punishment is harsher than the punisher's optimal tariff, so carrying it out costs the punisher "
                  "too: the partner %s and you %s a year against its optimal tariff. It is not a best response, so the "
                  "threat is not subgame perfect, and a cheater may bet that it will not be carried out."
                  % (money(point.partner_cost), money(point.home_cost)))
    if point.home_patience == INFINITE and point.partner_patience == INFINITE:
        held = "At this punishment neither side can be held to free trade, however patient."
    elif INFINITE in (point.home_patience, point.partner_patience):
        held = ("At this punishment %s cannot be held to free trade, however patient: the punishment it faces costs "
                "it less than its own tariff gains it." % ("you" if point.home_patience == INFINITE else "the partner"))
    else:
        held = ("Free trade holds when both discount the future at a yearly rate of at most %s."
                % rate_text(max(point.home_patience, point.partner_patience)))
    if ends:
        belief += past_the_end(point, share, ends)
    exact = [None if d == INFINITE else d for d in (point.home_patience, point.partner_patience)]
    return {"share": share, "label": "%g%% of the optimal tariff" % share, "rows": rows, "patience": exact, "credible": belief,
            "held": held, "is_credible": point.partner_credible and point.home_credible}


def past_the_end(point, share, ends):
    """Why a punishment above the prohibitive tariff changes nothing, for each side whose punishment has reached it."""
    def stops(end, tariff, exports):
        if end["stops_trade"]:
            return "the prohibitive tariff, %s, at which %s stop altogether" % (pct(tariff * 100), exports)
        return "%s, the highest tariff this model takes" % pct(tariff * 100)
    nothing = "a harsher threat cannot stop trade that has already stopped, so it costs %s no more, costs %s no more " \
              "to carry out, and leaves the smallest discount factor %s where it is: %s."
    home, partner = ends["home"], ends["partner"]
    if home == partner and share >= home["share"] - 1e-9:
        return (" From %g%% of the optimal tariff on, each punishment is %s: " % (home["share"], stops(
                    home, point.against_home, "the cheater's exports")) +
                nothing % ("the cheater", "the punisher", "of each side", "%s for you, %s for the partner" % (
                    patience_text(point.home_patience), patience_text(point.partner_patience))))
    out = ""
    for end, tariff, punishment, exports, cheater, punisher, patience in (
            (home, point.against_home, "the partner's punishment", "your exports to it", "you", "the partner",
             point.home_patience),
            (partner, point.against_partner, "your punishment", "the partner's exports to you", "the partner",
             "you", point.partner_patience)):
        if share >= end["share"] - 1e-9:
            out += (" From %g%% of the optimal tariff on, %s is %s: " % (end["share"], punishment,
                                                                         stops(end, tariff, exports)) +
                    nothing % (cheater, punisher, "you need" if cheater == "you" else "the partner needs",
                               patience_text(patience)))
    return out


def punishment_sides(chosen):
    """(you, the partner) with the curves the punishment section draws."""
    shape = SHAPES[chosen["shape"]]
    return (Side(chosen["demand"], chosen["supply"], chosen["imports"], shape), replace(chosen["partner"], shape=shape))


def punishment_ends(home, partner):
    """Where on the slider (in % of the punisher's optimal tariff) the punishment each side faces stops changing: the
    prohibitive tariff, or the model's 1000% when that is lower. None with constant elasticities, which have none."""
    if home.shape != LINEAR:
        return None
    return {who: {"share": round(100 * punisher.highest / punisher.optimal, 4), "tariff": punisher.highest,
                  "stops_trade": punisher.prohibitive <= HIGHEST_TARIFF}
            for who, punisher in (("home", partner), ("partner", home))}


def slider_range(ends):
    """(top, step) of the slider: 300% in steps of 5 with constant elasticities; with straight lines the first step
    at or past the higher of the two prohibitive tariffs, in steps of 5 or a multiple of 5 to keep the points few."""
    if ends is None:
        return CONSTANT_TOP, 5
    far = max(end["share"] for end in ends.values())
    step = 5 * max(1, math.ceil(far / (5 * MOST_POINTS)))
    return step * math.ceil(far / step - 1e-9), step


def punishment_study(chosen):
    """The patience of both sides at each punishment drawn, and at the one chosen. A {"problem"} when the chosen
    curves cannot take these elasticities (straight lines need a supply elasticity of at least 1)."""
    home, partner = punishment_sides(chosen)
    try:
        home.outcome(0.0), partner.outcome(0.0)
    except TermsError as exc:
        return {"problem": str(exc), "shape": chosen["shape"], "at": min(chosen["punishment"], CONSTANT_TOP)}
    ends = punishment_ends(home, partner)
    top, step = slider_range(ends)
    at = min(chosen["punishment"], top)
    shares = sorted(set(range(0, top + 1, step)) | {at} | ({e["share"] for e in ends.values()} if ends else set()))
    curve = [punished(home, partner, k / 100) for k in shares]
    lowest = {who: next((round(p.share * 100, 4) for p in curve if getattr(p, who) != INFINITE), None)
              for who in ("home_patience", "partner_patience")}
    return {"problem": None, "shape": chosen["shape"], "home": home, "partner": partner, "ends": ends, "top": top,
            "step": step, "shares": shares, "curve": curve, "points": [describe(p, ends) for p in curve], "at": at,
            "capped": any(max(p.against_home, p.against_partner) >= HIGHEST_TARIFF for p in curve),
            "chosen": describe(punished(home, partner, at / 100), ends), "lowest": lowest}


def chart_guides(study):
    """The optimal tariff (100% for both) and, with straight lines, where each side's punishment is prohibitive."""
    guides = [(100, "optimal tariff")]
    ends = study["ends"]
    if ends:
        words = "prohibitive" if any(e["stops_trade"] for e in ends.values()) else "1000% cap"
        if ends["home"]["share"] == ends["partner"]["share"]:
            guides.append((ends["home"]["share"], words))
        else:
            guides += sorted([(ends["home"]["share"], words + ", against you"),
                              (ends["partner"]["share"], words + ", against the partner")])
    return guides


def punishment_chart(study):
    def line(attribute):
        return [None if getattr(p, attribute) == INFINITE else getattr(p, attribute) for p in study["curve"]]
    xs = study["shares"]
    you, partner = line("home_patience"), line("partner_patience")
    at = xs.index(study["at"])
    return charts.lines("Smallest discount factor that keeps free trade, by the size of the punishment (%% of the "
                        "punisher's optimal tariff, %s); a gap means no discount factor below 1 is enough"
                        % SHAPES[study["shape"]], xs, [("you", you), ("the partner", partner)], "%",
                        band=(100, study["top"], "not credible"), marker=(xs[at], [you[at], partner[at]]),
                        guides=chart_guides(study))


def study(args):
    try:
        chosen = read(args)
    except (ValueError, TermsError) as exc:
        return {"problem": str(exc)}
    best = optimal_tariff(chosen["supply"])
    tariffs = sorted(set(SWEEP) | {chosen["tariff"], round(best, 6)})
    return dict(chosen, problem=None, best=best, yours=outcome(chosen["tariff"], chosen["demand"], chosen["supply"]),
                at_best=outcome(best, chosen["demand"], chosen["supply"]),
                rows=[outcome(t, chosen["demand"], chosen["supply"]) for t in tariffs],
                partner_best=optimal_tariff(chosen["partner"].supply),
                war=war_grid(chosen, best, optimal_tariff(chosen["partner"].supply)), patience=patience(chosen),
                punishment=punishment_study(chosen))


def terms_pages():
    pages = Blueprint("terms", __name__)

    @pages.get("/terms-of-trade")
    def page():
        result = study(request.args)
        chart = "" if result["problem"] else charts.paired_bars(
            "Terms-of-trade gain and deadweight loss, % of imports before",
            [("%g%%" % round(100 * o.tariff, 2), 100 * o.terms_of_trade, 100 * o.deadweight)
             for o in result["rows"] if o.tariff], ("terms-of-trade gain", "deadweight loss"))
        punishment_chart_svg = ("" if result["problem"] or result["punishment"]["problem"]
                                else punishment_chart(result["punishment"]))
        return render_template("terms.html", result=result, chart=chart, punishment_chart=punishment_chart_svg,
                               args=request.args, infinite=INFINITE)

    @pages.get("/export/terms-of-trade.csv")
    def export():
        result = study(request.args)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        scale = result["imports"]
        return csv_response("terms_of_trade.csv", [
            "tariff_percent", "seller_price", "buyer_price", "quantity", "revenue_usd", "terms_of_trade_usd",
            "deadweight_usd", "national_gain_usd", "foreign_loss_usd", "world_gain_usd"],
            [[round(100 * o.tariff, 4), round(o.seller_price, 6), round(o.buyer_price, 6), round(o.quantity, 6),
              *(round(v * scale, 2) for v in (o.revenue, o.terms_of_trade, o.deadweight, o.national_gain,
                                              o.foreign_loss, o.world_gain))] for o in result["rows"]])

    @pages.get("/export/punishment.xlsx")
    def punishment_export():
        result = study(request.args)
        problem = result["problem"] or result["punishment"]["problem"]
        if problem:
            return Response(problem, status=400, mimetype="text/plain")
        return xlsx_response("punishment_%s.xlsx" % result["shape"], punishment_workbook(result["punishment"]))

    return pages

"""Page and export on the terms-of-trade gain and the optimal tariff."""
from flask import Blueprint, Response, render_template, request

from .. import charts, impact
from ..terms_of_trade import (HIGHEST_TARIFF, INFINITE, Side, TermsError, free_trade_patience, highest_discount_rate, optimal_tariff,
                              outcome, punished, supply_from_pass_through, trade_war)
from .csvfile import csv_response
from .formatting import money, pct
from .inputs import read_number

SWEEP = (0.0, 0.025, 0.05, 0.10, 0.25, 0.50)
SHARES = range(0, 301, 5)        # punishments drawn, in percent of each punisher's optimal tariff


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
    partner_pass_through = read_number(args.get("partner_pass_through"), "partner's pass-through, in percent,", 0.1, 100,
                                       100 * impact.US_EXPORTS["pass_through"].mid)
    return {"demand": demand, "supply": supply, "pass_through": pass_through, "given_supply": bool(args.get("supply")),
            "tariff": read_number(args.get("tariff"), "tariff, in percent,", 0, 1000, 10.0) / 100, "imports": imports,
            "partner": Side(partner_demand, supply_from_pass_through(partner_pass_through / 100, partner_demand),
                            read_number(args.get("exports"), "exports before, in dollars,", 1, 1e13, imports)),
            "partner_pass_through": partner_pass_through,
            "punishment": read_number(args.get("punishment"), "punishment, in percent of the optimal tariff,", 0, 300,
                                      100.0)}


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


def describe(point):
    """The figures of one punishment, as the page writes them (the script shows the same text as the slider moves).
    rows: [who, punishment it faces, smallest discount factor, rates up to, whether that punishment is credible]."""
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
    exact = [None if d == INFINITE else d for d in (point.home_patience, point.partner_patience)]
    return {"share": share, "label": "%g%% of the optimal tariff" % share, "rows": rows, "patience": exact, "credible": belief,
            "held": held, "is_credible": point.partner_credible and point.home_credible}


def punishment_study(chosen):
    """The patience of both sides at each punishment drawn, and at the one chosen."""
    home, partner = home_side(chosen), chosen["partner"]
    shares = sorted(set(SHARES) | {chosen["punishment"]})
    curve = [punished(home, partner, k / 100) for k in shares]
    lowest = {who: next((round(p.share * 100, 4) for p in curve if getattr(p, who) != INFINITE), None)
              for who in ("home_patience", "partner_patience")}
    return {"shares": shares, "curve": curve, "points": [describe(p) for p in curve], "at": chosen["punishment"],
            "capped": any(max(p.against_home, p.against_partner) >= HIGHEST_TARIFF for p in curve),
            "chosen": describe(punished(home, partner, chosen["punishment"] / 100)), "lowest": lowest}


def punishment_chart(study):
    def line(attribute):
        return [None if getattr(p, attribute) == INFINITE else getattr(p, attribute) for p in study["curve"]]
    xs = study["shares"]
    you, partner = line("home_patience"), line("partner_patience")
    at = xs.index(study["at"])
    return charts.lines("Smallest discount factor that keeps free trade, by the size of the punishment (% of the "
                        "punisher's optimal tariff); a gap means no discount factor below 1 is enough",
                        xs, [("you", you), ("the partner", partner)], "%", band=(100, 300, "not credible"),
                        marker=(xs[at], [you[at], partner[at]]))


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
        punishment_chart_svg = "" if result["problem"] else punishment_chart(result["punishment"])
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

    return pages

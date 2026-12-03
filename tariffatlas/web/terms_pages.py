"""Page and export on the terms-of-trade gain and the optimal tariff."""
from flask import Blueprint, Response, render_template, request

from .. import charts, impact
from ..terms_of_trade import (INFINITE, Side, TermsError, free_trade_patience, highest_discount_rate, optimal_tariff,
                              outcome, supply_from_pass_through, trade_war)
from .csvfile import csv_response
from .inputs import read_number

SWEEP = (0.0, 0.025, 0.05, 0.10, 0.25, 0.50)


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
            "partner_pass_through": partner_pass_through}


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
                war=war_grid(chosen, best, optimal_tariff(chosen["partner"].supply)), patience=patience(chosen))


def terms_pages():
    pages = Blueprint("terms", __name__)

    @pages.get("/terms-of-trade")
    def page():
        result = study(request.args)
        chart = "" if result["problem"] else charts.paired_bars(
            "Terms-of-trade gain and deadweight loss, % of imports before",
            [("%g%%" % round(100 * o.tariff, 2), 100 * o.terms_of_trade, 100 * o.deadweight)
             for o in result["rows"] if o.tariff], ("terms-of-trade gain", "deadweight loss"))
        return render_template("terms.html", result=result, chart=chart, args=request.args, infinite=INFINITE)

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

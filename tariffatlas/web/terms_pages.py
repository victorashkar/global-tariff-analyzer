"""Page and export on the terms-of-trade gain and the optimal tariff."""
from flask import Blueprint, Response, jsonify, render_template, request

from .. import charts, impact
from ..terms_of_trade import (INFINITE, Partner, Side, TermsError, highest_discount_rate, optimal_tariff, outcome,
                              supply_from_pass_through, trade_war, yearly_game)
from .csvfile import csv_response
from .formatting import fixed, money, pct
from .inputs import read_number

SWEEP = (0.0, 0.025, 0.05, 0.10, 0.25, 0.50)
MAX_PARTNERS = 8
FOREVER = 11                 # the last step of the punishment-length slider
LENGTHS = tuple(range(1, FOREVER))
# The chart of the threshold against the punishment's length: its box in SVG units.
CHART = {"width": 640, "height": 260, "left": 56, "right": 24, "top": 20, "bottom": 44}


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
            "multiple": read_number(args.get("punish_multiple"), "punishment, as a multiple of the optimal tariff,",
                                    0.25, 4, 1.0),
            "years": read_years(args.get("punish_years")),
            "partner_rows": read_partners(args)}


def read_years(text):
    years = read_number(text, "length of the punishment, in years (11 for ever),", 1, FOREVER, FOREVER)
    if not float(years).is_integer():
        raise ValueError("Enter the length of the punishment as a whole number of years.")
    return INFINITE if years == FOREVER else int(years)


def read_partners(args):
    """[(name, share of imports %, share of exports %, supply elasticity or None)] from the partners table; a row left
    blank is skipped, and with no row at all there is one partner taking all of your trade."""
    columns = [args.getlist(k) if hasattr(args, "getlist") else [] for k in
               ("partner_name", "partner_imports", "partner_exports", "partner_supply")]
    rows = []
    for i in range(max(map(len, columns))):
        name, imports, exports, supply = (c[i].strip() if i < len(c) else "" for c in columns)
        if not (name or imports or exports or supply):
            continue
        label = name or "Partner %d" % (len(rows) + 1)
        rows.append((label[:40],
                     read_number(imports, "share of your imports from %s, in percent," % label, 0, 100, 0.0),
                     read_number(exports, "share of your exports to %s, in percent," % label, 0, 100, 0.0),
                     read_number(supply, "supply elasticity of %s's goods" % label, 0.01, 1000)))
    if len(rows) > MAX_PARTNERS:
        raise ValueError("Give at most %d partners." % MAX_PARTNERS)
    return rows or [("Partner", 100.0, 100.0, None)]


def partners(chosen):
    """Partner objects in dollars: the shares are scaled to add up to 100% of imports and of exports."""
    rows = chosen["partner_rows"]
    total_in, total_out = sum(r[1] for r in rows), sum(r[2] for r in rows)
    if total_in <= 0 or total_out <= 0:
        raise TermsError("Give the partners a share of your imports and of your exports above zero.")
    exports = chosen["partner"].imports
    return [Partner(name, chosen["supply"] if supply is None else supply, chosen["imports"] * m / total_in,
                    exports * x / total_out) for name, m, x, supply in rows]


def shares_scaled(chosen):
    rows = chosen["partner_rows"]
    return any(abs(sum(r[k] for r in rows) - 100) > 1e-9 for k in (1, 2))


def war_grid(chosen, home_best, partner_best):
    """[[(home gain, partner gain)]]: rows are your tariff (none, optimal), columns the partner's."""
    war = trade_war(home_side(chosen), chosen["partner"])
    return [[war[(h, p)] for p in (0.0, partner_best)] for h in (0.0, home_best)]


def home_side(chosen):
    return Side(chosen["demand"], chosen["supply"], chosen["imports"])


def game(chosen, years=None):
    return yearly_game(chosen["demand"], partners(chosen), chosen["partner"].demand, chosen["partner"].supply,
                       chosen["multiple"], chosen["years"] if years is None else years)


def threshold_text(d):
    return "none below 1" if d == INFINITE else fixed(d, 3)


def rate_text(d):
    rate = highest_discount_rate(d)
    return "no rate" if rate is None else ("any rate" if rate == INFINITE else pct(rate * 100, 1))


def tariffs_text(values):
    """One rate, or the range of the rates when partners differ."""
    low, high = min(values), max(values)
    return pct(low * 100) if abs(high - low) < 1e-12 else "%s to %s" % (pct(low * 100), pct(high * 100))


def length_text(years):
    return "for ever" if years == INFINITE else ("1 year" if years == 1 else "%d years" % years)


def game_table(g):
    """Rows of the yearly game's table as text: you against all partners, then each partner against you."""
    rows = [["You, against every partner", tariffs_text([r.your_tariff for r in g.rows]),
             tariffs_text([r.it_punishes_at for r in g.rows]), money(g.cheat_gain), money(g.war_gain),
             threshold_text(g.your_patience), rate_text(g.your_patience)]]
    for r in g.rows:
        gain = r.its_gain - r.its_loss
        rows.append([r.partner.name, pct(r.its_tariff * 100), pct(r.you_punish_at * 100), money(r.its_gain),
                     money(gain), threshold_text(r.its_patience), rate_text(r.its_patience)])
    return rows


def verdict(g):
    """What the thresholds mean, in words."""
    who = [("you", g.your_patience, g.cheat_gain, [r.it_punishes_at for r in g.rows])] + [
        (r.partner.name, r.its_patience, r.its_gain, [r.you_punish_at]) for r in g.rows]
    words = []
    stuck = [w for w in who if w[1] == INFINITE]
    if stuck:
        name, _, _, rates = stuck[0]
        if max(rates) == 0:
            reason = "the other side has no tariff that hurts it, and so no threat to make"
        elif g.years == INFINITE:
            reason = "the punishment costs it less than its own tariff gains it"
        else:
            reason = "%s of punishment cost it less than its own tariff gains it" % length_text(g.years)
        words.append("Here free trade cannot be held by threat: for %s, %s." % (name, reason))
    elif max(w[1] for w in who) == 0:
        words.append("No one gains from a tariff, so free trade needs no threat.")
    else:
        words.append("All keep free trade when the yearly rate at which they discount the future is at most %s."
                     % rate_text(max(w[1] for w in who)))
    if len(g.rows) > 1:
        each = g.your_patience_each_alone
        words.append(("If each partner answered only a tariff on its own goods, you could cheat on one at a time: "
                      + ("no discount factor below 1 would then keep you from cheating on at least one" if each == INFINITE
                         else "free trade with all would then need a discount factor of %s" % threshold_text(each))
                      + ", against %s when they answer together." % threshold_text(g.your_patience)))
    if g.multiple > 1:
        at_best = sum(r.its_gain for r in g.rows)
        punishing = sum(r.its_gain_punishing for r in g.rows)
        words.append("A punishment above the optimal tariff costs the punisher too: the partners gain %s a year while "
                     "punishing you, against %s at their own optimal tariffs, so the threat must be believed." % (
                         money(punishing), money(at_best)))
    elif g.multiple < 1:
        words.append("A punishment below the optimal tariff is milder, so more patience is needed to keep free trade.")
    return " ".join(words)


def chart_points(chosen):
    """{"you": [(x, y)], "partner": [(x, y)]}: the smallest discount factor at each length of punishment, for you and
    for the partner who needs the most patience, in the chart's SVG units; none below 1 sits on the top line."""
    width, height = CHART["width"] - CHART["left"] - CHART["right"], CHART["height"] - CHART["top"] - CHART["bottom"]
    xs = {n: CHART["left"] + width * (n - 1) / (FOREVER - 1) for n in LENGTHS + (FOREVER,)}
    points = {"you": [], "partner": []}
    for n in LENGTHS + (FOREVER,):
        g = game(chosen, INFINITE if n == FOREVER else n)
        for key, d in (("you", g.your_patience), ("partner", max(r.its_patience for r in g.rows))):
            points[key].append((round(xs[n], 1), round(CHART["top"] + height * (1 - min(d, 1.0)), 1)))
    return points


def game_view(chosen):
    """Everything the yearly game shows, as text and chart points, for the page and for its live updates."""
    g = game(chosen)
    points = chart_points(chosen)
    at = (FOREVER if chosen["years"] == INFINITE else chosen["years"]) - 1
    return {"table": game_table(g), "verdict": verdict(g), "you": threshold_text(g.your_patience),
            "you_rate": rate_text(g.your_patience), "multiple": "%g x" % chosen["multiple"],
            "punishment": tariffs_text([r.it_punishes_at for r in g.rows]), "length": length_text(chosen["years"]),
            "scaled": shares_scaled(chosen),
            "points": {k: " ".join("%g,%g" % p for p in v) for k, v in points.items()},
            "marker": {k: v[at] for k, v in points.items()}}


def study(args):
    try:
        chosen = read(args)
        view = game_view(chosen)
    except (ValueError, TermsError) as exc:
        return {"problem": str(exc)}
    best = optimal_tariff(chosen["supply"])
    tariffs = sorted(set(SWEEP) | {chosen["tariff"], round(best, 6)})
    return dict(chosen, problem=None, best=best, yours=outcome(chosen["tariff"], chosen["demand"], chosen["supply"]),
                at_best=outcome(best, chosen["demand"], chosen["supply"]),
                rows=[outcome(t, chosen["demand"], chosen["supply"]) for t in tariffs],
                partner_best=optimal_tariff(chosen["partner"].supply),
                war=war_grid(chosen, best, optimal_tariff(chosen["partner"].supply)), game=view,
                chart_box=CHART, lengths=LENGTHS, forever=FOREVER, max_partners=MAX_PARTNERS)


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

    @pages.get("/api/terms-of-trade/game")
    def api_game():
        """The yearly game for the page's controls, which call it as they move."""
        try:
            return jsonify(game_view(read(request.args)))
        except (ValueError, TermsError) as exc:
            return jsonify(problem=str(exc)), 400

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

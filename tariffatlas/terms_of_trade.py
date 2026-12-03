"""When can a tariff make the importing country better off? The large-country case.

If foreign sellers cut their price when buyers turn away, part of a tariff is paid by
them: a terms-of-trade gain. Against it stands the deadweight loss of the trades that no
longer happen. With constant elasticities, and every figure per dollar of imports before:

    import demand     Q = P ** -eta             P: price buyers pay, duty included
    foreign supply    Q = p ** eps              p: price sellers get
    tariff            P = (1 + t) * p

    seller price      p = (1 + t) ** (-eta / (eta + eps))
    terms of trade    (1 - p) * Q               what sellers give up on the goods still bought
    deadweight        importers' surplus lost minus what they pay more on the goods still bought
    national gain     duty revenue - importers' surplus lost = terms of trade - deadweight

The national gain peaks at the optimal tariff t* = 1 / eps, whatever eta is. The share of
the tariff in the buyers' price, measured in logs as ln P / ln(1 + t), is eps / (eta + eps);
measured pass-through near 1 means a large eps and an optimal tariff near zero. The foreign country loses more than the
importer gains, so the world as a whole loses at any tariff.

When both countries set their optimal tariffs, both can end worse off than with none. If they
meet again every year, free trade can still hold: each keeps it as long as cheating once (its
optimal tariff while the other stays at zero, gain T) is worth less than the trade war that
follows for ever (gain W each year after). With a yearly discount factor d, keeping free trade
is worth 0 and cheating T + W d / (1 - d), so free trade holds when d >= T / (T - W).
"""
import math
from dataclasses import dataclass

INFINITE = math.inf


class TermsError(ValueError):
    """The elasticities or the tariff cannot be used; the message is for the user."""


def supply_from_pass_through(pass_through, demand):
    """Foreign supply elasticity that gives this pass-through: pass-through = eps / (eta + eps).
    impact.py applies pass-through to the price level rather than its log; for tariffs of a few
    tens of percent the two differ by little."""
    if not 0 < pass_through <= 1:
        raise TermsError("Pass-through must be more than 0% and at most 100%.")
    return INFINITE if pass_through == 1 else pass_through * demand / (1 - pass_through)


def optimal_tariff(supply):
    return 0.0 if supply == INFINITE else 1 / supply


@dataclass(frozen=True)
class Outcome:
    tariff: float
    seller_price: float
    buyer_price: float
    quantity: float
    revenue: float
    terms_of_trade: float
    deadweight: float
    foreign_loss: float

    @property
    def national_gain(self):
        return self.terms_of_trade - self.deadweight

    @property
    def world_gain(self):
        return self.national_gain - self.foreign_loss


def outcome(tariff, demand, supply):
    """Outcome per dollar of imports before. demand: eta > 0; supply: eps > 0 or INFINITE."""
    if not demand > 0 or not supply > 0:
        raise TermsError("Both elasticities must be more than zero.")
    if not 0 <= tariff <= 10:
        raise TermsError("The tariff must be between 0% and 1000%.")
    k = 1 + tariff
    seller = 1.0 if supply == INFINITE else k ** (-demand / (demand + supply))
    buyer = k * seller
    quantity = buyer ** -demand
    surplus_lost = math.log(buyer) if abs(demand - 1) < 1e-12 else (buyer ** (1 - demand) - 1) / (1 - demand)
    foreign = 0.0 if supply == INFINITE else (1 - seller ** (1 + supply)) / (1 + supply)
    return Outcome(tariff, seller, buyer, quantity, tariff * seller * quantity, (1 - seller) * quantity,
                   surplus_lost - (buyer - 1) * quantity, foreign)


@dataclass(frozen=True)
class Side:
    """One country as an importer: its import demand elasticity, the supply elasticity of the
    goods it buys, and what it buys before any tariff, in dollars."""
    demand: float
    supply: float
    imports: float


def trade_war(home, partner, home_tariff=None, partner_tariff=None):
    """{(home tariff, partner tariff): (home gain, partner gain)} in dollars, for each country at no
    tariff or at the given one (its optimal tariff when None). Each country's own imports and
    exports are separate markets, so a country's best tariff does not depend on the other's: setting
    it is a dominant choice, and when both do, both can end worse off than with none."""
    home_tariff = optimal_tariff(home.supply) if home_tariff is None else home_tariff
    partner_tariff = optimal_tariff(partner.supply) if partner_tariff is None else partner_tariff
    table = {}
    for h in (0.0, home_tariff):
        for p in (0.0, partner_tariff):
            at_home, abroad = outcome(h, home.demand, home.supply), outcome(p, partner.demand, partner.supply)
            table[(h, p)] = (home.imports * at_home.national_gain - partner.imports * abroad.foreign_loss,
                             partner.imports * abroad.national_gain - home.imports * at_home.foreign_loss)
    return table


def patience_for_free_trade(alone, both):
    """Smallest yearly discount factor at which a country keeps free trade rather than cheat once and
    face a trade war for ever. alone: its gain from its tariff while the other sets none; both: its
    gain when both set theirs. 0 when cheating gains nothing; INFINITE when the war is no punishment."""
    if alone <= 0:
        return 0.0
    if both >= 0:
        return INFINITE
    return alone / (alone - both)


def highest_discount_rate(patience):
    """The yearly rate r with 1 / (1 + r) = patience: free trade holds for rates up to it."""
    if patience == 0:
        return INFINITE
    return None if patience == INFINITE else 1 / patience - 1


def free_trade_patience(home, partner, home_tariff=None, partner_tariff=None):
    """(home, partner) patience for free trade under the threat of the trade war of trade_war()."""
    home_tariff = optimal_tariff(home.supply) if home_tariff is None else home_tariff
    partner_tariff = optimal_tariff(partner.supply) if partner_tariff is None else partner_tariff
    war = trade_war(home, partner, home_tariff, partner_tariff)
    both = war[(home_tariff, partner_tariff)]
    return (patience_for_free_trade(war[(home_tariff, 0.0)][0], both[0]),
            patience_for_free_trade(war[(0.0, partner_tariff)][1], both[1]))

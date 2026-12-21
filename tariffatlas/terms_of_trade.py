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

The threat need not be the optimal tariff. If the punisher answers cheating with a tariff s for ever
and the cheater keeps its own optimal tariff, cheating gains T once and T - F(s) a year after, where
F(s) is what the punisher's tariff costs the cheater's exporters; free trade holds when d >= T / F(s).
At s = 0 nothing holds it; a harsher s lowers the patience needed until trade stops (the
prohibitive tariff). Only the optimal tariff is the punisher's own best answer: above it every
extra point costs the punisher as well, so the threat is not subgame perfect and may not be believed.

Straight lines, for working on paper: demand Q = 1 - eta (P - 1) and supply Q = 1 + eps (p - 1),
through the same point before with the same elasticities there, and a duty of t per dollar of the
price before (P = p + t). Then p = 1 - eta t / (eta + eps), Q = 1 - k t with k = eta eps / (eta + eps),
trade stops at t = 1 / k and the optimal duty is (eta + eps) / (eps (2 eta + eps)).
"""
import math
from dataclasses import dataclass

INFINITE = math.inf
CONSTANT, LINEAR = "constant elasticity", "straight lines"
HIGHEST_TARIFF = 10.0         # 1000%, the most outcome() takes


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


def linear_outcome(tariff, demand, supply):
    """Outcome per dollar of imports before, with straight-line demand and supply through the point before
    (price 1, quantity 1) and the given elasticities there; the tariff is a duty per dollar of the price
    before. Above the prohibitive tariff nothing is traded, as at it."""
    if not demand > 0 or not supply >= 1 or supply == INFINITE:
        raise TermsError("With straight lines the import demand elasticity must be more than zero and the foreign "
                         "supply elasticity at least 1 and finite, or sellers would be paid below zero before trade "
                         "stops.")
    if not 0 <= tariff <= HIGHEST_TARIFF:
        raise TermsError("The tariff must be between 0% and 1000%.")
    tariff = min(tariff, linear_prohibitive_tariff(demand, supply))
    seller_fall, buyer_rise = demand * tariff / (demand + supply), supply * tariff / (demand + supply)
    quantity = 1 - supply * seller_fall
    return Outcome(tariff, 1 - seller_fall, 1 + buyer_rise, quantity, tariff * quantity, seller_fall * quantity,
                   buyer_rise * (1 - quantity) / 2, seller_fall * (1 + quantity) / 2)


def linear_prohibitive_tariff(demand, supply):
    return (demand + supply) / (demand * supply)


def linear_optimal_tariff(demand, supply):
    return (demand + supply) / (supply * (2 * demand + supply))


@dataclass(frozen=True)
class Side:
    """One country as an importer: its import demand elasticity, the supply elasticity of the
    goods it buys, and what it buys before any tariff, in dollars."""
    demand: float
    supply: float
    imports: float
    shape: str = CONSTANT

    def outcome(self, tariff):
        if self.shape == LINEAR:
            return linear_outcome(tariff, self.demand, self.supply)
        return outcome(tariff, self.demand, self.supply)

    @property
    def optimal(self):
        return linear_optimal_tariff(self.demand, self.supply) if self.shape == LINEAR else optimal_tariff(self.supply)

    @property
    def prohibitive(self):
        """The tariff at which imports stop; none with constant elasticities, which outcome() caps at 1000%."""
        return linear_prohibitive_tariff(self.demand, self.supply) if self.shape == LINEAR else INFINITE

    @property
    def highest(self):
        """The highest tariff the model gives a different answer for."""
        return min(self.prohibitive, HIGHEST_TARIFF)


def trade_war(home, partner, home_tariff=None, partner_tariff=None):
    """{(home tariff, partner tariff): (home gain, partner gain)} in dollars, for each country at no
    tariff or at the given one (its optimal tariff when None). Each country's own imports and
    exports are separate markets, so a country's best tariff does not depend on the other's: setting
    it is a dominant choice, and when both do, both can end worse off than with none."""
    home_tariff = home.optimal if home_tariff is None else home_tariff
    partner_tariff = partner.optimal if partner_tariff is None else partner_tariff
    table = {}
    for h in (0.0, home_tariff):
        for p in (0.0, partner_tariff):
            at_home, abroad = home.outcome(h), partner.outcome(p)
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
    home_tariff = home.optimal if home_tariff is None else home_tariff
    partner_tariff = partner.optimal if partner_tariff is None else partner_tariff
    war = trade_war(home, partner, home_tariff, partner_tariff)
    both = war[(home_tariff, partner_tariff)]
    return (patience_for_free_trade(war[(home_tariff, 0.0)][0], both[0]),
            patience_for_free_trade(war[(0.0, partner_tariff)][1], both[1]))


def punishment_tariff(punisher, share):
    """The tariff a punisher sets at `share` times its optimal tariff, no higher than the model goes."""
    if share < 0:
        raise TermsError("The punishment cannot be below zero.")
    return min(share * punisher.optimal, punisher.highest)


def is_credible(punisher, tariff):
    """Whether the punisher would carry the punishment out. Above its optimal tariff every extra point lowers its
    own gain, so the punishment is not its best answer and the threat is not subgame perfect. At or below it the
    punisher gains from each point (and would go up to its optimal tariff if it could choose)."""
    return tariff <= punisher.optimal + 1e-9


@dataclass(frozen=True)
class Punished:
    """One point of the yearly game when each side answers cheating with `share` times its optimal tariff.
    against_home: the partner's punishment tariff; home_patience: the smallest discount factor at which home
    keeps free trade under it (INFINITE: none below 1); the same for the partner; *_cost: what carrying the
    punishment out costs the punisher a year, in dollars, against setting its optimal tariff."""
    share: float
    against_home: float
    home_patience: float
    partner_credible: bool
    partner_cost: float
    against_partner: float
    partner_patience: float
    home_credible: bool
    home_cost: float


def punished(home, partner, share):
    against_home, against_partner = punishment_tariff(partner, share), punishment_tariff(home, share)
    home_d, _ = free_trade_patience(home, partner, partner_tariff=against_home)
    _, partner_d = free_trade_patience(home, partner, home_tariff=against_partner)

    def cost(punisher, tariff):
        return punisher.imports * (punisher.outcome(punisher.optimal).national_gain
                                   - punisher.outcome(tariff).national_gain)
    return Punished(share, against_home, home_d, is_credible(partner, against_home), cost(partner, against_home),
                    against_partner, partner_d, is_credible(home, against_partner), cost(home, against_partner))

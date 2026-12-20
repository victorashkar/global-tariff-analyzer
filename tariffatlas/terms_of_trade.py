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

Two changes make the game closer to real trade wars and stay inside the model. The punishment
tariff can be any multiple of the punisher's optimal tariff (politics often sets it higher), and
it can last a limited number of years L before free trade returns. Cheating is then worth
T + W (d + d^2 + ... + d^L), and the threshold solves d + ... + d^L = T / -W; with L for ever this
is T / (T - W) again. And a country can face several partners, each with its own supply
elasticity and share of imports. Since each market is separate, each country's best tariff on each
partner (1 / that partner's supply elasticity) does not depend on any other tariff, so cheating on
all at once and facing all of them together adds up the partners' T and W.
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


def discounted_years(d, years=INFINITE):
    """d + d^2 + ... + d^years: what a dollar in each of the next `years` years is worth today."""
    if years == INFINITE:
        return INFINITE if d >= 1 else d / (1 - d)
    return sum(d ** k for k in range(1, int(years) + 1))


def patience_for_free_trade(alone, both, years=INFINITE):
    """Smallest yearly discount factor at which a country keeps free trade rather than cheat once and
    face `years` years of punishment (for ever by default). alone: its gain from its tariff while the
    others set none; both: its gain in each punishment year. 0 when cheating gains nothing; INFINITE
    when no discount factor below 1 makes the punishment outweigh the gain."""
    if not (years == INFINITE or (years >= 1 and float(years).is_integer())):
        raise TermsError("The punishment must last a whole number of years, at least 1.")
    if alone <= 0:
        return 0.0
    if both >= 0:
        return INFINITE
    if years == INFINITE:
        return alone / (alone - both)
    target = alone / -both               # d + ... + d^years must reach this; at d = 1 the sum is `years`
    if target >= years:
        return INFINITE
    low, high = 0.0, 1.0                 # the sum rises with d, so halve the interval until it is exact
    for _ in range(200):
        middle = (low + high) / 2
        if discounted_years(middle, years) < target:
            low = middle
        else:
            high = middle
        if high - low < 1e-15:
            break
    return high


def highest_discount_rate(patience):
    """The yearly rate r with 1 / (1 + r) = patience: free trade holds for rates up to it."""
    if patience == 0:
        return INFINITE
    return None if patience == INFINITE else 1 / patience - 1


def punishment_tariff(supply, multiple=1.0):
    """The punisher's tariff: `multiple` times its optimal tariff on goods with this supply elasticity."""
    if not 0 <= multiple <= 10:
        raise TermsError("The punishment must be between 0 and 10 times the optimal tariff.")
    return multiple * optimal_tariff(supply)


def free_trade_patience(home, partner, home_tariff=None, partner_tariff=None, multiple=1.0, years=INFINITE):
    """(home, partner) patience for free trade. Each cheats with its own tariff (its optimal tariff when
    None) and is punished for `years` years by the other at `multiple` times the other's optimal tariff,
    while it keeps its own tariff, its best whatever the other does. With the defaults the punishment is
    the trade war of trade_war() for ever."""
    home_tariff = optimal_tariff(home.supply) if home_tariff is None else home_tariff
    partner_tariff = optimal_tariff(partner.supply) if partner_tariff is None else partner_tariff
    home_cheats = outcome(home_tariff, home.demand, home.supply)
    partner_cheats = outcome(partner_tariff, partner.demand, partner.supply)
    home_punished = outcome(punishment_tariff(partner.supply, multiple), partner.demand, partner.supply)
    partner_punished = outcome(punishment_tariff(home.supply, multiple), home.demand, home.supply)
    home_alone = home.imports * home_cheats.national_gain
    partner_alone = partner.imports * partner_cheats.national_gain
    return (patience_for_free_trade(home_alone, home_alone - partner.imports * home_punished.foreign_loss, years),
            patience_for_free_trade(partner_alone, partner_alone - home.imports * partner_punished.foreign_loss,
                                    years))


@dataclass(frozen=True)
class Partner:
    """One partner in the yearly game: the supply elasticity of its goods to you, what you buy from it
    and what it buys from you, in dollars before any tariff. Every partner buys your goods with the same
    demand and your sellers' supply elasticity (a Side with imports 0)."""
    name: str
    supply: float
    imports: float
    exports: float


@dataclass(frozen=True)
class PartnerRow:
    partner: Partner
    your_tariff: float           # your optimal tariff on its goods, 1 / its supply elasticity
    its_tariff: float            # its optimal tariff on your goods
    you_punish_at: float         # your punishment tariff on its goods if it cheats
    it_punishes_at: float        # its punishment tariff on your goods if you cheat
    your_gain: float             # what your tariff on its goods gains you a year
    your_loss: float             # what its punishment tariff costs you a year
    its_gain: float              # what its tariff on your goods gains it a year
    its_loss: float              # what your punishment tariff costs it a year
    its_gain_punishing: float    # what its punishment tariff gains it a year (less than its_gain when not optimal)
    years: float

    @property
    def your_patience_alone(self):
        """Your threshold if this partner alone answered, for a tariff on its goods only."""
        return patience_for_free_trade(self.your_gain, self.your_gain - self.your_loss, self.years)

    @property
    def its_patience(self):
        """This partner's threshold: it cheats on you alone and you punish it."""
        return patience_for_free_trade(self.its_gain, self.its_gain - self.its_loss, self.years)


@dataclass(frozen=True)
class YearlyGame:
    rows: tuple
    multiple: float
    years: float

    @property
    def cheat_gain(self):
        """T: what you gain the year you set your optimal tariff on every partner and they set none."""
        return sum(r.your_gain for r in self.rows)

    @property
    def war_gain(self):
        """W: what you gain in each punishment year, your tariffs kept and every partner punishing."""
        return sum(r.your_gain - r.your_loss for r in self.rows)

    @property
    def your_patience(self):
        """Your threshold when every partner answers a tariff on any of them."""
        return patience_for_free_trade(self.cheat_gain, self.war_gain, self.years)

    @property
    def your_patience_each_alone(self):
        """Your threshold when each partner answers only a tariff on its own goods: you could then cheat on
        one at a time, so free trade with all needs the largest of the partners' thresholds."""
        return max(r.your_patience_alone for r in self.rows)


def yearly_game(demand, partners, partner_demand, partner_supply, multiple=1.0, years=INFINITE):
    """The yearly game of you against several partners. demand: your import demand elasticity;
    partner_demand and partner_supply: the partners' import demand elasticity for your goods and your
    sellers' supply elasticity, the same for all."""
    if not partners:
        raise TermsError("Give at least one partner.")
    patience_for_free_trade(0.0, 0.0, years)                  # refuses a punishment that is not whole years
    rows = []
    for p in partners:
        if not p.imports >= 0 or not p.exports >= 0 or p.imports + p.exports == 0:
            raise TermsError("Each partner needs imports or exports above zero.")
        yours, its = optimal_tariff(p.supply), optimal_tariff(partner_supply)
        you_punish, it_punishes = punishment_tariff(p.supply, multiple), punishment_tariff(partner_supply, multiple)
        rows.append(PartnerRow(
            p, yours, its, you_punish, it_punishes,
            your_gain=p.imports * outcome(yours, demand, p.supply).national_gain,
            your_loss=p.exports * outcome(it_punishes, partner_demand, partner_supply).foreign_loss,
            its_gain=p.exports * outcome(its, partner_demand, partner_supply).national_gain,
            its_loss=p.imports * outcome(you_punish, demand, p.supply).foreign_loss,
            its_gain_punishing=p.exports * outcome(it_punishes, partner_demand, partner_supply).national_gain,
            years=years))
    return YearlyGame(tuple(rows), multiple, years)

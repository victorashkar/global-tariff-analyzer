"""Where lost trade goes: three partial-equilibrium methods on the same product group.

single    the target's sales fall with one elasticity; other origins are not modelled
ces       two-level CES (Armington): buyers first split spending between this product group
          and everything else (elasticity eta), then between origins (elasticity sigma)
smart     the WITS SMART formulas (Laird and Yeats 1986): linear trade creation plus a
          trade-diversion term that moves buyers along a fixed total

All three use full pass-through, so a seller's price before duty does not change and the
cost factor of the target's goods is k = (1 + t0 + d) / (1 + t0). Values are before duty.

Other origins can get an extra duty of their own (`rest_extra`), as under a duty on every
country. CES and SMART then move buyers by the ratio of the two cost factors, so equal
duties divert nothing and only shrink the group. The single elasticity still ignores them.
"""
from dataclasses import dataclass

METHODS = ("single", "ces", "smart")
SIGMA, ETA, SMART_SIGMA = 2.53, 1.53, 1.5


class DiversionError(ValueError):
    """A group cannot be modelled; the message says why."""


@dataclass(frozen=True)
class Market:
    """One product group in the importing country. Rates are fractions."""
    target: float               # imports from the country whose goods get the extra duty
    rest: float                 # imports from every other country
    target_rate: float
    rest_rate: float
    extra: float
    rest_extra: float = 0.0

    def __post_init__(self):
        if self.target <= 0:
            raise DiversionError("no imports from the country")
        if self.rest < 0:
            raise DiversionError("imports from the country exceed imports from the world")

    @property
    def cost_factor(self):
        return (1 + self.target_rate + self.extra) / (1 + self.target_rate)

    @property
    def rest_cost_factor(self):
        return (1 + self.rest_rate + self.rest_extra) / (1 + self.rest_rate)

    @property
    def target_share(self):
        """Share of what buyers spend, duty included."""
        spent = self.target * (1 + self.target_rate)
        return spent / (spent + self.rest * (1 + self.rest_rate))


@dataclass(frozen=True)
class Change:
    """Dollar changes before duty. `capped` marks a result outside the method's range."""
    target: float
    rest: float
    capped: bool = False

    @property
    def total(self):
        return self.target + self.rest


def single(market, sigma=SIGMA):
    return Change(market.target * (market.cost_factor ** -sigma - 1), 0.0)


def price_index(market, sigma):
    """Cost of the product group relative to before, with origins combined by CES."""
    k, kr, share = market.cost_factor, market.rest_cost_factor, market.target_share
    if abs(sigma - 1) < 1e-9:
        return k ** share * kr ** (1 - share)
    return (share * k ** (1 - sigma) + (1 - share) * kr ** (1 - sigma)) ** (1 / (1 - sigma))


def ces(market, sigma=SIGMA, eta=ETA):
    pull = price_index(market, sigma) ** (sigma - eta)
    return Change(market.target * (market.cost_factor ** -sigma * pull - 1),
                  market.rest * (market.rest_cost_factor ** -sigma * pull - 1))


def smart(market, sigma=SMART_SIGMA, eta=ETA):
    """Creation on each side from its own cost factor; diversion from the ratio of the two.
    A side whose straight line passes below zero sales is stopped at zero."""
    ratio = (market.cost_factor / market.rest_cost_factor) ** -sigma
    moved = market.target * market.rest * (ratio - 1) / (market.target * ratio + market.rest)
    target = -market.target * eta * (market.cost_factor - 1) + moved
    rest = -market.rest * eta * (market.rest_cost_factor - 1) - moved
    capped = target < -market.target or rest < -market.rest
    return Change(max(target, -market.target), max(rest, -market.rest), capped)


@dataclass(frozen=True)
class Origin:
    """One origin among many in the same product group. Rates are fractions."""
    imports: float
    rate: float
    extra: float = 0.0

    @property
    def cost_factor(self):
        return (1 + self.rate + self.extra) / (1 + self.rate)


def ces_many(origins, sigma=SIGMA, eta=ETA):
    """[change in sales before duty] of each origin when each has its own extra duty: the two-level
    CES of `ces` with any number of origins. Splitting an origin in two with the same duty
    changes nothing, so the two-origin case is `ces` itself."""
    spent = [o.imports * (1 + o.rate) for o in origins]
    total = sum(spent)
    if total <= 0:
        raise DiversionError("no imports in the group")
    shares = [s / total for s in spent]
    if abs(sigma - 1) < 1e-9:
        index = 1.0
        for share, o in zip(shares, origins):
            index *= o.cost_factor ** share
    else:
        index = sum(share * o.cost_factor ** (1 - sigma) for share, o in zip(shares, origins)) ** (1 / (1 - sigma))
    pull = index ** (sigma - eta)
    return [o.imports * (o.cost_factor ** -sigma * pull - 1) for o in origins]


def rest_of_world_rate(world, world_rate, target, target_rate):
    """The rate on other origins that makes the two parts average to the world rate."""
    rest = world - target
    if rest <= 0:
        return 0.0
    return max(0.0, (world_rate * world - target_rate * target) / rest)


def compare(markets, sigma=SIGMA, eta=ETA, smart_sigma=SMART_SIGMA):
    """{method: {"target", "rest", "total", "capped"}} summed over markets."""
    out = {m: {"target": 0.0, "rest": 0.0, "total": 0.0, "capped": 0} for m in METHODS}
    for market in markets:
        changes = {"single": single(market, sigma), "ces": ces(market, sigma, eta),
                   "smart": smart(market, smart_sigma, eta)}
        for method, change in changes.items():
            row = out[method]
            row["target"] += change.target
            row["rest"] += change.rest
            row["total"] += change.total
            row["capped"] += change.capped
    return out

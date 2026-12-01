"""Where lost trade goes: three partial-equilibrium methods on the same product group.

single    the target's sales fall with one elasticity; other origins are not modelled
ces       two-level CES (Armington): buyers first split spending between this product group
          and everything else (elasticity eta), then between origins (elasticity sigma)
smart     the WITS SMART formulas (Laird and Yeats 1986): linear trade creation plus a
          trade-diversion term that moves buyers along a fixed total

All three use full pass-through, so a seller's price before duty does not change and the
cost factor of the target's goods is k = (1 + t0 + d) / (1 + t0). Values are before duty.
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

    def __post_init__(self):
        if self.target <= 0:
            raise DiversionError("no imports from the country")
        if self.rest < 0:
            raise DiversionError("imports from the country exceed imports from the world")

    @property
    def cost_factor(self):
        return (1 + self.target_rate + self.extra) / (1 + self.target_rate)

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
    k, share = market.cost_factor, market.target_share
    if abs(sigma - 1) < 1e-9:
        return k ** share
    return (share * k ** (1 - sigma) + 1 - share) ** (1 / (1 - sigma))


def ces(market, sigma=SIGMA, eta=ETA):
    pull = price_index(market, sigma) ** (sigma - eta)
    return Change(market.target * (market.cost_factor ** -sigma * pull - 1), market.rest * (pull - 1))


def smart(market, sigma=SMART_SIGMA, eta=ETA):
    creation = -market.target * eta * (market.cost_factor - 1)
    ratio = market.cost_factor ** -sigma
    moved = market.target * market.rest * (ratio - 1) / (market.target * ratio + market.rest)
    change = creation + moved
    if change < -market.target:
        return Change(-market.target, -moved, capped=True)
    return Change(change, -moved)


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

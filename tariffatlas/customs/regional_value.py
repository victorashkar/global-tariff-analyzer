"""Regional value content (RVC): how much of a good's value was made inside a trade agreement's area.

A good made with imported parts qualifies for an agreement's rate only if enough of its
value is regional. Four formulas are in use; each agreement allows some of them:

    build-down          (AV - VNM) / AV      own labour, overhead and profit count as regional
    build-up            VOM / AV             only regional materials count
    transaction value   (TV - VNM) / TV      USMCA's version of build-down
    net cost            (NC - VNM) / NC      profit, selling costs and royalties are left out

AV is the adjusted value (the price without international freight, as in a US customs
value), TV the transaction value, NC the net cost, VNM the value of non-originating
materials and VOM the value of originating materials. A material of unknown origin is
non-originating in the build-down formulas and is not counted by the build-up.

The same good scores lowest under build-up, which only counts regional materials, so
its threshold is the lower of a pair. Net cost leaves profit out of the denominator, so
it is the method a low-margin or related-party producer is left with.
"""
from dataclasses import dataclass

METHODS = ("build-down", "build-up", "transaction value", "net cost")


class ContentError(ValueError):
    """The costs cannot be scored; the message is for the user."""


@dataclass(frozen=True)
class Agreement:
    name: str
    thresholds: dict          # method -> percent; product-specific rules may set others
    source: str


AGREEMENTS = {
    "USMCA": Agreement("United States-Mexico-Canada Agreement", {"transaction value": 60.0, "net cost": 50.0},
                       "https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/04_Rules_of_Origin.pdf"),
    "KORUS": Agreement("United States-Korea Free Trade Agreement", {"build-down": 45.0, "build-up": 35.0},
                       "https://ustr.gov/sites/default/files/uploads/agreements/fta/korus/asset_upload_file587_12705.pdf"),
    "CAFTA-DR": Agreement("Dominican Republic-Central America Free Trade Agreement",
                          {"build-down": 35.0, "build-up": 30.0},
                          "https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file38_3918.pdf"),
}


@dataclass(frozen=True)
class Costs:
    """US dollars for one unit of the good, or for any batch, as long as every figure is for the same batch."""
    value: float                      # adjusted value, or transaction value under USMCA
    non_originating: float            # VNM, materials of unknown origin included
    originating: float = 0.0          # VOM
    total_cost: float = None          # for net cost
    excluded_costs: float = 0.0       # sales promotion, royalties, shipping and packing, non-allowable interest

    def __post_init__(self):
        amounts = [self.value, self.non_originating, self.originating, self.excluded_costs]
        if self.total_cost is not None:
            amounts.append(self.total_cost)
        if any(a < 0 for a in amounts):
            raise ContentError("Costs cannot be negative.")
        if not self.value > 0:
            raise ContentError("The value of the good must be more than zero.")
        if self.non_originating + self.originating > self.value:
            raise ContentError("The materials cost more than the good is worth; check the figures.")
        if self.total_cost is not None and self.excluded_costs >= self.total_cost:
            raise ContentError("The excluded costs must be smaller than the total cost.")

    @property
    def net_cost(self):
        return None if self.total_cost is None else self.total_cost - self.excluded_costs


@dataclass(frozen=True)
class Score:
    method: str
    base: float                # the denominator
    content: float             # percent
    formula: str
    counted: str               # the material the formula counts: "non-originating" or "originating"
    amount: float              # its value

    def margin(self, threshold):
        """Dollars of room before the score reaches the threshold: non-originating material that could
        still be added, or originating material above the minimum. Negative: the shortfall."""
        if self.counted == "originating":
            return self.amount - self.base * threshold / 100
        return self.base * (1 - threshold / 100) - self.amount


def score(costs, method):
    """Score of one method, or ContentError when its figures were not given."""
    vnm, vom = costs.non_originating, costs.originating
    if method in ("build-down", "transaction value"):
        av = costs.value
        name = "AV" if method == "build-down" else "TV"
        return Score(method, av, 100 * (av - vnm) / av,
                     "(%s - VNM) / %s = (%s - %s) / %s" % (name, name, _n(av), _n(vnm), _n(av)),
                     "non-originating", vnm)
    if method == "build-up":
        return Score(method, costs.value, 100 * vom / costs.value, "VOM / AV = %s / %s" % (_n(vom), _n(costs.value)),
                     "originating", vom)
    if method == "net cost":
        nc = costs.net_cost
        if nc is None:
            raise ContentError("The net cost method needs the producer's total cost.")
        if vnm > nc:
            raise ContentError("The non-originating materials cost more than the net cost; check the figures.")
        return Score(method, nc, 100 * (nc - vnm) / nc, "(NC - VNM) / NC = (%s - %s) / %s" % (_n(nc), _n(vnm), _n(nc)),
                     "non-originating", vnm)
    raise ContentError("Unknown method %r; use one of %s." % (method, ", ".join(METHODS)))


@dataclass(frozen=True)
class Test:
    score: Score
    threshold: float

    @property
    def passes(self):
        return self.score.content >= self.threshold - 1e-9


def qualify(costs, thresholds):
    """(tests, skipped): one Test per method the agreement allows, and (method, reason) for any
    method whose figures are missing. The good meets the value rule if any test passes."""
    tests, skipped = [], []
    for method, threshold in thresholds.items():
        try:
            tests.append(Test(score(costs, method), threshold))
        except ContentError as exc:
            skipped.append((method, str(exc)))
    return tests, skipped


def _n(amount):
    text = "{:,.2f}".format(amount)
    return text[:-3] if text.endswith(".00") else text

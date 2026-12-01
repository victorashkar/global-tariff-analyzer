"""First-round effect of an extra tariff, product group by product group.

Method: partial equilibrium with one demand elasticity. For each group

    price paid    P1/P0 = 1 + r * d / (1 + t0)
    quantity      Q1/Q0 = (P1/P0) ** -s
    sale value    M1    = M * Q1/Q0 * seller price ratio
    extra duty          = (t0 + d) * M1 - t0 * M
    buyer cost          = (P1/P0 - 1) * (1 + t0) * M * Q1/Q0
    lost-trade triangle = 1/2 * (P1/P0 - 1) * (1 + t0) * M * (1 - Q1/Q0)

with M imports before, t0 the old rate, d the extra rate that really applies
(headline points times coverage), r the share of the duty that reaches the price
paid, s the elasticity. Nothing here is a forecast of share prices or of policy.
"""
from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class Range:
    """Low, central and high value of one assumption, with the reason for it."""
    low: float
    mid: float
    high: float
    why: str
    url: str = ""

    def __post_init__(self):
        if not self.low <= self.mid <= self.high:
            raise ValueError("a range must be ordered low, mid, high")


FAJGELBAUM = "https://www.nber.org/papers/w25638"
CAVALLO = "https://www.nber.org/papers/w26396"

US_IMPORTS = {
    "elasticity": Range(
        1.53, 2.53, 3.53,
        "Central 2.53 and low 1.53 are the origin-level and product-level elasticities in Fajgelbaum et al. "
        "(NBER 25638). The high end is this project's assumption, the same distance above.", FAJGELBAUM),
    "pass_through": Range(
        0.80, 0.95, 1.00,
        "Cavallo et al. (NBER 26396) find US pass-through near 95% after one year; Fajgelbaum et al. find it "
        "complete. The low end is this project's assumption.", CAVALLO),
    "coverage": Range(
        0.50, 0.75, 1.00,
        "Share of each group that is not exempt. The exemption lists are not modelled, so this is an "
        "assumption with no source."),
}
US_EXPORTS = {
    "elasticity": Range(
        0.54, 1.04, 2.04,
        "Central 1.04 is foreign demand for US goods in Fajgelbaum et al. (NBER 25638). Both ends are this "
        "project's assumptions.", FAJGELBAUM),
    "pass_through": Range(
        0.50, 0.75, 1.00,
        "Cavallo et al. (NBER 26396) put foreign pass-through perhaps as low as 50%; Fajgelbaum et al. find "
        "it complete. The centre is the midpoint.", CAVALLO),
    "coverage": Range(
        0.50, 0.75, 1.00,
        "Share of US exports a partner would cover. Assumption with no source."),
}
OUTPUTS = ("new_imports", "lost_sales", "extra_duty", "buyer_cost", "triangle")


def effective_extra(points, kind, ordinary_percent):
    """Extra percentage points a heading adds to a group whose ordinary rate is known.

    A "total" heading absorbs the ordinary duty: 12.5% in all on a 4% good adds 8.5.
    """
    if kind == "additive":
        return points
    if kind == "total":
        return max(0.0, points - (ordinary_percent or 0.0))
    raise ValueError("no general rule for a %r heading" % kind)


def group_effect(imports, old_rate, extra_rate, elasticity, pass_through, coverage):
    """Effects for one group. Rates are fractions; works on numbers or numpy arrays."""
    d = extra_rate * coverage
    price = 1 + pass_through * d / (1 + old_rate)
    quantity = price ** -elasticity
    seller_price = price * (1 + old_rate) / (1 + old_rate + d)
    new_imports = imports * quantity * seller_price
    rise = (price - 1) * (1 + old_rate) * imports
    return {"new_imports": new_imports,
            "lost_sales": imports - new_imports,
            "extra_duty": (old_rate + d) * new_imports - old_rate * imports,
            "buyer_cost": rise * quantity,
            "triangle": 0.5 * rise * (1 - quantity)}


def total_effect(groups, elasticity, pass_through, coverage):
    """Sum over groups: [{"imports", "old_rate", "extra_rate"}]."""
    total = {name: 0.0 for name in OUTPUTS}
    for g in groups:
        effect = group_effect(g["imports"], g["old_rate"], g["extra_rate"],
                              elasticity, pass_through, coverage)
        for name in OUTPUTS:
            total[name] = total[name] + effect[name]
    return total


def central(groups, ranges):
    return total_effect(groups, **{k: r.mid for k, r in ranges.items()})


def simulate(groups, ranges, draws=4000, seed=20261201):
    """5th, 50th and 95th percentile of each output when all assumptions vary together.

    Draws are triangular between low and high with the peak at the central value.
    The band shows what the stated assumptions allow, not the chance of being right.
    """
    rng = np.random.default_rng(seed)
    sample = {name: (np.full(draws, r.mid) if r.low == r.high
                     else rng.triangular(r.low, r.mid, r.high, draws))
              for name, r in ranges.items()}
    total = total_effect(groups, **sample)
    out = {}
    for name in OUTPUTS:
        values = np.broadcast_to(total[name], (draws,))
        low, mid, high = np.percentile(values, [5, 50, 95])
        out[name] = {"p5": float(low), "p50": float(mid), "p95": float(high)}
    return out


def sensitivity(groups, ranges, output="lost_sales"):
    """One assumption at a time from low to high, largest swing first."""
    base = {k: r.mid for k, r in ranges.items()}
    rows = []
    for name, r in ranges.items():
        low = total_effect(groups, **dict(base, **{name: r.low}))[output]
        high = total_effect(groups, **dict(base, **{name: r.high}))[output]
        rows.append({"assumption": name, "low_value": r.low, "high_value": r.high,
                     "low": float(low), "high": float(high), "swing": float(abs(high - low))})
    return sorted(rows, key=lambda row: -row["swing"])


def describe(ranges):
    return [dict(asdict(r), name=name) for name, r in ranges.items()]

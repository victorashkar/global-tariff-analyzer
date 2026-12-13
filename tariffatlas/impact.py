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

Coverage, the share of a group the duty reaches, comes from the exemption lists of US
notes 50 and 52 where the group's trade is stored by HTS code (`cover_high` and
`cover_low` on the group, see analysis.code_coverage):

    coverage = cover_high - condition_met * (cover_high - cover_low)

cover_high counts only the lists the code alone decides; cover_low also takes out the
lists with a condition (civil aircraft, pharmaceutical use, USMCA). Groups without
code-level trade fall back on the flat `coverage` assumption. For Canada and Mexico, whose
conditional list is the goods entered free under USMCA, the share that meets the condition is
known: a group carries `claimed_share`, the share of its imports entered free under USMCA (the
dbt mart usmca_claimed_share, from Census), which replaces the condition_met assumption.

Passenger vehicles and wood products pay their own section 232 heading, and the country-wide headings leave them
out (9903.05.90). A group holding chapters 44, 87 or 94 carries `off_vehicles_wood`, the share of its trade off those
lists (the dbt mart vehicles_wood_off_lists: each 6-digit code split by Census's 10-digit lines), and its coverage is
multiplied by it, so a car is charged its section 232 duty or nothing, never the country-wide duty as well:

    coverage = (cover_high - condition_met * (cover_high - cover_low)) * off_vehicles_wood

A product-list duty (section 232 metals or vehicles, the section 301 lists on China) reaches only the
codes its list names. A group with such a part carries `list_share`, the share of its trade on the list
(the dbt mart scenario_list_coverage), `list_rate`, the list's extra rate, and `list_stacks`, whether the
country-wide duty is charged on the listed goods as well. The group is then two slices, each run through
the formulas above on its own:

    listed slice    imports * list_share        d = list_rate (+ the country-wide d when it stacks)
    the rest        imports * (1 - list_share)  d = the country-wide d

and their effects are added. This is not the same as charging list_share * list_rate on the whole group.
The listed goods' price rises by the whole list rate and the rest's not at all; and quantity, the price
raised to the power -s, is curved (each further point of price loses fewer sales than the one before), so a
large rise on a fifth of the trade loses fewer sales, and collects less duty, than a fifth of that rise on all
of it (see `averaged_extra`).

Two product lists at once (a steel good that is also an auto part) make three listed slices, from the dbt mart
list_pair_overlap: the goods on the first list only, on the second only, and on both. A group then carries
`list_slices`, one (share, rate, stacks) per slice, and is run as those slices plus the rest:

    on the first list only    d = first list's rate  (+ the country-wide d when it stacks)
    on the second list only   d = second list's rate (+ the country-wide d when it stacks)
    on both                   d = both rates added, or the one whose heading's text or note excepts the other
                                  (+ the country-wide d only when it stacks on both lists)
    the rest                  imports * (1 - the three shares)    d = the country-wide d

Counting each list's share on its own instead would charge the overlap once per list at that list's rate alone
(the stacked rate never applies) and count its trade twice.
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
        "Share of a group that is not exempt, used only for groups with no trade stored by HTS code. There "
        "the exemption lists cannot be matched to trade, so this is an assumption with no source."),
    "condition_met": Range(
        0.0, 0.5, 1.0,
        "Share of the trade on a conditional exemption list (civil aircraft, pharmaceutical use, named "
        "articles, goods of Canada or Mexico entered free under USMCA) that meets the condition and is "
        "claimed. The notes say what qualifies, not how much does: the whole range is possible and the "
        "centre is its midpoint, an assumption with no source."),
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
OUTPUTS = ("new_imports", "lost_sales", "extra_duty", "buyer_cost", "triangle", "list_duty")


def effective_extra(points, kind, ordinary_percent):
    """Extra percentage points a heading adds to a group whose ordinary rate is known.

    A "total" heading absorbs the ordinary duty: 12.5% in all on a 4% good adds 8.5.
    """
    if kind == "additive":
        return points
    if kind == "total":
        return max(0.0, points - (ordinary_percent or 0.0))
    raise ValueError("no general rule for a %r heading" % kind)


def slice_effect(imports, old_rate, d, elasticity, pass_through):
    """Effects of an extra rate d that reaches all of this trade. Rates are fractions; works on numbers or numpy
    arrays."""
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


def listed_slices(group):
    """[(share, rate, stacks)] of a group's product-list part: its list_slices when it has two lists, else the
    one slice of list_share, list_rate and list_stacks; [] without a list part."""
    if group.get("list_slices"):
        return [tuple(s) for s in group["list_slices"]]
    share = group.get("list_share", 0.0)
    return [(share, group.get("list_rate", 0.0), group.get("list_stacks", True))] if share else []


def group_effect(imports, old_rate, extra_rate, elasticity, pass_through, coverage,
                 list_share=0.0, list_rate=0.0, list_stacks=True, slices=None):
    """Effects for one group: the country-wide extra rate times its coverage on the whole group, and, when the
    group has a product-list part, each list rate on its listed slice only (see the module text). slices:
    [(share, rate, stacks)] of two lists' slices; by default the one slice of list_share. list_duty is the duty
    the list part collects."""
    d = extra_rate * coverage
    if slices is None:
        slices = [(list_share, list_rate, list_stacks)] if list_share else []
    if not slices:
        return dict(slice_effect(imports, old_rate, d, elasticity, pass_through), list_duty=0.0)
    out = slice_effect(imports * (1 - sum(share for share, _, _ in slices)), old_rate, d, elasticity, pass_through)
    list_duty = 0.0
    for share, rate, stacks in slices:
        on_list = slice_effect(imports * share, old_rate, (d if stacks else 0.0) + rate, elasticity, pass_through)
        out = {name: out[name] + on_list[name] for name in out}
        list_duty = list_duty + rate * on_list["new_imports"]
    out["list_duty"] = list_duty
    return out


def averaged_extra(group, coverage):
    """The extra rate the group would get if its list duty were spread over all its trade: the country-wide rate
    times coverage, plus share * rate of each listed slice (less the country-wide rate on a slice it does not
    stack on). The page sets the effects of this rate beside the sliced effects."""
    d = group["extra_rate"] * coverage
    return d + sum(share * rate - (0.0 if stacks else share * d) for share, rate, stacks in listed_slices(group))


def group_coverage(group, coverage, condition_met):
    """Coverage of one group: from its code-level shares when it has them, else the flat assumption. The share
    meeting the condition is the group's own claimed_share when it has one, else condition_met. Times the group's
    off_vehicles_wood when it has one: the share of its trade off the passenger-vehicle and wood lists, whose goods
    pay their own section 232 heading and no country-wide duty (the dbt mart vehicles_wood_off_lists)."""
    off = group.get("off_vehicles_wood", 1.0)
    if "cover_high" not in group:
        return coverage * off
    met = group.get("claimed_share", condition_met)
    return (group["cover_high"] - met * (group["cover_high"] - group["cover_low"])) * off


def total_effect(groups, elasticity, pass_through, coverage, condition_met=0.5):
    """Sum over groups: [{"imports", "old_rate", "extra_rate"}, optionally "cover_high" and "cover_low"]."""
    total = {name: 0.0 for name in OUTPUTS}
    for g in groups:
        effect = group_effect(g["imports"], g["old_rate"], g["extra_rate"],
                              elasticity, pass_through, group_coverage(g, coverage, condition_met),
                              slices=listed_slices(g))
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

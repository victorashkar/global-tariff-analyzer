"""What one tariff average hides: spread, the welfare-weighted average, escalation.

A trade-weighted average gives little weight to the tariffs that stop the most trade, so
two further summaries are used in practice:

  spread   standard deviation of the group rates, weighted by imports
  TRI      trade restrictiveness index, the one uniform rate with the same welfare cost.
           With one elasticity for every group (Feenstra 1995) it is
               sqrt( sum of share x rate squared )
           so TRI squared = average squared + spread squared, and TRI >= average.

Escalation compares the rates on raw materials, intermediate and consumer goods. The
effective rate of protection (Corden 1966) turns it into protection of the maker's own
value added: (output rate - input share x input rate) / (1 - input share).
"""
import math

PEAK = 15.0               # percent; the "international peak" line used by the WTO and the OECD
STAGES = ("Raw materials", "Intermediate goods", "Consumer goods")
RATE_FIELDS = {"applied": "ahs_weighted", "mfn": "mfn_weighted"}


def weighted_rates(table, measure="applied"):
    """[(group, imports, rate in percent)] for groups that have both."""
    field = RATE_FIELDS[measure]
    return [(r["group"], r["import_kusd"], r[field]) for r in table.products()
            if r["import_kusd"] and r[field] is not None]


def summary(rates):
    """Average, spread, TRI (percent) and groups at or above the peak line."""
    total = sum(imports for _, imports, _ in rates)
    if not total:
        return None
    average = sum(imports * rate for _, imports, rate in rates) / total
    squared = sum(imports * rate ** 2 for _, imports, rate in rates) / total
    peaks = [group for group, _, rate in rates if rate >= PEAK]
    return {"average": average, "tri": math.sqrt(squared),
            "spread": math.sqrt(max(0.0, squared - average ** 2)), "peaks": peaks,
            "peak_share": sum(imports for group, imports, _ in rates if group in peaks) / total,
            "highest": max(rates, key=lambda r: r[2])}


def escalation(table, measure="applied"):
    """[(stage, rate)] from raw to finished; None where WITS has no rate."""
    field = RATE_FIELDS[measure]
    return [(stage, table.rows[stage][field] if stage in table.rows else None) for stage in STAGES]


def effective_protection(output_rate, input_rate, input_share):
    """Protection of value added, in the unit of the rates. input_share is at free-trade prices."""
    if not 0 <= input_share < 1:
        raise ValueError("The input share must be at least 0 and below 1.")
    return (output_rate - input_share * input_rate) / (1 - input_share)


def rank(store, iso3, partner, measure="applied"):
    """(place, number of countries) by TRI on that partner's goods, 1 being the most restrictive."""
    scores = {}
    for (reporter, other), table in store.tables.items():
        found = summary(weighted_rates(table, measure)) if other == partner else None
        if found:
            scores[reporter] = found["tri"]
    if iso3 not in scores:
        return None
    return 1 + sum(score > scores[iso3] for score in scores.values()), len(scores)

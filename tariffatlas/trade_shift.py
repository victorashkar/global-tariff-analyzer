"""Builds the markets for `diversion` from the stored tables of one country."""
from . import analysis, diversion
from .store import US, WORLD


def markets_for(store, iso3, kind, points, coverage, excepted=None, rest_points=0.0):
    """([(group, Market)], [(group, reason)]) for US imports from one country. `rest_points` is an
    extra duty on every other origin, added to their rate with the same coverage."""
    inbound, world = store.table(US, iso3), store.table(US, WORLD)
    groups, skipped = analysis.build_groups(inbound, kind, points, excepted)
    markets = []
    for g in groups:
        row = world.rows[g["group"]]
        total, (rate, _) = row["import_kusd"] * 1000, analysis.usable_rate(row)
        try:
            markets.append((g["group"], diversion.Market(
                g["imports"], total - g["imports"], g["old_rate"],
                diversion.rest_of_world_rate(total, rate / 100, g["imports"], g["old_rate"]),
                g["extra_rate"] * coverage, rest_points / 100 * coverage)))
        except diversion.DiversionError as exc:
            skipped.append((g["group"], str(exc)))
    return markets, skipped


def run(store, iso3, points=None, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA, rest_points=0.0):
    """Everything the page shows, or {"problem": reason} when there is no table."""
    inbound = store.table(US, iso3)
    if inbound is None or not inbound.has_rates:
        return {"problem": "Not calculated: %s." % store.gap(US, iso3)}
    heading, kind, points, basis = analysis.starting_duty(store, iso3, points)
    markets, skipped = markets_for(store, iso3, kind, points, coverage, analysis.excepted_groups(heading), rest_points)
    groups = sorted(({"group": name, "imports": m.target, "share": m.target / (m.target + m.rest), "extra": m.extra,
                      **{method: values for method, values in diversion.compare([m], sigma, eta).items()}}
                     for name, m in markets), key=lambda g: g["ces"]["target"])
    return {"problem": None, "kind": kind, "points": points, "rest_points": rest_points, "basis": basis,
            "coverage": coverage, "sigma": sigma,
            "eta": eta, "before": sum(m.target for _, m in markets), "groups": groups, "skipped": skipped,
            "totals": diversion.compare([m for _, m in markets], sigma, eta),
            "citation": store.citation(inbound), "world_citation": store.citation(store.table(US, WORLD))}

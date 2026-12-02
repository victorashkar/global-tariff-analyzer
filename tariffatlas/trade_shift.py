"""Builds the markets for `diversion` from the stored tables of one country."""
from . import analysis, diversion
from .customs.stacking import named_exceptions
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


def every_origin(store, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA):
    """Every origin under its own live country-wide US duty at once, by many-origin CES.

    Imports whose origin has no usable rate for a group are pooled as "the rest", at the rate
    that keeps the world average, with no extra duty. Returns rows per origin, largest loss first,
    and the change in all imports.
    """
    world = store.table(US, WORLD)
    groups, duty, without = {}, {}, []
    for iso3 in store.countries:
        if iso3 == US:
            continue
        if store.gap(US, iso3):
            without.append(iso3)
            continue
        heading, kind, points, _ = analysis.starting_duty(store, iso3, None)
        found, _ = analysis.build_groups(store.table(US, iso3), kind, points, analysis.excepted_groups(heading))
        groups[iso3] = {g["group"]: g for g in found}
        duty[iso3] = heading
    rows = {iso3: {"iso3": iso3, "before": 0.0, "change": 0.0, "heading": duty[iso3]} for iso3 in groups}
    rest = {"before": 0.0, "change": 0.0}
    for row in world.products():
        rate, _ = analysis.usable_rate(row)
        listed = [(iso3, g[row["group"]]) for iso3, g in groups.items() if row["group"] in g]
        if rate is None or not listed:
            continue
        total, inside = row["import_kusd"] * 1000, sum(g["imports"] for _, g in listed)
        average = sum(g["imports"] * g["old_rate"] for _, g in listed) / inside
        origins = [diversion.Origin(g["imports"], g["old_rate"], g["extra_rate"] * coverage) for _, g in listed]
        pooled = max(0.0, total - inside)
        if pooled:
            origins.append(diversion.Origin(pooled, diversion.rest_of_world_rate(total, rate / 100, inside, average)))
        changes = diversion.ces_many(origins, sigma, eta)
        for (iso3, g), change in zip(listed, changes):
            rows[iso3]["before"] += g["imports"]
            rows[iso3]["change"] += change
        if pooled:
            rest["before"] += pooled
            rest["change"] += changes[-1]
    ordered = sorted(rows.values(), key=lambda r: r["change"])
    before = sum(r["before"] for r in ordered) + rest["before"]
    change = sum(r["change"] for r in ordered) + rest["change"]
    return {"rows": ordered, "rest": rest, "before": before, "change": change, "coverage": coverage,
            "sigma": sigma, "eta": eta, "citation": store.citation(world), "without": without,
            "own_exceptions": [iso3 for iso3 in groups if named_exceptions(store, iso3)]}

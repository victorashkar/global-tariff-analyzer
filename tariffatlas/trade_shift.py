"""Builds the markets for `diversion` from the stored tables of one country."""
from . import analysis, diversion
from .customs.stacking import named_exceptions
from .store import US, WORLD


def markets_for(store, iso3, kind, points, coverage, excepted=None, rest_points=0.0):
    """([(group, Market)], [(group, reason)]) for US imports from one country. Each group's duty reaches its
    covered share from trade by code where data/comtrade/covered_shares.csv has the partner, else `coverage`.
    `rest_points` is an extra duty on every other origin, added to their rate with the flat coverage."""
    world = store.table(US, WORLD)
    groups, skipped, _ = analysis.inbound_groups(store, iso3, kind, points, excepted)
    markets = []
    for g in groups:
        row = world.rows[g["group"]]
        total, (rate, _) = row["import_kusd"] * 1000, analysis.usable_rate(row)
        reach, _ = analysis.covered(g, coverage)
        try:
            markets.append((g["group"], diversion.Market(
                g["imports"], total - g["imports"], g["old_rate"],
                diversion.rest_of_world_rate(total, rate / 100, g["imports"], g["old_rate"]),
                g["extra_rate"] * reach, rest_points / 100 * coverage)))
        except diversion.DiversionError as exc:
            skipped.append((g["group"], str(exc)))
    return markets, skipped


def run(store, iso3, points=None, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA, rest_points=0.0):
    """Everything the page shows, or {"problem": reason} when there is no table."""
    heading, kind, points, basis = analysis.starting_duty(store, iso3, points)
    found, _, source = analysis.inbound_groups(store, iso3, kind, points)
    if source is None:
        return {"problem": "Not calculated: %s." % store.gap(US, iso3)}
    reach = {g["group"]: analysis.covered(g, coverage) for g in found}
    markets, skipped = markets_for(store, iso3, kind, points, coverage, analysis.excepted_groups(heading), rest_points)
    groups = sorted(({"group": name, "imports": m.target, "share": m.target / (m.target + m.rest), "extra": m.extra,
                      "covered": reach[name][0], "covered_from": reach[name][1],
                      **{method: values for method, values in diversion.compare([m], sigma, eta).items()}}
                     for name, m in markets), key=lambda g: g["ces"]["target"])
    from_code = [g for g in found if "cover_high" in g]
    for g in groups:
        g["claimed_share"] = next((f.get("claimed_share") for f in found if f["group"] == g["group"]), None)
    inbound = store.table(US, iso3)
    return {"problem": None, "kind": kind, "points": points, "rest_points": rest_points, "basis": basis,
            "usmca": usmca_claims(store, iso3, found),
            "coverage": coverage, "sigma": sigma, "source": source,
            "code_year": from_code[0]["code_year"] if from_code else None,
            "coverage_heading": analysis.default_heading(store, iso3),
            "eta": eta, "before": sum(m.target for _, m in markets), "groups": groups, "skipped": skipped,
            "totals": diversion.compare([m for _, m in markets], sigma, eta),
            "citation": store.citation(inbound) if source == "WITS" else store.covered_citation(iso3, from_code[0]["code_year"]),
            "world_citation": store.citation(store.table(US, WORLD))}


def usmca_claims(store, iso3, groups):
    """What the page cites for the share meeting the USMCA condition, or None when no group carries a claimed
    share: the months of Census imports it is of, how many groups have one, the groups left on the assumed
    condition_met (no trade off note 52's lists in the Census months), and the citation."""
    coded = [g for g in groups if "cover_high" in g]
    measured = [g for g in coded if "claimed_share" in g]
    if not measured:
        return None
    return {"months": measured[0]["claimed_months"], "groups": len(measured),
            "assumed": [g["group"] for g in coded if "claimed_share" not in g],
            "scope": analysis.CLAIMS_OFF_LISTS, "citation": store.usmca_citation()}


def every_origin(store, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA):
    """Every origin under its own live country-wide US duty at once, by many-origin CES.

    Imports whose origin has no usable rate for a group are pooled as "the rest", at the rate
    that keeps the world average, with no extra duty. An origin with no WITS rates but covered shares by code
    (Taiwan) joins with its imports by code (analysis.groups_from_code_trade). Each origin's duty reaches the
    covered share of each group where the Spark job wrote one, else `coverage`; for Canada and Mexico the trade on
    the USMCA condition meets it in each group's share claimed off note 52's lists (analysis.inbound_groups), not
    the assumed half. Returns rows per origin, largest loss first, and the change in all imports.
    """
    world = store.table(US, WORLD)
    groups, duty, source, without = {}, {}, {}, []
    for iso3 in store.countries:
        if iso3 == US:
            continue
        heading, kind, points, _ = analysis.starting_duty(store, iso3, None)
        found, _, source[iso3] = analysis.inbound_groups(store, iso3, kind, points, analysis.excepted_groups(heading))
        if source[iso3] is None:
            without.append(iso3)
            continue
        groups[iso3] = {g["group"]: g for g in found}
        duty[iso3] = heading
    rows = {iso3: {"iso3": iso3, "before": 0.0, "change": 0.0, "heading": duty[iso3], "source": source[iso3],
                   "covered_from": "trade by code" if any("cover_high" in g for g in groups[iso3].values())
                   else "assumed"} for iso3 in groups}
    rest = {"before": 0.0, "change": 0.0}
    for row in world.products():
        rate, _ = analysis.usable_rate(row)
        listed = [(iso3, g[row["group"]]) for iso3, g in groups.items() if row["group"] in g]
        if rate is None or not listed:
            continue
        total, inside = row["import_kusd"] * 1000, sum(g["imports"] for _, g in listed)
        average = sum(g["imports"] * g["old_rate"] for _, g in listed) / inside
        origins = [diversion.Origin(g["imports"], g["old_rate"], g["extra_rate"] * analysis.covered(g, coverage)[0])
                   for _, g in listed]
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
            "own_exceptions": [iso3 for iso3 in groups if named_exceptions(store, iso3)],
            "from_code_trade": [iso3 for iso3 in groups if source[iso3] == "trade by code"],
            "covered_by_code": [iso3 for iso3 in groups if rows[iso3]["covered_from"] == "trade by code"],
            "code_years": {iso3: next(g["code_year"] for g in groups[iso3].values() if "code_year" in g)
                           for iso3 in groups if rows[iso3]["covered_from"] == "trade by code"},
            "usmca": {iso3: claims for iso3 in groups
                      for claims in [usmca_claims(store, iso3, groups[iso3].values())] if claims}}

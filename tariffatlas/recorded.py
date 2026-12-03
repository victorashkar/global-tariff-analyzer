"""Where US imports really went: each partner's imports and share of the US total in two years (IMF IMTS).

The scenarios start from WITS trade of 2023. This compares recorded years, for example 2024 (before the duties of
2025) with 2025. It shows what happened, not why: exchange rates, demand, stockpiling ahead of duties and goods
routed through a third country all move these figures too.

    change        = imports(latest) - imports(base)
    change_pct    = change / imports(base) * 100
    share(year)   = imports from the partner / US imports from the world * 100
    share_points  = share(latest) - share(base)

The world total includes goods the US could not assign to a country, so country shares add up to a little less
than 100; the rest is reported as `unassigned`.
"""
from .store import WORLD


class YearError(ValueError):
    """The years asked for cannot be compared; the message is for the user."""


def years(store):
    return sorted(store.us_imports.get(WORLD, {}))


def shift(store, base, latest):
    available = years(store)
    if base not in available or latest not in available:
        raise YearError("Choose years from %s." % ", ".join(map(str, available)))
    if base >= latest:
        raise YearError("The first year must come before the second.")
    world = store.us_imports[WORLD]
    rows, missing = [], []
    for iso3, values in store.us_imports.items():
        if iso3 == WORLD:
            continue
        if base not in values or latest not in values:
            missing.append(iso3)
            continue
        before, after = values[base], values[latest]
        change = after - before
        rows.append({"iso3": iso3, "name": store.name(iso3), "before": before, "after": after, "change": change,
                     "change_pct": change / before * 100 if before > 0 else None,
                     "share_before": before / world[base] * 100, "share_after": after / world[latest] * 100})
    for r in rows:
        r["share_points"] = r["share_after"] - r["share_before"]
    rows.sort(key=lambda r: r["change"])
    assigned = {year: sum(r[key] for r in rows) for year, key in ((base, "before"), (latest, "after"))}
    return {"base": base, "latest": latest, "world_before": world[base], "world_after": world[latest],
            "world_change": world[latest] - world[base], "rows": rows, "missing": sorted(missing),
            "unassigned": {year: world[year] - assigned[year] for year in (base, latest)}}

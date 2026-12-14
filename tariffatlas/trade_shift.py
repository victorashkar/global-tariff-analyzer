"""Builds the markets for `diversion` from the stored tables of one country.

A product-list part (steel, cars, car parts, furniture) reaches only the goods its list names, so a group with
one is cut into slices, as on the country page (impact.py): the goods on the list (or, with two lists, on the
first only, the second only and both) and the rest. Each slice is a market of its own, since buyers replace a
Japanese car part with a Korean or Mexican car part, not with Korean chemicals:

    the country's slice     its imports in the group * its share on the list (scenario_list_coverage)
                            extra: the list's points above its ordinary rate at its own rate on the list
                            (Japan's car parts: 9903.94.43, 15% in all, max(0, 15 - old rate)), plus the
                            country-wide duty when it stacks
    the others' slice       their imports in the group * their share on the list, summed over every other
                            partner in the mart (dollars over dollars)
                            extra: each partner's own points on the list, weighted by its dollars on it
                            (Korea and the EU at 15% in all, Mexico at 25 on top), plus `rest_points`

and the rest of the group is the market of the goods on no list, at the country-wide duty only. A list that
reaches no other partner (the section 301 lists name China) gives the others the country's own mix of goods and no
list duty, since the list does not reach them. The every-origin page does the same with every origin at once.
"""
from . import analysis, diversion, impact
from .customs.stacking import named_exceptions
from .store import US, WORLD


def slices_of(group):
    """[(share, extra rate, stacks)] of a group's listed slices (analysis.list_fields), [] when it has none."""
    if "list_slices" in group:
        return list(group["list_slices"])
    if group.get("list_share"):
        return [(group["list_share"], group["list_rate"], group["list_stacks"])]
    return []


def both_points(on_both, first, second):
    """Points on both lists by the mart's rule ('A only' and 'B only' in the mart's order), as
    analysis.both_points: one of the two and not settled take the larger."""
    return {"both add": first + second, "cap, then add": first + second, "A only": first,
            "B only": second}.get(on_both, max(first, second))


def others_on_lists(store, iso3, part, second, group, rest_rate):
    """[(share of the other origins' imports in the group, points above their ordinary rate)], one per listed slice
    of slices_of, or None when no other partner is in the mart for the list (or both lists).

    Every other partner's dollars on the list (scenario_list_coverage; with a second list, on the first only, the
    second only and both, list_pair_overlap) over its imports in the group, summed before dividing; the points are
    each partner's own on the list (effective_extra of its rate at the other origins' ordinary rate, rest_rate, in
    percent) weighted by its dollars on the slice."""
    first = part["heading"]
    if second is None:
        imports = covered = duty = 0.0
        for partner, lists in store.list_coverage.items():
            row = lists.get(first, {}).get(group)
            if partner == iso3 or not row or row["status"] != "in force":
                continue
            imports += row["imports_usd"]
            covered += row["covered_usd"]
            duty += row["covered_usd"] * impact.effective_extra(row["points"], row["rate_kind"], rest_rate * 100)
        if not imports:
            return None
        return [(covered / imports, duty / covered if covered else 0.0)]
    a, b = sorted((first, second["heading"]))
    imports, dollars, duty = 0.0, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    for partner, lists in store.list_coverage.items():
        row = lists.get(a, {}).get(group)
        if partner == iso3 or not row or b not in lists or row["status"] != "in force":
            continue
        imports += row["imports_usd"]
        pair = store.list_overlaps.get((partner, a, b), {}).get(group)
        if not pair:
            continue
        eff_a = impact.effective_extra(pair["points_a"], pair.get("rate_kind_a") or "additive", rest_rate * 100)
        eff_b = impact.effective_extra(pair["points_b"], pair.get("rate_kind_b") or "additive", rest_rate * 100)
        sides = [(pair["a_only_usd"], eff_a), (pair["b_only_usd"], eff_b),
                 (pair["both_usd"], both_points(pair["on_both"], eff_a, eff_b))]
        if first != a:
            sides = [sides[1], sides[0], sides[2]]
        for i, (usd, points) in enumerate(sides):
            dollars[i] += max(0.0, usd)
            duty[i] += max(0.0, usd) * points
    if not imports:
        return None
    return [(usd / imports, cost / usd if usd else 0.0) for usd, cost in zip(dollars, duty)]


def group_markets(store, iso3, g, total, rate, coverage, rest_points, part=None, second=None):
    """[(slice name, Market)] of one group: one market when the group has no list part, else one per listed
    slice the country sells in and one for the rest (see the module's docstring). rate: the world's ordinary
    rate of the group, in percent."""
    reach, _ = analysis.covered(g, coverage)
    wide = g["extra_rate"] * reach
    rest_rate = diversion.rest_of_world_rate(total, rate / 100, g["imports"], g["old_rate"])
    rest_total, flat = total - g["imports"], rest_points / 100 * coverage
    slices = slices_of(g)
    if not slices:
        return [("all", diversion.Market(g["imports"], rest_total, g["old_rate"], rest_rate, wide, flat))]
    others = others_on_lists(store, iso3, part, second, g["group"], rest_rate)
    if others is None:
        others = [(share, 0.0) for share, _, _ in slices]
    if second is None and len(slices) > 1:
        # One list charged at two rates (a tariff-rate quota: the UK's cars within it and beyond): the other origins'
        # goods on the list are one pool, shared between the slices in proportion to this country's.
        listed = sum(share for share, _, _ in slices)
        others = [(others[0][0] * share / listed, others[0][1]) for share, _, _ in slices]
        names = tuple(g.get("slice_names") or ["on the list, part %d" % (i + 1) for i in range(len(slices))])
    else:
        names = ("on the list",) if len(slices) == 1 else ("first only", "second only", "on both")
    out = []
    for name, (share, extra, stacks), (other_share, other_points) in zip(names, slices, others):
        if share > 0:
            out.append((name, diversion.Market(g["imports"] * share, rest_total * other_share, g["old_rate"],
                                               rest_rate, extra + (wide if stacks else 0.0),
                                               flat + other_points / 100)))
    off = 1 - sum(share for share, _, _ in slices)
    if off > 1e-12:
        out.append(("off the lists", diversion.Market(
            g["imports"] * off, rest_total * max(0.0, 1 - sum(share for share, _ in others)), g["old_rate"],
            rest_rate, wide, flat)))
    return out


def markets_for(store, iso3, kind, points, coverage, excepted=None, rest_points=0.0, part=None, second=None,
                pair=None, window=analysis.SCENARIO_WINDOW):
    """([(group, Market)], [(group, reason)]) for US imports from one country. Each group's duty reaches its
    covered share from trade by code where data/comtrade/covered_shares.csv has the partner, else `coverage`.
    `rest_points` is an extra duty on every other origin, added to their rate with the flat coverage. With a list
    part a group gives one market per slice (group_markets), so a group can appear more than once."""
    named, skipped = sliced_markets(store, iso3, kind, points, coverage, excepted, rest_points, part, second, pair,
                                    window)
    return [(group, market) for group, _, market in named], skipped


def sliced_markets(store, iso3, kind, points, coverage, excepted=None, rest_points=0.0, part=None, second=None,
                   pair=None, window=analysis.SCENARIO_WINDOW):
    """markets_for with each market's slice name: ([(group, slice name, Market)], skipped). window: the months
    Canada's and Mexico's USMCA claims are read over (analysis.USMCA_WINDOWS)."""
    world = store.table(US, WORLD)
    groups, skipped, _ = analysis.inbound_groups(store, iso3, kind, points, excepted, part, second, pair, window)
    markets = []
    for g in groups:
        row = world.rows[g["group"]]
        total, (rate, _) = row["import_kusd"] * 1000, analysis.usable_rate(row)
        try:
            markets += [(g["group"], name, m) for name, m in
                        group_markets(store, iso3, g, total, rate, coverage, rest_points, part, second)]
        except diversion.DiversionError as exc:
            skipped.append((g["group"], str(exc)))
    return markets, skipped


def list_parts(store, iso3, list_heading=None, second_list=None, stated=False):
    """(part, second, pair) of the lists chosen, as on the country page (analysis.list_part and list_pair);
    ValueError carries a message for the page."""
    if not list_heading:
        return None, None, None
    wide = analysis.default_heading(store, iso3)
    part = analysis.list_part(store, iso3, list_heading, None, wide, stated)
    second = analysis.list_part(store, iso3, second_list, None, wide) if second_list else None
    pair = analysis.list_pair(store, iso3, part, second) if second else None
    return part, second, pair


def run(store, iso3, points=None, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA, rest_points=0.0,
        list_heading=None, second_list=None, stated=False, window=analysis.SCENARIO_WINDOW, compare=True):
    """Everything the page shows, or {"problem": reason} when there is no table. list_heading and second_list add
    one or two product lists at the country's own rate on each (list_parts), with every other origin at its own
    rate on them (others_on_lists).

    For Canada and Mexico the USMCA claims are read over `window` (the latest 12 months, as on the country page);
    with compare, result["usmca_windows"] gives the same scenario under every window of analysis.USMCA_WINDOWS
    (window_runs)."""
    settings = dict(points=points, coverage=coverage, sigma=sigma, eta=eta, rest_points=rest_points,
                    list_heading=list_heading, second_list=second_list, stated=stated)
    heading, kind, points, basis = analysis.starting_duty(store, iso3, points)
    found, _, source = analysis.inbound_groups(store, iso3, kind, points, window=window)
    if source is None:
        return {"problem": "Not calculated: %s." % store.gap(US, iso3)}
    part, second, pair = list_parts(store, iso3, list_heading, second_list, stated)
    if part:
        found, _, source = analysis.inbound_groups(store, iso3, kind, points, None, part, second, pair, window)
    reach = {g["group"]: analysis.covered(g, coverage) for g in found}
    named, skipped = sliced_markets(store, iso3, kind, points, coverage, analysis.excepted_groups(heading),
                                    rest_points, part, second, pair, window)
    by_group = {}
    for group, slice_name, m in named:
        by_group.setdefault(group, []).append((slice_name, m))
    groups = []
    for name, sliced in by_group.items():
        ms = [m for _, m in sliced]
        imports, rest = sum(m.target for m in ms), sum(m.rest for m in ms)
        groups.append({"group": name, "imports": imports, "share": imports / (imports + rest),
                       "extra": sum(m.target * m.extra for m in ms) / imports,
                       "covered": reach[name][0], "covered_from": reach[name][1],
                       "slices": [{"name": slice_name, "imports": m.target, "rest": m.rest, "extra": m.extra,
                                   "rest_extra": m.rest_extra, **diversion.compare([m], sigma, eta)}
                                  for slice_name, m in sliced] if part else [],
                       **{method: values for method, values in diversion.compare(ms, sigma, eta).items()}})
    groups.sort(key=lambda g: g["ces"]["target"])
    markets = [(group, m) for group, _, m in named]
    from_code = [g for g in found if "cover_high" in g]
    for g in groups:
        g["claimed_share"] = next((f.get("claimed_share") for f in found if f["group"] == g["group"]), None)
    inbound = store.table(US, iso3)
    every = [m for _, m in markets]
    claims = usmca_claims(store, iso3, [f for f in found if f["group"] in by_group], window)
    out = {"problem": None, "kind": kind, "points": points, "rest_points": rest_points, "basis": basis,
            "list_part": part, "second_part": second, "list_pair": pair, "list_parts": store.list_parts(iso3),
            "usmca": claims, "usmca_windows": None,
            "coverage": coverage, "sigma": sigma, "source": source,
            "code_year": from_code[0]["code_year"] if from_code else None,
            "coverage_heading": analysis.default_heading(store, iso3),
            "eta": eta, "before": sum(m.target for m in every), "groups": groups, "skipped": skipped,
            "totals": diversion.compare(every, sigma, eta),
            "citation": store.citation(inbound) if source == "WITS" else store.covered_citation(iso3, from_code[0]["code_year"]),
            "world_citation": store.citation(store.table(US, WORLD))}
    if claims and compare:
        out["usmca_windows"] = window_runs(
            out, window, lambda other: run(store, iso3, **settings, window=other, compare=False))
    return out


def window_runs(result, window, rerun):
    """[{window, months, weighting, share, claimed_usd, imports_usd, used, totals, groups}] of the diversion page under
    each window of analysis.USMCA_WINDOWS: result itself for `window` and rerun(other window) for the others,
    each with Canada's or Mexico's claimed share over the groups that carry one (claimed dollars over the dollars
    off note 52's lists, as the mart weighs them), the totals of each method and {group: group row of that run}.
    A window the mart has no row for is left out."""
    out = []
    for name in analysis.USMCA_WINDOWS:
        other = result if name == window else rerun(name)
        if other.get("problem") or not other["usmca"]:
            continue
        claims = other["usmca"]
        out.append({"window": name, "months": claims["months"], "weighting": claims["weighting"],
                    "share": claims["share"], "claimed_usd": claims["claimed_usd"],
                    "imports_usd": claims["imports_usd"], "used": name == window, "totals": other["totals"],
                    "groups": {g["group"]: g for g in other["groups"]}})
    return out


def usmca_claims(store, iso3, groups, window=analysis.SCENARIO_WINDOW):
    """What the page cites for the share meeting the USMCA condition, or None when no group carries a claimed
    share: the window of months of Census imports it is of (the mart usmca_claimed_share_recent), how many groups
    have one, the groups left on the assumed condition_met (no trade off note 52's lists in the Census months),
    the share over the groups that have one (claimed dollars over the dollars off the lists) and the citation."""
    coded = [g for g in groups if "cover_high" in g]
    measured = [g for g in coded if "claimed_share" in g]
    if not measured:
        return None
    claimed, imports = sum(g["claimed_usd"] for g in measured), sum(g["claimed_base_usd"] for g in measured)
    citation = store.usmca_citation(window, iso3)
    return {"months": measured[0]["claimed_months"], "groups": len(measured), "window": window,
            "weighting": citation["weighting"], "claimed_usd": claimed, "imports_usd": imports,
            "share": claimed / imports if imports else None,
            "assumed": [g["group"] for g in coded if "claimed_share" not in g],
            "scope": analysis.CLAIMS_OFF_LISTS, "citation": citation}


def open_lists(store):
    """[{heading, what, points, rate_kind}] of the live product lists the every-origin page can take: those whose
    heading names no country, so that every origin has a rate on them (the list heading's, or its own heading's),
    and that need no statement from the user; from data/hts/lists.csv and chapter 99."""
    out = []
    for heading, row in sorted(store.stored_lists.items()):
        found = next((h for h in store.headings if h["htsno"] == heading), None)
        if (found and not found["countries"] and found["program"]["status"] == "in force"
                and found["kind"] in ("additive", "total") and not row.get("statement")):
            out.append({"heading": heading, "what": row["what"], "points": found["points"], "rate_kind": found["kind"]})
    return out


def world_list_share(store, heading, group):
    """(share of all partners' US imports in the group on the list, dollars on it, imports): every partner's
    covered dollars over its imports in scenario_list_coverage, summed before dividing; None without rows."""
    imports = covered = 0.0
    for lists in store.list_coverage.values():
        row = lists.get(heading, {}).get(group)
        if row:
            imports += row["imports_usd"]
            covered += row["covered_usd"]
    return (covered / imports, covered, imports) if imports else None


def origin_list(store, iso3, heading):
    """One origin's part of a list for the every-origin page: {rate_heading, points, rate_kind, stacks, shares}
    (shares: {group: covered share}), or None when none of its trade is on the list."""
    part = store.list_part(iso3, heading)
    if part is None:
        return None
    chosen = analysis.list_part(store, iso3, heading, None, analysis.default_heading(store, iso3))
    return {"rate_heading": part["rate_heading"], "points": part["points"], "rate_kind": part["rate_kind"],
            "stacks": chosen["stacks"], "shares": {g: r["covered_share"] for g, r in part["groups"].items()}}


def every_origin(store, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA, list_heading=None,
                 window=analysis.SCENARIO_WINDOW, compare=True):
    """Every origin under its own live country-wide US duty at once, by many-origin CES.

    Imports whose origin has no usable rate for a group are pooled as "the rest", at the rate
    that keeps the world average, with no extra duty. An origin with no WITS rates but covered shares by code
    (Taiwan) joins with its imports by code (analysis.groups_from_code_trade). Each origin's duty reaches the
    covered share of each group where the Spark job wrote one, else `coverage`; for Canada and Mexico the trade on
    the USMCA condition meets it in each group's share claimed off note 52's lists over `window` (the latest 12
    months; analysis.inbound_groups), not the assumed half. Returns rows per origin, largest loss first, and the
    change in all imports; with compare, "usmca_windows" gives the same run under every window of
    analysis.USMCA_WINDOWS, with Canada's and Mexico's claimed share and change under each (origin_windows).

    list_heading (one of open_lists) adds a product list with every origin at its own rate on it: each group is
    then two markets, each run by many-origin CES on its own. The goods on the list: each origin's imports in the
    group times its share on the list (scenario_list_coverage), at the points its own rate on the list adds above
    its old rate (Japan's car parts 9903.94.43, max(0, 15 - old rate); Mexico's 9903.94.05, 25), plus its
    country-wide duty when that stacks on the list; the pooled rest the world's dollars on the list (every partner's
    in the mart) less the origins', at the list heading's own rate. The goods on no list: the rest of each origin's
    imports at its country-wide duty, as without a list. A group an origin's country-wide heading keeps out (Metals,
    under the section 232 exception) stays out with its listed goods, as it does without a list.
    """
    world = store.table(US, WORLD)
    groups, duty, source, without = {}, {}, {}, []
    for iso3 in store.countries:
        if iso3 == US:
            continue
        heading, kind, points, _ = analysis.starting_duty(store, iso3, None)
        found, _, source[iso3] = analysis.inbound_groups(store, iso3, kind, points, analysis.excepted_groups(heading),
                                                         window=window)
        if source[iso3] is None:
            without.append(iso3)
            continue
        groups[iso3] = {g["group"]: g for g in found}
        duty[iso3] = heading
    chosen = None
    if list_heading:
        chosen = next((l for l in open_lists(store) if l["heading"] == list_heading), None)
        if chosen is None:
            raise ValueError("Heading %s is not a live product list that reaches every origin without a stated "
                             "condition; choose one of the list." % list_heading)
    own = {iso3: origin_list(store, iso3, list_heading) for iso3 in groups} if chosen else {}
    rows = {iso3: {"iso3": iso3, "before": 0.0, "change": 0.0, "heading": duty[iso3], "source": source[iso3],
                   "covered_from": "trade by code" if any("cover_high" in g for g in groups[iso3].values())
                   else "assumed", "listed_before": 0.0, "listed_change": 0.0,
                   "list_rate": own[iso3] if own.get(iso3) else None} for iso3 in groups}
    rest = {"before": 0.0, "change": 0.0}
    for row in world.products():
        rate, _ = analysis.usable_rate(row)
        listed = [(iso3, g[row["group"]]) for iso3, g in groups.items() if row["group"] in g]
        if rate is None or not listed:
            continue
        total, inside = row["import_kusd"] * 1000, sum(g["imports"] for _, g in listed)
        average = sum(g["imports"] * g["old_rate"] for _, g in listed) / inside
        rest_rate = diversion.rest_of_world_rate(total, rate / 100, inside, average)
        world_share = world_list_share(store, list_heading, row["group"]) if chosen else None
        on_list = {iso3: (own[iso3]["shares"].get(row["group"], 0.0) if own.get(iso3) else 0.0) if world_share else 0.0
                   for iso3, _ in listed}
        # A passenger-vehicle or wood list chosen here is already out of the country-wide duty's reach in the goods
        # on no list, so the shares off those lists (analysis.with_vehicles_wood) are not taken out a second time.
        taken = {iso3: on_list[iso3] if own.get(iso3) and list_heading in analysis.VEHICLES_WOOD_HEADINGS
                 and not own[iso3]["stacks"] else 0.0 for iso3, _ in listed}
        wide = {iso3: g["extra_rate"] * analysis.covered(analysis.with_vehicles_wood(g, taken[iso3]), coverage)[0]
                for iso3, g in listed}
        nests = [("off", {iso3: g["imports"] * (1 - on_list[iso3]) for iso3, g in listed}, wide,
                  max(0.0, total * (1 - (world_share[0] if world_share else 0.0)) - sum(
                      g["imports"] * (1 - on_list[iso3]) for iso3, g in listed)), 0.0)]
        if world_share:
            extra = {}
            for iso3, g in listed:
                mine = own.get(iso3)
                if mine:
                    points = impact.effective_extra(mine["points"], mine["rate_kind"], g["old_rate"] * 100)
                    extra[iso3] = points / 100 + (wide[iso3] if mine["stacks"] else 0.0)
            pooled_points = impact.effective_extra(chosen["points"], chosen["rate_kind"], rest_rate * 100)
            nests.append(("on", {iso3: g["imports"] * on_list[iso3] for iso3, g in listed}, extra,
                          max(0.0, total * world_share[0] - sum(g["imports"] * on_list[iso3] for iso3, g in listed)),
                          pooled_points / 100))
        for name, sales, extra, pooled, pooled_extra in nests:
            members = [(iso3, g) for iso3, g in listed if sales[iso3] > 0]
            if not members and not pooled:
                continue
            origins = [diversion.Origin(sales[iso3], g["old_rate"], extra.get(iso3, 0.0)) for iso3, g in members]
            if pooled:
                origins.append(diversion.Origin(pooled, rest_rate, pooled_extra))
            changes = diversion.ces_many(origins, sigma, eta)
            for (iso3, _), change in zip(members, changes):
                rows[iso3]["before"] += sales[iso3]
                rows[iso3]["change"] += change
                if name == "on":
                    rows[iso3]["listed_before"] += sales[iso3]
                    rows[iso3]["listed_change"] += change
            if pooled:
                rest["before"] += pooled
                rest["change"] += changes[-1]
    ordered = sorted(rows.values(), key=lambda r: r["change"])
    before = sum(r["before"] for r in ordered) + rest["before"]
    change = sum(r["change"] for r in ordered) + rest["change"]
    out = {"rows": ordered, "rest": rest, "before": before, "change": change, "coverage": coverage,
            "sigma": sigma, "eta": eta, "citation": store.citation(world), "without": without,
            "own_exceptions": [iso3 for iso3 in groups if named_exceptions(store, iso3)],
            "from_code_trade": [iso3 for iso3 in groups if source[iso3] == "trade by code"],
            "covered_by_code": [iso3 for iso3 in groups if rows[iso3]["covered_from"] == "trade by code"],
            "code_years": {iso3: next(g["code_year"] for g in groups[iso3].values() if "code_year" in g)
                           for iso3 in groups if rows[iso3]["covered_from"] == "trade by code"},
            "usmca": {iso3: claims for iso3 in groups
                      for claims in [usmca_claims(store, iso3, groups[iso3].values(), window)] if claims},
            "usmca_windows": None, "window": window,
            "list": chosen, "lists": open_lists(store),
            "listed": sorted((r for r in ordered if r["listed_before"] > 0), key=lambda r: -r["listed_before"])}
    if out["usmca"] and compare:
        out["usmca_windows"] = origin_windows(out, window, lambda other: every_origin(
            store, coverage, sigma, eta, list_heading, window=other, compare=False))
    return out


def origin_windows(result, window, rerun):
    """[{window, months, weighting, used, change, origins: {iso3: {share, before, change}}}] of the every-origin
    page under each window of analysis.USMCA_WINDOWS: result itself for `window`, rerun(other) for the others.
    origins has Canada and Mexico (the origins with USMCA claims): the claimed share over their groups that carry
    one, and their imports and change in the run; change is that of all imports."""
    out = []
    for name in analysis.USMCA_WINDOWS:
        other = result if name == window else rerun(name)
        if not other["usmca"]:
            continue
        rows = {r["iso3"]: r for r in other["rows"]}
        first = next(iter(other["usmca"].values()))
        out.append({"window": name, "months": first["months"], "weighting": first["weighting"],
                    "used": name == window, "change": other["change"],
                    "origins": {iso3: {"share": claims["share"], "before": rows[iso3]["before"],
                                       "change": rows[iso3]["change"]}
                                for iso3, claims in sorted(other["usmca"].items())}})
    return out

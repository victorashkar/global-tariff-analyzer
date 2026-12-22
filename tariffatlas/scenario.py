"""A scenario of several duties at once: rows of (country, product group, duty), run by the two-level CES of the
every-origin page (diversion.ces_many).

Each row charges one origin's goods in one WITS product group, or in all its groups ("All groups"), an extra duty:

    points       the duty adds this many points to the group's ordinary rate
    total rate   the duty is this rate in all, the ordinary rate included: it adds max(0, total - ordinary) points
    (blank)      the origin's live country-wide heading, as on its country page (none: no extra duty)

A row for one group wins over the same country's "All groups" row. The duty reaches the covered share of the group
(analysis.covered: from trade by code where the Spark job wrote it, else the flat `coverage`), so an origin's extra
rate is d = effective points / 100 * covered share, as on the diversion pages.

In each product group the origins named by a row are markets of their own; the rest of US imports in the group are
pooled as one more origin with no extra duty, at the rate that keeps the world's average (as on the every-origin
page). Many-origin CES then moves buyers among them (diversion.ces_many):

    spending share   s_i = M_i (1 + t_i) / sum_j M_j (1 + t_j)
    cost factor      k_i = (1 + t_i + d_i) / (1 + t_i)
    price index      P   = (sum_i s_i k_i^(1 - sigma))^(1 / (1 - sigma))
    change           dM_i = M_i (k_i^-sigma P^(sigma - eta) - 1)

Splitting an origin in two with the same duty changes nothing, so a scenario of one row is the two-origin CES of that
country's diversion page at the same rate (trade_shift.run). The dashboard adds up:

    duty collected     sum over the rows' origins of d_i (M_i + dM_i): the extra duty on what is still bought
    US imports lost    - sum of every change, the pooled origins included
    trade diverted     sum of the changes that are gains (origins whose sales rise)

Values are before duty, as on the diversion pages. The product-list duties (section 232, 301) are not in the
baseline: every origin starts at its ordinary rate, as on the diversion pages without a list.
"""
from . import analysis, diversion, impact
from .store import US, WORLD

ALL = "All groups"
MODES = {"points": "extra points", "total": "total rate"}
MAX_ROWS = 30
MAX_DUTY = 300.0
OTHERS = "Every other origin"


class ScenarioError(ValueError):
    """The rows cannot be run; `messages` says why, one line per problem, for the page."""

    def __init__(self, messages):
        super().__init__(" ".join(messages))
        self.messages = list(messages)


def groups_of(store):
    """The WITS product groups of US imports from the world, in the table's order."""
    return [row["group"] for row in store.table(US, WORLD).products()]


def live_duty(store, iso3):
    """(heading or None, kind, points) of the origin's live country-wide heading (analysis.starting_duty)."""
    heading, kind, points, _ = analysis.starting_duty(store, iso3, None)
    return heading, kind, points


def raw_rows(args):
    """[{country, group, mode, duty}] as typed: the repeated country, group, mode and duty of the query, in order,
    without the rows that have neither a country nor a duty."""
    def column(name):
        return args.getlist(name) if hasattr(args, "getlist") else list(args.get(name, []))
    countries, groups, modes, duties = (column(n) for n in ("country", "group", "mode", "duty"))
    rows = []
    for i in range(max(len(countries), len(groups), len(modes), len(duties))):
        def cell(values):
            return (values[i] if i < len(values) else "").strip()
        if cell(countries) or cell(duties):
            rows.append({"country": cell(countries).upper(), "group": cell(groups) or ALL,
                         "mode": cell(modes) or "points", "duty": cell(duties)})
    return rows


def query_of(rows):
    """[(name, value)] of the query that gives these rows back (raw_rows), for links and the URL."""
    out = []
    for row in rows:
        out += [("country", row["country"]), ("group", row["group"]), ("mode", row["mode"]), ("duty", row["duty"])]
    return out


def read_rows(store, args, modelled):
    """raw_rows checked: a row may name a country of `modelled`, a product group of the world table or All groups,
    points or total, and a duty from 0 to MAX_DUTY or blank (the live duty). Each row with a duty gets its number as
    `value`. Raises ScenarioError with every problem found."""
    known, problems = set(groups_of(store)), []
    rows = raw_rows(args)
    if len(rows) > MAX_ROWS:
        raise ScenarioError(["A scenario takes at most %d rows; this one has %d. Remove some rows and try again."
                             % (MAX_ROWS, len(rows))])
    seen = {}
    for n, row in enumerate(rows, 1):
        place = store.find_country(row["country"]) if row["country"] else None
        if not row["country"]:
            problems.append("Row %d has a duty but no country; choose a country." % n)
        elif place is None or place["iso3"] == US:
            problems.append("Row %d: %s is not a country in the stored tables; choose one from the list."
                            % (n, row["country"]))
        elif place["iso3"] not in modelled:
            problems.append("Row %d: %s has no US tariff table and no trade by code, so it cannot be modelled."
                            % (n, place["name"]))
        if row["group"] != ALL and row["group"] not in known:
            problems.append("Row %d: %s is not a product group; choose one from the list." % (n, row["group"]))
        if row["mode"] not in MODES:
            problems.append("Row %d: the duty is either extra points or a total rate." % n)
        if row["duty"]:
            try:
                value = float(row["duty"])
            except ValueError:
                problems.append("Row %d: enter the duty as a number, for example 25, or leave it blank for the "
                                "live duty." % n)
            else:
                if not 0 <= value <= MAX_DUTY:            # also refuses nan and infinity
                    problems.append("Row %d: enter a duty between 0 and %g." % (n, MAX_DUTY))
                row["value"] = value
        key = (row["country"], row["group"])
        if row["country"] and key in seen:
            problems.append("Row %d repeats row %d (%s, %s); keep one of them." % (n, seen[key], row["country"],
                                                                                  row["group"]))
        seen.setdefault(key, n)
    if problems:
        raise ScenarioError(problems)
    return rows


def resolve(store, row):
    """(kind, points, heading or None, excepted groups) a row charges: its typed duty, else the live heading."""
    if "value" in row:
        return ("total" if row["mode"] == "total" else "additive"), row["value"], None, {}
    heading, kind, points = live_duty(store, row["country"])
    return kind, points, heading, analysis.excepted_groups(heading)


def describe(kind, points, heading):
    words = ("%g%% in all, the ordinary rate included" % points if kind == "total" else "%g points" % points)
    if heading is not None:
        return "live heading %s: %s" % (heading["htsno"], words)
    return words


def run(store, rows, coverage=0.75, sigma=diversion.SIGMA, eta=diversion.ETA, window=analysis.SCENARIO_WINDOW):
    """The dashboard of a scenario: tiles, the change by origin, the table by country and group, the inputs of each
    market (for the workbook) and the sources. rows: read_rows."""
    world = store.table(US, WORLD)
    base, sources, applied, skipped = {}, {}, [], []
    for n, row in enumerate(rows, 1):
        iso3 = row["country"]
        if iso3 not in base:
            found, _, source = analysis.inbound_groups(store, iso3, "additive", 0.0, window=window)
            base[iso3] = {g["group"]: g for g in found}
            year = next((g["code_year"] for g in found if "code_year" in g), None)
            sources[iso3] = {"from": source, "citation": store.citation(store.table(US, iso3)) if source == "WITS"
                             else store.ordinary_citation(iso3, year)}
            if year is not None:
                sources[iso3]["covered"] = store.covered_citation(iso3, year)
        kind, points, heading, excepted = resolve(store, row)
        applied.append({"row": n, "iso3": iso3, "name": store.name(iso3), "group": row["group"], "kind": kind,
                        "points": points, "heading": heading["htsno"] if heading else None,
                        "typed": "value" in row, "mode": row["mode"], "words": describe(kind, points, heading),
                        "excepted": excepted})
    # Which row charges each (origin, group): a row for the group wins over the origin's "All groups" row.
    charge = {}
    for a in applied:
        groups = base[a["iso3"]] if a["group"] == ALL else [a["group"]]
        for group in groups:
            if a["group"] == ALL and (a["iso3"], group) in charge:
                continue
            charge[(a["iso3"], group)] = a
    markets, cells, origins = [], [], {}
    for wrow in world.products():
        group = wrow["group"]
        members = []
        for (iso3, g), a in charge.items():
            if g != group:
                continue
            found = base[iso3].get(group)
            if found is None:
                skipped.append({"iso3": iso3, "name": store.name(iso3), "group": group, "row": a["row"],
                                "reason": "no trade or no tariff average in this group"})
            elif group in a["excepted"]:
                skipped.append({"iso3": iso3, "name": store.name(iso3), "group": group, "row": a["row"],
                                "reason": a["excepted"][group]})
            else:
                members.append((iso3, found, a))
        if not members:
            continue
        rate, _ = analysis.usable_rate(wrow)
        total = (wrow["import_kusd"] or 0.0) * 1000
        inside = sum(g["imports"] for _, g, _ in members)
        if rate is None or total - inside < -1e-6:
            for iso3, _, a in members:
                skipped.append({"iso3": iso3, "name": store.name(iso3), "group": group, "row": a["row"],
                                "reason": "no world tariff average for the group" if rate is None
                                else "imports from the origins exceed imports from the world"})
            continue
        average = sum(g["imports"] * g["old_rate"] for _, g, _ in members) / inside
        rest_rate = diversion.rest_of_world_rate(total, rate / 100, inside, average)
        pooled = max(0.0, total - inside)
        line = []
        for iso3, g, a in members:
            points = impact.effective_extra(a["points"], a["kind"], g["old_rate"] * 100)
            reach, reach_from = analysis.covered(g, coverage)
            line.append({"iso3": iso3, "name": store.name(iso3), "group": group, "row": a["row"],
                         "imports": g["imports"], "old_rate": g["old_rate"], "points": points,
                         "covered": reach, "covered_from": reach_from, "extra": points / 100 * reach,
                         "kind": a["kind"], "typed_points": a["points"]})
        if pooled > 0:
            line.append({"iso3": None, "name": OTHERS, "group": group, "row": None, "imports": pooled,
                         "old_rate": rest_rate, "points": 0.0, "covered": 0.0, "covered_from": "none",
                         "extra": 0.0, "kind": "additive", "typed_points": 0.0})
        changes = diversion.ces_many([diversion.Origin(c["imports"], c["old_rate"], c["extra"]) for c in line],
                                     sigma, eta)
        spent = sum(c["imports"] * (1 + c["old_rate"]) for c in line)
        for c, change in zip(line, changes):
            c.update(change=change, after=c["imports"] + change, share=c["imports"] * (1 + c["old_rate"]) / spent,
                     cost_factor=(1 + c["old_rate"] + c["extra"]) / (1 + c["old_rate"]),
                     duty=c["extra"] * (c["imports"] + change))
            key = c["iso3"] or OTHERS
            o = origins.setdefault(key, {"iso3": c["iso3"], "name": c["name"], "before": 0.0, "change": 0.0,
                                         "duty": 0.0})
            o["before"] += c["imports"]
            o["change"] += change
            o["duty"] += c["duty"]
        markets.append({"group": group, "world_imports": total, "world_rate": rate / 100, "rest_rate": rest_rate,
                        "world_citation": store.citation(world), "origins": line})
        cells += line
    change = sum(c["change"] for c in cells)
    tiles = {"duty": sum(c["duty"] for c in cells), "lost": -change,
             "diverted": sum(c["change"] for c in cells if c["change"] > 0),
             "before": sum(c["imports"] for c in cells)}
    by_origin = sorted(origins.values(), key=lambda o: o["change"])
    return {"rows": applied, "markets": markets, "cells": cells, "origins": by_origin, "tiles": tiles,
            "skipped": skipped, "sources": sources, "coverage": coverage, "sigma": sigma, "eta": eta,
            "window": window, "world_citation": store.citation(world)}


def modelled_countries(store):
    """{iso3: {name, kind, points, heading}} of every origin a row may name: those with a US tariff table from WITS
    or trade by code (analysis.inbound_groups), with the live duty a blank row takes."""
    out = {}
    for iso3 in sorted(store.countries, key=store.name):
        if iso3 == US:
            continue
        _, _, source = analysis.inbound_groups(store, iso3, "additive", 0.0)
        if source is None:
            continue
        heading, kind, points = live_duty(store, iso3)
        out[iso3] = {"name": store.name(iso3), "kind": kind, "points": points,
                     "heading": heading["htsno"] if heading else None}
    return out

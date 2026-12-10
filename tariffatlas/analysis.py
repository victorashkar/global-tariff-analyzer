"""Turns the stored figures for one country into a scenario, its effects and who is exposed."""
from . import impact
from .customs.stacking import SECTION_232_EXCEPTION, named_exceptions
from .store import US

# Which French-library industry makes, sells or uses each WITS product group in the US.
# This mapping is an assumption of the project: WITS groups and industry portfolios
# are built for different purposes, and several groups belong to two industries.
PRODUCERS = {
    "Animal": ["NoDur"], "Vegetable": ["NoDur"], "Food Products": ["NoDur"], "Minerals": ["Other"],
    "Fuels": ["Enrgy"], "Chemicals": ["Chems", "Hlth"], "Plastic or Rubber": ["Manuf"],
    "Hides and Skins": ["NoDur"], "Wood": ["Manuf"], "Textiles and Clothing": ["NoDur"],
    "Footwear": ["NoDur"], "Stone and Glass": ["Manuf"], "Metals": ["Manuf"],
    "Mach and Elec": ["BusEq", "Manuf"], "Transportation": ["Durbl", "Manuf"],
    "Miscellaneous": ["Durbl", "Other"]}
BUYERS = {
    "Animal": ["NoDur", "Shops"], "Vegetable": ["NoDur", "Shops"], "Food Products": ["Shops"],
    "Minerals": ["Manuf"], "Fuels": ["Enrgy", "Utils"], "Chemicals": ["Hlth", "Manuf"],
    "Plastic or Rubber": ["Manuf"], "Hides and Skins": ["Shops"], "Wood": ["Manuf", "Other"],
    "Textiles and Clothing": ["Shops"], "Footwear": ["Shops"], "Stone and Glass": ["Other"],
    "Metals": ["Manuf", "Durbl"], "Mach and Elec": ["BusEq", "Shops"],
    "Transportation": ["Durbl", "Shops"], "Miscellaneous": ["Shops"]}

DISCLAIMER = ("This is an analysis with stated assumptions, for learning. It is not a forecast and "
              "not investment advice.")


def default_heading(store, iso3):
    """The country-wide heading used for the starting scenario, or None.

    Where two country-wide headings name one country, the stored text does not settle
    whether they add up, so the larger one is used and both are shown.
    """
    headings = store.country_wide(iso3)
    return max(headings, key=lambda h: h["points"]) if headings else None


def starting_duty(store, iso3, points):
    """(heading or None, kind, points, basis). points=None uses the live country-wide heading."""
    if points is not None:
        return None, "additive", points, "rate you entered"
    heading = default_heading(store, iso3)
    if heading is None:
        return None, "additive", 0.0, "no live country-wide heading names this country"
    return heading, heading["kind"], heading["points"], "heading %s" % heading["htsno"]


def usable_rate(row):
    """(old rate in percent, which measure) preferring the applied trade-weighted average."""
    for field in ("ahs_weighted", "ahs_simple"):
        if row[field] is not None:
            return row[field], field
    return None, None


def excepted_groups(heading):
    """{product group: reason} that the heading's own action does not reach.

    The exception for section 232 goods covers articles of steel, aluminum and copper, which
    are nearly all of the WITS group Metals. It also covers vehicles and wood products, but
    the groups Transportation and Wood hold much else (aircraft, pulp, paper) and stay in.
    """
    number = SECTION_232_EXCEPTION.get(heading["program"]["id"]) if heading else None
    if number is None:
        return {}
    return {"Metals": "heading %s keeps steel, aluminum and copper goods out of this action; they pay "
                      "section 232 duties instead" % number}


def code_coverage(store, iso3, heading):
    """{product group: shares} of the heading's reach, from US imports by HTS code and notes 50 and 52.

    For each WITS group with code-level trade: cover_high, the share left once the lists that the
    code alone decides are taken out, and cover_low, the share left if every conditional list
    (civil aircraft, pharmaceutical use, USMCA) were met as well. {} when no trade is stored.
    """
    year = store.code_trade_year(iso3)
    if heading is None or year is None:
        return {}
    cache = getattr(store, "coverage_cache", None)        # the stored data never change while the app runs
    key = (iso3, year, heading["htsno"])
    if cache is not None and key in cache:
        return cache[key]
    out = {}
    for group, trade, listed, conditional in store.book.exempt_trade(iso3, year, heading["htsno"]):
        if trade > 0:
            high = 1 - listed / trade
            out[group] = {"cover_high": high, "cover_low": max(0.0, high - conditional / trade),
                          "code_trade": trade, "code_year": year}
    if cache is not None:
        cache[key] = out
    return out


def build_groups(table, kind, points, excepted=None, cover=None):
    """(groups for the model, [(group, reason)] left out). cover: code_coverage, by group."""
    excepted, cover = excepted or {}, cover or {}
    groups, skipped = [], []
    for row in table.products():
        rate, measure = usable_rate(row)
        if row["group"] in excepted:
            skipped.append((row["group"], excepted[row["group"]]))
        elif not row["import_kusd"]:
            skipped.append((row["group"], "no trade reported"))
        elif rate is None:
            skipped.append((row["group"], "no tariff average reported"))
        else:
            extra = impact.effective_extra(points, kind, rate)
            groups.append({"group": row["group"], "imports": row["import_kusd"] * 1000,
                           "old_rate": rate / 100, "extra_rate": extra / 100,
                           "extra_points": extra, "measure": measure, **cover.get(row["group"], {})})
    return groups, skipped


def total_sales(table):
    """Dollars over every product group, whether or not the scenario reaches it."""
    return 1000 * sum(row["import_kusd"] or 0.0 for row in table.products())


def run(groups, ranges, draws):
    per_group = []
    for g in groups:
        effect = impact.central([g], ranges)
        per_group.append(dict(g, **effect))
    per_group.sort(key=lambda g: -g["lost_sales"])
    before = sum(g["imports"] for g in groups)
    return {"groups": per_group, "before": before, "central": impact.central(groups, ranges),
            "band": impact.simulate(groups, ranges, draws=draws),
            "sensitivity": impact.sensitivity(groups, ranges),
            "assumptions": impact.describe(ranges)}


def exposure_by_industry(import_run, export_run):
    """Dollar amounts touching each US industry, through three channels. No sign is put on shares."""
    table = {}

    def add(mapping, group, amount, channel):
        industries = mapping[group]
        for name in industries:                      # shared groups are split equally
            row = table.setdefault(name, {"buyer_cost": 0.0, "protected_sales": 0.0,
                                          "lost_exports": 0.0})
            row[channel] += amount / len(industries)

    for g in (import_run or {}).get("groups", []):
        add(BUYERS, g["group"], g["buyer_cost"], "buyer_cost")
        add(PRODUCERS, g["group"], g["lost_sales"], "protected_sales")
    for g in (export_run or {}).get("groups", []):
        add(PRODUCERS, g["group"], g["lost_sales"], "lost_exports")
    rows = [dict(v, industry=k) for k, v in table.items()]
    return sorted(rows, key=lambda r: -(r["buyer_cost"] + r["protected_sales"] + r["lost_exports"]))


def analyse(store, iso3, points=None, retaliation=0.0, draws=4000):
    """Scenario for one country. points=None uses the live country-wide heading."""
    heading, kind, points, basis = starting_duty(store, iso3, points)
    out = {"iso3": iso3, "kind": kind, "points": points, "basis": basis, "heading": heading,
           "exceptions": named_exceptions(store, iso3) if heading else [],
           "other_headings": [h for h in store.country_wide(iso3) if h is not heading],
           "retaliation": retaliation, "imports": None, "exports": None, "problems": [],
           "disclaimer": DISCLAIMER, "exposure_share_gdp": None, "lost_share_gdp": None,
           "code_level": None, "coverage_basis": None}
    if iso3 == US:
        out["problems"].append("The United States does not charge tariffs on itself.")
        return dict(out, industries=[])

    inbound, outbound = store.table(US, iso3), store.table(iso3, US)
    if inbound is not None and inbound.has_rates:
        listed_by = default_heading(store, iso3)
        out["coverage_basis"] = listed_by
        cover = code_coverage(store, iso3, listed_by)
        out["code_level"] = next(iter(cover.values()))["code_year"] if cover else None
        groups, skipped = build_groups(inbound, kind, points, excepted_groups(heading), cover)
        out["imports"] = dict(run(groups, impact.US_IMPORTS, draws), skipped=skipped,
                              citation=store.citation(inbound))
        gdp = store.economy_figure(iso3, "gdp_usd")
        if gdp:
            out["exposure_share_gdp"] = total_sales(inbound) / gdp["value"]
            out["lost_share_gdp"] = out["imports"]["central"]["lost_sales"] / gdp["value"]
            out["gdp"] = gdp
    else:
        out["problems"].append("US imports side not calculated: %s." % store.gap(US, iso3))
    if outbound is not None and outbound.has_rates:
        groups, skipped = build_groups(outbound, "additive", retaliation)
        out["exports"] = dict(run(groups, impact.US_EXPORTS, draws), skipped=skipped,
                              citation=store.citation(outbound))
    else:
        out["problems"].append("US exports side not calculated: %s." % store.gap(iso3, US))
    out["industries"] = exposure_by_industry(out["imports"], out["exports"])
    return out

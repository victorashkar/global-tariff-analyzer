"""Every country under the same question: how much of its trade with the US is exposed?"""
from . import analysis, impact
from .customs.stacking import named_exceptions
from .store import US

ORDERS = {"lost_sales": "sales lost, dollars", "lost_share": "sales lost, share of GDP",
          "exposure": "sales to the US, share of GDP", "points": "extra duty, points",
          "name": "name"}


def row_for(store, iso3, points=None):
    """One country's line; `missing` says why there is no result."""
    heading, kind, duty, basis = analysis.starting_duty(store, iso3, points)
    row = {"iso3": iso3, "name": store.name(iso3), "kind": kind, "points": duty, "basis": basis, "before": None,
           "lost_sales": None, "lost_share": None, "exposure": None, "missing": "",
           "exceptions": [h["htsno"] for h in named_exceptions(store, iso3)] if heading else []}
    table = store.table(US, iso3)
    if table is None or not table.has_rates:
        return dict(row, missing=store.gap(US, iso3))
    cover = analysis.code_coverage(store, iso3, analysis.default_heading(store, iso3))
    claims = store.usmca_recent(iso3, analysis.CLAIMS_OFF_LISTS, analysis.SCENARIO_WINDOW)
    if cover and claims:                         # Canada and Mexico: as on the country page
        cover = analysis.with_claims(cover, claims, analysis.CLAIMS_OFF_LISTS)
    groups, _ = analysis.build_groups(table, kind, duty, analysis.excepted_groups(heading), cover)
    row["before"] = analysis.total_sales(table)
    row["lost_sales"] = impact.central(groups, impact.US_IMPORTS)["lost_sales"]
    gdp = store.economy_figure(iso3, "gdp_usd")
    if gdp:
        row["lost_share"] = row["lost_sales"] / gdp["value"]
        row["exposure"] = row["before"] / gdp["value"]
    return row


def rank(store, order="lost_sales", points=None):
    """(rows with a value, largest first; rows without one). Ordering by name runs from A to Z."""
    rows = [row_for(store, iso3, points) for iso3 in store.countries if iso3 != US]
    have = [r for r in rows if not r["missing"] and r[order] is not None]
    lack = [dict(r, missing=r["missing"] or "no GDP figure") for r in rows if r["missing"] or r[order] is None]
    key = (lambda r: r["name"]) if order == "name" else (lambda r: (-r[order], r["name"]))
    return sorted(have, key=key), sorted(lack, key=lambda r: r["name"])

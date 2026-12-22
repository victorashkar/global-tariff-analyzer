"""Two countries side by side: the figures the Two countries page shows, also used by the question box.

    rate(store, reporter, partner, group)   one WITS average, with its year and the reason when there is none
    profile(store, iso3)                    one country's column of the page
    group_rows(store, codes)                the ordinary US rate on both, product group by product group

A product group's rate is the applied trade-weighted average, or the simple one where WITS has no weighted figure
(analysis.usable_rate). Without a group it is the all-products applied trade-weighted average.
"""
from . import analysis, ranking, structure
from .store import US, WORLD

MEASURES = {"ahs_weighted": "applied, trade-weighted", "ahs_simple": "applied, simple average"}


def rate(store, reporter, partner, group=None):
    """{"value", "measure", "period", "why", "group", "table"}: the rate reporter charges on partner's goods."""
    table, gap = store.table(reporter, partner), store.gap(reporter, partner)
    found = {"value": None, "measure": None, "period": None, "why": gap, "group": group or "All Products",
             "table": None if gap else table}
    if gap:
        return found
    if group is None:
        value, measure = table.total["ahs_weighted"], "ahs_weighted"
    else:
        row = table.rows.get(group)
        value, measure = analysis.usable_rate(row) if row else (None, None)
        if value is None:
            return dict(found, why="no average is published for %s" % group)
    return dict(found, value=value, measure=measure, period=table.year)


def profile(store, iso3):
    """The figures of one country that the side-by-side page shows, each with its reason when missing."""
    charged = store.table(iso3, WORLD)
    index = structure.summary(structure.weighted_rates(charged)) if charged else None
    return {"iso3": iso3, "name": store.name(iso3), "line": ranking.row_for(store, iso3),
            "headings": store.country_wide(iso3), "gdp": store.economy_figure(iso3, "gdp_usd"),
            "index": index, "charged": rate(store, iso3, WORLD), "on_us": rate(store, iso3, US),
            "ordinary": rate(store, US, iso3)}


def group_rows(store, codes):
    """[(group, rate of the first, rate of the second, imports from the first, from the second)] in dollars,
    for the producing groups both have a rate in; [] when either has no US import table."""
    tables = [store.table(US, code) for code in codes]
    rows = []
    if all(tables):
        for group in tables[0].rows:
            both = [t.rows.get(group) for t in tables]
            if group in analysis.PRODUCERS and all(both):
                rows.append((group, *[analysis.usable_rate(r)[0] for r in both],
                             *[(r["import_kusd"] or 0) * 1000 for r in both]))
    return rows

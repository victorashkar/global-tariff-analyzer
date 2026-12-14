"""Trade-flow lines for the map: one line from each partner to the US, from the IMF's recorded imports.

The figures are those of the US imports page (recorded.shift), so a line and that page's row always agree.

    width (px)   = MAX_WIDTH * imports from the partner in the chosen year / imports from the largest partner
    change (%)   = (imports in the chosen year - imports in the year compared with) / imports in that year * 100

The width is linear in dollars, so a line half as wide carries half the imports. The colour is one of five classes of
the change. A partner with no IMF figure for the chosen year gets no line, and the reason instead.
"""
from .. import recorded
from ..store import US

MAX_WIDTH = 14.0   # pixels, the largest partner of the chosen year

# Upper bounds of the change classes (%), and the classes from the largest fall to the largest rise. Red falls and
# blue rises (ColorBrewer RdBu, readable with red-green colour blindness); grey within 5% either way.
CUTS = (-20.0, -5.0, 5.0, 20.0)
CLASSES = (
    {"label": "fell more than 20%", "colour": "#b2182b"},
    {"label": "fell 5% to 20%", "colour": "#ef8a62"},
    {"label": "within 5% either way", "colour": "#8c8c8c"},
    {"label": "rose 5% to 20%", "colour": "#67a9cf"},
    {"label": "rose more than 20%", "colour": "#2166ac"},
)
NO_CHANGE = {"label": "no figure for the earlier year", "colour": "#4d4d4d"}


def change_class(pct):
    """The index of the class of a change in percent: -20% falls in "fell 5% to 20%", +5% in "within 5%"."""
    if pct is None:
        return None
    if pct < CUTS[0]:
        return 0
    if pct < CUTS[1]:
        return 1
    if pct <= CUTS[2]:
        return 2
    if pct <= CUTS[3]:
        return 3
    return 4


def _why(store, iso3, latest):
    if iso3 == US:
        return "every line ends here: these are US imports"
    years = store.us_imports.get(iso3)
    if not years:
        return "the IMF publishes no US imports from it (IMTS has no series for this partner)"
    if latest not in years:
        return "the IMF publishes no US imports from it for %d" % latest
    return "the US recorded no imports from it in %d" % latest


def build(store, base, latest):
    """Lines keyed by the numeric country code of the map's shapes. Raises recorded.YearError for bad years."""
    result = recorded.shift(store, base, latest)
    rows = {r["iso3"]: r for r in result["rows"]}
    largest = max(result["rows"], key=lambda r: r["after"])
    countries = {}
    for iso3, country in store.countries.items():
        entry = {"iso3": iso3, "name": country["name"]}
        r = rows.get(iso3)
        if r is None and iso3 != US and latest in store.us_imports.get(iso3, {}):
            # A figure for the chosen year but none for the earlier one: a line with no change colour.
            imports = store.us_imports[iso3][latest]
            r = {"after": imports, "before": None, "change_pct": None}
        if r is None or r["after"] <= 0:
            entry.update(imports=None, why=_why(store, iso3, latest))
        else:
            entry.update(imports=r["after"], before=r["before"], change_pct=r["change_pct"],
                         width=round(MAX_WIDTH * r["after"] / largest["after"], 4),
                         change_class=change_class(r["change_pct"]))
        countries[country["numeric"]] = entry
    return {"year": latest, "base": base, "max_width": MAX_WIDTH,
            "largest": {"iso3": largest["iso3"], "name": largest["name"], "imports": largest["after"]},
            "classes": list(CLASSES), "no_change": NO_CHANGE,
            "source": store.manifest["imf"]["source"], "url": store.manifest["imf"]["url"],
            "retrieved": store.manifest["imf"]["retrieved"], "countries": countries}

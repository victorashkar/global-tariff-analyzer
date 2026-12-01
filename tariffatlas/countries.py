"""Joining three code systems: map shapes (ISO numeric), WITS codes and ISO alpha-3."""
from .sources.wits import WITS_TO_ISO

# WITS files these two under an older or residual code.
NUMERIC_TO_WITS = {"158": "OAS", "688": "SER"}
# On the map but not an economy in WITS. Shown as "no data", never filled in.
NOT_IN_WITS = {"850": "VIR", "630": "PRI", "832": "JEY", "831": "GGY", "833": "IMN",
               "438": "LIE", "663": "MAF", "248": "ALA"}
EU_MEMBERS = frozenset(
    "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD "
    "POL PRT ROU SVK SVN ESP SWE".split())
NOTES = {
    "TWN": "WITS has no entry named Taiwan. Trade values come from its residual code "
           "'Other Asia, nes' (OAS); WITS publishes no tariff averages under it.",
    "SRB": "WITS files Serbia under the older code SER.",
}


def build_registry(map_shapes, wits_countries, latest_years):
    """One row per map shape that has an ISO code.

    map_shapes: [(numeric, name)]; wits_countries: {numeric: (code, name)};
    latest_years: {wits code: year}.
    """
    by_code = {code for code, _ in wits_countries.values()}
    rows = []
    for numeric, name in map_shapes:
        if not numeric:
            continue
        code = NUMERIC_TO_WITS.get(numeric) or wits_countries.get(numeric, (None,))[0]
        if code is not None and code not in by_code:
            code = None
        iso3 = WITS_TO_ISO.get(code, code) or NOT_IN_WITS.get(numeric)
        if iso3 is None:
            continue
        rows.append({"iso3": iso3, "numeric": numeric, "name": name,
                     "wits_code": code or "", "wits_year": latest_years.get(code, "")})
    # A territory can share its state's code (Ashmore and Cartier Is. is also 036, Australia).
    # The shape whose name WITS uses wins; otherwise the first one.
    chosen = {}
    for row in rows:
        official = wits_countries.get(row["numeric"], ("", ""))[1]
        if row["iso3"] not in chosen or row["name"] == official:
            chosen[row["iso3"]] = row
    return sorted(chosen.values(), key=lambda r: r["iso3"])

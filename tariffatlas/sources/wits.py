"""World Bank WITS: applied (AHS) and MFN tariff averages by product group, the share of
duty-free lines, and bound rates.

The country-profile pages publish, per reporter, partner and year, one table with
import value, tariff averages and the share of duty-free tariff lines for 21 product
groups. The table is embedded in the page as JavaScript arrays, which is what
`parse_profile` reads.

AHS = effectively applied rate: the lowest rate a reporter has on file for that
partner, so trade agreements are included. MFN = the rate for WTO members without
an agreement. Neither includes the extra US duties of HTS chapter 99.

Bound rates (the ceilings a WTO member has committed to) are not on the profile pages.
WITS computes their simple average and the share of lines that are bound (binding
coverage) from the WTO's IDB and CTS databases, and the World Bank publishes them, with
the MFN simple average on the same lines and year, as World Development Indicators for
three groups: all products, manufactured products and primary products. `parse_bound`
reads those series. No public WITS table without an account gives a trade-weighted bound
average or the 21 product groups for bound rates, so neither is stored.
"""
import json
import re

from defusedxml import ElementTree

from . import http

BASE = "https://wits.worldbank.org"
COUNTRIES_URL = BASE + "/API/V1/wits/datasource/tradestats-tariff/country/ALL"
AVAILABILITY_URL = (BASE + "/API/V1/wits/datasource/tradestats-tariff/dataavailability"
                    "/country/ALL/indicator/all")
NS = "{http://wits.worldbank.org}"

# Column headings as printed on the page -> our field name.
COLUMNS = {
    "Import (US$ Thousand)": "import_kusd",
    "AHS Simple Average (%)": "ahs_simple",
    "AHS Weighted Average (%)": "ahs_weighted",
    "MFN Simple Average (%)": "mfn_simple",
    "MFN Weighted Average (%)": "mfn_weighted",
    # Share of the group's tariff lines whose rate is zero, in percent of its lines.
    "MFN Duty Free Tariff Lines Share (%)": "mfn_duty_free_share",
    "AHS Duty Free Tariff Lines Share (%)": "ahs_duty_free_share",
}
# Four groups slice the same trade by stage of processing; the other sixteen by product.
STAGE_GROUPS = ("Capital goods", "Consumer goods", "Intermediate goods", "Raw materials")
TOTAL_GROUP = "All Products"
PRODUCT_GROUPS = (
    "Animal", "Vegetable", "Food Products", "Minerals", "Fuels", "Chemicals",
    "Plastic or Rubber", "Hides and Skins", "Wood", "Textiles and Clothing", "Footwear",
    "Stone and Glass", "Metals", "Mach and Elec", "Transportation", "Miscellaneous")

# WITS keeps some old codes. Ours are the current ISO 3166 codes.
WITS_TO_ISO = {"ROM": "ROU", "ZAR": "COD", "TMP": "TLS", "SUD": "SDN", "SER": "SRB",
               "MNT": "MNE", "OAS": "TWN"}


def profile_url(reporter, year, partner):
    return "%s/CountryProfile/en/Country/%s/Year/%s/TradeFlow/Import/Partner/%s/Product/all-groups" % (
        BASE, reporter, year, partner)


def to_number(text):
    """A WITS cell: blank means "not reported", which is not the same as zero."""
    text = (text or "").replace(",", "").strip()
    return float(text) if text else None


def parse_profile(html):
    """Return one dict per product group; [] when the page has no table rows."""
    arrays = {name: json.loads("[%s]" % body)
              for name, body in re.findall(r"var (col\d+) =\s*\[(.*?)\];", html, re.S)}
    headings = dict(re.findall(r"\{ ?text: ?'([^']+)', ?datafield: ?'(col\d+)'", html))
    groups = arrays.get("col0", [])
    rows = []
    for i, group in enumerate(groups):
        row = {"group": group}
        for heading, field in COLUMNS.items():
            column = arrays.get(headings.get(heading), [])
            if len(column) != len(groups):
                raise ValueError("WITS column %r is missing or misaligned" % heading)
            row[field] = to_number(column[i])
        rows.append(row)
    return rows


def parse_countries(xml):
    """{numeric code: (wits code, name)} for single economies (not country groups)."""
    out = {}
    for node in ElementTree.fromstring(xml).iter(NS + "country"):
        if node.get("isgroup") == "No":
            out[node.get("countrycode")] = (node.find(NS + "iso3Code").text.strip(),
                                            node.find(NS + "name").text.strip())
    return out


def parse_latest_years(xml):
    """{wits code: most recent year with tariff data}."""
    latest = {}
    for node in ElementTree.fromstring(xml).iter(NS + "reporter"):
        code, year = node.get("iso3Code"), int(node.find(NS + "year").text)
        latest[code] = max(year, latest.get(code, 0))
    return latest


def fetch_profile(reporter, year, partner, **kwargs):
    return parse_profile(http.get_text(profile_url(reporter, year, partner), **kwargs))


# Bound rates: World Development Indicators computed with WITS (UNCTAD TRAINS, WTO IDB and CTS).
BOUND_GROUPS = {"All Products": "MRCH", "Manufactured products": "MANF", "Primary products": "TCOM"}
BOUND_SERIES = {
    "bound_simple": "TM.TAX.%s.BR.ZS",        # bound rate, simple mean over the bound lines (%)
    "bound_lines_share": "TM.TAX.%s.BC.ZS",   # binding coverage: bound lines in percent of all lines
    "mfn_simple": "TM.TAX.%s.SM.FN.ZS",       # MFN applied rate, simple mean (%)
}
BOUND_PAGE = "https://data.worldbank.org/indicator/TM.TAX.MRCH.BR.ZS"


def bound_url(indicator):
    return ("https://api.worldbank.org/v2/country/all/indicator/%s"
            "?format=json&per_page=20000&date=1988:2026" % indicator)


def bound_indicators():
    """[(product group, field, World Bank indicator code)] for every series `bound_rows` needs."""
    return [(group, field, pattern % code) for group, code in BOUND_GROUPS.items()
            for field, pattern in BOUND_SERIES.items()]


def parse_bound(text):
    """{(iso3, year): value} of one indicator; years with no value are left out, not read as zero."""
    payload = json.loads(text)
    if len(payload) < 2 or payload[0].get("pages", 1) != 1:
        raise ValueError("unexpected World Bank answer: %s" % str(payload[:1])[:200])
    return {(r["countryiso3code"], int(r["date"])): float(r["value"])
            for r in payload[1] if r["value"] is not None and r["countryiso3code"]}


def bound_rows(series, reporters):
    """One row per reporter and group: the latest year with a bound average, and the binding coverage and MFN
    simple average of that same year (None when that year has none, so bound and applied are never compared
    across years). series is {(group, field): {(iso3, year): value}}. Reporters with no bound average in any
    year (non-members of the WTO, or no schedule in the IDB) get no row."""
    rows = []
    for iso3 in reporters:
        for group in BOUND_GROUPS:
            bound = series[group, "bound_simple"]
            years = [year for (iso, year) in bound if iso == iso3]
            if not years:
                continue
            year = max(years)
            rows.append({"reporter": iso3, "product_group": group, "year": year,
                         "bound_simple": bound[iso3, year],
                         "bound_lines_share": series[group, "bound_lines_share"].get((iso3, year)),
                         "mfn_simple": series[group, "mfn_simple"].get((iso3, year))})
    return rows


def fetch_bound(reporters, **kwargs):
    series = {(group, field): parse_bound(http.get_text(bound_url(code), **kwargs))
              for group, field, code in bound_indicators()}
    return bound_rows(series, reporters)

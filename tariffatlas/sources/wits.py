"""World Bank WITS: applied (AHS) and MFN tariff averages by product group.

The country-profile pages publish, per reporter, partner and year, one table with
import value and tariff averages for 21 product groups. The table is embedded in
the page as JavaScript arrays, which is what `parse_profile` reads.

AHS = effectively applied rate: the lowest rate a reporter has on file for that
partner, so trade agreements are included. MFN = the rate for WTO members without
an agreement. Neither includes the extra US duties of HTS chapter 99.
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

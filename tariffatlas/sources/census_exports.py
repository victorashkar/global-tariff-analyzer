"""US Census Bureau: US exports by 10-digit Schedule B number and country of destination, from the monthly U.S. Exports
of Domestic and Foreign Merchandise files (EXDB).

Why. The EU's notices against US goods print 8-digit lines of the EU's Combined Nomenclature (CN). The dbt mart
partner_measures_on_us splits each listed 6-digit code between its CN lines by each member's own imports from the US
(Eurostat): the partner side. The US side is Schedule B, the Census Bureau's export classification: the same six HS
digits, then four national digits of its own. A US exporter files every shipment under a Schedule B number, so the
share of a code that falls under the listed lines, read off Schedule B, is the figure an exporter can check against
their own declarations. The two sides record the same trade at two borders, in two months (a ship that leaves in
December lands in January) and at two values (FOB at the US port, CIF at the EU's), so they need not agree.

Where the data come from. Census's international trade API wants a key (an unkeyed call is redirected to its
"missing key" page, checked again on 2026-12-17). The same figures are in the monthly export files, free with no key
(MONTHLY_FILE, listed on PAGE): a zip of about 150 MB whose EXP_DETL.TXT has one fixed-width line (FIELDS, from the
layout Documentation/EXP_DETL.lay in the zip and LAYOUT) per domestic-or-foreign code, 10-digit Schedule B number,
country and district of exportation, with the month's values and the year's to date. December's file holds the whole
year to date. "Domestic" goods were grown, produced or manufactured in the US (or enhanced there); "foreign" goods are
re-exports of goods that entered the US and leave in the same condition. Both are US exports, and Census's total
exports (the figure UN Comtrade carries as US exports) are their sum, so both are kept here.

`detail` reads the lines of chosen destinations, `by_line` sums them by 8-digit Schedule B line and `by_code` by
6-digit code; both are stored (EXPORTS_SB8 and EXPORTS_HS6 under data/census/), and a dbt test holds the 8-digit lines
of each destination and code to the 6-digit totals to the dollar. CONCORD.TXT in the same zip describes every
10-digit number (`concordance`), which the seed schedule_b_cn_lines quotes.
"""
import zipfile

from . import http

MONTHLY_FILE = "https://www.census.gov/trade/downloads/%(year)d/Merch/ex_m/EXDB%(yy)02d%(month)02d.ZIP"
PAGE = "https://www.census.gov/foreign-trade/data/EXDB.html"
LAYOUT = "https://www.census.gov/foreign-trade/reference/products/layouts/exdb.html"
DETAIL = "EXP_DETL.TXT"
CONCORD = "CONCORD.TXT"
# The year stored is all of 2025: the December file's year to date.
YEAR, MONTH = 2025, 12

# Positions of EXP_DETL.TXT, counted from 1 as Documentation/EXP_DETL.lay prints them.
FIELDS = {"df": (1, 1), "commodity": (2, 11), "cty_code": (12, 15), "district": (16, 17), "year": (18, 21),
          "month": (22, 23), "all_val_yr": (219, 233)}
CONCORD_FIELDS = {"commodity": (1, 10), "descriptn": (11, 160)}
# 1 domestic, 2 foreign (re-exports), as the layout's "Domestic or Foreign Code".
KINDS = {"1": "domestic", "2": "foreign"}

# Census country codes (Schedule C, COUNTRY.TXT in the zip) of the 27 EU members, in the order of wto.EU.
DESTINATIONS = {"AUT": "4330", "BEL": "4231", "BGR": "4870", "HRV": "4791", "CYP": "4910", "CZE": "4351",
                "DNK": "4099", "EST": "4470", "FIN": "4050", "FRA": "4279", "DEU": "4280", "GRC": "4840",
                "HUN": "4370", "IRL": "4190", "ITA": "4759", "LVA": "4490", "LTU": "4510", "LUX": "4239",
                "MLT": "4730", "NLD": "4210", "POL": "4550", "PRT": "4710", "ROU": "4850", "SVK": "4359",
                "SVN": "4792", "ESP": "4700", "SWE": "4010"}

EXPORTS_SB8 = "exports_sb8.csv"
EXPORTS_HS6 = "exports_hs6.csv"
LINE_FIELDS = ["partner", "year", "sb8", "hs6", "value_usd"]
CODE_FIELDS = ["partner", "year", "hs6", "value_usd"]


class CensusExportError(http.FetchError):
    """A monthly export file could not be read as the layout says."""


def monthly_url(year, month):
    return MONTHLY_FILE % {"year": year, "yy": year % 100, "month": month}


def fetch(year, month, cache):
    """The path of one month's zip, downloaded once into cache (a directory) and kept there."""
    path = cache / ("EXDB%02d%02d.ZIP" % (year % 100, month))
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        path.write_bytes(http.get(monthly_url(year, month), timeout=1800, retries=2))
    return path


def zipped_lines(archive, wanted, countries=None):
    """The lines of one text file of a monthly zip (its name in any case), one at a time, as text. countries (Census
    country codes) keeps only the lines of EXP_DETL.TXT whose country is one of them, picked out before decoding."""
    first, last = FIELDS["cty_code"]
    places = None if countries is None else {c.encode() for c in countries}
    with zipfile.ZipFile(archive) as zipped:
        name = next((n for n in zipped.namelist() if n.upper() == wanted), None)
        if name is None:
            raise CensusExportError("the monthly file has no %s" % wanted)
        with zipped.open(name) as handle:
            for raw in handle:
                if places is None or raw[first - 1:last] in places:
                    yield raw.decode("latin-1").rstrip("\r\n")


def _cut(line, fields, name):
    first, last = fields[name]
    return line[first - 1:last].strip()


def detail(lines, destinations=DESTINATIONS, year=YEAR, month=MONTH):
    """[{partner, commodity, kind, district, value_usd}] of the lines of EXP_DETL.TXT whose country is one of
    destinations ({iso3: Census code}): the year's exports to date in whole dollars. A short line, a line of another
    year or month, a code that is not 10 digits or a domestic-or-foreign code the layout does not define raises
    CensusExportError: the layout has changed or the file is not the one asked for, and nothing should be guessed."""
    by_country = {code: iso3 for iso3, code in destinations.items()}
    out = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        cty = _cut(line, FIELDS, "cty_code")
        if cty not in by_country:
            continue
        if len(line) < FIELDS["all_val_yr"][1]:
            raise CensusExportError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL,
                                                                                                len(line)))
        when = (int(_cut(line, FIELDS, "year")), int(_cut(line, FIELDS, "month")))
        if when != (year, month):
            raise CensusExportError("line %d is of %d-%02d, not %d-%02d" % ((number,) + when + (year, month)))
        commodity, kind = _cut(line, FIELDS, "commodity"), _cut(line, FIELDS, "df")
        if len(commodity) != 10 or not commodity.isdigit():
            raise CensusExportError("line %d has Schedule B number %r, not 10 digits" % (number, commodity))
        if kind not in KINDS:
            raise CensusExportError("line %d has domestic-or-foreign code %r" % (number, kind))
        out.append({"partner": by_country[cty], "commodity": commodity, "kind": KINDS[kind],
                    "district": _cut(line, FIELDS, "district"), "value_usd": int(_cut(line, FIELDS, "all_val_yr"))})
    return out


def _summed(rows, digits, column, year):
    sums = {}
    for r in rows:
        key = (r["partner"], r["commodity"][:digits])
        sums[key] = sums.get(key, 0) + r["value_usd"]
    return [dict({"partner": partner, "year": year, column: code}, hs6=code[:6], value_usd=value)
            for (partner, code), value in sorted(sums.items()) if value > 0]


def by_line(rows, year=YEAR):
    """[row of LINE_FIELDS]: detail rows summed over domestic and foreign goods, districts and the last two digits, one
    row per destination and 8-digit Schedule B line with exports above 0, sorted."""
    return _summed(rows, 8, "sb8", year)


def by_code(rows, year=YEAR):
    """[row of CODE_FIELDS]: detail rows summed to 6-digit HS code per destination, straight from the 10-digit
    numbers (not from by_line), codes above 0, sorted. Census's own 6-digit totals, which the 8-digit lines must add
    up to."""
    return _summed(rows, 6, "hs6", year)


def concordance(lines):
    """{10-digit Schedule B number: its description} from CONCORD.TXT."""
    out = {}
    for line in lines:
        if line.strip():
            out[_cut(line, CONCORD_FIELDS, "commodity")] = _cut(line, CONCORD_FIELDS, "descriptn")
    return out

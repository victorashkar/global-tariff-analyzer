"""Eurostat's Comext: each EU member's imports from the United States by 8-digit line of the Combined Nomenclature.

The EU's notices against US goods (sources/wto.py) list 8-digit CN lines. US exports are known by 6-digit HS code
only (UN Comtrade), so matching the lists to them at 6 digits counts a whole code as listed when one of its lines is:
an upper bound. Comext gives what each member imported from the US under every CN line, which shows how a code's
trade divides between its listed and unlisted lines.

The data are Comext's dataset DS-045409 ("EU trade since 1988 by HS2-4-6 and CN8"), asked through Eurostat's public
SDMX 2.1 API, no key needed: one call per member for the year, flow 1 (imports), partner US, indicator
VALUE_IN_EUROS, as SDMX-CSV. The answer holds every level of the nomenclature (chapters, headings, HS codes, CN lines
and the total); only the 8-digit lines are kept. A line whose code ends in X (such as 03XXXXXX) is trade Eurostat
keeps confidential, given only by chapter: it is counted apart and matched to nothing.

Values are in euros at the member's border (CIF), as the member declares them; the partner of an import from outside
the EU is the country of origin. Only the split of each code between its lines is used, so the currency and the
valuation cancel out.
"""
import csv
import io

from . import http

DATASET = "DS-045409"
API = "https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/data/"
QUERY = API + DATASET + "/A.%s.US..1.VALUE_IN_EUROS?startPeriod=%d&endPeriod=%d&format=SDMX-CSV"
# Comext's reporter codes for the 27 members (ISO 3166 alpha-2, Greece as GR, not Eurostat's usual EL), in the order
# of wto.EU.
REPORTERS = {"AUT": "AT", "BEL": "BE", "BGR": "BG", "HRV": "HR", "CYP": "CY", "CZE": "CZ", "DNK": "DK", "EST": "EE",
             "FIN": "FI", "FRA": "FR", "DEU": "DE", "GRC": "GR", "HUN": "HU", "IRL": "IE", "ITA": "IT", "LVA": "LV",
             "LTU": "LT", "LUX": "LU", "MLT": "MT", "NLD": "NL", "POL": "PL", "PRT": "PT", "ROU": "RO", "SVK": "SK",
             "SVN": "SI", "ESP": "ES", "SWE": "SE"}
COLUMNS = ("freq", "reporter", "partner", "product", "flow", "indicators", "TIME_PERIOD", "OBS_VALUE")
FIELDS = ["partner", "year", "cn8", "hs6", "value_eur"]


def url(iso3, year):
    return QUERY % (REPORTERS[iso3], year, year)


def parse(text, iso3, year):
    """(lines, confidential_eur): [{partner, year, cn8, hs6, value_eur}] of the answer's 8-digit CN lines with a value
    above 0, sorted by line, and the euros of its confidential 8-digit lines. ValueError when the answer is not
    Comext's SDMX-CSV for this member, the US, imports and the year."""
    reader = csv.DictReader(io.StringIO(text))
    columns = reader.fieldnames or []
    if any(c not in columns for c in COLUMNS):
        raise ValueError("not an SDMX-CSV answer of %s (columns %s)" % (DATASET, columns))
    rows = list(reader)
    lines, confidential = {}, 0.0
    for r in rows:
        if (r["freq"], r["reporter"], r["partner"], r["flow"], r["indicators"], r["TIME_PERIOD"]) != (
                "A", REPORTERS[iso3], "US", "1", "VALUE_IN_EUROS", str(year)):
            raise ValueError("row of another series in the answer for %s %d: %s" % (iso3, year, r))
        code = r["product"]
        if len(code) != 8 or not r["OBS_VALUE"]:
            continue
        value = float(r["OBS_VALUE"])
        if not code.isdigit():
            confidential += value
        elif value > 0:
            lines[code] = lines.get(code, 0.0) + value
    out = [{"partner": iso3, "year": year, "cn8": code, "hs6": code[:6], "value_eur": round(value)}
           for code, value in sorted(lines.items())]
    return out, confidential


def fetch(iso3, year, get=http.get_text):
    """parse() of the member's answer for the year; FetchError when it cannot be read, ValueError when it holds no
    8-digit line (a year Eurostat has not published answers with no rows)."""
    lines, confidential = parse(get(url(iso3, year), timeout=180, retries=3, pause=1.0), iso3, year)
    if not lines:
        raise ValueError("no 8-digit CN line of %s's imports from the US in %d" % (iso3, year))
    return lines, confidential


# The labels of the CN lines: the codelist CXT_NC of the dataset's structure (every CN code since 1988, each with its
# English, French and German label; a code whose label changed joins its labels with the years each was in force,
# such as "Aerial filters and separators(2017-2500);Aerial filters and separators(2007-2016)"). One public call.
CODELIST = API[:-len("data/")] + "dataflow/ESTAT/" + DATASET + "/latest?references=descendants&detail=referencepartial"
NC_CODELIST = "CXT_NC"
_SDMX = {"s": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure",
         "c": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common"}
_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def labels(xml_bytes, digits=8):
    """{CN code of `digits` digits: its English label as the codelist prints it} from the dataflow's structure
    message; ValueError when the message holds no CN codelist."""
    from defusedxml import ElementTree
    root = ElementTree.fromstring(xml_bytes)
    for codelist in root.iter("{%s}Codelist" % _SDMX["s"]):
        if codelist.get("id") != NC_CODELIST:
            continue
        out = {}
        for code in codelist.findall("s:Code", _SDMX):
            key = code.get("id")
            if len(key) == digits and key.isdigit():
                english = [n.text for n in code.findall("c:Name", _SDMX) if n.get(_LANG) == "en"]
                out[key] = english[0] if english else ""
        return out
    raise ValueError("no codelist %s in the structure message" % NC_CODELIST)

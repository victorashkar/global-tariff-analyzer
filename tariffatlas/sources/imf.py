"""IMF International Trade in Goods (IMTS): what the US recorded importing from each partner, by year.

The WITS tables stop at 2023, before the duties of 2025. IMTS has the years after, so the app can show where US
imports really went, and it has Taiwan, which WITS lists with trade but without tariff averages.

The series is MG_CIF_USD ("imports of goods, CIF"). The US records imports at customs value, which leaves out
freight and insurance; the IMF figure for Taiwan in 2024 equals, to the dollar, the value UN Comtrade lists as FOB
for the same flow. So read these figures as customs value. OBS_VALUE is in US dollars: the series carries
SCALE="6", but the world total for 2024 is 3,267,388,705,988, which is the US total in dollars, not in millions.
"""
from defusedxml import ElementTree

from . import http

DATASET_URL = "https://data.imf.org/en/datasets/IMF.STA:IMTS"
API = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IMTS/"
INDICATOR = "MG_CIF_USD"
FIRST_YEAR = 2022
WORLD = "G001"
# IMF codes that differ from the ISO 3166 codes the app uses.
ALIASES = {"WBG": "PSE"}


def url(reporter="USA", first_year=FIRST_YEAR):
    """All partners of one reporter, yearly, from first_year on."""
    return "%s%s.%s..A?startPeriod=%d" % (API, reporter, INDICATOR, first_year)


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def parse(text):
    """{partner code: {year: dollars}}, with IMF partner codes mapped through ALIASES.

    Raises ValueError when the answer holds no series, so an error page is never stored as data.
    """
    root = ElementTree.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    out = {}
    for series in root.iter():
        if _local(series.tag) != "Series":
            continue
        if series.get("INDICATOR") != INDICATOR:
            raise ValueError("unexpected IMF indicator %r" % series.get("INDICATOR"))
        code = series.get("COUNTERPART_COUNTRY")
        values = {}
        for obs in series:
            if _local(obs.tag) == "Obs" and obs.get("OBS_VALUE") not in (None, "", "NaN"):
                values[int(obs.get("TIME_PERIOD"))] = float(obs.get("OBS_VALUE"))
        if values:
            out[ALIASES.get(code, code)] = values
    if not out:
        raise ValueError("the IMF answer holds no %s series" % INDICATOR)
    return out


def is_aggregate(code):
    """IMF region and residual codes (G001 World, G998 EU, TX598 Asia not specified...) are not countries."""
    return len(code) != 3


def fetch(**kwargs):
    return parse(http.get_text(url(), **kwargs))


# -- What the IMF says about its US figures -----------------------------------------------------------------------
#
# The IMF publishes no footnote per partner for US imports. What it does publish is in the data message itself:
# the attributes of the dataset, the indicator group, each series and each observation, whose codes are explained
# in the IMF's codelists. `series_notes` reads them from one answer for a few partners (NOTES_PARTNERS) and
# `code_text` the name and description of a code. scripts/refresh.py trade_notes stores both in data/imf/notes.json.
NOTES_PARTNERS = ("FJI", "PAN")
NOTES_YEAR = 2023
CODELIST = "https://api.imf.org/external/sdmx/2.1/codelist/IMF/%s"
# The attribute -> codelist of each coded attribute the notes explain.
CODELISTS = {"VALUATION": "CL_VALUATION", "OVERLAP": "CL_OVERLAP", "DERIVATION_TYPE": "CL_DERIVATION_TYPE"}


def notes_url(partners=NOTES_PARTNERS, year=NOTES_YEAR, reporter="USA"):
    return "%s%s.%s.%s.A?startPeriod=%d&endPeriod=%d" % (API, reporter, INDICATOR, "+".join(partners), year, year)


def series_notes(text):
    """{"dataset": {...}, "indicator": {...}, "series": {partner: {...}}} of one IMTS answer: the dataset's
    publisher, source citation and update date, the indicator group's name and valuation, and per series its
    methodology, overlap flag and the derivation type of its observations. ValueError when there is no series."""
    root = ElementTree.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    out = {"dataset": {}, "indicator": {}, "series": {}}
    for node in root.iter():
        tag = _local(node.tag)
        if tag == "DataSet":
            out["dataset"] = {k: node.get(k) for k in ("PUBLISHER", "SHORT_SOURCE_CITATION", "UPDATE_DATE")}
        elif tag == "Group" and node.get("INDICATOR") == INDICATOR:
            out["indicator"] = {k: node.get(k) for k in ("INDICATOR", "SERIES_NAME", "VALUATION", "UNIT")}
        elif tag == "Series":
            code = node.get("COUNTERPART_COUNTRY")
            out["series"][ALIASES.get(code, code)] = {
                "METHODOLOGY": node.get("METHODOLOGY"), "OVERLAP": node.get("OVERLAP"), "SCALE": node.get("SCALE"),
                "DERIVATION_TYPE": sorted({o.get("DERIVATION_TYPE") for o in node if _local(o.tag) == "Obs"})}
    if not out["series"]:
        raise ValueError("the IMF answer holds no series")
    return out


def code_text(text, code):
    """(name, description) of one code of an SDMX codelist message; ValueError when the code is not in it."""
    root = ElementTree.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    for node in root.iter():
        if _local(node.tag) == "Code" and node.get("id") == code:
            parts = {_local(child.tag): " ".join((child.text or "").split()) for child in node
                     if child.get("{http://www.w3.org/XML/1998/namespace}lang") in (None, "en")}
            return parts.get("Name", ""), parts.get("Description", "")
    raise ValueError("the codelist has no code %s" % code)


# -- Exchange rates ------------------------------------------------------------------------------------------------
#
# A bound duty per unit is printed in the member's own currency (Switzerland's in francs per 100 kg gross), and US
# export values are in dollars, so turning it into a percentage needs the year's rate. The WTO's guidelines for
# converting non ad valorem duties (TN/MA/20, 16 January 2007, paragraph 19) take "the annual average market exchange
# rate published in the International Financial Statistics (IFS) by the International Monetary Fund (IMF)". The IMF's
# Exchange Rates dataset (IMF.STA:ER, which feeds the IFS: its series carry IFS_FLAG="true") gives it as the indicator
# XDC_USD (national currency per US dollar) with the transformation PA_RT (period average): for Switzerland in 2025,
# 0.8313558333333335 francs per dollar.
EXCHANGE_DATASET_URL = "https://data.imf.org/en/datasets/IMF.STA:ER"
EXCHANGE_API = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,ER/"
EXCHANGE_INDICATOR = "XDC_USD"
EXCHANGE_AVERAGE = "PA_RT"


def exchange_rate_url(countries, first_year):
    """Yearly period-average rates (national currency per US dollar) of the countries (ISO codes), from first_year."""
    return "%s%s.%s.%s.A?startPeriod=%d" % (EXCHANGE_API, "+".join(countries), EXCHANGE_INDICATOR, EXCHANGE_AVERAGE,
                                           first_year)


def exchange_rates(text):
    """{(country, year): national currency per US dollar, period average} of one ER answer. ValueError when it holds
    another indicator or transformation, or no rate at all, so an error page is never stored as data."""
    root = ElementTree.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    out = {}
    for series in root.iter():
        if _local(series.tag) != "Series":
            continue
        if (series.get("INDICATOR"), series.get("TYPE_OF_TRANSFORMATION")) != (EXCHANGE_INDICATOR, EXCHANGE_AVERAGE):
            raise ValueError("unexpected IMF exchange rate series %s %s" % (series.get("INDICATOR"),
                                                                           series.get("TYPE_OF_TRANSFORMATION")))
        if series.get("FREQUENCY") != "A":
            raise ValueError("unexpected IMF exchange rate frequency %r" % series.get("FREQUENCY"))
        for obs in series:
            if _local(obs.tag) == "Obs" and obs.get("OBS_VALUE") not in (None, "", "NaN"):
                out[(series.get("COUNTRY"), int(obs.get("TIME_PERIOD")))] = float(obs.get("OBS_VALUE"))
    if not out:
        raise ValueError("the IMF answer holds no %s %s rate" % (EXCHANGE_INDICATOR, EXCHANGE_AVERAGE))
    return out


def fetch_exchange_rates(countries, first_year, **kwargs):
    return exchange_rates(http.get_text(exchange_rate_url(countries, first_year), **kwargs))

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

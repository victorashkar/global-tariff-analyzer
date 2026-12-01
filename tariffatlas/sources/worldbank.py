"""World Bank World Development Indicators: GDP and goods exports, for exposure ratios."""
import json

from . import http

INDICATORS = {"gdp_usd": "NY.GDP.MKTP.CD", "exports_usd": "TX.VAL.MRCH.CD.WT"}


def url(indicator):
    return ("https://api.worldbank.org/v2/country/all/indicator/%s"
            "?format=json&per_page=20000&date=2018:2026" % indicator)


def parse(text):
    """{(iso3, year): value} for observations that exist."""
    payload = json.loads(text)
    if len(payload) < 2 or payload[0].get("pages", 1) != 1:
        raise ValueError("unexpected World Bank answer: %s" % str(payload[:1])[:200])
    return {(r["countryiso3code"], int(r["date"])): r["value"]
            for r in payload[1] if r["value"] is not None and r["countryiso3code"]}


def fetch(**kwargs):
    return {name: parse(http.get_text(url(code), **kwargs)) for name, code in INDICATORS.items()}

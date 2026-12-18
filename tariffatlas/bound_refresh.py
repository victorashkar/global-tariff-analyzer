"""The steps of `scripts/refresh.py bound_lines` and of the Airflow task of the same name.

1. `lines`: every tariff line of the Schedules in SCHEDULES with its final bound duty, from the WTO's Consolidated
   Tariff Schedules (sources/cts.py), written to data/wto/bound_lines.csv.
2. `editions`: the HS edition each Schedule is printed in, from the head of its CTS page, written to
   data/wto/bound_editions.csv. The PySpark job and the dbt mart walk a Schedule's codes from that edition to HS2022
   (the WCO's correlation tables, sources/hs_correlation.py), so the US exports under codes it does not print find
   their lines.
3. `exports`: US exports by 6-digit HS code in wto_refresh.EXPORT_YEAR to the places of those Schedules that
   data/wto/us_exports_hs6.csv does not already hold (it holds the 27 EU members, for the WTO notices), written to
   data/wto/us_exports_bound_hs6.csv. A place's purchases from the US are the weights of its trade-weighted bound
   average (tariffatlas/spark/bound_rates.py).

A Schedule or a place that cannot be read stops the step before anything is written over.
"""
import csv
from pathlib import Path

from . import trade_refresh, wto_refresh
from .sources import comtrade, cts, http, wto

LINES = "bound_lines.csv"
EDITIONS = "bound_editions.csv"
EXPORTS = "us_exports_bound_hs6.csv"
# The Schedules read, by the member's name in the CTS pages' addresses, with the code their lines are stored under
# and the places on the map they apply to. The EU's Schedule binds all 27 members. The United Kingdom's own Schedule
# is not in the CTS yet (its pages have no rows), so it is not here.
SCHEDULES = {
    "european-union": ("EUN", tuple(wto.EU)),
    "japan": ("JPN", ("JPN",)),
    "china": ("CHN", ("CHN",)),
    "india": ("IND", ("IND",)),
    "canada": ("CAN", ("CAN",)),
    "mexico": ("MEX", ("MEX",)),
    "korea-republic-of": ("KOR", ("KOR",)),
    "brazil": ("BRA", ("BRA",)),
}
SCHEDULE_FIELDS = ["schedule", "place"]


def places(schedules=SCHEDULES):
    """[{schedule, place}]: the places on the map each Schedule read applies to."""
    return [{"schedule": code, "place": place} for code, members in schedules.values() for place in members]


def _write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def lines(data, schedules=SCHEDULES, cache=None, pause=1.0, log=print, fetch=cts.fetch_part):
    """Every tariff line of both parts of each Schedule, written to data/wto/bound_lines.csv; the rows."""
    rows = []
    for member, (code, _) in schedules.items():
        found = []
        for part in cts.PARTS:
            found += fetch(member, code, part, pause=pause, log=log, cache=cache)
        if not found:
            raise http.FetchError("no tariff lines read from the CTS of %s" % member)
        kinds = {k: sum(r["kind"] == k for r in found) for k in ("ad valorem", "non ad valorem", "unbound")}
        log("  %s: %d lines, %s" % (code, len(found), kinds))
        rows += found
    _write_csv(wto_refresh.folder(data) / LINES, rows, cts.FIELDS)
    _write_csv(wto_refresh.folder(data) / "bound_places.csv", places(schedules), SCHEDULE_FIELDS)
    return rows


def editions(data, schedules=SCHEDULES, pause=1.0, log=print, fetch=cts.fetch_edition):
    """{schedule, hs_edition, quote, url} of each Schedule, written to data/wto/bound_editions.csv; the rows."""
    rows = [fetch(member, code, pause=pause) for member, (code, _) in schedules.items()]
    for r in rows:
        log("  %s: %s" % (r["schedule"], r["hs_edition"]))
    _write_csv(wto_refresh.folder(data) / EDITIONS, rows, cts.EDITION_FIELDS)
    return rows


def exports(data, schedules=SCHEDULES, year=wto_refresh.EXPORT_YEAR, cache=None, pause=trade_refresh.PAUSE,
            log=print, fetch=comtrade.fetch_records):
    """US exports by 6-digit code to the places of `schedules` missing from data/wto/us_exports_hs6.csv, written to
    data/wto/us_exports_bound_hs6.csv; the rows."""
    data = Path(data)
    have = set()
    stored = wto_refresh.folder(data) / wto_refresh.EXPORTS
    if stored.exists():
        with stored.open(encoding="utf-8") as handle:
            have = {r["partner"] for r in csv.DictReader(handle)}
    codes = trade_refresh.codes_asked(data)
    partners = dict(trade_refresh.partners(data))
    rows = []
    for place in [p["place"] for p in places(schedules) if p["place"] not in have]:
        if not partners.get(place):
            raise http.FetchError("%s has no Comtrade partner code in data/comtrade/partner_codes.csv" % place)
        found = fetch(place, year, codes, pause=pause, log=log, cache=cache, partner=partners[place], flow="X")
        rows += [{"partner": place, "year": year, "hs6": hs6, "value_usd": round(r["value_usd"])}
                 for hs6, r in sorted(found.items()) if r["value_usd"] > 0]
        log("  %s: US exports under %d codes in %d" % (place, sum(1 for r in found.values() if r["value_usd"] > 0),
                                                       year))
    _write_csv(wto_refresh.folder(data) / EXPORTS, rows, wto_refresh.EXPORT_FIELDS)
    return rows

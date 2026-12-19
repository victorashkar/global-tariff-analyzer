"""The steps of `scripts/refresh.py bound_lines` and of the Airflow task group of the same name.

1. `read_schedule`: one Schedule of SCHEDULES, every tariff line of both parts with its final bound duty, from the
   WTO's Consolidated Tariff Schedules (sources/cts.py), and the HS edition it is printed in, from the head of its CTS
   page. Both are written to a staging folder (the cache), not to data/. A Schedule takes about an hour of paced
   calls, and each is read on its own (one mapped Airflow task each), so a Schedule that cannot be read fails alone.
2. `merge`: data/wto/bound_lines.csv, bound_editions.csv and bound_places.csv written again, each Schedule's rows
   taken from the staging folder where it was read in this run and kept from the stored files where it was not. A
   Schedule that failed therefore keeps the lines stored before (or stays absent if it never had any), and the others
   are not held back by it. The PySpark job and the dbt mart walk a Schedule's codes from its edition to HS2022 (the
   WCO's correlation tables, sources/hs_correlation.py), so the US exports under codes it does not print find their
   lines.
3. `exports`: US exports by 6-digit HS code in wto_refresh.EXPORT_YEAR to the places of the Schedules stored that
   data/wto/us_exports_hs6.csv does not already hold (it holds the 27 EU members, for the WTO notices), written to
   data/wto/us_exports_bound_hs6.csv. A place's purchases from the US are the weights of its trade-weighted bound
   average (tariffatlas/spark/bound_rates.py). A place that cannot be read stops the step before anything is
   written over.
"""
import csv
from pathlib import Path

from . import trade_refresh, wto_refresh
from .sources import comtrade, cts, http, wto

LINES = "bound_lines.csv"
EDITIONS = "bound_editions.csv"
EXPORTS = "us_exports_bound_hs6.csv"
PLACES = "bound_places.csv"
# The staging folder of step 1, under the cache folder given.
STAGING = "bound_schedules"
# The Schedules read, by the member's name in the CTS pages' addresses, with the code their lines are stored under
# and the places on the map they apply to. The EU's Schedule binds all 27 members. Chinese Taipei is the WTO's name
# for the Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu; its Schedule binds Taiwan on the map.
# The United Kingdom's own Schedule (submitted in 2018, in force since 1 January 2021) is asked for too, but the
# CTS pages print none of its lines yet (both parts answer "0 results" and the page names no HS edition): the WTO's
# Goods Schedules e-library lists its procedure, G/MA/TAR/RS/570, as under reservations. Its task fails until the WTO
# consolidates it, and the merge keeps everything else.
SCHEDULES = {
    "european-union": ("EUN", tuple(wto.EU)),
    "japan": ("JPN", ("JPN",)),
    "china": ("CHN", ("CHN",)),
    "india": ("IND", ("IND",)),
    "canada": ("CAN", ("CAN",)),
    "mexico": ("MEX", ("MEX",)),
    "korea-republic-of": ("KOR", ("KOR",)),
    "brazil": ("BRA", ("BRA",)),
    "switzerland": ("CHE", ("CHE",)),
    "australia": ("AUS", ("AUS",)),
    "viet-nam": ("VNM", ("VNM",)),
    "chinese-taipei": ("TWN", ("TWN",)),
    "united-kingdom": ("GBR", ("GBR",)),
}
SCHEDULE_FIELDS = ["schedule", "place"]


class Unconsolidated(http.FetchError):
    """The CTS has no lines of the Schedule (the UK's today): waiting and asking again will not change that."""


def places(schedules=SCHEDULES):
    """[{schedule, place}]: the places on the map each Schedule applies to."""
    return [{"schedule": code, "place": place} for code, members in schedules.values() for place in members]


def _write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def staging(cache):
    """The staging folder of read_schedule under a cache folder."""
    return Path(cache) / STAGING


def _staged(folder, code):
    return Path(folder) / ("%s_lines.csv" % code), Path(folder) / ("%s_edition.csv" % code)


def read_schedule(member, folder, schedules=None, cache=None, pause=1.0, log=print, fetch=None, fetch_edition=None):
    """Every tariff line of both parts of one Schedule and its HS edition, written to `folder` (the staging folder)
    as <code>_lines.csv and <code>_edition.csv; {schedule, lines, kinds, hs_edition}. Anything staged for the
    Schedule before is removed first, so a failed read leaves nothing for the merge to take. A Schedule with no
    lines raises Unconsolidated; a page that cannot be read, or that names no HS edition, http.FetchError."""
    schedules, fetch = schedules or SCHEDULES, fetch or cts.fetch_part
    fetch_edition = fetch_edition or cts.fetch_edition
    code = schedules[member][0]
    lines_file, edition_file = _staged(folder, code)
    for stale in (lines_file, edition_file):
        if stale.exists():
            stale.unlink()
    found = []
    for part in cts.PARTS:
        found += fetch(member, code, part, pause=pause, log=log, cache=cache)
    if not found:
        raise Unconsolidated("no tariff lines read from the CTS of %s: both parts have no rows" % member)
    edition = fetch_edition(member, code, pause=pause)
    kinds = {k: sum(r["kind"] == k for r in found) for k in ("ad valorem", "non ad valorem", "unbound")}
    log("  %s: %d lines, %s, %s" % (code, len(found), kinds, edition["hs_edition"]))
    _write_csv(edition_file, [edition], cts.EDITION_FIELDS)
    # The lines last: a staged lines file means the edition beside it is complete too.
    _write_csv(lines_file, found, cts.FIELDS)
    return {"schedule": code, "lines": len(found), "kinds": kinds, "hs_edition": edition["hs_edition"]}


def merge(data, folder, schedules=None, log=print):
    """data/wto/bound_lines.csv, bound_editions.csv and bound_places.csv written again from the Schedules staged in
    `folder` and, for every Schedule not staged, the rows stored before; the staged files taken are removed.
    {read, kept, missing, lines}: the Schedules read in this run, those kept as stored, and those with no lines at
    all (never read). With nothing staged the three files are written back byte for byte as they were."""
    schedules = schedules or SCHEDULES
    out = wto_refresh.folder(data)
    stored_lines, stored_editions = _read_csv(out / LINES), _read_csv(out / EDITIONS)
    lines, editions, report, taken = [], [], {"read": [], "kept": [], "missing": []}, []
    for member, (code, _) in schedules.items():
        lines_file, edition_file = _staged(folder, code)
        if lines_file.exists() and edition_file.exists():
            these, edition = _read_csv(lines_file), _read_csv(edition_file)
            report["read"].append(code)
            taken += [lines_file, edition_file]
        else:
            these = [r for r in stored_lines if r["schedule"] == code]
            edition = [r for r in stored_editions if r["schedule"] == code]
            report["kept" if these else "missing"].append(code)
        lines += these
        editions += edition if these else []
    have = {r["schedule"] for r in lines}
    _write_csv(out / LINES, lines, cts.FIELDS)
    _write_csv(out / EDITIONS, editions, cts.EDITION_FIELDS)
    _write_csv(out / PLACES, [p for p in places(schedules) if p["schedule"] in have], SCHEDULE_FIELDS)
    for path in taken:
        path.unlink()
    log("  bound lines: read %s, kept %s, none for %s" % (report["read"], report["kept"], report["missing"]))
    return dict(report, lines=len(lines))


def stored_places(data):
    """[place] of data/wto/bound_places.csv: the places whose Schedule's lines are stored."""
    return [r["place"] for r in _read_csv(wto_refresh.folder(data) / PLACES)]


def exports(data, year=wto_refresh.EXPORT_YEAR, cache=None, pause=trade_refresh.PAUSE, log=print,
            fetch=comtrade.fetch_records):
    """US exports by 6-digit code to the places of data/wto/bound_places.csv missing from data/wto/us_exports_hs6.csv,
    written to data/wto/us_exports_bound_hs6.csv; the rows. (Taiwan is Comtrade's partner 490, "Other Asia, nes",
    the code under which the US reports its trade with Taiwan.)"""
    data = Path(data)
    have = set()
    stored = wto_refresh.folder(data) / wto_refresh.EXPORTS
    if stored.exists():
        with stored.open(encoding="utf-8") as handle:
            have = {r["partner"] for r in csv.DictReader(handle)}
    codes = trade_refresh.codes_asked(data)
    partners = dict(trade_refresh.partners(data))
    rows = []
    for place in [p for p in stored_places(data) if p not in have]:
        if not partners.get(place):
            raise http.FetchError("%s has no Comtrade partner code in data/comtrade/partner_codes.csv" % place)
        found = fetch(place, year, codes, pause=pause, log=log, cache=cache, partner=partners[place], flow="X")
        rows += [{"partner": place, "year": year, "hs6": hs6, "value_usd": round(r["value_usd"])}
                 for hs6, r in sorted(found.items()) if r["value_usd"] > 0]
        log("  %s: US exports under %d codes in %d" % (place, sum(1 for r in found.values() if r["value_usd"] > 0),
                                                       year))
    _write_csv(wto_refresh.folder(data) / EXPORTS, rows, wto_refresh.EXPORT_FIELDS)
    return rows

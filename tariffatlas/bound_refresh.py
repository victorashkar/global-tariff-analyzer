"""The steps of `scripts/refresh.py bound_lines` and of the Airflow tasks bound_schedule, bound_merge and bound_lines.

1. `fetch_schedule`: one Schedule of SCHEDULES, every tariff line of both parts with its final bound duty, from the
   WTO's Consolidated Tariff Schedules (sources/cts.py), and the HS edition its CTS page names. Both are staged in a
   folder of their own (by default .cache/bound_schedules: <code>.csv and <code>.edition.json), so each Schedule is
   a step that can fail, be retried and be skipped on a rerun on its own: a Schedule already staged costs no call,
   and the CTS pages themselves are kept one file a call in .cache/cts. A Schedule that fails leaves
   <code>.failed.txt with its reason; one that comes in removes it.
2. `merge`: every Schedule asked for, from the staging folder, into data/wto/bound_lines.csv (the lines),
   bound_editions.csv (the HS edition each Schedule is printed in; the PySpark job and the dbt mart walk a Schedule's
   codes from that edition to HS2022 through the WCO's correlation tables, sources/hs_correlation.py) and
   bound_places.csv, but only when every one came in. Otherwise data/wto/bound_gaps.csv lists each Schedule missing
   with its reason, as data/comtrade/gaps.csv does for Comtrade, and the three files are kept as they were, so the
   averages are never taken over some Schedules of one refresh and some of another.
3. `exports`: US exports by 6-digit HS code in wto_refresh.EXPORT_YEAR to the places of those Schedules that
   data/wto/us_exports_hs6.csv does not already hold (it holds the 27 EU members, for the WTO notices), written to
   data/wto/us_exports_bound_hs6.csv. A place's purchases from the US are the weights of its trade-weighted bound
   average (tariffatlas/spark/bound_rates.py).
"""
import csv
import json
import os
from pathlib import Path

from . import trade_refresh, wto_refresh
from .sources import comtrade, cts, http, wto

LINES = "bound_lines.csv"
EDITIONS = "bound_editions.csv"
EXPORTS = "us_exports_bound_hs6.csv"
PLACES = "bound_places.csv"
GAPS = "bound_gaps.csv"
GAP_FIELDS = ["schedule", "member", "reason"]
# The Schedules read, by the member's name in the CTS pages' addresses, with the code their lines are stored under
# and the places on the map they apply to. The EU's Schedule binds all 27 members. Switzerland's Schedule (LIX) binds
# Liechtenstein too, which the map has but WITS gives no applied rates for, so only Switzerland is placed here. The
# Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu is "chinese-taipei" in the CTS's addresses and TWN on
# the map. The United Kingdom's own Schedule is not in the CTS yet (both its pages say "No results found"), so it is
# not here; NOT_READ gives the reason the app shows.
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
}
# Places a WTO member's own Schedule binds that is not read, with the reason.
NOT_READ = {"GBR": "the United Kingdom's own WTO Schedule has no rows in the Consolidated Tariff Schedules yet (both "
                   "its pages on ttd.wto.org say \"No results found\"), so there is no line to read"}


class EmptySchedule(http.FetchError):
    """The CTS answered but gave no tariff line: waiting will not change it, so it is not retried."""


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


def staged(staging, code):
    """(lines, edition, failure note) paths of a Schedule in the staging folder."""
    staging = Path(staging)
    return staging / ("%s.csv" % code), staging / ("%s.edition.json" % code), staging / ("%s.failed.txt" % code)


def fetch_schedule(member, staging, schedules=SCHEDULES, cache=None, pause=1.0, log=print, fetch=None,
                   fetch_edition=None):
    """One Schedule: every tariff line of both parts and its HS edition, staged as <code>.csv and
    <code>.edition.json. Return the number of lines. A Schedule staged already is not asked for again. A failure
    leaves <code>.failed.txt with its reason for the merge and is raised (EmptySchedule when the CTS gave no line,
    which a retry will not change); the staged files are only ever replaced whole."""
    fetch = fetch or cts.fetch_part
    fetch_edition = fetch_edition or cts.fetch_edition
    code = schedules[member][0]
    path, edition_path, note = staged(staging, code)
    if path.exists() and edition_path.exists():
        with path.open(encoding="utf-8") as handle:
            count = sum(1 for _ in csv.DictReader(handle))
        log("  %s: %d lines staged already, not asked again" % (code, count))
        return count
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        found = []
        for part in cts.PARTS:
            found += fetch(member, code, part, pause=pause, log=log, cache=cache)
        if not found:
            raise EmptySchedule("no tariff lines read from the CTS of %s" % member)
        edition = fetch_edition(member, code, pause=pause)
    except Exception as exc:
        note.write_text("%s\n" % (exc if isinstance(exc, http.FetchError) else "%s: %s" % (type(exc).__name__, exc)),
                        encoding="utf-8")
        raise
    partial = path.with_suffix(".csv.partial")
    _write_csv(partial, found, cts.FIELDS)
    os.replace(partial, path)
    edition_path.write_text(json.dumps(edition, sort_keys=True) + "\n", encoding="utf-8")
    if note.exists():
        note.unlink()
    kinds = {k: sum(r["kind"] == k for r in found) for k in ("ad valorem", "non ad valorem", "unbound")}
    log("  %s: %d lines, %s, %s" % (code, len(found), kinds, edition["hs_edition"]))
    return len(found)


class Incomplete(http.FetchError):
    """Not every Schedule asked for came in; the stored files are kept."""


def merge(data, staging, schedules=SCHEDULES, log=print):
    """Every staged Schedule of `schedules` into data/wto/bound_lines.csv, bound_editions.csv and bound_places.csv,
    in the order of `schedules`, only when all of them are staged. data/wto/bound_gaps.csv is written either way:
    one row per Schedule missing with its reason, none when all came in. Return (lines, editions); raise Incomplete,
    leaving the three files untouched, when a Schedule is missing."""
    folder = wto_refresh.folder(data)
    rows, editions, gaps = [], [], []
    for member, (code, _) in schedules.items():
        path, edition_path, note = staged(staging, code)
        if path.exists() and edition_path.exists():
            with path.open(newline="", encoding="utf-8") as handle:
                rows += list(csv.DictReader(handle))
            editions.append(json.loads(edition_path.read_text(encoding="utf-8")))
            continue
        reason = note.read_text(encoding="utf-8").strip() if note.exists() else "not fetched yet"
        gaps.append({"schedule": code, "member": member, "reason": reason})
    _write_csv(folder / GAPS, gaps, GAP_FIELDS)
    if gaps:
        raise Incomplete("%d of %d Schedules did not come in (%s); data/wto/%s is kept as it was, see data/wto/%s"
                         % (len(gaps), len(schedules), ", ".join(g["schedule"] for g in gaps), LINES, GAPS))
    _write_csv(folder / LINES, rows, cts.FIELDS)
    _write_csv(folder / EDITIONS, editions, cts.EDITION_FIELDS)
    _write_csv(folder / PLACES, places(schedules), SCHEDULE_FIELDS)
    log("  merged %d Schedules: %d lines" % (len(schedules), len(rows)))
    return rows, editions


def lines(data, staging, schedules=SCHEDULES, cache=None, pause=1.0, log=print, fetch=None, fetch_edition=None):
    """Every Schedule in turn without Airflow (fetch_schedule, a failure logged and left to the merge), then the
    merge; (lines, editions)."""
    for member in schedules:
        try:
            fetch_schedule(member, staging, schedules, cache=cache, pause=pause, log=log, fetch=fetch,
                           fetch_edition=fetch_edition)
        except http.FetchError as exc:
            log("  %s left out: %s" % (member, exc))
    return merge(data, staging, schedules, log=log)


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

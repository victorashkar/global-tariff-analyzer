"""US imports by 6-digit code for every partner, one partner at a time.

The Comtrade preview throttles hard: after a few dozen calls it answers HTTP 429, then 403 for some minutes.
A refresh of every partner therefore cannot be one loop that stops at the first refusal. It is split into
steps that know nothing of any scheduler:

    fetch_partner   one partner: its CSV under data/comtrade/partners/, or a note saying why not
    merge           every partner CSV into data/comtrade/us_imports_hs6.csv, the others into gaps.csv
    record_manifest the manifest entry: partners asked, partners got, gaps with their reasons

airflow/dags/refresh_trade.py runs fetch_partner as one Airflow task per partner, so a refused partner is
retried on its own with a growing wait while the others go on. scripts/refresh.py runs the same steps in
order without Airflow, with the same retries (`with_retries`). Each Comtrade answer is kept in the per-call
cache (.cache/comtrade), so a retry or a rerun only asks for the batches it does not have yet.
"""
import csv
import datetime
import json
import os
import time
from pathlib import Path

from .sources import comtrade, http

YEAR = 2023
# Retry policy of one partner, the same with and without Airflow: 6 retries after the first try, waiting
# 2, 4, 8, 16, 30 and 30 minutes. The preview's 403 lasts some minutes, so shorter waits only add refusals.
RETRIES = 6
RETRY_DELAY = 120
MAX_RETRY_DELAY = 1800
PAUSE = 5.0
# The pause between calls, the retry policy and the answer cache can be set from the environment (the Docker
# image of docs/HOW_IT_WORKS.md does): name -> (setting, how to read it, default). Unset or empty keeps the default.
ENVIRONMENT = {"TRADE_PAUSE": ("pause", float, PAUSE), "TRADE_RETRIES": ("retries", int, RETRIES),
               "TRADE_RETRY_DELAY": ("retry_delay", int, RETRY_DELAY),
               "TRADE_MAX_RETRY_DELAY": ("max_retry_delay", int, MAX_RETRY_DELAY)}
# The value in dollars, the net weight in kilograms and the quantity in the unit Comtrade's code names
# (comtrade.QUANTITY_UNITS); a weight or quantity Comtrade does not give is left blank.
FIELDS = ["partner", "year", "hs6", "value_usd", "net_wgt_kg", "qty", "qty_unit_code"]
GAP_FIELDS = ["partner", "partner_code", "reason"]


class Refused(http.FetchError):
    """Comtrade refused for now (throttled or out of quota): worth trying again later."""


class Unusable(http.FetchError):
    """An answer that waiting will not change (a bad address, a reply that is not Comtrade's): no retry."""


def is_throttle(message):
    return any(sign in message for sign in ("429", "403", "quota"))


def settings(environ, root):
    """{pause, retries, retry_delay, max_retry_delay, cache} from TRADE_* variables in `environ`, with the
    defaults above and the cache in <root>/.cache/comtrade. A value that is not a number, or is negative,
    stops with a message naming the variable instead of starting a run of hours on a wrong setting."""
    out = {}
    for name, (key, kind, default) in ENVIRONMENT.items():
        text = (environ.get(name) or "").strip()
        try:
            value = kind(text) if text else default
        except ValueError:
            raise ValueError("%s must be a %s, not %r" % (name, "whole number" if kind is int else "number", text))
        if value < 0:
            raise ValueError("%s must not be negative, not %r" % (name, text))
        out[key] = value
    out["cache"] = Path(environ.get("TRADE_CACHE_DIR") or Path(root) / ".cache" / "comtrade")
    return out


def codes_asked(data):
    """Every 6-digit code of the stored chapters 1 to 97."""
    codes = set()
    with (data / "hts" / "chapters.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            number = json.loads(line)["htsno"].replace(".", "")
            if len(number) >= 6:
                codes.add(number[:6])
    return codes


def partners(data):
    """[(iso3, Comtrade code or None)] of every partner in data/comtrade/partner_codes.csv, in file order."""
    return [(r["iso3"], int(r["partner_code"]) if r["partner_code"] else None)
            for r in _read(data / "comtrade" / "partner_codes.csv")]


def partner_folder(data):
    return data / "comtrade" / "partners"


def _note(data, iso3):
    return partner_folder(data) / ("%s.failed.txt" % iso3)


def fetch_partner(iso3, code, data, year=YEAR, codes=None, cache=None, pause=PAUSE, log=print):
    """Fetch one partner's US imports by code and write partners/<iso3>.csv; return the number of rows.

    No waiting inside: a refusal raises Refused at once, so the caller (Airflow or with_retries) decides
    when to try again. Every answer already got stays in `cache`, so the next try starts where this one
    stopped. Each failure leaves partners/<iso3>.failed.txt with its reason for the merge step; a success
    removes it. The CSV is replaced only by a complete new answer.
    """
    codes = codes_asked(data) if codes is None else codes
    folder = partner_folder(data)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if code is None:
            raise http.FetchError("Comtrade's reference list has no current partner code for %s" % iso3)
        found = comtrade.fetch_records(iso3, year, codes, pause=pause, log=log, cache=cache, waits=(), partner=code)
    except http.FetchError as exc:
        message = str(exc)
        _note(data, iso3).write_text(message + "\n", encoding="utf-8")
        raise (Refused if is_throttle(message) else Unusable)(message) from exc
    rows = [{"partner": iso3, "year": year, "hs6": hs6, "value_usd": "%.0f" % r["value_usd"],
             "net_wgt_kg": _amount(r["net_wgt_kg"]), "qty": _amount(r["qty"]), "qty_unit_code": r["qty_unit_code"]}
            for hs6, r in sorted(found.items())]
    partial = folder / ("%s.csv.partial" % iso3)
    _write(partial, rows, FIELDS)
    os.replace(partial, folder / ("%s.csv" % iso3))
    if _note(data, iso3).exists():
        _note(data, iso3).unlink()
    return len(rows)


def merge(data, asked, year=YEAR):
    """Join the partner CSVs of `year` into us_imports_hs6.csv; list every partner asked without one in
    gaps.csv with its reason. Return (rows written, partners got, gaps). A failed partner never stops it."""
    folder, rows, got, gaps = partner_folder(data), [], [], []
    for iso3, code in sorted(asked, key=lambda p: p[0]):
        path, note = folder / ("%s.csv" % iso3), _note(data, iso3)
        own = _read(path) if path.exists() else None
        if own is None or any(int(r["year"]) != year for r in own):
            reason = (note.read_text(encoding="utf-8").strip() if note.exists()
                      else "not fetched yet" if own is None else "the stored answer is for another year")
            gaps.append({"partner": iso3, "partner_code": code or "", "reason": reason})
            continue
        got.append(iso3)
        rows += own
    if not got:
        raise http.FetchError("no partner was fetched; the stored file is kept")
    _write(data / "comtrade" / "us_imports_hs6.csv", rows, FIELDS)
    _write(data / "comtrade" / "gaps.csv", gaps, GAP_FIELDS)
    return len(rows), got, gaps


def record_manifest(data, asked, got, gaps, rows, codes, year=YEAR, today=None):
    """Write the comtrade entry of data/manifest.json."""
    path = data / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    manifest["comtrade"] = {
        "source": "UN Comtrade, US imports by 6-digit HS code (public preview API)", "url": comtrade.PREVIEW,
        "page": comtrade.PAGE, "files": ["data/comtrade/us_imports_hs6.csv", "data/comtrade/gaps.csv"],
        "records": rows, "year": year, "codes_asked": codes, "partners_asked": len(asked),
        "partners": sorted(got), "gaps": len(gaps),
        "licence": "UN Comtrade terms of use; cite UN Comtrade",
        "retrieved": today or datetime.date.today().isoformat()}
    path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return manifest["comtrade"]


def waits(retries=RETRIES, delay=RETRY_DELAY, most=MAX_RETRY_DELAY):
    """Seconds waited before each retry: the delay doubles every time, up to `most`."""
    return [min(delay * 2 ** n, most) for n in range(retries)]


def with_retries(step, retries=RETRIES, delay=RETRY_DELAY, most=MAX_RETRY_DELAY, sleep=time.sleep, log=print):
    """Run step() until it succeeds, waiting between tries as Airflow would with exponential backoff.
    Only Refused is tried again; the last refusal is raised."""
    for wait in waits(retries, delay, most) + [None]:
        try:
            return step()
        except Refused as exc:
            if wait is None:
                raise
            log("  refused (%s); trying again in %d s" % (str(exc)[-60:], wait))
            sleep(wait)


def refresh(data, cache=None, year=YEAR, only=None, sleep=time.sleep, pause=PAUSE, log=print, retries=RETRIES,
            retry_delay=RETRY_DELAY, max_retry_delay=MAX_RETRY_DELAY):
    """Every step in order, without Airflow. Returns the manifest entry. `only` limits the partners fetched;
    every partner is merged, so the stored CSVs of the others are kept. A partner whose answers are all in
    `cache` costs no call, so a second run over the same cache asks only for the partners still missing."""
    asked = partners(data)
    codes = codes_asked(data)
    for iso3, code in [p for p in asked if not only or p[0] in only]:
        try:
            with_retries(lambda: fetch_partner(iso3, code, data, year, codes, cache, pause, log),
                         retries, retry_delay, max_retry_delay, sleep=sleep, log=log)
        except http.FetchError as exc:
            log("  %s left out: %s" % (iso3, exc))
    rows, got, gaps = merge(data, asked, year)
    return record_manifest(data, asked, got, gaps, rows, len(codes), year)


def _amount(value):
    """A weight or quantity as written: at most three decimals, no trailing zeros, blank when unknown."""
    return "" if value is None else ("%.3f" % value).rstrip("0").rstrip(".")


def _read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
